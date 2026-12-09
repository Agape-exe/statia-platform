// Verifica configuración de build con valores sintéticos; no prueba servicios remotos.
import { test } from 'node:test'
import assert from 'node:assert/strict'
import { spawnSync } from 'node:child_process'

const valid = {
  VITE_SUPABASE_URL: 'https://supabase.example.org',
  VITE_SUPABASE_PUBLISHABLE_KEY: 'sb_publishable_ejemplo_de_configuracion',
  VITE_API_URL: 'https://api.example.org',
  VITE_AUTH_MIN_PASSWORD_LENGTH: '8',
}
const check = (overrides) => spawnSync(process.execPath, ['scripts/check-production-env.mjs'], {
  env: { ...process.env, ...valid, ...overrides }, encoding: 'utf8',
})

test('acepta orígenes HTTPS y clave publicable sin mostrar sus valores', () => {
  const result = check({})
  assert.equal(result.status, 0)
  assert.ok(!result.stdout.includes(valid.VITE_SUPABASE_PUBLISHABLE_KEY))
})

test('identifica cada variable ausente por su nombre', () => {
  for (const name of Object.keys(valid)) {
    const result = check({ [name]: '' })
    assert.notEqual(result.status, 0)
    assert.ok(result.stderr.includes(`Faltan variables de compilación: ${name}.`))
  }
})

test('impide publicar con API local, valores ausentes, claves privadas o URLs con credenciales', () => {
  for (const overrides of [
    { VITE_API_URL: 'http://localhost:8000' },
    { VITE_API_URL: '' },
    { VITE_SUPABASE_URL: 'https://user:pass@example.org' },
    { VITE_SUPABASE_PUBLISHABLE_KEY: 'sb_secret_valor_sintetico' },
    { VITE_GEMINI_API_KEY: 'valor_sintetico' },
    { VITE_OPENAI_API_KEY: 'valor_sintetico' },
    { VITE_TERRA_API_KEY: 'valor_sintetico' },
    { VITE_OPENAI_TERRA_ENABLED: 'true' },
    { VITE_AUTH_MIN_PASSWORD_LENGTH: '8.5' },
  ]) assert.notEqual(check(overrides).status, 0)
})
