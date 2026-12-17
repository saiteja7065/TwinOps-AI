import { type ReactNode } from 'react'
import * as Menu from '@radix-ui/react-dropdown-menu'
import * as Dialog from '@radix-ui/react-dialog'
import {
  Check,
  ChevronDown,
  X,
  LoaderCircle,
  Inbox,
  TriangleAlert,
  type LucideIcon,
} from 'lucide-react'

interface SelectProps<T extends string> {
  label: string
  value: T
  options: { id: T; name: string }[]
  onSelect: (id: T) => void
  icon: LucideIcon
  className?: string
}
export function Select<T extends string>({
  label,
  value,
  options,
  onSelect,
  icon: Icon,
  className = '',
}: SelectProps<T>) {
  const selected = options.find((i) => i.id === value)?.name
  return (
    <Menu.Root>
      <Menu.Trigger className={'select-btn ' + className} aria-label={label + ', ' + selected}>
        <Icon size={17} />
        <span>{selected}</span>
        <ChevronDown size={14} />
      </Menu.Trigger>
      <Menu.Portal>
        <Menu.Content className="popup" sideOffset={7} collisionPadding={10}>
          <Menu.Label>{label}</Menu.Label>
          {options.map((item) => (
            <Menu.Item key={item.id} onSelect={() => onSelect(item.id)}>
              {item.name}
              {value === item.id && <Check size={16} />}
            </Menu.Item>
          ))}
        </Menu.Content>
      </Menu.Portal>
    </Menu.Root>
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
        <Dialog.Content aria-describedby={undefined} className={'panel ' + (side ? 'drawer' : '')}>
          <header className="flex items-center justify-between gap-4">
            <Dialog.Title>{title}</Dialog.Title>
            <Dialog.Close aria-label="Close" className="icon-btn">
              <X size={19} />
            </Dialog.Close>
          </header>
          {children}
        </Dialog.Content>
      </Dialog.Portal>
    </Dialog.Root>
  )
}

export function Feedback({
  loading,
  retry,
  children,
}: {
  loading?: boolean
  retry?: () => void
  children: ReactNode
}) {
  return (
    <div className="feedback" role={retry ? 'alert' : 'status'}>
      {loading ? (
        <LoaderCircle className="motion-safe:animate-spin" />
      ) : retry ? (
        <TriangleAlert />
      ) : (
        <Inbox />
      )}
      {children}
      {retry && (
        <button className="select-btn" onClick={retry}>
          Try again
        </button>
      )}
    </div>
  )
}
