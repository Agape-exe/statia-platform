// PostgreSQL/RLS real en WASM; Auth y Storage emulados, sin servicios remotos.
import { PGlite } from '@electric-sql/pglite'
import { readFile } from 'node:fs/promises'
import { test } from 'node:test'
import assert from 'node:assert/strict'

const migration = (name) => readFile(new URL(`../migrations/${name}`, import.meta.url), 'utf8')
const formats = '202612080013_file_formats.sql'
const user = '00000000-0000-4000-8000-000000000001'
const project = '10000000-0000-4000-8000-000000000001'

test('Formatos: guarda de orden, tipos por rol, MIME del bucket, datos previos e idempotencia', async () => {
  const db = new PGlite()
  const q = async (sql, args = []) => (await db.query(sql, args)).rows
  const bucket = async () => (await q("select * from storage.buckets where id='project-files'"))[0]
  let count = 0
  const insert = (type, role) => {
    const id = `20000000-0000-4000-8000-${String(++count).padStart(12, '0')}`
    return q(
      'insert into public.project_files(id,project_id,uploaded_by,original_name,storage_path,file_type,file_role,file_size) values($1,$2,$3,$4,$5,$6,$7,100)',
      [id, project, user, `archivo.${type}`, `${user}/${project}/${id}/archivo.${type}`, type, role],
    )
  }
  try {
    await db.exec(`
      create role anon; create role authenticated;
      create schema auth; create table auth.users(id uuid primary key);
      create function auth.uid() returns uuid language sql stable as
      $$ select nullif(current_setting('request.jwt.claim.sub',true),'')::uuid $$;
      create schema storage;
      create table storage.buckets(id text primary key,name text,public boolean,file_size_limit bigint,allowed_mime_types text[]);
      create table storage.objects(id uuid default gen_random_uuid(),bucket_id text,name text);
      alter table storage.objects enable row level security;
      create function storage.foldername(text) returns text[] language sql immutable as
      $$ select (string_to_array($1,'/'))[1:array_length(string_to_array($1,'/'),1)-1] $$;
      grant usage on schema public,auth,storage to authenticated,anon;
      grant execute on function auth.uid(), storage.foldername(text) to authenticated,anon;
      insert into auth.users values ('${user}');
    `)
    for (const name of ['202611150001_projects.sql', '202611150002_chat.sql', '202611200009_instrument_docx.sql'])
      await db.exec(await migration(name))
    await assert.rejects(db.exec(await migration(formats)), /011 antes de 013/)
    await db.exec('rollback')
    await db.exec(await migration('202612040011_derived_tables.sql'))
    await q('insert into public.projects(id,user_id,name,project_type) values($1,$2,$3,$4)', [project, user, 'Proyecto', 'general'])
    const previous = [['csv', 'dataset'], ['xlsx', 'dataset'], ['json', 'dataset'], ['pdf', 'instrument'], ['docx', 'instrument']]
    for (const [type, role] of previous) await insert(type, role)
    const before = await bucket()
    await db.exec(await migration(formats))
    await db.exec(await migration(formats))
    const after = await bucket()
    assert.equal(after.public, false)
    assert.equal(after.file_size_limit, before.file_size_limit)
    assert.deepEqual(after.allowed_mime_types, [
      ...before.allowed_mime_types,
      'text/tab-separated-values',
      'application/vnd.ms-excel',
      'application/x-spss-sav',
      'application/x-stata-dta',
    ].filter((mime, index, all) => all.indexOf(mime) === index))
    assert.equal((await q('select * from public.project_files')).length, previous.length)

    await db.exec(`set role authenticated; set request.jwt.claim.sub='${user}';`)
    for (const type of ['csv', 'tsv', 'xlsx', 'xls', 'json', 'sav', 'dta']) await insert(type, 'dataset')
    for (const type of ['pdf', 'docx', 'xls', 'xlsx']) await insert(type, 'instrument')
    for (const type of ['pdf', 'docx', 'doc', 'ods', 'png']) await assert.rejects(insert(type, 'dataset'))
    for (const type of ['csv', 'tsv', 'json', 'sav', 'dta', 'doc', 'png']) await assert.rejects(insert(type, 'instrument'))
  } finally {
    await db.close()
  }
})
