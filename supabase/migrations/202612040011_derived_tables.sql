begin;

do $$
begin
    if not exists (
        select 1 from storage.buckets
        where id = 'project-files'
          and 'application/vnd.openxmlformats-officedocument.wordprocessingml.document' = any(allowed_mime_types)
    ) then
        raise exception 'Aplicar y verificar las migraciones 002 y 009 antes de 011';
    end if;
end;
$$;

-- Derivados columnares (Parquet) privados junto a cada original, en la misma carpeta
-- {usuario}/{proyecto}/{archivo}/: las políticas RLS de 002 se aplican sin cambios.
update storage.buckets
set allowed_mime_types = array_append(allowed_mime_types, 'application/vnd.apache.parquet')
where id = 'project-files' and not ('application/vnd.apache.parquet' = any(allowed_mime_types));

-- 50 MB por archivo: el máximo de Supabase Storage Free. Nunca se reduce un límite mayor
-- configurado para un plan de pago; ampliarlo más allá es una decisión del propietario.
update storage.buckets
set file_size_limit = 52428800
where id = 'project-files' and coalesce(file_size_limit, 0) < 52428800;

commit;
