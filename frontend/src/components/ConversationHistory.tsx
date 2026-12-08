import type { Conversation } from '../types/chat'

export function ConversationHistory({
  conversations,
  selected,
  busy,
  titleFor,
  onSelect,
}: {
  conversations: Conversation[]
  selected: string
  busy: boolean
  titleFor: (text: string) => string
  onSelect: (id: string) => void
}) {
  if (!conversations.length)
    return <p className="muted">Todavía no hay conversaciones.</p>
  return (
    <nav className="conversation-list" aria-label="Conversaciones">
      {conversations.map((item) => {
        const title = titleFor(item.title)
        return (
          <button
            key={item.id}
            aria-current={selected === item.id ? 'page' : undefined}
            aria-label={`Abrir conversación: ${title}`}
            title={title}
            disabled={busy}
            onClick={() => onSelect(item.id)}
          >
            {title}
          </button>
        )
      })}
    </nav>
  )
}
