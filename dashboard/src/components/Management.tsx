import { AlertTriangle, X } from 'lucide-react'
import {
  Children,
  cloneElement,
  isValidElement,
  useEffect,
  useRef,
  useState,
  type ReactElement,
  type ReactNode,
} from 'react'
import { createPortal } from 'react-dom'
import { useAuth } from '../auth/useAuth'

type FieldProps = Readonly<{
  label: string
  error?: string
  children: ReactNode
  className?: string
}>

export function Field({ label, error, children, className = '' }: FieldProps) {
  return (
    <label className={`field ${className}`}>
      <span>{label}</span>
      {children}
      {error && <small className="field-error">{error}</small>}
    </label>
  )
}

type ModalProps = Readonly<{
  title: string
  children: ReactNode
  onClose: () => void
  size?: 'wide' | 'drawer'
}>

function modalClassName(size: ModalProps['size']): string {
  if (size === 'wide') return 'modal wide-modal'
  if (size === 'drawer') return 'modal drawer-modal'
  return 'modal'
}

export function Modal({ title, children, onClose, size }: ModalProps) {
  const dialog = useRef<HTMLDialogElement>(null)
  const previous = useRef<HTMLElement | null>(null)
  useEffect(() => {
    previous.current = document.activeElement as HTMLElement
    queueMicrotask(() =>
      dialog.current
        ?.querySelector<HTMLElement>('input, select, textarea, button:not([aria-label="Fechar"])')
        ?.focus(),
    )
    const escape = (event: KeyboardEvent) => {
      if (event.key === 'Escape') onClose()
    }
    document.addEventListener('keydown', escape)
    return () => {
      document.removeEventListener('keydown', escape)
      previous.current?.focus()
    }
  }, [onClose])
  const splitActions = (nodes: ReactNode) => {
    const parts = Children.toArray(nodes)
    const index = parts.findIndex(
      (part) =>
        isValidElement<{ className?: string }>(part) &&
        part.props.className?.split(' ').includes('form-actions'),
    )
    return index < 0
      ? { body: parts, actions: null }
      : { body: parts.filter((_, itemIndex) => itemIndex !== index), actions: parts[index] }
  }
  let content: ReactNode
  if (isValidElement<{ className?: string; children?: ReactNode }>(children) && children.type === 'form') {
    const { body, actions } = splitActions(children.props.children)
    content = cloneElement(
      children as ReactElement<{ className?: string }>,
      { className: 'modal-form' },
      <div className={`modal-body ${children.props.className || ''}`}>{body}</div>,
      actions,
    )
  } else {
    const { body, actions } = splitActions(children)
    content = (
      <>
        <div className="modal-body">{body}</div>
        {actions}
      </>
    )
  }
  const backdropClass =
    size === 'drawer' ? 'modal-backdrop drawer-backdrop' : 'modal-backdrop'
  return createPortal(
    <div
      className={backdropClass}
      onMouseDown={(event) => {
        if (event.target === event.currentTarget) onClose()
      }}
    >
      <dialog
        ref={dialog}
        className={modalClassName(size)}
        open
        aria-modal="true"
        aria-label={title}
        onMouseDown={(event) => event.stopPropagation()}
      >
        <header>
          <h2>{title}</h2>
          <button className="icon-button" type="button" onClick={onClose} aria-label="Fechar">
            <X />
          </button>
        </header>
        {content}
      </dialog>
    </div>,
    document.body,
  )
}

const statusLabels: Record<string, string> = {
  trialing: 'Em teste',
  past_due: 'Em atraso',
  canceled: 'Cancelada',
  comp: 'Cortesia',
  suspended: 'Suspensa',
  active: 'Ativo',
  paused: 'Pausado',
  disabled: 'Desativado',
  valid: 'Válida',
  invalid: 'Inválida',
  expired: 'Expirada',
  expiring: 'Expirando',
  unknown: 'Desconhecido',
  connecting: 'Aguardando leitura do QR',
  connected: 'Conectado',
  disconnected: 'Desconectado',
  banned: 'Banido',
  error: 'Erro',
  ok: 'OK',
  success: 'Sucesso',
  failed: 'Falhou',
  running: 'Em execução',
  open: 'Aberto',
  acknowledged: 'Reconhecido',
  resolved: 'Resolvido',
  archived: 'Arquivado',
  completed: 'Concluída',
  admin: 'Administrador',
  operator: 'Operador',
  viewer: 'Leitor',
}

type StatusBadgeProps = Readonly<{ value: string }>

export function StatusBadge({ value }: StatusBadgeProps) {
  return (
    <span className={`status-badge status-${value}`}>
      {statusLabels[value] ?? value.replaceAll('_', ' ')}
    </span>
  )
}

type TagsInputProps = Readonly<{
  label: string
  value: string[]
  onChange: (next: string[]) => void
  disabled?: boolean
  hint?: string
  /** Comprimento mínimo após normalizar (sem acento). Padrão 3. */
  minLen?: number
  /** Quando true, deduplica por forma sem acento ao adicionar. */
  normalizeOnAdd?: boolean
}>

export function TagsInput({
  label,
  value,
  onChange,
  disabled = false,
  hint,
  minLen = 3,
  normalizeOnAdd = true,
}: TagsInputProps) {
  const { user } = useAuth()
  const readOnly = disabled || user?.role !== 'admin'
  const [draft, setDraft] = useState('')
  const [rejectHint, setRejectHint] = useState('')
  const add = () => {
    const raw = draft.trim().replace(/\s+/g, ' ')
    setDraft('')
    if (!raw) return
    if (normalizeOnAdd) {
      const chave = raw
        .normalize('NFD')
        .replace(/\p{M}/gu, '')
        .toLowerCase()
      if (chave.length < minLen) {
        setRejectHint(`Mínimo ${minLen} letras (sem contar acento).`)
        return
      }
      if (
        value.some(
          (item) => item.normalize('NFD').replace(/\p{M}/gu, '').toLowerCase() === chave,
        )
      ) {
        setRejectHint('Já existe (mesmo sem acento).')
        return
      }
      setRejectHint('')
      onChange([...value, raw])
      return
    }
    if (!value.includes(raw)) onChange([...value, raw])
  }
  return (
    <div className="field tag-field">
      <span>{label}</span>
      <div className={`chip-input ${readOnly ? 'read-only' : ''}`}>
        {value.map((item) => (
          <span className="tag" key={item}>
            {item}
            {!readOnly && (
              <button
                type="button"
                aria-label={`Remover ${item}`}
                onClick={() => onChange(value.filter((entry) => entry !== item))}
              >
                <X />
              </button>
            )}
          </span>
        ))}
        {!readOnly && (
          <input
            aria-label={label}
            value={draft}
            placeholder={value.length ? '' : 'Digite e tecle Enter'}
            onChange={(event) => {
              setDraft(event.target.value)
              if (rejectHint) setRejectHint('')
            }}
            onBlur={add}
            onKeyDown={(event) => {
              if (event.key === 'Enter' || event.key === ',') {
                event.preventDefault()
                add()
              } else if (event.key === 'Backspace' && !draft && value.length) {
                onChange(value.slice(0, -1))
              }
            }}
          />
        )}
        {readOnly && !value.length && <span className="muted">—</span>}
      </div>
      {rejectHint ? <small className="field-error">{rejectHint}</small> : hint && <small className="muted">{hint}</small>}
    </div>
  )
}

type ConfirmDialogProps = Readonly<{
  question: string
  consequence?: string
  actionLabel: string
  onCancel: () => void
  onConfirm: () => void
}>

export function ConfirmDialog({
  question,
  consequence,
  actionLabel,
  onCancel,
  onConfirm,
}: ConfirmDialogProps) {
  return (
    <Modal title="Confirmar ação" onClose={onCancel}>
      <div className="confirm-body">
        <span className="confirm-icon">
          <AlertTriangle />
        </span>
        <div>
          <strong>{question}</strong>
          {consequence && <p className="muted">{consequence}</p>}
        </div>
      </div>
      <div className="form-actions">
        <button className="button ghost" type="button" onClick={onCancel}>
          Cancelar
        </button>
        <button className="button danger-solid" type="button" onClick={onConfirm}>
          {actionLabel}
        </button>
      </div>
    </Modal>
  )
}

type ConfirmButtonProps = Readonly<{
  children: ReactNode
  question: string
  onConfirm: () => void
  className?: string
}>

export function ConfirmButton({
  children,
  question,
  onConfirm,
  className = 'button danger-button',
}: ConfirmButtonProps) {
  const [open, setOpen] = useState(false)
  const label = typeof children === 'string' ? children : 'Confirmar'
  return (
    <>
      <button className={className} type="button" onClick={() => setOpen(true)}>
        {children}
      </button>
      {open && (
        <ConfirmDialog
          question={question}
          actionLabel={label}
          onCancel={() => setOpen(false)}
          onConfirm={() => {
            setOpen(false)
            onConfirm()
          }}
        />
      )}
    </>
  )
}
