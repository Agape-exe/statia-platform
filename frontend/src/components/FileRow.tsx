import type { ReactNode } from 'react'
import {
  ChevronDown,
  ChevronRight,
  FileSpreadsheet,
  FileText,
} from 'lucide-react'
import type { ProjectFile } from '../types/chat'

/** Encabezado plegable de un archivo del proyecto, con sus acciones siempre a la vista. */
export function FileRow({
  file,
  details,
  open,
  controls,
  disabled,
  onToggle,
  children,
}: {
  file: ProjectFile
  details: ReactNode
  open: boolean
  controls: string
  disabled?: boolean
  onToggle: () => void
  children: ReactNode
}) {
  return (
    <div className="file-row">
      <h2>
        <button
          type="button"
          aria-expanded={open}
          aria-controls={controls}
          disabled={disabled}
          onClick={onToggle}
        >
          {open ? (
            <ChevronDown size={16} aria-hidden="true" />
          ) : (
            <ChevronRight size={16} aria-hidden="true" />
          )}
          {file.file_role === 'instrument' ? (
            <FileText className="file-icon" size={18} aria-hidden="true" />
          ) : (
            <FileSpreadsheet
              className="file-icon"
              size={18}
              aria-hidden="true"
            />
          )}
          <span>{file.original_name}</span>
        </button>
      </h2>
      <p className="muted">{details}</p>
      <div className="file-actions">{children}</div>
    </div>
  )
}
