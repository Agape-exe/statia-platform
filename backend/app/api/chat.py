import asyncio
import logging
from contextlib import asynccontextmanager
from datetime import datetime, timedelta, timezone
from typing import Annotated
from uuid import UUID, uuid4

from fastapi import APIRouter, File, Form, HTTPException, Query, Request, Response, UploadFile
from pydantic import ValidationError

from app.core.auth import CurrentUser
from app.models.chat import (AssistantReply, ConversationCreate, Decision, FileRows, HeaderRow, IngestionView, Plan,
                             ProviderChange, Rename, Turn)
from app.services.providers import (DEFAULT_PROVIDER, catalog, check_available, check_default_available,
                                    require_rollback_safety, session_for)
from app.services.plan_capabilities import descriptive_warnings
from app.services.gemini import validate_reply
from app.services.conversation import ACTION_LABELS, linked_files, process_turn
from app.services.columnar import new_workdir, remove_tree
from app.services.ingestion import effective, new_state, receive, start, status, visible
from app.services.formats import DATASETS, INSTRUMENTS, MIMES, WORKBOOKS, check_format
from app.services.profiling import instrument_limit, safe_name
from app.services.execution_preparation import EXECUTION_ACTIONS, normalized_preparation
from app.services.titles import title_completed_activity

router = APIRouter(prefix='/projects/{project_id}', tags=['Asistente'])


async def project_for(identity, project_id):
    return await identity.store.one('projects', {'id': str(project_id), 'user_id': identity.user_id})


async def conversation_for(identity, project_id, conversation_id):
    await project_for(identity, project_id)
    conversation = await identity.store.one('conversations', {'id': str(conversation_id), 'project_id': str(project_id)})
    if conversation.get('active_request_id') and conversation.get('active_since'):
        started = datetime.fromisoformat(conversation['active_since'].replace('Z', '+00:00'))
        if started < datetime.now(timezone.utc) - timedelta(seconds=180):
            await identity.store.rpc('fail_chat_turn', {'p_conversation': str(conversation_id), 'p_request': conversation['active_request_id']})
            conversation = await identity.store.one('conversations', {'id': str(conversation_id), 'project_id': str(project_id)})
    return conversation


@router.get('/conversations', summary='Listar conversaciones del proyecto')
async def list_conversations(project_id: UUID, user: CurrentUser):
    await project_for(user, project_id)
    return await user.store.rows('conversations', {'project_id': str(project_id)}, order='updated_at.desc')


@router.post('/conversations', status_code=201, summary='Crear conversación con bienvenida y etapa inicial')
async def create_conversation(project_id: UUID, body: ConversationCreate, user: CurrentUser, request: Request):
    await project_for(user, project_id)
    if not request.app.state.settings.legacy_chat:
        from app.services.chat import check_available as check_chat
        check_chat(request.app.state)
        await require_rollback_safety(user.store, 'openai')
        cid = await user.store.rpc('create_provider_conversation', {'p_project': str(project_id), 'p_source': None, 'p_provider': 'openai'})
        return await user.store.one('conversations', {'id': cid})
    provider = body.provider
    if body.source_conversation_id:
        source = await conversation_for(user, project_id, body.source_conversation_id)
        if not source.get('stage_data', {}).get('goal_change'):
            raise HTTPException(409, 'No hay una nueva finalidad pendiente en la conversación de origen.')
        # Una nueva finalidad conserva el destinatario elegido en su origen; no cambia sin acción del usuario.
        provider = provider or source.get('assistant_provider', 'gemini')
    if provider is None:
        provider = DEFAULT_PROVIDER
        check_default_available(request.app.state)
    if provider != 'gemini':
        check_available(provider, request.app.state)
        await require_rollback_safety(user.store, provider)
    cid = await user.store.rpc('create_provider_conversation', {'p_project': str(project_id),
        'p_source': str(body.source_conversation_id) if body.source_conversation_id else None, 'p_provider': provider})
    return await user.store.one('conversations', {'id': cid})


@router.get('/assistant-providers', summary='Informar los destinatarios de datos y su disponibilidad')
async def assistant_providers(project_id: UUID, user: CurrentUser, request: Request):
    await project_for(user, project_id)
    return catalog(request.app.state)


@router.patch('/conversations/{conversation_id}/provider', summary='Cambiar explícitamente el destinatario de próximos turnos')
async def change_provider(project_id: UUID, conversation_id: UUID, body: ProviderChange, user: CurrentUser, request: Request):
    from app.api.chat_turns import require_legacy
    require_legacy(request)
    await conversation_for(user, project_id, conversation_id)
    check_available(body.provider, request.app.state)
    await require_rollback_safety(user.store, body.provider)
    await user.store.rpc('select_conversation_provider', {'p_conversation': str(conversation_id),
        'p_provider': body.provider, 'p_expected': body.expected_provider})
    return await user.store.one('conversations', {'id': str(conversation_id)})


@router.get('/conversations/{conversation_id}', summary='Recuperar conversación, mensajes, archivos y propuestas')
async def get_conversation(project_id: UUID, conversation_id: UUID, user: CurrentUser, request: Request):
    conversation = await conversation_for(user, project_id, conversation_id)
    if conversation.get('stage_data', {}).get('execution_preparation'):
        conversation = {**conversation, 'stage_data': {**conversation['stage_data'], 'execution_preparation': normalized_preparation(conversation['stage_data']['execution_preparation'])}}
    messages = await user.store.rows('messages', {'conversation_id': str(conversation_id)}, order='position.desc', limit=100)
    messages.reverse()
    await attach_run_events(user.store, conversation_id, messages)
    await attach_analyses(user.store, conversation_id, messages)
    preparation_run = None
    request_id = (conversation.get('stage_data', {}).get('execution_preparation') or {}).get('result', {}).get('request_id')
    if request_id:
        runs = await user.store.rows('analysis_runs', {'conversation_id': str(conversation_id), 'request_id': request_id}, select='id,request_id,status')
        preparation_run = next((r for r in runs if r['status'] in ('completed', 'partial') or r.get('result') is not None), None)
        if preparation_run:
            preparation_run = {k: preparation_run[k] for k in ('id', 'request_id', 'status')}
    proposals = await user.store.rows('analysis_proposals', {'conversation_id': str(conversation_id)}, order='created_at.asc')
    latest = await user.store.rows('analysis_runs', {'conversation_id': str(conversation_id), 'project_id': str(project_id)}, order='created_at.desc', limit=1, select='id,proposal_id,status')
    latest_run = {k: latest[0][k] for k in ('id', 'proposal_id', 'status')} if latest else None
    turns = await user.store.rows('chat_requests', {'conversation_id': str(conversation_id)}, order='created_at.desc', limit=1)
    retry = None
    if turns and (turns[0]['status'] == 'failed' or conversation.get('active_request_id') == turns[0]['request_id']):
        retry = {key: value for key, value in turns[0]['payload'].items() if key != 'display'}
        retry['request_id'] = turns[0]['request_id']
        from app.api.chat_turns import ACTIONS
        # Un turno del asistente anterior no se puede reintentar con el chat actual.
        if not request.app.state.settings.legacy_chat and (turns[0].get('provider') != 'openai' or retry['action'] not in ACTIONS):
            retry = None
    registry = request.app.state.ingestions
    files = [visible(f, registry) for f in await linked_files(user.store, conversation)]
    return {'conversation': conversation, 'messages': messages, 'files': files, 'proposals': proposals,
            'retry_turn': retry, 'has_more_messages': len(messages) == 100, 'preparation_run': preparation_run, 'latest_analysis_run': latest_run}


@router.get('/conversations/{conversation_id}/messages', summary='Recuperar historial anterior por posición, sin perder mensajes antiguos')
async def earlier_messages(project_id: UUID, conversation_id: UUID, user: CurrentUser,
                           before: Annotated[int, Query(gt=0)]):
    await conversation_for(user, project_id, conversation_id)
    messages = await user.store.rows('messages', {'conversation_id': str(conversation_id), 'position': ('lt', before)}, order='position.desc', limit=100)
    messages.reverse()
    await attach_run_events(user.store, conversation_id, messages)
    await attach_analyses(user.store, conversation_id, messages)
    return {'messages': messages, 'has_more_messages': len(messages) == 100}


def ready_files(files, registry):
    # Un dataset fallido o en proceso no tiene perfil: no participa en comprensión ni planes.
    return [f for f in files if f['file_role'] != 'dataset' or status(f, registry) in (None, 'listo')]


async def attach_analyses(store, conversation_id, messages):
    """Análisis del chat junto al mensaje que los explica. Sin la migración 012 el historial sigue visible."""
    from app.services.chat import saved_analyses
    answers = [m['id'] for m in messages if m['role'] == 'assistant']
    try:
        analyses = await saved_analyses(store, str(conversation_id), answers) if answers else []
    except HTTPException as exc:
        if exc.status_code != 503:
            raise
        analyses = []
    for message in messages:
        if own := [{k: a[k] for k in ('id', 'title', 'manifest')} for a in analyses if a['message_id'] == message['id']]:
            message['analyses'] = own


async def attach_run_events(store, conversation_id, messages):
    ids = [m.get('metadata', {}).get('analysis_run_id') for m in messages if m.get('metadata', {}).get('analysis_run_id')]
    if not ids:
        return
    runs = await store.rows('analysis_runs', {'conversation_id': str(conversation_id), 'id': ids}, select='id,proposal_id,request_id,status')
    by_id = {r['id']: r for r in runs}
    for message in messages:
        run = by_id.get(message.get('metadata', {}).get('analysis_run_id'))
        if run:
            message['metadata'] = {**message['metadata'], 'proposal_id': run['proposal_id'], 'execution_request_id': run['request_id'], 'execution_status': run['status']}


@router.patch('/conversations/{conversation_id}', summary='Renombrar sin sobrescritura automática posterior')
async def rename_conversation(project_id: UUID, conversation_id: UUID, body: Rename, user: CurrentUser):
    await conversation_for(user, project_id, conversation_id)
    return (await user.store.update('conversations', {'id': str(conversation_id)}, {'title': body.title, 'title_manual': True}))[0]


@router.delete('/conversations/{conversation_id}', status_code=204, summary='Eliminar conversación conservando archivos reutilizables del proyecto')
async def delete_conversation(project_id: UUID, conversation_id: UUID, user: CurrentUser):
    conversation = await conversation_for(user, project_id, conversation_id)
    if conversation.get('active_request_id'):
        raise HTTPException(409, 'Espera a que termine el turno antes de eliminar la conversación.')
    await remove_charts(user, project_id, conversation_id)
    await user.store.delete('conversations', {'id': str(conversation_id)})


async def remove_charts(user, project_id, conversation_id):
    """Los gráficos del chat se borran antes que la conversación: después RLS ya no los reconoce."""
    from app.services.chat import BUCKET, chart_path, saved_analyses
    try:
        for analysis in await saved_analyses(user.store, str(conversation_id), limit=1000):
            for number in range(1, len(analysis['manifest']['graficos']) + 1):
                await user.store.remove_object(chart_path(user.user_id, project_id, conversation_id, analysis['id'], number), bucket=BUCKET)
    except HTTPException:
        logging.getLogger(__name__).warning('Quedaron gráficos de una conversación eliminada sin borrar de Storage.')


@router.post('/conversations/{conversation_id}/turns', summary='Persistir y procesar un turno idempotente o una acción del flujo')
async def send_turn(project_id: UUID, conversation_id: UUID, body: Turn, user: CurrentUser, request: Request):
    conversation = await conversation_for(user, project_id, conversation_id)
    if body.action == 'message' and not body.content:
        raise HTTPException(422, 'Escribe un mensaje.')
    if not request.app.state.settings.legacy_chat:
        from app.api.chat_turns import start_turn
        return await start_turn(project_id, conversation, body, user, request)
    payload = body.model_dump(mode='json', exclude={'request_id'}, exclude_none=True)
    execution_labels = EXECUTION_ACTIONS
    payload['display'] = body.content or execution_labels.get(body.action) or ACTION_LABELS[body.action]
    params = {'p_conversation': str(conversation_id), 'p_request': str(body.request_id)}
    registry = request.app.state.ingestions
    processing = [f['original_name'] for f in await linked_files(user.store, conversation)
                  if f['file_role'] == 'dataset' and status(f, registry) in ('pendiente', 'procesando')]
    if processing:
        raise HTTPException(409, f'Todavía se está procesando «{processing[0]}». Espera a que termine para continuar.')
    # Filas anteriores a la migración 007 eran Gemini; el predeterminado nuevo no se les aplica.
    selected = conversation.get('assistant_provider', 'gemini')
    await require_rollback_safety(user.store, selected)
    provider = session_for(selected, request.app.state)
    started = await user.store.rpc('begin_provider_chat_turn', {**params, 'p_payload': payload,
        'p_provider': selected, 'p_model': provider.trace['model']})
    if started == 'completed':
        return {'status': 'completed', 'replayed': True}
    if started == 'provider_changed':
        raise HTTPException(409, 'El proveedor cambió o este reintento pertenece a otra configuración. Recarga y envía una nueva solicitud explícita.')
    if started in ('busy', 'mismatch'):
        raise HTTPException(409, 'Ya hay una respuesta en curso. Espera y recarga.' if started == 'busy' else 'La clave de reintento pertenece a otro mensaje.')
    try:
        conversation = await conversation_for(user, project_id, conversation_id)
        files = ready_files(await linked_files(user.store, conversation), registry)
        # La interpretación de resultados históricos no depende de volver a
        # descargar originales. Ampliar perfiles legados solo al comprender.
        if body.action == 'files_ready' or conversation['current_stage'] in ('upload_dataset', 'understanding', 'goal'):
            files = [await with_workbook(file, request, user) for file in files]
        # Libros aún sin hoja interna (incluidos los pendientes de versiones anteriores): la fija el sistema.
        files = [await auto_select_sheet(file, request, user, project_id) for file in files]
        project = await project_for(user, project_id)
        # Tiempo total menor que la concesión durable de 180 segundos.
        async with asyncio.timeout(150):
            if body.share_instrument_text:
                from app.services.instrument_worker import inspect_instrument
                expanded = []
                for attached in files:
                    if attached['file_role'] == 'instrument' and not attached['metadata'].get('instrument_extraction_version'):
                        async with request.app.state.profile_lock:
                            original = await user.store.download(attached['storage_path'])
                            metadata = await inspect_instrument(attached['original_name'], original, request.app.state.settings)
                        attached = {**attached, 'metadata': metadata}
                    expanded.append(attached)
                files = expanded
            preparation = normalized_preparation(conversation.get('stage_data', {}).get('execution_preparation'))
            from app.services.execution_preparation import preparation_message_route
            preparing = preparation_message_route(body, preparation) == 'execution' and (body.action in ('prepare_execution', 'clarify_execution', 'review_execution') or bool(preparation.get('result', {}).get('questions')))
            command = None if preparing else await workbook_command(conversation, body, files, request, user, project_id)
            if command:
                result = command
            elif preparing:
                if request.app.state.analysis_lock.locked():
                    raise HTTPException(409, 'El motor está ocupado. Reintenta la misma solicitud en un momento.')
                async with request.app.state.analysis_lock:
                    result = await process_turn(user.store, project, conversation, body, files, provider, request.app.state.settings, request.app.state.analysis_lock)
            else:
                result = await process_turn(user.store, project, conversation, body, files, provider, request.app.state.settings, request.app.state.analysis_lock)
        title_completed_activity(conversation, body, result)
        result.setdefault('metadata', {})['reply_to_request_id'] = str(body.request_id)
        result['metadata']['selected_provider'] = selected
        result['metadata']['generation'] = provider.trace if provider.calls else {'source': 'deterministic'}
        await user.store.rpc('finish_chat_turn', {**params, 'p_result': result})
    except BaseException as exc:
        try:
            await asyncio.shield(user.store.rpc('fail_chat_turn', params))
        except Exception:
            logging.getLogger(__name__).warning('No se pudo liberar el turno; expirará su concesión.')
        if isinstance(exc, TimeoutError):
            raise HTTPException(504, 'La consulta tardó demasiado. Tu mensaje se conservó; puedes reintentar.') from None
        raise
    return {'status': 'completed', 'replayed': False}


@router.patch('/conversations/{conversation_id}/proposals/{proposal_id}', summary='Aceptar o rechazar un plan, sin ejecutar estadísticas')
async def decide(project_id: UUID, conversation_id: UUID, proposal_id: UUID, body: Decision, user: CurrentUser,
                 request: Request):
    from app.api.chat_turns import require_legacy
    require_legacy(request)
    conversation = await conversation_for(user, project_id, conversation_id)
    proposal = await user.store.one('analysis_proposals', {'id': str(proposal_id), 'conversation_id': str(conversation_id)})
    # Replay de una decisión histórica: no transiciona a ready ni reinterpreta su contrato.
    # Preparación/ejecución revalidan obligatoriamente productos, incluso si ya fue aceptada.
    if proposal['status'] == body.status:
        return {'status': body.status}
    if body.status == 'accepted':
        try:
            plan = Plan.model_validate(proposal['analysis_plan'])
            from app.services.variable_types import check_study_revision
            project = await project_for(user, project_id)
            await check_study_revision(plan, user.store, project)
            from app.services.workbook_context import attach_structure
            files = attach_structure(ready_files(await linked_files(user.store, conversation), request.app.state.ingestions),
                                     conversation.get('stage_data', {}))
            validate_reply(AssistantReply(response='Validación del plan', suggested_stage='proposal', proposals=[plan]),
                           files, project, conversation.get('stage_data', {}))
            from app.services.requested_scope import proposal_scope, validate_plan_scope
            scope = await proposal_scope(user.store, proposal, conversation.get('stage_data', {}).get('requested_scope'))
            validate_plan_scope(plan, scope, files)
        except (ValidationError, ValueError) as exc:
            from app.services.planning_errors import PlanningError
            if isinstance(exc, PlanningError) and exc.category in ('output_scope', 'output_capability', 'requested_scope', 'variable_type'):
                raise HTTPException(422, str(exc), headers={'X-Statia-Error': exc.category}) from None
            raise HTTPException(422, 'El plan ya no es válido para los archivos actuales. Solicita una propuesta nueva.') from None
    if proposal['status'] != body.status:
        await user.store.rpc('decide_proposal', {'p_conversation': str(conversation_id), 'p_proposal': str(proposal_id), 'p_status': body.status})
    return {'status': body.status, 'warnings': descriptive_warnings(plan) if body.status == 'accepted' else []}


# Solo los datos del resumen plegado de Datos: el perfil completo no se lee al listar.
MAX_SHEETS = 30  # Límite de hojas por libro en la ingesta.
SUMMARY_SELECT = ('sheets:metadata->sheets,selected_sheet:metadata->selected_sheet,rows:metadata->profile->row_count,'
                  'columns:metadata->profile->column_count,empty:metadata->layout->empty_unnamed_columns,'
                  + ','.join(f'role_{i}:metadata->sheet_profiles->{i}->role' for i in range(MAX_SHEETS)))


def listed_summary(file, metadata):
    """Hojas de datos del libro; filas y columnas solo si hay una única tabla. Ninguna hoja se destaca."""
    if metadata is None:
        values = {key: file.pop(key, None) for key in ('sheets', 'selected_sheet', 'rows', 'columns', 'empty')}
        roles = [file.pop(f'role_{i}', None) for i in range(MAX_SHEETS)]
    else:
        profile = metadata.get('profile') or {}
        values = {'sheets': metadata.get('sheets'), 'selected_sheet': metadata.get('selected_sheet'),
                  'rows': profile.get('row_count'), 'columns': profile.get('column_count'),
                  'empty': (metadata.get('layout') or {}).get('empty_unnamed_columns')}
        roles = [entry.get('role') for entry in metadata.get('sheet_profiles') or []]
    names = values['sheets'] or []
    if file['file_role'] != 'dataset' or (values['rows'] is None and not names):
        return None
    data_sheets, single = None, True
    if file['file_type'] in WORKBOOKS:
        if any(roles):
            data = [name for name, role in zip(names, roles) if role == 'datos']
            data_sheets, single = len(data), data == [values['selected_sheet']]
        else:
            single = len(names) == 1  # Libro histórico: sus hojas aún no tienen rol guardado.
    known = single and values['rows'] is not None and values['columns'] is not None
    return {'data_sheets': data_sheets, 'total_sheets': len(names) if file['file_type'] in WORKBOOKS else None,
            'rows': values['rows'] if known else None,
            'columns': values['columns'] - len(values['empty'] or []) if known else None}


@router.get('/files', summary='Listar archivos disponibles para reutilización')
async def list_files(project_id: UUID, user: CurrentUser, request: Request):
    await project_for(user, project_id)
    files = await user.store.rows('project_files', {'project_id': str(project_id)}, order='created_at.desc',
                                 select='id,original_name,file_type,file_role,file_size,created_at,'
                                        'ingestion:metadata->ingestion,original_only:metadata->original_only,' + SUMMARY_SELECT)
    registry = request.app.state.ingestions
    listed = []
    for file in files:
        metadata = None if 'ingestion' in file else file.pop('metadata', None) or {}
        stored = file.pop('ingestion') if metadata is None else metadata.get('ingestion')
        only = file.pop('original_only', None) if metadata is None else metadata.get('original_only')
        summary = listed_summary(file, metadata)
        state = effective({'id': file['id'], 'metadata': {'ingestion': stored}}, registry)
        listed.append({**file, 'metadata': {'sheets': [], **({'ingestion': state} if state else {}),
                                            **({'original_only': only} if only else {})},
                       **({'summary': summary} if summary else {})})
    return listed


@router.post('/conversations/{conversation_id}/files', status_code=201, summary='Inspeccionar, subir a bucket privado y asociar archivo')
async def upload_file(project_id: UUID, conversation_id: UUID, request: Request, user: CurrentUser,
                      file: Annotated[UploadFile, File()], file_role: Annotated[str, Form()] = 'dataset'):
    async with request.app.state.file_upload_lock:
        return await upload_project_file(project_id, conversation_id, request, user, file, file_role)


async def upload_project_file(project_id, conversation_id, request, user, file, file_role):
    conversation = await conversation_for(user, project_id, conversation_id)
    if file_role not in ('dataset', 'instrument'):
        raise HTTPException(422, 'El rol debe ser dataset o instrument.')
    if conversation.get('active_request_id'):
        raise HTTPException(409, 'Espera a que termine la respuesta antes de adjuntar archivos.')
    settings = request.app.state.settings
    registry = request.app.state.ingestions
    files = await linked_files(user.store, conversation)
    name = (file.filename or 'archivo')[:240]
    extension = check_format(name, INSTRUMENTS if file_role == 'instrument' else DATASETS)
    workdir = new_workdir('statia-subida-')
    keep = False
    try:
        source = workdir / f'original.{extension}'
        if file_role == 'instrument':
            # Los instrumentos conservan su flujo y su límite de 10 MB.
            limit = instrument_limit(settings)
            size, digest = await receive(file, source, limit, settings, error=HTTPException(
                413, f'El archivo supera el límite de {limit // 1048576} MB.'))
            from app.services.instrument_worker import inspect_instrument
            async with request.app.state.profile_lock:
                metadata = await inspect_instrument(name, source.read_bytes(), settings)
        else:
            size, digest = await receive(file, source, settings.max_file_bytes, settings)
            if not size:
                raise HTTPException(422, 'El archivo está vacío.')
            metadata = {'file_type': extension, 'ingestion': new_state()}
        existing = await user.store.rows('project_files', {'project_id': str(project_id)})
        match = next((f for f in existing if f['file_role'] == file_role and f['file_type'] == metadata['file_type']
                      and f.get('metadata', {}).get('content_sha256') == digest
                      # Un fallo de validación no se reutiliza: una subida nueva vuelve a procesarse.
                      and not (status(f, registry) == 'fallido' and not effective(f, registry).get('retryable'))
                      # Un libro perfilado puede necesitar otra hoja: conservar la posibilidad de nueva referencia.
                      and not (f['file_type'] in WORKBOOKS and f.get('metadata', {}).get('profile'))), None)
        linked = {f['id'] for f in files}
        if match and match['id'] in linked:
            return visible(match, registry)
        if len(files) >= settings.max_conversation_files:
            raise HTTPException(422, 'Se alcanzó el límite de archivos de la conversación.')
        if match:
            await user.store.insert('conversation_files', {'conversation_id': str(conversation_id), 'file_id': match['id'], 'project_id': str(project_id)})
            return visible(match, registry)
        metadata['content_sha256'] = digest
        fid = str(uuid4())
        path = f'{user.user_id}/{project_id}/{fid}/{safe_name(name)}'
        await user.store.upload_file(path, source, MIMES[metadata['file_type']])
        record = {'id': fid, 'project_id': str(project_id), 'uploaded_by': user.user_id, 'original_name': name,
                  'storage_path': path, 'file_type': metadata['file_type'], 'file_role': file_role, 'file_size': size, 'metadata': metadata}
        try:
            saved = (await user.store.insert('project_files', record))[0]
            await user.store.insert('conversation_files', {'conversation_id': str(conversation_id), 'file_id': fid, 'project_id': str(project_id)})
        except Exception:
            # Compensación: jamás registrar como disponible una subida que falló.
            await compensate(user.store, fid, [path])
            raise
        if file_role == 'instrument':
            return saved
        keep = True
        return await follow(request, user, saved, source, workdir, compensate_on_failure=True)
    finally:
        if not keep:
            remove_tree(workdir)


async def compensate(store, fid, paths):
    try:
        await store.delete('project_files', {'id': fid})
        for path in paths:
            await store.remove_object(path)
    except Exception:
        logging.getLogger(__name__).warning('La compensación de una subida requiere revisar objetos huérfanos del bucket.')


async def follow(request, user, record, source, workdir, *, compensate_on_failure):
    """Procesa en segundo plano y espera un tiempo acotado: los archivos pequeños vuelven listos."""
    settings = request.app.state.settings
    job, task = start(request.app, user.store.fork(), user.user_id, record, source, workdir)
    if not settings.ingest_wait_seconds:
        return visible(record, request.app.state.ingestions)
    done, _ = await asyncio.wait({task}, timeout=settings.ingest_wait_seconds)
    if done and job.failure is not None and compensate_on_failure and not job.metadata['ingestion'].get('retryable'):
        # Igual que antes: un archivo inválido detectado durante la subida no queda registrado.
        await compensate(user.store, record['id'], [record['storage_path']])
        raise job.failure
    current = await user.store.one('project_files', {'id': record['id'], 'project_id': record['project_id']})
    return visible(current, request.app.state.ingestions)


@router.get('/files/{file_id}/ingestion', response_model=IngestionView, summary='Consultar el estado del procesamiento de un dataset')
async def ingestion_state(project_id: UUID, file_id: UUID, request: Request, user: CurrentUser, response: Response):
    await project_for(user, project_id)
    file = await user.store.one('project_files', {'id': str(file_id), 'project_id': str(project_id)})
    response.headers['Cache-Control'] = 'no-store'
    state = effective(file, request.app.state.ingestions) or {'status': 'listo', 'progress': 1, 'stage': 'Listo'}
    return IngestionView.from_state(str(file_id), state)


@router.post('/files/{file_id}/ingestion', response_model=None, summary='Reintentar el procesamiento de un dataset fallido o interrumpido')
async def retry_ingestion(project_id: UUID, file_id: UUID, request: Request, user: CurrentUser):
    await project_for(user, project_id)
    async with request.app.state.file_upload_lock:
        file = await user.store.one('project_files', {'id': str(file_id), 'project_id': str(project_id)})
        state = effective(file, request.app.state.ingestions)
        if file['file_role'] != 'dataset' or state is None or state.get('status') != 'fallido':
            raise HTTPException(409, 'Solo se puede reintentar un procesamiento fallido o interrumpido.')
        if not state.get('retryable'):
            raise HTTPException(422, 'Este archivo no cumple el formato o los límites. Corrígelo y súbelo de nuevo.')
        settings = request.app.state.settings
        workdir = new_workdir('statia-reintento-')
        try:
            source = workdir / f"original.{file['file_type']}"
            size, digest = await user.store.download_to(file['storage_path'], source, max_bytes=settings.max_file_bytes)
            if digest != file['metadata'].get('content_sha256'):
                raise HTTPException(409, 'El original guardado no coincide con su huella. Vuelve a subir el archivo.')
            previous = file['metadata'].get('ingestion', {})
            metadata = {'file_type': file['file_type'], 'content_sha256': digest,
                        'ingestion': new_state(previous.get('attempts', 1) + 1)}
            record = (await user.store.update('project_files', {'id': str(file_id)}, {'metadata': metadata}))[0]
        except BaseException:
            remove_tree(workdir)
            raise
        return await follow(request, user, record, source, workdir, compensate_on_failure=False)


@router.put('/files/{file_id}/sheet', summary='Compatibilidad: fijar la hoja interna de un XLSX histórico (la interfaz no la usa)')
async def select_sheet(project_id: UUID, file_id: UUID, body: Rename, request: Request, user: CurrentUser):
    # Solo por compatibilidad con clientes anteriores: el sistema fija esa hoja interna al subir el libro
    # y todas las hojas de datos sirven para el análisis sin elegir ninguna.
    await project_for(user, project_id)
    file = await user.store.one('project_files', {'id': str(file_id), 'project_id': str(project_id)})
    return await store_sheet(file, body.title, request, user, project_id)


async def store_sheet(file, sheet, request, user, project_id, replace=False):
    """Escribe la hoja interna (`selected_sheet`, compatibilidad) con el JWT del usuario."""
    if file['file_type'] not in WORKBOOKS:
        raise HTTPException(422, 'Solo los libros de Excel permiten seleccionar hojas.')
    if status(file, request.app.state.ingestions) not in (None, 'listo'):
        raise HTTPException(409, 'El libro todavía no está listo. Espera a que termine su procesamiento.')
    # Congelar el perfil usado por planes: otra hoja se adjunta como nueva referencia.
    if file['metadata'].get('profile') and not replace:
        raise HTTPException(409, 'La hoja ya fue perfilada. Adjunta el libro de nuevo para trabajar con otra hoja sin alterar planes previos.')
    from app.services.workbook import select_profile
    file = await with_workbook(file, request, user)
    async with request.app.state.profile_lock:
        current = await user.store.one('project_files', {'id': file['id'], 'project_id': str(project_id)})
        if current['metadata'].get('profile') and not replace:
            raise HTTPException(409, 'La hoja ya fue perfilada. Adjunta el libro de nuevo sin alterar planes previos.')
        metadata = {**file['metadata'], **current['metadata']}
        if replace:
            metadata.pop('layout', None)
        metadata = select_profile(metadata, sheet)
        return (await user.store.update('project_files', {'id': file['id']}, {'metadata': metadata}))[0]


async def auto_select_sheet(file, request, user, project_id):
    """Libros pendientes (también históricos): el sistema fija la hoja interna de compatibilidad."""
    from app.services.workbook import principal_sheet
    metadata = file['metadata']
    if file['file_type'] not in WORKBOOKS or file['file_role'] != 'dataset' or metadata.get('profile') or not metadata.get('sheet_profiles'):
        return file
    sheet = principal_sheet(metadata['sheet_profiles'])
    if sheet is None:
        return file
    try:
        return await store_sheet(file, sheet, request, user, project_id)
    except HTTPException as exc:
        if exc.status_code != 409:
            raise
        # Otra petición ya la eligió: usar la selección guardada.
        return await user.store.one('project_files', {'id': file['id'], 'project_id': str(project_id)})


@router.put('/files/{file_id}/sheets/{sheet}/header', summary='Corregir la fila de encabezado de una hoja no congelada')
async def set_header_row(project_id: UUID, file_id: UUID, sheet: str, body: HeaderRow, request: Request, user: CurrentUser):
    await project_for(user, project_id)
    return await store_header_row(str(file_id), sheet, body.header_row, request, user, project_id)


async def store_header_row(file_id, sheet, header_row, request, user, project_id):
    file = await user.store.one('project_files', {'id': file_id, 'project_id': str(project_id)})
    if file['file_type'] not in WORKBOOKS or file['file_role'] != 'dataset':
        raise HTTPException(422, 'Solo los libros de Excel con datos permiten corregir la fila de encabezado.')
    if status(file, request.app.state.ingestions) not in (None, 'listo'):
        raise HTTPException(409, 'El libro todavía no está listo. Espera a que termine su procesamiento.')
    from app.services.derived import replace_derived
    from app.services.workbook import select_profile
    async with request.app.state.profile_lock:
        current = await user.store.one('project_files', {'id': file_id, 'project_id': str(project_id)})
        metadata = current['metadata']
        if sheet not in (metadata.get('sheets') or []):
            raise HTTPException(422, 'La hoja no existe en el libro.')
        # La hoja seleccionada se congela en cuanto sostiene resultados: su lectura ya no cambia.
        # Antes de la primera ejecución sí se corrige; los planes previos se revalidan al aceptar y ejecutar.
        selected = metadata.get('profile') and metadata.get('selected_sheet') == sheet
        if selected and await has_runs(user, project_id):
            raise HTTPException(409, 'Esta hoja ya sostiene resultados guardados y está congelada. Adjunta el libro de nuevo para leerla desde otra fila.')
        overrides = dict(metadata.get('header_overrides') or {})
        if header_row is None:
            overrides.pop(sheet, None)
        else:
            overrides[sheet] = header_row
        async with reinspected(current, request, user, overrides) as output:
            inspected = output['metadata']
            entry = next(e for e in inspected['sheet_profiles'] if e['sheet'] == sheet)
            if entry['status'] != 'available':
                raise HTTPException(422, 'Con esa fila de encabezado la hoja no es legible: ' + ' '.join(entry['warnings']))
            updated = {**metadata, **{k: inspected[k] for k in ('sheets', 'sheet_profiles', 'workbook_profile_version')},
                       'header_overrides': overrides}
            if selected:
                updated.pop('layout', None)
                updated = select_profile(updated, sheet)
            # El Parquet de la hoja corresponde a la lectura anterior: se sustituye por el recién derivado.
            updated, obsolete = await replace_derived(user.store, current, updated, sheet, output['tables'])
        saved = (await user.store.update('project_files', {'id': file_id}, {'metadata': updated}))[0]
        if obsolete:
            try:
                await user.store.remove_object(obsolete)
            except HTTPException:
                logging.getLogger(__name__).warning('Quedó un derivado obsoleto sin eliminar; ya no se utiliza.')
        return saved


async def has_runs(user, project_id):
    return bool(await user.store.rows('analysis_runs', {'project_id': str(project_id)}, limit=1, select='id'))


async def workbook_command(conversation, body, files, request, user, project_id):
    """«el encabezado está en la fila 3»: interpretación determinista, sin proveedor.

    «usa la hoja X» ya no se atiende aquí: no cambia ningún estado global y el turno sigue hacia el
    asistente, que enfoca sus propuestas en esa hoja (`stage_data.focus_sheets`).
    """
    from app.services.conversation import static_result
    from app.services.workbook_context import header_command
    if body.action != 'message' or not body.content:
        return None
    stage = conversation['current_stage']
    if found := header_command(body.content, files):
        file, sheet, row = found
        if file is None:
            return static_result(conversation, stage, 'Indica en qué hoja está, por ejemplo: «el encabezado de la hoja Ventas está en la fila 3».')
        try:
            updated = await store_header_row(file['id'], sheet, row, request, user, project_id)
        except HTTPException as exc:
            return static_result(conversation, stage, f'No pude leer «{sheet}» desde la fila {row}: {exc.detail}')
        entry = next(e for e in updated['metadata']['sheet_profiles'] if e['sheet'] == sheet)
        return static_result(conversation, stage, (
            f'Listo: leeré la hoja «{sheet}» con el encabezado en la fila {row} ({entry["profile"]["row_count"]} registros y '
            f'{entry["profile"]["column_count"]} columnas). El original no cambia.'))
    return None


@asynccontextmanager
async def reinspected(file, request, user, header_rows):
    """Relee un libro guardado en el proceso hijo de ingesta: la API no carga DuckDB.

    Quien llama posee el cerrojo del motor. Las tablas derivadas existen hasta salir del contexto.
    """
    from app.services.analysis_worker import run_calculation
    from app.services.ingestion import MESSAGES
    from app.services.ingestion_worker import limits
    settings = request.app.state.settings
    workdir = new_workdir()
    try:
        source = workdir / f"original.{file['file_type']}"
        await user.store.download_to(file['storage_path'], source, max_bytes=settings.max_file_bytes)
        yield await run_calculation(
            {'name': file['original_name'], 'path': str(source), 'workdir': str(workdir), 'header_rows': header_rows,
             'limits': limits(settings)},
            timeout=settings.ingest_timeout_seconds, memory_mb=320, module='app.services.ingestion_worker',
            messages=MESSAGES, output_limit=128 * 1024 * 1024)
    finally:
        await asyncio.to_thread(remove_tree, workdir)


async def with_workbook(file, request, user):
    """Ampliación efímera de perfiles antiguos; jamás reescribe su selección o perfil."""
    from app.services.workbook import WORKBOOK_PROFILE_VERSION
    if file['file_type'] not in WORKBOOKS or (file['metadata'].get('workbook_profile_version') or 0) >= WORKBOOK_PROFILE_VERSION:
        return file
    if file['metadata'].get('original_only'):
        return file
    async with request.app.state.profile_lock, reinspected(file, request, user, file['metadata'].get('header_overrides')) as output:
        inspected = output['metadata']
    return {**file, 'metadata': {**file['metadata'], **{k: inspected[k] for k in ('sheets', 'sheet_profiles', 'workbook_profile_version')}}}


@router.get('/files/{file_id}/profile', summary='Consultar perfil descriptivo o metadatos del instrumento')
async def get_profile(project_id: UUID, file_id: UUID, user: CurrentUser, request: Request, response: Response,
                      sheet: str | None = Query(default=None, min_length=1, max_length=31)):
    await project_for(user, project_id)
    file = visible(await user.store.one('project_files', {'id': str(file_id), 'project_id': str(project_id)}),
                   request.app.state.ingestions)
    if status(file, request.app.state.ingestions) not in (None, 'listo'):
        response.headers['Cache-Control'] = 'no-store'
        return file['metadata']
    file = await with_workbook(file, request, user)
    metadata = file['metadata']
    if sheet is not None:
        if file['file_type'] in WORKBOOKS:
            from app.services.workbook import select_profile
            metadata = select_profile(metadata, sheet)
        elif file['file_role'] != 'dataset' or sheet != metadata.get('selected_sheet'):
            raise HTTPException(422, 'La hoja solicitada no existe en esta tabla.')
    response.headers['Cache-Control'] = 'no-store'
    return metadata


def without_preview(file):
    """Un dataset que Statia no pudo interpretar se guarda sin vista previa: el chat usa su original."""
    if (file['metadata'] or {}).get('original_only'):
        from app.services.ingestion_worker import ORIGINAL_ONLY
        raise HTTPException(422, ORIGINAL_ONLY)


@router.get('/files/{file_id}/rows', response_model=FileRows, summary='Consultar una página de registros del derivado, sin enviar datos a IA')
async def get_rows(project_id: UUID, file_id: UUID, request: Request, user: CurrentUser, response: Response,
                   offset: int = Query(default=0, ge=0, le=20_000_000), limit: int = Query(default=50, ge=1, le=100),
                   sheet: str | None = Query(default=None, min_length=1, max_length=31)):
    from app.services.analysis_worker import run_calculation
    from app.services.data_preview import empty_unnamed_columns, requested_sheet
    from app.services.derived import opened_tables
    from app.services.ingestion_worker import limits
    from app.services.table_worker import MESSAGES
    await project_for(user, project_id)
    file = await user.store.one('project_files', {'id': str(file_id), 'project_id': str(project_id)})
    if file['file_role'] != 'dataset':
        raise HTTPException(422, 'Los instrumentos se consultan desde sus metadatos.')
    if status(file, request.app.state.ingestions) not in (None, 'listo'):
        raise HTTPException(409, 'El archivo todavía no está listo para consultar sus registros.')
    without_preview(file)
    settings = request.app.state.settings
    sheet = requested_sheet(file, sheet)
    if file['file_type'] in WORKBOOKS and sheet not in (file['metadata'].get('sheets') or [sheet]):
        raise HTTPException(422, 'La hoja seleccionada no existe en el original.')
    # DuckDB solo en un proceso hijo acotado y con el cerrojo del motor: un único hijo a la vez.
    async with opened_tables(user.store, settings) as open_table:
        table = await open_table(file, sheet)
        async with request.app.state.profile_lock:
            page = await run_calculation(
                {'table': table, 'file_type': file['file_type'], 'sheet': sheet, 'offset': offset, 'limit': limit,
                 'omit': empty_unnamed_columns(file['metadata'], sheet), 'limits': limits(settings)},
                timeout=settings.ingest_timeout_seconds, memory_mb=320, module='app.services.table_worker',
                messages=MESSAGES, output_limit=16 * 1024 * 1024)
    response.headers['Cache-Control'] = 'no-store'
    return page


@router.get('/files/{file_id}/exploration', summary='Explorar una tabla completa para la vista Datos, sin enviar datos a IA')
async def get_exploration(project_id: UUID, file_id: UUID, request: Request, user: CurrentUser, response: Response,
                          sheet: str | None = Query(default=None, min_length=1, max_length=31)):
    from app.services.analysis_worker import run_calculation
    from app.services.data_preview import empty_unnamed_columns, requested_sheet
    from app.services.derived import opened_tables
    from app.services.exploration import cache_path, initial_sheet, read_cache, sheet_list, stored_profile, write_cache
    from app.services.exploration_worker import MESSAGES
    from app.services.ingestion_worker import limits
    await project_for(user, project_id)
    file = await user.store.one('project_files', {'id': str(file_id), 'project_id': str(project_id)})
    if file['file_role'] != 'dataset':
        raise HTTPException(422, 'La exploración solo está disponible para datasets.')
    if status(file, request.app.state.ingestions) not in (None, 'listo'):
        raise HTTPException(409, 'El archivo todavía no está listo para explorarlo.')
    without_preview(file)
    response.headers['Cache-Control'] = 'no-store'
    file = await with_workbook(file, request, user)
    sheets = sheet_list(file)
    if file['file_type'] in WORKBOOKS:
        sheet = sheet or initial_sheet(sheets)
        if sheet is None:
            return {'sheet': None, 'sheets': sheets, 'table': None}
        entry = next((s for s in sheets if s['sheet'] == sheet), None)
        if entry is None:
            raise HTTPException(422, 'La hoja seleccionada no existe en el original.')
        if not entry['available']:
            raise HTTPException(422, f'No se puede explorar esta hoja: {entry["reason"]}')
    else:
        sheet = requested_sheet(file, sheet)
    settings = request.app.state.settings
    cached = cache_path(file, sheet, settings)
    table = await asyncio.to_thread(read_cache, cached)
    if table is None:
        async with opened_tables(user.store, settings) as open_table:
            source = await open_table(file, sheet)
            async with request.app.state.profile_lock:
                table = await run_calculation(
                    {'table': source, 'file_type': file['file_type'], 'sheet': sheet,
                     'profile': stored_profile(file, sheet), 'omit': empty_unnamed_columns(file['metadata'], sheet),
                     'limits': limits(settings)},
                    timeout=settings.ingest_timeout_seconds, memory_mb=320, module='app.services.exploration_worker',
                    messages=MESSAGES, output_limit=16 * 1024 * 1024)
        await asyncio.to_thread(write_cache, cached, table)
    return {'sheet': sheet, 'sheets': sheets, 'table': table}


@router.get('/files/{file_id}/download', summary='Descargar original con autorización del propietario y RLS')
async def download_file(project_id: UUID, file_id: UUID, user: CurrentUser):
    await project_for(user, project_id)
    file = await user.store.one('project_files', {'id': str(file_id), 'project_id': str(project_id)})
    return Response(await user.store.download(file['storage_path']), media_type=MIMES[file['file_type']],
                    headers={'Content-Disposition': f'attachment; filename="{safe_name(file["original_name"])}"', 'Cache-Control': 'no-store'})
