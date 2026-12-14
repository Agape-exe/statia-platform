// PostgreSQL en memoria; estructuras mínimas de Auth y Storage para aplicar SQL de producto.
import assert from 'node:assert/strict'
import { readFile, readdir } from 'node:fs/promises'
import { createRequire } from 'node:module'

const require = createRequire(new URL('../../supabase/package.json', import.meta.url))
const { PGlite } = require('@electric-sql/pglite')
const migrations = new URL('../../supabase/migrations/', import.meta.url)
const owner = '00000000-0000-4000-8000-000000000001'
const other = '00000000-0000-4000-8000-000000000002'
const project = '10000000-0000-4000-8000-000000000001'
const file = '20000000-0000-4000-8000-000000000001'
const object = [owner, project, file, 'statia-derivado-0.parquet'].join('/')
const mode = process.argv[2]
assert.ok(['migraciones', 'politicas'].includes(mode))

const db = new PGlite()
const rows = async (sql, params) => (await db.query(sql, params)).rows

try {
  await db.exec(
    'create role anon; create role authenticated;' +
      'create schema auth; create table auth.users(id uuid primary key);' +
      "create function auth.uid() returns uuid language sql stable as $$ select nullif(current_setting('request.jwt.claim.sub',true),'')::uuid $$;" +
      'create schema storage; create table storage.buckets(id text primary key,name text,public boolean,file_size_limit bigint,allowed_mime_types text[]);' +
      'create table storage.objects(id uuid default gen_random_uuid(),bucket_id text,name text);' +
      'alter table storage.objects enable row level security;' +
      "create function storage.foldername(text) returns text[] language sql immutable as $$ select (string_to_array($1,'/'))[1:array_length(string_to_array($1,'/'),1)-1] $$;" +
      'grant usage on schema public,auth,storage to authenticated,anon;' +
      'grant execute on function auth.uid(), storage.foldername(text) to authenticated,anon;' +
      'grant select,insert,delete on storage.objects to authenticated;',
  )
  const names = (await readdir(migrations)).filter((name) => name.endsWith('.sql')).sort()
  assert.equal(names.length, 13)
  for (const name of names) {
    await db.exec(await readFile(new URL(name, migrations), 'utf8'))
    console.log('Aplicada', name)
  }

  if (mode === 'migraciones') {
    const bucket = () => rows("select public, allowed_mime_types from storage.buckets where id='project-files'")
    const constraints = () =>
      rows("select conname, pg_get_constraintdef(oid) as def from pg_constraint where conrelid='public.project_files'::regclass order by conname")
    const state = async () => ({ bucket: await bucket(), constraints: await constraints() })
    const before = await state()
    await db.exec(await readFile(new URL(names.at(-1), migrations), 'utf8'))
    assert.deepEqual(await state(), before)
    assert.equal(before.bucket[0].public, false)
    for (const mime of ['application/vnd.apache.parquet', 'application/x-spss-sav', 'application/x-stata-dta']) {
      assert.ok(before.bucket[0].allowed_mime_types.includes(mime))
    }
    assert.match(before.constraints.find((item) => item.conname === 'project_files_file_type_check').def, /'sav'/)
    console.log('Reaplicación 013: catálogo y MIME idénticos; bucket privado.')
  } else {
    await rows('insert into auth.users values ($1), ($2)', [owner, other])
    const impersonate = async (user) => {
      await db.exec('reset role; set role authenticated;')
      await rows("select set_config('request.jwt.claim.sub', $1, false)", [user])
    }
    const remove = async () => rows("delete from storage.objects where bucket_id='project-files' and name=$1 returning name", [object])
    await impersonate(owner)
    await rows("insert into public.projects(id,user_id,name,project_type) values($1,$2,'Taller','general')", [project, owner])
    await rows("insert into storage.objects(bucket_id,name) values('project-files',$1)", [object])
    await impersonate(other)
    assert.deepEqual(await remove(), [])
    await impersonate(owner)
    assert.deepEqual(await remove(), [{ name: object }])
    assert.deepEqual(await rows('select name from storage.objects'), [])
    console.log('Cuenta ajena: 0 filas eliminadas. Propietaria: 1 fila eliminada. Listado posterior: 0.')
  }
} finally {
  await db.close()
}
