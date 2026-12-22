import { useId, useState, type ReactNode } from 'react'
import { Search } from 'lucide-react'

export type SelectItem = Readonly<{
  id: string
  label: string
  detail?: string
  warning?: string
}>

type SelectListProps = Readonly<{
  label: string
  items: ReadonlyArray<SelectItem>
  selected: ReadonlyArray<string>
  onChange: (next: string[]) => void
  disabled?: boolean
  /** Texto do contador quando nada está marcado (ex.: "Todos"). */
  noneLabel?: string
  empty?: ReactNode
}>

const sem = (text: string) => text.normalize('NFD').replace(/\p{M}/gu, '').toLocaleLowerCase('pt-BR')

export function SelectList({ label, items, selected, onChange, disabled = false, noneLabel, empty }: SelectListProps) {
  const [query, setQuery] = useState('')
  const titleId = useId()
  const chosen = new Set(selected)
  const visible = query ? items.filter((item) => sem(`${item.label} ${item.detail ?? ''}`).includes(sem(query))) : items
  const toggle = (id: string) => onChange(chosen.has(id) ? selected.filter((value) => value !== id) : [...selected, id])
  const allVisibleChosen = visible.length > 0 && visible.every((item) => chosen.has(item.id))
  const toggleVisible = () => {
    const ids = new Set(visible.map((item) => item.id))
    onChange(allVisibleChosen ? selected.filter((id) => !ids.has(id)) : [...selected, ...visible.map((item) => item.id).filter((id) => !chosen.has(id))])
  }
  const count = selected.length === 0 && noneLabel ? noneLabel : `${selected.length} de ${items.length}`
  return (
    <div className="select-list" role="group" aria-labelledby={titleId}>
      <div className="select-list-head">
        <strong id={titleId}>{label}</strong>
        <span className="select-list-count">{count}</span>
        {!disabled && items.length > 1 && (
          <button type="button" className="link-button" onClick={toggleVisible}>
            {allVisibleChosen ? 'Limpar' : 'Marcar todos'}
          </button>
        )}
      </div>
      {items.length > 6 && (
        <label className="select-list-search">
          <Search aria-hidden />
          <input value={query} onChange={(event) => setQuery(event.target.value)} placeholder="Buscar" aria-label={`Buscar em ${label}`} />
        </label>
      )}
      {items.length === 0 ? (
        <div className="select-list-empty">{empty ?? 'Nada para escolher.'}</div>
      ) : (
        <ul>
          {visible.map((item) => (
            <li key={item.id}>
              <label className={chosen.has(item.id) ? 'selected' : ''}>
                <input type="checkbox" disabled={disabled} checked={chosen.has(item.id)} onChange={() => toggle(item.id)} />
                <span>{item.label}</span>
                {item.warning ? <small className="field-error">{item.warning}</small> : item.detail && <small>{item.detail}</small>}
              </label>
            </li>
          ))}
          {visible.length === 0 && <li className="select-list-empty">Nada encontrado.</li>}
        </ul>
      )}
    </div>
  )
}
