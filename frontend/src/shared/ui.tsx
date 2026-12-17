import { type ReactNode } from 'react'
import * as Menu from '@radix-ui/react-dropdown-menu'
import * as Dialog from '@radix-ui/react-dialog'
import { Check, ChevronDown, X, type LucideIcon } from 'lucide-react'
import type { Alert } from '../api/contracts'

interface SelectProps<T extends string> {
  label: string
  icon: LucideIcon
  value: T
  options: { id: T; name: string }[]
  onSelect: (id: T) => void
}
/** A title-block field: its label stays visible above the current value. */
export function Select<T extends string>({
  label,
  icon: Icon,
  value,
  options,
  onSelect,
}: SelectProps<T>) {
  const selected = options.find((i) => i.id === value)?.name
  return (
    <Menu.Root>
      <Menu.Trigger className="field" aria-label={label + ', ' + selected}>
        <Icon size={17} className="field-icon" aria-hidden />
        <span className="field-label">{label}</span>
        <span className="field-value">
          <span>{selected}</span>
          <ChevronDown size={13} aria-hidden />
        </span>
      </Menu.Trigger>
      <Menu.Portal>
        <Menu.Content className="popup" align="start" sideOffset={4} collisionPadding={10}>
          <Menu.Label>{label}</Menu.Label>
          {options.map((item) => (
            <Menu.Item key={item.id} onSelect={() => onSelect(item.id)}>
              {item.name}
              {value === item.id && <Check size={15} aria-hidden />}
            </Menu.Item>
          ))}
        </Menu.Content>
      </Menu.Portal>
    </Menu.Root>
  )
}

interface SwitchOption<T extends string> {
  id: T
  name: string
  icon?: LucideIcon
  /** Full accessible name when the visible text is abbreviated. */
  label?: string
}
export function Switch<T extends string>({
  label,
  value,
  options,
  onChange,
  showLabel = false,
}: {
  label: string
  value: T
  options: SwitchOption<T>[]
  onChange: (id: T) => void
  showLabel?: boolean
}) {
  return (
    <div className="switch" role="group" aria-label={label}>
      {showLabel && <span aria-hidden>{label}</span>}
      {options.map((item) => (
        <button
          key={item.id}
          aria-label={item.label}
          aria-pressed={item.id === value}
          onClick={() => onChange(item.id)}
        >
          {item.icon && <item.icon size={14} aria-hidden />}
          {item.name}
        </button>
      ))}
    </div>
  )
}

/** An engraved label. The same code marks a building everywhere it appears. */
export function Plate({ children }: { children: ReactNode }) {
  return (
    <span className="plate-tag" aria-hidden>
      {children}
    </span>
  )
}

const glyphs = {
  High: 'M7 .8 13.2 7 7 13.2.8 7Z',
  Medium: 'M7 1.2 13.4 12.6H.6Z',
  Low: 'M7 2.4a4.6 4.6 0 1 0 0 9.2 4.6 4.6 0 0 0 0-9.2Z',
}
/** Priority reads by shape first: diamond, triangle, circle. Resolved alerts are outlined. */
export function Priority({ level, open = true }: { level: Alert['severity']; open?: boolean }) {
  return (
    <svg
      className={'priority ' + level + (open ? '' : ' resolved')}
      viewBox="0 0 14 14"
      width="14"
      height="14"
      aria-hidden
    >
      <path d={glyphs[level]} />
    </svg>
  )
}

export function Panel({
  title,
  close,
  children,
  side = false,
}: {
  title: string
  close: () => void
  children: ReactNode
  side?: boolean
}) {
  return (
    <Dialog.Root
      open
      onOpenChange={(open) => {
        if (!open) close()
      }}
    >
      <Dialog.Portal>
        <Dialog.Overlay className="overlay" />
        <Dialog.Content aria-describedby={undefined} className={'sheet ' + (side ? 'drawer' : '')}>
          <header>
            <Dialog.Title>{title}</Dialog.Title>
            <Dialog.Close aria-label="Close" className="icon-btn">
              <X size={18} aria-hidden />
            </Dialog.Close>
          </header>
          {children}
        </Dialog.Content>
      </Dialog.Portal>
    </Dialog.Root>
  )
}

export function Feedback({ retry, children }: { retry?: () => void; children: ReactNode }) {
  return (
    <div className="feedback" role={retry && 'alert'}>
      <p>{children}</p>
      {retry && (
        <button className="btn" onClick={retry}>
          Try again
        </button>
      )}
    </div>
  )
}

/** Missing data is stated, so an empty panel is never mistaken for a quiet one. */
export function NotLoaded({ what }: { what: 'Readings' | 'Alerts' }) {
  return <p className="empty not-loaded">{what} for this selection have not loaded.</p>
}

const failures = {
  selection: [
    'Unable to load the selected readings.',
    'Refresh failed. Showing the last successful readings for this selection.',
  ],
  comparison: [
    'Unable to load the campus comparison.',
    'Unable to refresh the campus comparison. Showing the last successful one.',
  ],
}
/** One failure message for every page that shows readings. */
export function Failure({
  of,
  cached,
  busy,
  retry,
}: {
  of: keyof typeof failures
  cached: boolean
  busy: boolean
  retry: () => void
}) {
  return (
    <div role="alert" className="failure">
      <Priority level="High" />
      {failures[of][Number(cached)]}
      <button className="text-btn" disabled={busy} onClick={retry}>
        Try again
      </button>
    </div>
  )
}
