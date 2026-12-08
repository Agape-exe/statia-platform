// PostgreSQL/RLS real en WASM; Auth y Storage emulados, sin servicios remotos.
import { PGlite } from '@electric-sql/pglite'
import { readFile, readdir } from 'node:fs/promises'
import { test } from 'node:test'
import assert from 'node:assert/strict'

const a = '00000000-0000-4000-8000-000000000001'
const b = '00000000-0000-4000-8000-000000000002'
const project = '10000000-0000-4000-8000-000000000001'
const request = '30000000-0000-4000-8000-000000000001'
const analysis = '40000000-0000-4000-8000-000000000001'

test('Análisis del chat: guardado transaccional, gráficos privados y aislamiento entre usuarios', async () => {
  const db = new PGlite()
  const q = async (sql, args = []) => (await db.query(sql, args)).rows
  const as = (user) => db.exec(`reset role; set role authenticated; set request.jwt.claim.sub='${user}';`)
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
    const cid = (await q("select public.create_provider_conversation($1,null,'openai') as id", [project]))[0].id
    const welcome = (await q('select content from public.messages where conversation_id=$1 order by position', [cid]))[0]
    assert.doesNotMatch(welcome.content, /plan/i)
    const begin = () =>
      q("select public.begin_provider_chat_turn($1,$2,$3,'openai','gpt-6.1-terra') as s", [cid, request, '{"display":"Compara"}'])
    assert.equal((await begin())[0].s, 'started')
    const path = `${a}/${project}/${cid}/${analysis}-1.png`
    const put = (name) => q("insert into storage.objects(bucket_id,name) values('analysis-results',$1)", [name])
    await put(path)
    const result = (type) => JSON.stringify({
      stage: 'ready', content: 'Listo', message_type: 'text',
      metadata: { generation: { provider: 'openai', model: 'gpt-6.1-terra' } },
      analyses: [{ id: analysis, analysis_type: type, title: 'Peso según sexo', manifest: { version: 1 }, code: 'x' }],
    })
    // Un análisis inválido deshace el turno entero: ni mensaje ni resultado a medias.
    await assert.rejects(q('select public.finish_chat_turn($1,$2,$3)', [cid, request, result('Tipo inválido')]))
    assert.equal((await q("select 1 from public.messages where content='Listo'")).length, 0)
    await q('select public.finish_chat_turn($1,$2,$3)', [cid, request, result('comparacion_grupos')])
    const rows = await q('select a.analysis_type, m.content from public.chat_analyses a join public.messages m on m.id=a.message_id')
    assert.deepEqual(rows, [{ analysis_type: 'comparacion_grupos', content: 'Listo' }])
    await assert.rejects(q("update public.chat_analyses set title='otro'"), /permission denied/)
    assert.equal((await q('select name from storage.objects')).length, 1)
    await as(b)
    assert.equal((await q('select 1 from public.chat_analyses')).length, 0)
    assert.equal((await q('select 1 from storage.objects')).length, 0)
    await assert.rejects(put(path))
    await assert.rejects(put(`${b}/${project}/${cid}/${analysis}-1.png`))
    await as(a)
    await q('delete from public.conversations where id=$1', [cid])
    assert.equal((await q('select 1 from public.chat_analyses')).length, 0)
  } finally {
    await db.close()
  }
})
