import { api, uploadWithProgress } from '../lib/api'
import type {
  AssistantProviderCatalog,
  AssistantProviderId,
  Conversation,
  ConversationDetail,
  DataPage,
  IngestionView,
  Message,
  ProjectFile,
  Turn,
  TurnStatus,
} from '../types/chat'
import type { Exploration } from '../types/exploration'
import { DEFAULT_PROVIDER } from '../types/chat'

const base = (projectId: string) => `/projects/${encodeURIComponent(projectId)}`
const chat = (projectId: string, conversationId: string) =>
  `${base(projectId)}/conversations/${encodeURIComponent(conversationId)}`
export const chatService = {
  providers: (projectId: string) =>
    api<AssistantProviderCatalog>(`${base(projectId)}/assistant-providers`),
  changeProvider: (
    projectId: string,
    id: string,
    provider: AssistantProviderId,
    expectedProvider: AssistantProviderId,
  ) =>
    api<Conversation>(`${chat(projectId, id)}/provider`, {
      method: 'PATCH',
      body: JSON.stringify({ provider, expected_provider: expectedProvider }),
    }),
  list: (projectId: string) =>
    api<Conversation[]>(`${base(projectId)}/conversations`),
  create: (
    projectId: string,
    sourceConversationId?: string,
    provider: AssistantProviderId = DEFAULT_PROVIDER,
  ) =>
    api<Conversation>(`${base(projectId)}/conversations`, {
      method: 'POST',
      body: JSON.stringify({
        source_conversation_id: sourceConversationId,
        provider,
      }),
    }),
  get: (projectId: string, id: string) =>
    api<ConversationDetail>(chat(projectId, id)),
  earlier: (projectId: string, id: string, before: number) =>
    api<{ messages: Message[]; has_more_messages: boolean }>(
      `${chat(projectId, id)}/messages?before=${before}`,
    ),
  rename: (projectId: string, id: string, title: string) =>
    api<Conversation>(chat(projectId, id), {
      method: 'PATCH',
      body: JSON.stringify({ title }),
    }),
  remove: (projectId: string, id: string) =>
    api<void>(chat(projectId, id), { method: 'DELETE' }),
  turn: (projectId: string, id: string, turn: Turn) =>
    api<{ status: 'processing' | 'completed' }>(
      chat(projectId, id) + '/turns',
      {
        method: 'POST',
        body: JSON.stringify(turn),
      },
    ),
  turnStatus: (projectId: string, id: string, requestId: string) =>
    api<TurnStatus>(`${chat(projectId, id)}/turns/${requestId}`),
  chart: (projectId: string, id: string, analysisId: string, number: number) =>
    api<Blob>(
      `${chat(projectId, id)}/analyses/${analysisId}/charts/${number}`,
      {},
      true,
    ),
  files: (projectId: string) => api<ProjectFile[]>(`${base(projectId)}/files`),
  rows: (projectId: string, id: string, offset = 0, sheet?: string) =>
    api<DataPage>(
      `${base(projectId)}/files/${encodeURIComponent(id)}/rows?offset=${offset}&limit=50${sheet === undefined ? '' : `&sheet=${encodeURIComponent(sheet)}`}`,
    ),
  exploration: (projectId: string, id: string, sheet?: string) =>
    api<Exploration>(
      `${base(projectId)}/files/${encodeURIComponent(id)}/exploration${sheet === undefined ? '' : `?sheet=${encodeURIComponent(sheet)}`}`,
    ),
  profile: (projectId: string, id: string, sheet?: string) =>
    api<ProjectFile['metadata']>(
      `${base(projectId)}/files/${encodeURIComponent(id)}/profile${sheet === undefined ? '' : `?sheet=${encodeURIComponent(sheet)}`}`,
    ),
  upload: (
    projectId: string,
    id: string,
    file: File,
    role: string,
    onProgress: (fraction: number) => void = () => {},
  ) => {
    const form = new FormData()
    form.append('file', file)
    form.append('file_role', role)
    return uploadWithProgress<ProjectFile>(
      chat(projectId, id) + '/files',
      form,
      onProgress,
    )
  },
  ingestion: (projectId: string, fileId: string) =>
    api<IngestionView>(
      `${base(projectId)}/files/${encodeURIComponent(fileId)}/ingestion`,
    ),
  retryIngestion: (projectId: string, fileId: string) =>
    api<ProjectFile>(
      `${base(projectId)}/files/${encodeURIComponent(fileId)}/ingestion`,
      { method: 'POST' },
    ),
  decide: (
    projectId: string,
    id: string,
    proposalId: string,
    status: 'accepted' | 'rejected',
  ) =>
    api(chat(projectId, id) + `/proposals/${proposalId}`, {
      method: 'PATCH',
      body: JSON.stringify({ status }),
    }),
  download: async (projectId: string, file: ProjectFile) => {
    const blob = await api<Blob>(
      `${base(projectId)}/files/${file.id}/download`,
      {},
      true,
    )
    const url = URL.createObjectURL(blob)
    const link = document.createElement('a')
    link.href = url
    link.download = file.original_name
    link.click()
    setTimeout(() => URL.revokeObjectURL(url), 1000)
  },
}
