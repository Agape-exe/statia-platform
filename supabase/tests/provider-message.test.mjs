// PostgreSQL WASM, Auth/Storage emulados. Sin claves, red ni modificaciones remotas.
import { PGlite } from '@electric-sql/pglite'
import { readFile } from 'node:fs/promises'
import { test } from 'node:test'
import assert from 'node:assert/strict'

const base = ['202611150001_projects.sql', '202611150002_chat.sql', '202611150003_chat_titles.sql',
  '202611150004_analysis_results.sql', '202611160005_chat_timeline.sql', '202611160006_research_context.sql',
  '202611170007_assistant_providers.sql']
const migration = (name) => readFile(new URL(`../migrations/${name}`, import.meta.url), 'utf8')

async function database(a) {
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
    insert into auth.users values ('${a}');
  `)
  for (const name of base) await db.exec(await migration(name))
  return db
}

test('010 exige 008 y retira «experimental» solo de los eventos nuevos de Terra', async () => {
  const a = '00000000-0000-0000-0000-000000000001'
  const project = '10000000-0000-0000-0000-000000000001'
  const db = await database(a)
  const q = async (sql, args = []) => (await db.query(sql, args)).rows
  try {
    // Sin la protección de rollback 008 la migración se rechaza completa.
    await assert.rejects(db.exec(await migration('202612040010_terra_provider_message.sql')), /008/)
    await db.exec('rollback')
    await db.exec(await migration('202611170008_provider_rollback_guard.sql'))
    await db.exec(`set role authenticated; set request.jwt.claim.sub='${a}';`)
    await q("insert into public.projects(id,user_id,name,project_type) values($1,$2,'Proyecto sintético','general')", [project, a])
    const cid = (await q('select public.create_provider_conversation($1) as id', [project]))[0].id
    await q("select public.select_conversation_provider($1,'openai','gemini')", [cid])
    const event = (await q("select content from public.messages where metadata->>'event'='provider_selected'"))[0]
    assert.match(event.content, /experimental/)
    await db.exec('reset role')
    await db.exec(await migration('202612040010_terra_provider_message.sql'))
    // Firma, invoker y permisos conservados; el historial no se reescribe.
    assert.equal((await q("select prosecdef from pg_proc where oid='public.record_provider_selection()'::regprocedure"))[0].prosecdef, false)
    await db.exec(`set role authenticated; set request.jwt.claim.sub='${a}';`)
    assert.equal((await q("select content from public.messages where metadata->>'event'='provider_selected'"))[0].content, event.content)
    await q("select public.select_conversation_provider($1,'gemini','openai')", [cid])
    await q("select public.select_conversation_provider($1,'openai','gemini')", [cid])
    const events = await q("select content, metadata from public.messages where metadata->>'event'='provider_selected' order by position")
    assert.equal(events.length, 3)
    assert.equal(events[1].content, 'Gemini procesará los próximos mensajes y el contexto compartido de esta conversación.')
    assert.equal(events[2].content, 'Terra (OpenAI) procesará los próximos mensajes y el contexto compartido de esta conversación.')
    assert.deepEqual(events[2].metadata, { source: 'deterministic', event: 'provider_selected', previous_provider: 'gemini', provider: 'openai' })
  } finally {
    await db.close()
  }
})
