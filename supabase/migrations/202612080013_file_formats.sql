begin;

do $$
begin
    if not exists (
        select 1 from storage.buckets
        where id = 'project-files' and 'application/vnd.apache.parquet' = any(allowed_mime_types)
    ) then
        raise exception 'Aplicar y verificar la migración 011 antes de 013';
    end if;
end;
$$;

-- Datasets: CSV, TSV, XLSX, XLS, JSON, SAV y DTA. Instrumentos: PDF, DOCX, XLS y XLSX.
-- Un libro de Excel puede ser lo uno o lo otro: decide file_role. Los archivos existentes ya cumplen.
alter table public.project_files drop constraint if exists project_files_file_type_check;
alter table public.project_files drop constraint if exists project_files_check;
alter table public.project_files add constraint project_files_file_type_check
  check (file_type in ('csv','tsv','xlsx','xls','json','sav','dta','pdf','docx'));
alter table public.project_files add constraint project_files_check
  check (case file_role
    when 'instrument' then file_type in ('pdf','docx','xls','xlsx')
    else file_type in ('csv','tsv','xlsx','xls','json','sav','dta')
  end);

update storage.buckets
set allowed_mime_types = allowed_mime_types || array(
  select mime from unnest(array[
    'text/tab-separated-values',
    'application/vnd.ms-excel',
    'application/x-spss-sav',
    'application/x-stata-dta'
  ]) as mime
  where not (mime = any(allowed_mime_types))
)
where id = 'project-files';

commit;
