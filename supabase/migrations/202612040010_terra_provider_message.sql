begin;

do $$
begin
    if to_regprocedure('public.record_provider_selection()') is null
        or to_regprocedure('public.provider_rollback_safety()') is null then
        raise exception 'Aplicar y verificar las migraciones 007 y 008 antes de 010';
    end if;
end;
$$;

-- Decisión de producto: Terra deja de presentarse como experimental. Solo cambia el texto
-- de los eventos de cambio de proveedor futuros; los mensajes ya guardados no se reescriben.
-- Misma firma, security invoker y search_path vacío: el trigger y los permisos de 007 siguen vigentes.
create or replace function public.record_provider_selection() returns trigger
language plpgsql security invoker set search_path = '' as $$
begin
    if new.assistant_provider is distinct from old.assistant_provider then
        insert into public.messages(conversation_id,role,content,message_type,metadata)
        values(new.id,'system',case when new.assistant_provider='gemini'
            then 'Gemini procesará los próximos mensajes y el contexto compartido de esta conversación.'
            else 'Terra (OpenAI) procesará los próximos mensajes y el contexto compartido de esta conversación.' end,
            'event',jsonb_build_object('source','deterministic','event','provider_selected',
                'previous_provider',old.assistant_provider,'provider',new.assistant_provider));
    end if;
    return new;
end;
$$;

commit;
