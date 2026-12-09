import { Fragment, type ReactNode } from 'react'
import Markdown from 'react-markdown'
import remarkGfm from 'remark-gfm'
import { splitNarration } from '../lib/narration'

export function ChatMarkdown({ children }: { children: string }) {
  return (
    <div className="chat-markdown">
      <Markdown
        remarkPlugins={[remarkGfm]}
        skipHtml
        components={{
          table: ({ children }) => (
            <div
              className="table-scroll"
              tabIndex={0}
              role="region"
              aria-label="Tabla del mensaje"
            >
              <table className="apa-table">{children}</table>
            </div>
          ),
          a: ({ href, children }) =>
            href && /^(https?:|mailto:)/i.test(href) ? (
              <a href={href} target="_blank" rel="noopener noreferrer">
                {children}
              </a>
            ) : (
              <span>{children}</span>
            ),
        }}
      >
        {children}
      </Markdown>
    </div>
  )
}

/**
 * Prosa Markdown con recursos insertados: cada marcador {{tabla:N}} o {{grafico:N}} se
 * sustituye por el componente que devuelve `renderMarker`. Sin HTML crudo ni innerHTML.
 */
export function NarrationMarkdown({
  text,
  renderMarker,
}: {
  text: string
  renderMarker: (key: string) => ReactNode
}) {
  return (
    <>
      {splitNarration(text).map((segment, index) =>
        segment.kind === 'text' ? (
          <ChatMarkdown key={index}>{segment.value}</ChatMarkdown>
        ) : (
          <Fragment key={index}>{renderMarker(segment.key)}</Fragment>
        ),
      )}
    </>
  )
}
