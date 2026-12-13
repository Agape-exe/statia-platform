import { api } from '../lib/api'
import { fileName, saveBlob } from '../lib/chat-analysis'
import type { Notebook, NotebookItem } from '../types/notebooks'

const base = (projectId: string) =>
  `/projects/${encodeURIComponent(projectId)}/notebooks`

export const notebooksService = {
  list: async (projectId: string) =>
    (await api<{ items: NotebookItem[] }>(base(projectId))).items,
  get: (projectId: string, conversationId: string) =>
    api<Notebook>(`${base(projectId)}/${encodeURIComponent(conversationId)}`),
  download: async (projectId: string, conversationId: string, title: string) =>
    saveBlob(
      await api<Blob>(
        `${base(projectId)}/${encodeURIComponent(conversationId)}/download`,
        {},
        true,
      ),
      fileName(title, 'ipynb'),
    ),
}
