begin;

do $$
begin
    if to_regprocedure('public.provider_rollback_safety()') is null
        or not exists(select 1 from storage.buckets where id = 'analysis-results') then
        raise exception 'Aplicar y verificar las migraciones 004 y 008 antes de 012';
    end if;
end;
$$;

-- Análisis ejecutados por Terra con Code Interpreter. Los planes y analysis_runs anteriores no cambian.
-- El manifiesto contiene las tablas; los PNG están en el bucket privado analysis-results.
create table public.chat_analyses (
    id uuid primary key default gen_random_uuid(),
    project_id uuid not null,
    conversation_id uuid not null,
    message_id uuid not null,
    request_id uuid not null,
    position smallint not null check (position between 1 and 50),
    analysis_type text not null check (analysis_type ~ '^[a-z_]{1,40}$'),
    title text not null check (char_length(title) between 1 and 160),
    manifest jsonb not null check (jsonb_typeof(manifest) = 'object'),
    code text not null default '' check (char_length(code) <= 60000),
    created_at timestamptz not null default now(),
    unique (conversation_id, request_id, position),
    foreign key (conversation_id, project_id) references public.conversations(id, project_id) on delete cascade,
    foreign key (message_id, conversation_id) references public.messages(id, conversation_id) on delete cascade
);
create index chat_analyses_type_idx on public.chat_analyses(project_id, analysis_type, created_at desc);
create index chat_analyses_message_idx on public.chat_analyses(message_id);

alter table public.chat_analyses enable row level security;
create policy chat_analyses_owner on public.chat_analyses for all to authenticated
using (exists(select 1 from public.projects p where p.id = project_id and p.user_id = (select auth.uid())))
with check (exists(select 1 from public.projects p where p.id = project_id and p.user_id = (select auth.uid())));
revoke all on public.chat_analyses from anon, authenticated;
-- Sin update: un resultado guardado no se reescribe.
grant select, insert, delete on public.chat_analyses to authenticated;

-- Gráficos del chat: {usuario}/{proyecto}/{conversación}/{archivo}. El borrado ya lo cubre results_storage_delete.
create policy chat_results_storage_read on storage.objects for select to authenticated
using (bucket_id = 'analysis-results' and (storage.foldername(name))[1] = (select auth.uid())::text
       and exists(select 1 from public.conversations c where c.project_id::text = (storage.foldername(objects.name))[2]
                  and c.id::text = (storage.foldername(objects.name))[3]));
create policy chat_results_storage_insert on storage.objects for insert to authenticated
with check (bucket_id = 'analysis-results' and (storage.foldername(name))[1] = (select auth.uid())::text
       and array_length(storage.foldername(name), 1) = 3 and name !~ '(^|/)\.\.(/|$)'
       and exists(select 1 from public.conversations c where c.project_id::text = (storage.foldername(objects.name))[2]
                  and c.id::text = (storage.foldername(objects.name))[3]));

-- Misma función de 008; añade en la misma transacción los análisis del turno.
create or replace function public.finish_chat_turn(p_conversation uuid, p_request uuid, p_result jsonb) returns void
language plpgsql security invoker set search_path = '' as $$
declare c public.conversations; plan jsonb; item jsonb; file_id text; message_id uuid; r public.chat_requests; v_position int := 0;
begin
    select * into c from public.conversations where id = p_conversation for update;
    if not found or c.active_request_id is distinct from p_request then raise exception 'Turno no activo'; end if;
    select * into r from public.chat_requests where conversation_id=p_conversation and request_id=p_request;
    if r.model is not null and not (
        coalesce(p_result->'metadata'->'generation'->>'source','')='deterministic'
        or (p_result->'metadata'->'generation'->>'provider' is not distinct from r.provider
            and p_result->'metadata'->'generation'->>'model' is not distinct from r.model)
    ) then raise exception 'La respuesta no coincide con la procedencia de la solicitud'; end if;

    for file_id in select jsonb_array_elements_text(coalesce(p_result->'link_file_ids','[]')) loop
        insert into public.conversation_files(conversation_id,file_id,project_id) values(p_conversation,file_id::uuid,c.project_id)
        on conflict do nothing;
    end loop;
    insert into public.messages(conversation_id,role,content,message_type,metadata)
    values(p_conversation,'assistant',p_result->>'content',p_result->>'message_type',coalesce(p_result->'metadata','{}')) returning id into message_id;
    for plan in select jsonb_array_elements(coalesce(p_result->'proposals','[]')) loop
        insert into public.analysis_proposals(conversation_id,title,objective,analysis_plan,source_message_id)
        values(p_conversation,plan->>'title',plan->>'objective',plan,message_id);
    end loop;
    for item in select jsonb_array_elements(coalesce(p_result->'analyses','[]')) loop
        v_position := v_position + 1;
        insert into public.chat_analyses(id,project_id,conversation_id,message_id,request_id,position,analysis_type,title,manifest,code)
        values((item->>'id')::uuid,c.project_id,p_conversation,message_id,p_request,v_position,
            item->>'analysis_type',item->>'title',item->'manifest',coalesce(item->>'code',''));
    end loop;
    update public.conversations set current_stage = p_result->>'stage',
        stage_data = coalesce(p_result->'stage_data',stage_data),
        primary_goal = coalesce(primary_goal,p_result->>'goal'),
        title = case when not title_manual then coalesce(p_result->>'title',title) else title end,
        active_request_id = null, active_since = null where id = p_conversation;
    update public.chat_requests set status = 'completed' where conversation_id = p_conversation and request_id = p_request;
end;
$$;

-- Bienvenida sin planes: el chat ejecuta directamente. Los mensajes guardados no se reescriben.
create or replace function public.create_conversation(p_project uuid, p_source uuid default null) returns uuid
language plpgsql security invoker set search_path = '' as $$
declare v_id uuid; v_source uuid; v_files jsonb; v_goal text; v_title text;
begin
    if p_source is not null then
        select stage_data->'goal_change'->>'goal', stage_data->'goal_change'->>'title' into v_goal, v_title
        from public.conversations where id = p_source and project_id = p_project and stage_data->'goal_change' <> 'null'::jsonb;
        if not found then raise exception 'No hay cambio de finalidad confirmado'; end if;
    end if;
    select c.id into v_source from public.conversations c
    where c.project_id = p_project and exists(select 1 from public.conversation_files f where f.conversation_id = c.id)
    order by c.updated_at desc limit 1;
    select coalesce(jsonb_agg(f.file_id), '[]'::jsonb) into v_files
    from public.conversation_files f where f.conversation_id = v_source;
    insert into public.conversations(project_id,title,primary_goal,current_stage,stage_data)
    values (p_project,coalesce(v_title,'Nueva conversación'),v_goal,case when v_source is null then 'instrument' else 'reuse' end,
        jsonb_build_object('reuse_file_ids',v_files)) returning id into v_id;
    insert into public.messages(conversation_id,role,content,message_type) values
    (v_id,'assistant','Hola, soy Statia, tu asistente estadístico. Exploro tus datos, te recomiendo el análisis adecuado, lo ejecuto y te explico los resultados. Pídeme lo que necesites con tus propias palabras.','text'),
    (v_id,'assistant',case when v_source is null then '¿Usaste algún instrumento, como un cuestionario o una encuesta, para recoger tus datos?'
        else '¿Quieres reutilizar los archivos de tu conversación más reciente o cargar archivos nuevos?' end,'question');
    return v_id;
end;
$$;

commit;
