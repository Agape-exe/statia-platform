import { describe, expect, it } from 'vitest'
import { messageProvenance } from '../lib/assistant-provider'
import type { Message } from '../types/chat'

describe('procedencia histórica independiente de la selección', () => {
  it.each([
    [
      {
        generation: { provider: 'gemini', model: 'modelo-antiguo' },
        selected_provider: 'openai',
      },
      'Gemini',
    ],
    [{ generation: { provider: 'openai', model: 'gpt-6.1-terra' } }, 'Terra'],
    [{ generation: { provider: 'gemini', model: null } }, 'Gemini'],
    [
      { generation: { source: 'deterministic' }, selected_provider: 'openai' },
      'Información del sistema',
    ],
    [{ selected_provider: 'openai' }, 'Statia'],
    [{}, 'Statia'],
    [
      { event: 'provider_selected', source: 'deterministic' },
      'Cambio de proveedor · Statia',
    ],
  ] as const)('usa únicamente metadata acreditada: %j', (metadata, label) => {
    const message: Message = {
      id: 'm',
      role: 'assistant',
      position: 1,
      content: '',
      message_type: 'text',
      metadata,
    }
    expect(messageProvenance(message)).toBe(label)
  })
  it('lee generation superior, distingue eventos y no atribuye mensajes del usuario', () => {
    const message: Message = {
      id: 'm',
      role: 'assistant',
      position: 1,
      content: '',
      message_type: 'text',
      metadata: {},
    }
    message.generation = { provider: 'openai', model: 'modelo-registrado' }
    expect(messageProvenance(message)).toBe('Terra')
    message.message_type = 'event'
    expect(messageProvenance(message)).toBe('Información del sistema')
    message.role = 'user'
    expect(messageProvenance(message)).toBeNull()
  })
})
