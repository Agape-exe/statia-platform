// PostgreSQL/RLS real en WASM con todas las migraciones; Auth y Storage emulados. No acredita Supabase remoto.
import { PGlite } from '@electric-sql/pglite'
import { readFile, readdir } from 'node:fs/promises'
import { test } from 'node:test'
import assert from 'node:assert/strict'

const a = '00000000-0000-4000-8000-000000000001'
const b = '00000000-0000-4000-8000-000000000002'
const project = '10000000-0000-4000-8000-000000000001'

test('Storage: los archivos solo se pueden borrar mientras exista su proyecto o conversación', async () => {
  const db = new PGlite()
  const q = async (sql, args = []) => (await db.query(sql, args)).rows
  const as = (user) => db.exec(`reset role; set role authenticated; set request.jwt.claim.sub='${user}';`)
  const put = (bucket, name) => q('insert into storage.objects(bucket_id,name) values($1,$2)', [bucket, name])
  const visible = async () => (await q('select name from storage.objects order by name')).map((row) => row.name)
  const remove = async (name) => (await q('delete from storage.objects where name=$1 returning name', [name])).length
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
      grant select,insert,delete on storage.objects to authenticated;
      insert into auth.users values ('${a}'),('${b}');
    `)
    const folder = new URL('../migrations/', import.meta.url)
    for (const name of (await readdir(folder)).filter((n) => n.endsWith('.sql')).sort())
      await db.exec(await readFile(new URL(name, folder), 'utf8'))
    await as(a)
    await q("insert into public.projects(id,user_id,name,project_type) values($1,$2,'Sintético','general')", [project, a])
    const create = async () => (await q("select public.create_provider_conversation($1,null,'openai') as id", [project]))[0].id
    const first = await create()
    const second = await create()
    const dataset = `${a}/${project}/30000000-0000-4000-8000-000000000001/datos.csv`
    const chart = `${a}/${project}/${first}/analisis-1.png`
    const other = `${a}/${project}/${second}/analisis-1.png`
    await put('project-files', dataset)
    await put('analysis-results', chart)
    await put('analysis-results', other)

    await as(b)
    assert.deepEqual(await visible(), [])
    assert.equal(await remove(chart), 0)

    // Con las filas presentes, la dueña ve y borra con su propio JWT.
    await as(a)
    assert.equal((await visible()).length, 3)
    assert.equal(await remove(chart), 1)

    // Sin la conversación, su gráfico queda fuera de alcance: por eso se borra antes.
    await q('delete from public.conversations where id=$1', [second])
    assert.equal((await visible()).includes(other), false)
    assert.equal(await remove(other), 0)

    // Lo mismo con el proyecto y sus datasets.
    assert.equal((await visible()).includes(dataset), true)
    await q('delete from public.projects where id=$1', [project])
    assert.deepEqual(await visible(), [])
    assert.equal(await remove(dataset), 0)
    await db.exec('reset role')
    assert.equal((await q('select name from storage.objects')).length, 2)
  } finally {
    await db.close()
  }
})
