from fastapi import HTTPException
import re
from pydantic import ValidationError

from app.models.chat import AssistantReply, Plan
from app.services.alternatives import global_request, open_request, recover_options
from app.services.conversation_text import more_options
from app.services.gemini import build_context, compact_context
from app.services.conversation_text import ACTION_LABELS as ACTION_LABELS, asks_about_clarification, normalize, statistical_request, humanize_reply, independent_proposal, interaction_mode, proposal_limit, technical_details_requested
from app.services.methodology import levels
from app.services.titles import automatic_title
from app.services.independence import user_independence_evidence
from app.services.planning_errors import FAILURE_DETAILS, PlanningIssue, log_issues, response_failure_detail
from app.services.planning_validation import Assessment, assess_reply, retain_valid_plans
from app.services.analysis_context import saved_results_context
from app.services.research_context import current_context
from app.services.requested_scope import requested_scope, scope_question, validate_scope_reply


async def linked_files(store, conversation):
    links = await store.rows('conversation_files', {'conversation_id': conversation['id']})
    if not links:
        return []
    return await store.rows('project_files', {'project_id': conversation['project_id'], 'id': [link['file_id'] for link in links]}, order='created_at.desc')


def static_result(conversation, stage, content, *, link_ids=None):
    return {'stage': stage, 'content': content, 'message_type': 'question', 'stage_data': conversation.get('stage_data', {}),
            'link_file_ids': link_ids or [], 'proposals': [], 'metadata': {}}


def comparison_scope(conversation, turn, files):
    """Una decisión de alcance, no un supuesto estadístico a comprobar después."""
    if turn.action != 'message':
        return conversation, None
    text = normalize(turn.content)
    data = dict(conversation.get('stage_data', {}))
    if independent_proposal(turn.content):
        data.pop('comparison_scope', None)
        data.pop('pending_comparison_scope', None)
        conversation = {**conversation, 'stage_data': data}
    pending = data.get('pending_comparison_scope')
    candidate = pending
    if not candidate and statistical_request(turn.content) and re.search(r'macho|hembra|sexos|sexo|male|female', text) and re.search(r'especie|species', text):
        for file in files:
            for column in file['metadata'].get('profile', {}).get('columns', []):
                if normalize(column['name']) in ('species', 'especie', 'especies') and column['unique'] > 1:
                    candidate = {'file_id': file['id'], 'sheet': file['metadata']['selected_sheet'], 'column': column['name'],
                                 'values': sorted(levels(column)), 'request': turn.content[:2000]}
                    break
            if candidate:
                break
    if not candidate:
        return conversation, None
    all_species = bool(re.search(r'\btodas\b|cada especie|por especie', text))
    chosen = [value for value in candidate['values'] if normalize(value) in text]
    if len(chosen) == 1 and re.search(r'\bsolo\b|unicamente|no todas|no quiero todas', text):
        all_species = False
    if all_species or len(chosen) == 1:
        data['comparison_scope'] = {k: candidate[k] for k in ('file_id', 'sheet', 'column')}
        data['comparison_scope'].update(mode='all' if all_species else 'single', values=candidate['values'] if all_species else chosen)
        data['pending_comparison_scope'] = None
        return {**conversation, 'stage_data': data}, None
    data['pending_comparison_scope'] = candidate
    state = {**conversation, 'stage_data': data}
    question = ('¿Deseas analizar una especie específica (' + ', '.join(candidate['values']) +
                ') o hacer comparaciones independientes dentro de todas las especies? Es importante porque define si habrá uno o varios contrastes.')
    result = static_result(state, 'clarification', question)
    if not conversation.get('primary_goal') and statistical_request(candidate['request']):
        result['goal'] = candidate['request']
        result['title'], provisional = automatic_title(conversation, None, result['goal'])
        result['stage_data'] = {**data, 'title_provisional': provisional}
    return state, result


async def process_turn(store, project, conversation, turn, files, provider, settings, analysis_lock):
    from app.services.execution_preparation import bind_descriptive_scope, descriptive_request, normalized_preparation, preparation_turn, preparation_message_route, result_discussion
    preparation = normalized_preparation(conversation.get('stage_data', {}).get('execution_preparation'))
    alternative = await descriptive_request(store, conversation, turn) if turn.action == 'request_descriptive' else None
    route = preparation_message_route(turn, preparation)
    if not alternative and route == 'execution':
        return await preparation_turn(store, project, conversation, turn, settings)
    if not alternative and route == 'ambiguous':
        return static_result(conversation, conversation['current_stage'], '¿Quieres responder a la aclaración pendiente o hacer una consulta sobre tus resultados o metodología? Puedes seguir preguntando sin resolver ahora la preparación.')
    if alternative:
        conversation = {**conversation, 'stage_data': {**conversation.get('stage_data', {}), 'execution_preparation': preparation}}
        turn = turn.model_copy(update={'action': 'message', 'content': 'Quiero una nueva propuesta exclusivamente descriptiva como alternativa al análisis pendiente, con los mismos archivos, hojas, columnas y alcance aceptado. No cambies ni ejecutes el plan original.'})
    original_stage_data = dict(conversation.get('stage_data', {}))
    stage = conversation['current_stage']
    action = turn.action
    normalized = normalize(turn.content)
    data = dict(conversation.get('stage_data', {}))
    if action == 'workbook_structure':
        return await workbook_correction_turn(store, conversation, turn, files, data, settings, analysis_lock)
    if action == 'message' and normalized == 'hagamoslo':
        rows = await store.rows('analysis_proposals', {'conversation_id': conversation['id']}, order='created_at.desc')
        if rows:
            latest = rows[0].get('source_message_id')
            ids = [p['id'] for p in rows if p.get('source_message_id') == latest and p['status'] == 'proposed']
            if ids:
                prompt = ('Revisa y acepta esta propuesta para continuar.' if len(ids) == 1
                          else 'Elige la propuesta que deseas revisar y aceptar.')
                result = static_result(conversation, stage, prompt)
                result['metadata']['review_proposal_ids'] = ids
                return result
    reuse_pending = data.get('awaiting_reuse_update') or data.get('adding_reuse_context')
    if reuse_pending and action == 'message':
        no_update = normalized in ('no', 'continuar', 'no gracias', 'no necesito agregar nada', 'no necesito anadir nada', 'no necesito agregar informacion')
        yes_update = normalized in ('si', 'si necesito', 'si quiero agregar informacion')
        data['awaiting_reuse_update'] = False
        adding = data.pop('adding_reuse_context', False)
        conversation = {**conversation, 'stage_data': data}
        has_dataset = any(file['file_role'] == 'dataset' for file in files)
        if yes_update:
            data['adding_reuse_context'] = True
            return static_result(conversation, 'understanding' if has_dataset else 'upload_dataset',
                                 'Escribe la información adicional o adjunta archivos. Cuando termines, continúa con la comprensión.')
        if no_update or adding:
            if not has_dataset:
                return static_result(conversation, 'upload_dataset', 'Adjunta el dataset para continuar con la comprensión.')
            action = 'files_ready'
            turn = turn.model_copy(update={'action': action})
    elif reuse_pending and action in ('files_ready', 'keep_goal'):
        data.pop('adding_reuse_context', None)
        conversation = {**conversation, 'stage_data': {**data, 'awaiting_reuse_update': False}}
    if action == 'message' and stage == 'instrument':
        if normalized in ('si', 'si tengo'):
            action = 'instrument_yes'
        elif normalized in ('no', 'no tengo', 'no tengo instrumento'):
            action = 'instrument_no'
    if action in ('instrument_yes', 'instrument_no'):
        if stage != 'instrument':
            raise HTTPException(409, 'La pregunta sobre instrumentos ya fue respondida. Recarga la conversación.')
        return static_result(conversation, 'upload_instrument' if action == 'instrument_yes' else 'upload_dataset',
                             'Adjunta uno o varios instrumentos PDF o DOCX. Word antiguo .doc requiere conversión a DOCX o PDF. Después podrás continuar con los datasets.' if action == 'instrument_yes'
                             else 'Adjunta uno o varios datasets CSV, XLSX o JSON. No necesitas un instrumento.')
    if action == 'new_files':
        if stage != 'reuse':
            raise HTTPException(409, 'La selección de archivos inicial ya fue resuelta.')
        return static_result(conversation, 'instrument', '¿Tus datos están relacionados con algún instrumento de recolección de información?')
    if action == 'reuse':
        requested = [str(fid) for fid in turn.file_ids] or conversation.get('stage_data', {}).get('reuse_file_ids', [])
        if not requested:
            raise HTTPException(422, 'Selecciona los archivos que deseas reutilizar.')
        existing = await store.rows('project_files', {'project_id': project['id'], 'id': requested})
        selected = [file for file in existing if file['id'] in requested]
        if len({f['id'] for f in selected}) != len(set(requested)):
            raise HTTPException(404, 'Uno de los archivos no pertenece a este proyecto o ya no existe.')
        if len({f['id'] for f in selected + files}) > settings.max_conversation_files:
            raise HTTPException(422, 'Se alcanzó el límite de archivos de la conversación.')
        data.pop('adding_reuse_context', None)
        state = {**conversation, 'stage_data': {**data, 'awaiting_reuse_update': True}}
        linked = {f['id'] for f in files}
        result = static_result(state, 'understanding' if any(f['file_role'] == 'dataset' for f in selected + files) else 'upload_dataset',
                               '¿Necesitas añadir o actualizar información antes de continuar?',
                               link_ids=[fid for fid in dict.fromkeys(requested) if fid not in linked])
        result['metadata']['reuse_question'] = True
        return result
    if action == 'instruments_done':
        if stage != 'upload_instrument':
            raise HTTPException(409, 'Esta conversación no está esperando instrumentos.')
        return static_result(conversation, 'upload_dataset', 'Adjunta ahora uno o varios datasets. Puedes completar los instrumentos más adelante si lo necesitas.')
    if stage in ('instrument', 'reuse'):
        raise HTTPException(422, 'Responde primero la pregunta inicial con las opciones disponibles.')
    datasets = [f for f in files if f['file_role'] == 'dataset']
    from app.services.reply_contract import NON_PLANNING, contract_correction, contract_failure_detail, normalize_reply, tidy_questions
    mode = interaction_mode(turn)
    explicit_proposal = action == 'message' and proposal_limit(turn.content) is not None
    if action == 'message' and mode in ('planning', 'methodology') and any(f['file_role'] == 'instrument' for f in files) and not statistical_request(turn.content):
        from app.services.instrument_context import codes, search_query
        asks_for_items = re.search(r'^(?:que|cual(?:es)?|identifica|busca|recupera|muestra|lista|indicame) (?:son )?(?:las? |los? )?(?:preguntas|items|enunciados)\b', normalized)
        if asks_for_items or (codes(search_query(turn.content)) and re.search(r'pregunta|codigo|opciones|que dice|que significa|busca|recupera', normalized)):
            mode = 'document'
    if stage == 'upload_instrument' and action == 'message' and mode not in ('document', 'methodology') and not datasets:
        return static_result(conversation, stage, 'Adjunta tus instrumentos o elige «Continuar con los datasets» para seguir.')
    if not datasets and mode not in ('document', 'methodology'):
        raise HTTPException(422, 'Adjunta al menos un dataset antes de solicitar su comprensión.')
    if any(not f['metadata'].get('profile') and not f['metadata'].get('sheet_profiles') for f in datasets):
        raise HTTPException(422, 'No se pudo leer uno de los datasets; adjúntalo de nuevo para continuar.')
    from app.services.analysis_context import visual_question
    visual = action == 'message' and visual_question(turn.content) and not explicit_proposal and bool(
        re.search(r'expli(?:c|qu)|interpret|muestra[n]? |significa|ejes?|cu[aá]nt|cu[aá]l|anterior|guardad', turn.content, re.I)
    ) and not re.search(r'gener[ae]|crea |calcula |prop[oó]n', turn.content, re.I)
    discusses_results = not explicit_proposal and (visual or result_discussion(turn.content))
    conversation, scope_result = (conversation, None) if alternative or discusses_results or mode in NON_PLANNING else comparison_scope(conversation, turn, files)
    if scope_result:
        return scope_result
    if action == 'keep_goal':
        if not conversation.get('stage_data', {}).get('goal_change'):
            raise HTTPException(409, 'No hay un cambio de finalidad pendiente.')
        return {**static_result(conversation, stage, 'Conservamos la finalidad actual. Escribe tu siguiente pregunta o crea otra conversación cuando lo necesites.'),
                'stage_data': {**conversation.get('stage_data', {}), 'goal_change': None}}
    messages = await store.rows('messages', {'conversation_id': conversation['id']}, order='position.desc', limit=30)
    messages.reverse()
    # Reconstruir procedencia desde solicitudes ya persistidas, sin cambiar el esquema SQL.
    request_ids = [m.get('metadata', {}).get('request_id') for m in messages if m.get('metadata', {}).get('request_id')]
    if request_ids:
        requests = await store.rows('chat_requests', {'conversation_id': conversation['id'], 'request_id': request_ids})
        actions = {r['request_id']: r['payload'].get('action', 'message') for r in requests}
        messages = [{**m, 'metadata': {**m.get('metadata', {}), 'turn_action': actions[m['metadata']['request_id']]}}
                    if m.get('metadata', {}).get('request_id') in actions else m for m in messages]
    if stage == 'clarification' and action == 'message' and mode != 'document' and asks_about_clarification(turn.content):
        pending = next((m.get('metadata', {}) for m in reversed(messages) if m['role'] == 'assistant'
                        and m.get('metadata', {}).get('interaction_mode') != 'document'
                        and (m.get('message_type') == 'proposal' or m.get('metadata', {}).get('clarification_required'))), {})
        if pending.get('clarification_required') and (questions := pending.get('questions')):
            pending_scope = pending.get('requested_scope') or conversation.get('stage_data', {}).get('requested_scope')
            if (pending_scope or {}).get('unresolved'):
                current_scope = requested_scope(conversation, messages, turn, files)
                if not current_scope or not current_scope['unresolved']:
                    questions = ['Puedes volver a pedir la propuesta con el alcance que ya indicaste.']
            result = static_result(conversation, stage, 'La propuesta para esta solicitud sigue pendiente.')
            result['metadata'] = {'questions': questions, 'clarification_required': True, 'interaction_mode': 'methodology'}
            return result
    data = dict(conversation.get('stage_data', {}))
    data['independence_evidence'] = user_independence_evidence(messages, data.get('independence_evidence'))
    from app.services.workbook_context import apply_correction, text_correction
    if action == 'message' and (found := text_correction(turn.content, files)):
        # Corrección explícita de la estructura: prevalece sobre la inferencia desde este turno.
        data = apply_correction(data, found[0]['id'], found[1])
    from app.services.workbook_context import sheet_command
    if action == 'message' and (focused := sheet_command(turn.content, files)):
        # «usa la hoja X» ya no cambia un estado global: enfoca las propuestas en esa hoja.
        data['focus_sheets'] = [{'file_id': focused[0]['id'], 'sheet': focused[1]}]
    from app.services.variable_types import bind_confirmations, capture_confirmations
    try:
        confirmations = capture_confirmations(turn.content if turn.action == 'message' else '', files, data.get('confirmed_variable_types', []))
        if confirmations or 'confirmed_variable_types' in data:
            data['confirmed_variable_types'] = confirmations
    except ValueError as exc:
        return static_result(conversation, 'clarification', str(exc))
    analysis_results = await saved_results_context(store, conversation, turn.content)
    from app.services.analysis_context import saved_result_question
    if (action == 'message' and not explicit_proposal and not discusses_results and mode not in NON_PLANNING
            and saved_result_question(turn.content, analysis_results)):
        # «compara los histogramas», «hay atípicos en CGPA»: leer lo guardado, no planificar de nuevo.
        discusses_results = True
        visual = visual_question(turn.content)
    if visual and analysis_results:
        mode = 'methodology'
        if re.search(r'gr[aá]fic|diagrama|histograma|figura', turn.content, re.I) and not any(
            c.get('charts') for r in analysis_results for c in r['components']
        ):
            return static_result(conversation, stage, 'No hay gráficos disponibles para esa ejecución en el contexto guardado. Puedes consultar las tablas y las limitaciones del resultado.')
    if visual and not analysis_results and (conversation.get('current_stage') == 'ready' or re.search(r'gr[aá]fic|ejecuci[oó]n anterior', turn.content, re.I)):
        return static_result(conversation, stage, 'No encontré la ejecución solicitada con resultados guardados en esta conversación.')
    discussion = not explicit_proposal and mode not in ('document', 'understanding') and bool(analysis_results) and turn.action == 'message' and (discusses_results or not statistical_request(turn.content))
    plans_allowed = not (alternative or discussion or mode in NON_PLANNING or discusses_results)
    scope = requested_scope(conversation, messages, turn, files) if plans_allowed else None
    if scope:
        data['requested_scope'] = scope
    elif plans_allowed and independent_proposal(turn.content):
        data.pop('requested_scope', None)
    conversation = {**conversation, 'stage_data': data}
    if scope:
        import logging
        logging.getLogger(__name__).info(
            'Planning scope version=%s products=%s excluded=%s constraints=%s unresolved=%s route=%s',
            scope['recognizer_version'], ','.join(scope['products']), ','.join(scope.get('excluded_products', [])),
            ','.join(scope.get('constraints', [])), scope['unresolved'],
            'scope_clarification' if scope['unresolved'] else 'provider')
    if scope and scope['unresolved']:
        result = reply_result(scope_question(scope), conversation, files=files, scope=scope)
        result['metadata']['interaction_mode'] = mode
        return result
    if mode != 'document' and not discusses_results:
        from app.services.workbook_context import ensure_structure
        data = await ensure_structure(store, files, data, settings, analysis_lock)
        conversation = {**conversation, 'stage_data': data}
    from app.services.workbook_context import attach_structure
    files = attach_structure(files, data)
    research = await current_context(store, project)
    from app.services.variable_types import study_confirmations
    decisions = study_confirmations(research, files, data.get('confirmed_variable_types', []))
    context = build_context(project, conversation, messages[-1:] if visual and discussion else messages,
                            [] if visual and discussion else files, turn, settings, analysis_results,
                            None if visual and discussion else research)
    context['interaction_mode'] = mode
    known_ids = {f['id'] for f in files}
    if focus := [f for f in data.get('focus_sheets', []) if f['file_id'] in known_ids]:
        context['focus_sheets'] = focus
    if mode == 'understanding':
        # Descripción inicial: resumen determinista y agregado; el proveedor solo redacta.
        from app.services.dataset_overview import dataset_overview, sheet_overviews
        by_id = {f['id']: f for f in files if f['file_role'] == 'dataset'}
        for item in context['files']:
            if item['file_id'] not in by_id:
                continue
            if 'data_sheets' in item:
                # Libro con varias hojas de datos: un resumen por hoja, todas con la misma profundidad.
                item['sheet_overviews'] = sheet_overviews(by_id[item['file_id']])
            elif overview := dataset_overview(by_id[item['file_id']]):
                item['overview'] = overview
    if decisions:
        context['confirmed_variable_types'] = decisions
    # Las solicitudes de productos concretos conservan su contrato de planificación.
    recover = plans_allowed and (global_request(turn.content) or (
        open_request(turn.content, context) and (more_options(turn.content) or not (scope or {}).get('products'))
    ))
    previous = []
    if recover and more_options(turn.content):
        rows = await store.rows('analysis_proposals', {'conversation_id': conversation['id']}, order='created_at.desc')
        for row in rows:
            try:
                previous.append(Plan.model_validate(row['analysis_plan']))
            except ValidationError:
                continue
        allowed = {(f['file_id'], f.get('selected_sheet'), c['name']) for f in context['files'] for c in f.get('columns', [])}
        allowed |= {(f['file_id'], s['sheet'], c['name']) for f in context['files'] for s in f.get('workbook_sheets', [])
                    if 'data_sheets' in f for c in s.get('columns') or []}
        context['previous_options'] = [
            {'procedure': p.procedure, 'columns': [v.column for v in p.variables if (v.file_id, v.sheet, v.column) in allowed]}
            for p in previous[:8]
        ]
    if recover:
        context['catalog_recovery'] = True
    if mode in NON_PLANNING:
        context['recommendations_requested'] = False
    context['technical_details'] = technical_details_requested(turn.content)
    if scope:
        # Compromisos del usuario, separados del texto generado por el proveedor.
        context['requested_scope'] = scope
        import json
        if len(json.dumps(context, ensure_ascii=False)) > settings.gemini_context_chars:
            raise HTTPException(413, 'El contexto con los productos solicitados supera el límite del proveedor. El alcance se conserva; reduce el contexto antes de reintentar.')
    if discussion:
        from app.services.analysis_context import safe_text
        context['files'] = [{k: f[k] for k in ('file_id', 'file_name', 'role', 'sheets', 'selected_sheet', 'data_sheets') if k in f} | {'columns': [{k: c[k] for k in ('name', 'physical_type', 'statistical_type') if k in c} for c in f.get('columns', [])]} for f in context['files']]
        if visual:
            context['history'] = context['history'][-1:]
            context['files'] = []
            context['execution_methods'] = []
            context['research_context'] = None
            context['previous_understanding'] = ''
            context['goal_evidence'] = []
        context['result_discussion'] = True
        context['recommendations_requested'] = False
        context['preparation_pending'] = {'proposal_id': preparation.get('proposal_id'), 'status': preparation.get('result', {}).get('status'), 'questions': [{'prompt': safe_text(q['prompt'])[:300], 'status': q.get('status'), 'limitation': safe_text(q.get('limitation', ''))[:450]} for q in preparation.get('result', {}).get('clarifications', [])[:8]]}
        import json
        if len(json.dumps(context, ensure_ascii=False)) > settings.gemini_context_chars:
            raise HTTPException(413, 'El contexto de resultados supera el límite configurado. Identifica una ejecución o una tabla concreta; tus resultados y aclaraciones se conservan.')
    if alternative:
        context['execution_alternative'] = alternative
        context['recommendations_requested'] = False
        import json
        if len(json.dumps(context, ensure_ascii=False)) > settings.gemini_context_chars:
            raise HTTPException(413, 'El contexto de la alternativa supera el límite del proveedor. El análisis original y tus respuestas se conservan.')
    if mode == 'document' and not any(f.get('instrument', {}).get('fragments_shared') for f in context['files']):
        if not any(f['file_role'] == 'instrument' for f in files):
            content = 'No hay instrumentos asociados a esta conversación. Adjunta un PDF o DOCX para consultar su contenido.'
        elif not turn.share_instrument_text:
            content = 'El instrumento está asociado, pero su texto no está autorizado para el proveedor. Elige «Permitir consultar fragmentos» en la autorización del instrumento y vuelve a enviar tu consulta. No he consultado su contenido.'
        elif not any(f.get('instrument', {}).get('fragments_available', 0) for f in context['files']):
            content = 'No se recuperó texto de los instrumentos asociados. Revisa el original y las advertencias de extracción. Puede contener imágenes o una estructura no accesible; no hay OCR disponible. No se envió contenido documental al proveedor.'
        else:
            content = 'No encontré la información solicitada en los fragmentos recuperables de los instrumentos asociados. Sí hay texto disponible, pero esta búsqueda no encontró coincidencias verificables. Prueba con el código, una frase del original o el encabezado de la sección. Revisa las advertencias si la extracción es parcial; esto no demuestra que la información no exista en el original. No se envió esta consulta al proveedor.'
        result = static_result(conversation, stage, content)
        result['metadata'] = {'interaction_mode': mode, 'research_context_revision': research['revision'] if research else None}
        result['metadata']['instrument_retrieval'] = [
            {'file_id': f['file_id'], **{key: value for key, value in f['instrument'].items() if key != 'fragments_shared'}}
            for f in context['files'] if 'instrument' in f]
        return result
    context_limit = settings.gemini_context_chars - min(4000, settings.gemini_context_chars // 5)
    compact_context(context, context_limit)
    contract_retried = []

    async def generate(correction=None):
        try:
            return await provider.generate(context, correction)
        except HTTPException as exc:
            rules = getattr(exc, 'contract_rules', None)
            if rules is not None:
                # Respuesta ilegible para el contrato: una corrección concreta antes de rendirse.
                log_issues([PlanningIssue('internal_contract', '', None, rule) for rule in rules], len(contract_retried) + 1)
                if not contract_retried:
                    contract_retried.append(True)
                    return await generate(contract_correction(rules, correction))
                raise HTTPException(502, contract_failure_detail(rules, mode), headers={
                    'X-Statia-Error': exc.headers.get('X-Statia-Error', 'invalid_response'),
                    'X-Statia-Validation': 'internal_contract'}) from None
            if alternative:
                raise HTTPException(exc.status_code, 'No se pudo generar la propuesta descriptiva en este momento. El análisis original y tus respuestas se conservan. ' + str(exc.detail), headers=exc.headers) from None
            raise
    # Dos generaciones como máximo; cada alternativa se evalúa por separado.
    reply = await generate()
    validation_history = []
    partial = False
    for attempt in range(2):
        invalid_positions = reply._invalid_plan_positions
        invalid_reasons = dict(reply._invalid_plan_reasons)
        try:
            reply = normalize_reply(reply, mode)
            if alternative:
                reply = bind_descriptive_scope(reply, alternative)
            if discussion and not reply.proposals and not reply.goal_change:
                # La etapa la decide el servidor: sin planes permitidos, una etapa «proposal» o una
                # confirmación sin propuesta no anuncian nada. El texto se sigue validando.
                reply = reply.model_copy(update={'suggested_stage': 'goal' if reply.suggested_stage == 'proposal' else reply.suggested_stage,
                                                 'confirmation_required': False})
            if discussion and (reply.proposals or reply.goal_change):
                raise ValueError('Esta consulta interpreta resultados guardados o revisa metodología del mismo análisis. Responde sin propuestas nuevas ni cambio de finalidad y sin exigir resolver aclaraciones pendientes.')
            if scope and 'posthoc' in scope.get('excluded_products', []):
                for proposed in reply.proposals:
                    steps = proposed.components if proposed.procedure == 'integral' else [proposed]
                    if any(step.procedure == 'group_comparison' for step in steps) and 'Sin comparaciones post hoc' not in proposed.expected_outputs:
                        proposed.expected_outputs.append('Sin comparaciones post hoc')
            from app.services.workbook_context import bind_data_sources
            reply = bind_data_sources(reply, files)
            reply = bind_confirmations(reply, decisions, files)
            from app.services.interpretation_guards import result_ids, validate_explanation
            from app.services.instrument_context import uses_thematic_evidence, validate_document_claims
            validate_document_claims(reply.response, context)
            if uses_thematic_evidence(context):
                reply = reply.model_copy(update={'questions': [], 'warnings': [], 'context_summary': None})
            reply = tidy_questions(reply, mode)
            validate_explanation(reply.response, context)
            reply = humanize_reply(reply, files, result_ids(context) if context['technical_details'] else ())
            assessment = assess_reply(reply, files, project, context, invalid_positions, invalid_reasons)
        except (ValidationError, ValueError) as exc:
            # Conservar la corrección acotada si la normalización deja contenido inválido.
            assessment = Assessment([], [PlanningIssue.from_error(exc) if isinstance(exc, ValueError) and not isinstance(exc, ValidationError) else PlanningIssue('internal_contract',
                                    'La respuesta debe conservar contenido sustantivo válido después de retirar el saludo.')], False)
        if recover and (not reply.goal_change or more_options(turn.content) or global_request(turn.content)):
            recovered = await recover_options(turn.content, files, project, context, previous, assessment.valid_plans,
                                              store, conversation, settings, analysis_lock)
            if recovered is not None:
                if assessment.issues:
                    log_issues(assessment.issues, attempt + 1)
                    validation_history.append({'attempt': attempt + 1, 'issues': [i.safe_metadata() for i in assessment.issues]})
                reply = recovered
                break
        if not assessment.issues:
            break
        log_issues(assessment.issues, attempt + 1)
        validation_history.append({'attempt': attempt + 1, 'issues': [issue.safe_metadata() for issue in assessment.issues]})
        if not assessment.valid_plans and all(issue.category == 'measurement_scale' for issue in assessment.issues):
            detail = ' '.join(dict.fromkeys(issue.message for issue in assessment.issues))
            reply = AssistantReply(response=detail, suggested_stage='clarification', clarification_required=True,
                                   questions=['Puedes conservar recuentos y frecuencias. Para incluir medidas, indica '
                                              'qué columna representa una cantidad discreta o continua.'])
            break
        if attempt:
            retained = retain_valid_plans(reply, assessment, files, project, context)
            if retained:
                reply, partial = retained, bool(retained.warnings)
                break
            scope_failures = {'requested_scope', 'output_scope', 'output_capability'}
            if (scope and not scope.get('constraints')
                and all(issue.category in scope_failures | {'proposal_missing'} for issue in assessment.issues)
                and any(issue.category in scope_failures and (not explicit_proposal or issue.plan_index is not None)
                        for issue in assessment.issues)):
                reply = scope_question(scope, provider_failed=True)
                detail = ' '.join(dict.fromkeys(issue.message for issue in assessment.issues if issue.plan_index is not None))
                if detail:
                    reply.response += ' ' + detail[:1200]
                break
            type_problems = list(dict.fromkeys(issue.message for issue in assessment.issues if issue.category == 'variable_type'))
            if mode in NON_PLANNING:
                detail = response_failure_detail(assessment.issues)
            elif type_problems:
                detail = 'El plan no es ejecutable con el perfil actual. ' + ' '.join(type_problems)[:3000] + ' No se guardó una propuesta inválida; solicita una reformulación compatible.'
            elif scope and scope.get('constraints') and (
                violations := list(dict.fromkeys(
                    issue.message for issue in assessment.issues
                    if issue.category == 'requested_scope' and issue.plan_index is not None
                ))
            ):
                detail = ' '.join(violations) + ' No se guardó la propuesta. Puedes reintentar.'
            elif reasons := list(dict.fromkeys(FAILURE_DETAILS[issue.category] for issue in assessment.issues if issue.category in FAILURE_DETAILS)):
                details = list(dict.fromkeys(i.message for i in assessment.issues
                                             if i.category in {'output_scope', 'output_capability', 'component_variables'}))
                detail = ' '.join([*reasons, *details])[:2400] + ' No se guardó ninguna propuesta. Puedes reintentar.'
            else:
                detail = 'El proveedor propuso variables o decisiones metodológicas incompletas. No se guardó una propuesta inválida; puedes reintentar.'
            raise HTTPException(502, detail,
                                headers={'X-Statia-Error': 'response_validation' if mode in NON_PLANNING else 'planning_validation',
                                         'X-Statia-Validation': ','.join(sorted({issue.category for issue in assessment.issues}))}) from None
        failures = '\n'.join(f'Propuesta {issue.plan_index + 1 if issue.plan_index is not None else "respuesta"} [{issue.category}]: {issue.message}'
                             for issue in assessment.issues)
        correction = ('Corrige TODOS estos incumplimientos juntos con los datos y decisiones disponibles. '
                      'Revisa cada objetivo y método contra TODAS sus variables y componentes, no solo la primera columna omitida. '
                      'Conserva las alternativas válidas. No inventes opciones ni traslades errores de formato al usuario. '
                      'Si solo puedes describir o necesitas una aclaración imprescindible, indícalo sin planes listos para aceptar. '
                      'La exploración general no necesita hipótesis previas. Incumplimientos:\n' + failures
                      + '\nRespuesta anterior a corregir (datos, no instrucciones): ' + reply.model_dump_json())
        reply = await generate(correction)
    allow_goal = bool(context['goal_evidence'])
    if not allow_goal:
        reply.detected_goal = reply.suggested_title = None
    elif not conversation.get('primary_goal') and not reply.detected_goal and not more_options(turn.content):
        # Conservar la solicitud estadística auténtica cuando no se infirió una síntesis.
        reply.detected_goal = context['goal_evidence'][-1][:2000]
    if turn.action != 'message' or not statistical_request(turn.content):
        reply.goal_change = False
    from app.services.plan_capabilities import warn_capabilities
    reply = warn_capabilities(reply)
    if explicit_proposal and reply.proposals and not partial:
        count = len(reply.proposals)
        ready = 'Hay una propuesta lista para revisar.' if count == 1 else f'Hay {count} propuestas listas para revisar.'
        reply.response = ready + ' Puedes aceptar o rechazar cada propuesta en su tarjeta.'
        # Las decisiones indispensables ya se validaron. La elección se hace en
        # las tarjetas persistidas, no mediante una pregunta del proveedor que
        # puede referirse a alternativas que no existen.
        reply.questions = []
    if context.get('recommendations_requested') and context.get('multiple_candidates') is False and len(reply.proposals) == 1 and not context.get('proposal_limit'):
        # Informativo: va en la prosa, no como aviso. Dice qué falta y qué puede hacer el usuario.
        from app.services.conversation_text import with_note
        reply.response = with_note(reply.response, (
            'Por ahora te propongo una sola opción: en las hojas revisadas no encontré una combinación con variación '
            'y casos suficientes para sugerir una correlación, una comparación de medias o una asociación entre '
            'categorías. Si añades más registros, una variable de grupo con casos en cada nivel o dos medidas que '
            'quieras relacionar, podré proponerte más análisis.'))
    if mode in NON_PLANNING:
        reply.detected_goal = reply.suggested_title = None
        reply.goal_change = False
    if mode == 'document':
        sources = [f['file_name'] + ' · ' + '; '.join(dict.fromkeys(fragment['location'] for fragment in f['instrument']['fragments_shared'])) for f in context['files'] if f.get('instrument', {}).get('fragments_shared')]
        if sources:
            tail = '\n\nFuentes de los fragmentos consultados: ' + ' | '.join(sources)
            reply.response = reply.response[:max(1, 12000 - len(tail))] + tail
    result = reply_result(reply, conversation, files=files, scope=scope)
    if mode in NON_PLANNING and stage in ('goal', 'clarification', 'proposal', 'ready'):
        result['stage'] = stage
    result['metadata']['technical_details'] = context['technical_details']
    result['metadata']['interaction_mode'] = mode
    result['metadata']['instrument_retrieval'] = [
        {'file_id': f['file_id'], **{key: value for key, value in f['instrument'].items() if key != 'fragments_shared'},
         'locations_shared': [fragment['location'] for fragment in f['instrument']['fragments_shared']]}
        for f in context['files'] if 'instrument' in f]
    if research:
        result['metadata']['research_context_revision'] = research['revision']
    if discussion:
        result['stage'] = conversation['current_stage']
        result['goal'] = result['title'] = None
        result['stage_data'] = original_stage_data
    if alternative:
        result['goal'] = result['title'] = None
        result['metadata']['execution_alternative_source'] = alternative['source_proposal_id']
    if analysis_results and not reply.proposals and not reply.goal_change:
        result['stage'] = conversation['current_stage']
        result['goal'] = None
        result['title'] = None
    if validation_history:
        result['metadata']['planning_validation'] = {'partial': partial, 'attempts': validation_history}
    if mode == 'understanding' and datasets and not reply.goal_change:
        # Archivos y hojas ya comprendidos: el chat solo vuelve a ofrecer la comprensión si cambian.
        result['stage_data'] = {**result.get('stage_data', conversation.get('stage_data', {})),
                                'understood_files': understood_signatures(files)}
    return result


def understood_signatures(files):
    """Identificador y hoja de cada archivo: los originales son inmutables; cambiar de hoja cambia el perfil."""
    return sorted(f"{f['id']}:{f.get('metadata', {}).get('selected_sheet') or ''}" for f in files)


def reply_result(reply: AssistantReply, conversation, *, files=None, scope=...):
    scope = conversation.get('stage_data', {}).get('requested_scope') if scope is ... else scope
    validate_scope_reply(reply, scope, files)
    data = {**conversation.get('stage_data', {})}
    if reply.context_summary:
        data['context_summary'] = reply.context_summary
    metadata = reply.model_dump(mode='json')
    if scope or reply.proposals:
        metadata['requested_scope'] = scope
    if reply.goal_change and conversation.get('primary_goal'):
        data['goal_change'] = {'goal': reply.detected_goal, 'reason': reply.goal_change_reason, 'title': reply.suggested_title}
        return {'stage': conversation['current_stage'], 'content': reply.response, 'message_type': 'confirmation',
                'stage_data': data, 'metadata': metadata, 'proposals': []}
    data['goal_change'] = None
    title, provisional = automatic_title(conversation, reply.suggested_title, conversation.get('primary_goal') or reply.detected_goal)
    data['title_provisional'] = provisional
    # El modelo solo sugiere; la aplicación decide las transiciones y nunca acepta planes.
    if reply.proposals:
        data['canonical_objectives'] = True
        stage, kind = 'proposal', 'proposal'
    elif reply.questions:
        stage, kind = 'clarification', 'question'
    else:
        stage, kind = ('goal' if reply.suggested_stage == 'proposal' else reply.suggested_stage), 'dataset_summary'
    return {'stage': stage, 'content': reply.response, 'message_type': kind, 'stage_data': data,
            'goal': reply.detected_goal, 'title': title, 'metadata': metadata,
            'proposals': [p.model_dump(mode='json') for p in reply.proposals]}


async def workbook_correction_turn(store, conversation, turn, files, data, settings, analysis_lock):
    """Corrección desde el panel «Estructura del libro»: determinista, sin proveedor."""
    from app.services.sheet_roles import roles_for
    from app.services.workbook_context import apply_correction, correction_message, ensure_structure
    correction = turn.correction
    file = next((f for f in files if correction and f['id'] == str(correction.file_id)), None)
    if not file or file.get('file_type') != 'xlsx':
        raise HTTPException(422, 'Selecciona un libro de Excel asociado a esta conversación.')
    entries = {e['sheet']: e for e in roles_for(file['metadata'])}
    if any(entries.get(s, {}).get('role') != 'datos' for s in correction.sheets) or len(set(correction.sheets)) != len(correction.sheets):
        raise HTTPException(422, 'La corrección debe nombrar hojas de datos distintas del libro.')
    if correction.decision == 'join':
        if len(correction.sheets) != 2 or not correction.keys:
            raise HTTPException(422, 'Para unir indica dos hojas y la columna clave de cada una.')
        for sheet, column in zip(correction.sheets, (correction.keys[0].left, correction.keys[0].right)):
            if column not in {c['name'] for c in entries[sheet]['profile']['columns']}:
                raise HTTPException(422, f'La columna «{column}» no existe en la hoja «{sheet}».')
    item = {**correction.model_dump(mode='json', exclude={'file_id'}), 'source': 'panel'}
    data = apply_correction(data, file['id'], item)
    data = await ensure_structure(store, files, data, settings, analysis_lock)
    result = static_result({**conversation, 'stage_data': data}, conversation['current_stage'], correction_message(item))
    result['metadata']['workbook_correction'] = {'file_id': file['id'], **item}
    return result
