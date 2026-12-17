import { Link, NavLink } from 'react-router-dom'
import { PanelLeftClose, PanelLeftOpen } from 'lucide-react'
import { routes } from './routes'

interface Props {
  count: number
  /** Set when shown in the mobile drawer. */
  close?: () => void
  compact?: boolean
  setCompact?: (compact: boolean) => void
}

export function Sidebar({ count, close, compact = false, setCompact }: Props) {
  const Toggle = compact ? PanelLeftOpen : PanelLeftClose
  const toggleLabel = compact ? 'Expand sidebar' : 'Collapse sidebar'
  return (
    <div className="sidebar">
      <Link to="/" className="brand" aria-label="TwinOps AI overview" onClick={close}>
        <img src="/mark.svg" width="33" height="33" alt="" />
        <span>
          TwinOps <b>AI</b>
        </span>
      </Link>
      <nav aria-label="Main navigation">
        {routes.map(({ name, path, icon: Icon, group, plan }) => (
          <div key={path} className={group || path === '/settings' ? 'starts-group' : ''}>
            {group && <div className="group-name">{group}</div>}
            <NavLink
              to={path}
              end
              className={plan ? 'planned-link' : ''}
              title={plan ? name + ', planned' : name}
              aria-label={name}
              onClick={close}
            >
              <Icon size={18} aria-hidden />
              <span>{name}</span>
              {path === '/anomalies' && count > 0 && <b>{count}</b>}
            </NavLink>
          </div>
        ))}
      </nav>
      <div className="side-foot">
        <p>
          <strong>Demo workspace</strong>No meters or equipment connected.
        </p>
        {setCompact && (
          <button
            className="icon-btn"
            aria-label={toggleLabel}
            title={toggleLabel}
            onClick={() => setCompact(!compact)}
          >
            <Toggle size={16} aria-hidden />
          </button>
        )}
      </div>
    </div>
  )
}
