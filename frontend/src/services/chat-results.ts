import { api } from '../lib/api'
import { fileName, saveBlob } from '../lib/chat-analysis'
import type { ChatResult, ChatResultPage } from '../types/chat-results'

export const PAGE = 50
const base = (projectId: string) =>
  `/projects/${encodeURIComponent(projectId)}/chat-analyses`

export const chatResultsService = {
  list: (
    projectId: string,
    filters: { type: string; conversation: string },
    offset = 0,
  ) => {
    const query = new URLSearchParams({
      limit: String(PAGE),
      offset: String(offset),
    })
    if (filters.type) query.set('analysis_type', filters.type)
    if (filters.conversation) query.set('conversation_id', filters.conversation)
    return api<ChatResultPage>(`${base(projectId)}?${query}`)
  },
  get: (projectId: string, id: string) =>
    api<ChatResult>(`${base(projectId)}/${encodeURIComponent(id)}`),
  downloadZip: async (projectId: string, id: string, title: string) =>
    saveBlob(
      await api<Blob>(
        `${base(projectId)}/${encodeURIComponent(id)}/download`,
        {},
        true,
      ),
      fileName(title, 'zip'),
    ),
}
