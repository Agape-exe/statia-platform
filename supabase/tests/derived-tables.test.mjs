// PostgreSQL/RLS real en WASM; Auth y Storage emulados, sin servicios remotos.
import { PGlite } from '@electric-sql/pglite'
import { readFile } from 'node:fs/promises'
import { test } from 'node:test'
import assert from 'node:assert/strict'

const migration = (name) => readFile(new URL(`../migrations/${name}`, import.meta.url), 'utf8')

async function database() {
  const db = new PGlite()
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
    grant select,insert,delete on storage.objects to authenticated;
  `)
  return db
}

test('Derivados: guarda de orden, MIME Parquet, 50 MB e idempotencia', async () => {
  const db = await database()
  try {
    for (const name of ['202611150001_projects.sql', '202611150002_chat.sql'])
      await db.exec(await migration(name))
    await assert.rejects(db.exec(await migration('202612040011_derived_tables.sql')), /009 antes de 011/)
    await db.exec('rollback')
    await db.exec(await migration('202611200009_instrument_docx.sql'))
    const before = (await db.query("select * from storage.buckets where id='project-files'")).rows[0]
    await db.exec(await migration('202612040011_derived_tables.sql'))
    await db.exec(await migration('202612040011_derived_tables.sql'))
    const after = (await db.query("select * from storage.buckets where id='project-files'")).rows[0]
    assert.equal(after.public, false)
    assert.equal(Number(after.file_size_limit), 52428800)
    assert.deepEqual(after.allowed_mime_types, [...before.allowed_mime_types, 'application/vnd.apache.parquet'])
    await db.exec("update storage.buckets set file_size_limit = 104857600 where id='project-files'")
    await db.exec(await migration('202612040011_derived_tables.sql'))
    const paid = (await db.query("select file_size_limit from storage.buckets where id='project-files'")).rows[0]
    assert.equal(Number(paid.file_size_limit), 104857600)
  } finally {
    await db.close()
  }
})

test('Derivados: misma RLS que los originales en la carpeta del archivo', async () => {
  const db = await database()
  const a = '00000000-0000-4000-8000-000000000001'
  const b = '00000000-0000-4000-8000-000000000002'
  const project = '10000000-0000-4000-8000-000000000001'
  const fid = '20000000-0000-4000-8000-000000000001'
  const q = async (sql, args = []) => (await db.query(sql, args)).rows
  try {
    await db.exec(`insert into auth.users values ('${a}'),('${b}');`)
    for (const name of ['202611150001_projects.sql', '202611150002_chat.sql', '202611200009_instrument_docx.sql',
      '202612040011_derived_tables.sql'])
      await db.exec(await migration(name))
    await db.exec(`set role authenticated; set request.jwt.claim.sub='${a}';`)
    await q('insert into public.projects(id,user_id,name,project_type) values($1,$2,$3,$4)', [project, a, 'Proyecto', 'general'])
    await q("insert into storage.objects(bucket_id,name) values('project-files',$1)", [`${a}/${project}/${fid}/datos.csv`])
    await q("insert into storage.objects(bucket_id,name) values('project-files',$1)", [`${a}/${project}/${fid}/statia-derivado-0.parquet`])
    assert.equal((await q('select * from storage.objects')).length, 2)
    await db.exec(`set request.jwt.claim.sub='${b}';`)
    assert.equal((await q('select * from storage.objects')).length, 0)
    await assert.rejects(q("insert into storage.objects(bucket_id,name) values('project-files',$1)",
      [`${a}/${project}/${fid}/statia-derivado-1.parquet`]))
    await assert.rejects(q("insert into storage.objects(bucket_id,name) values('project-files',$1)",
      [`${b}/${project}/${fid}/statia-derivado-0.parquet`]))
  } finally {
    await db.close()
  }
})
