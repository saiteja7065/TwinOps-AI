import { useState, type ReactNode } from 'react'
import { Link } from 'react-router-dom'
import { Download, Maximize2 } from 'lucide-react'
import type { Campus as Site, Scope, Snapshot } from '../api/contracts'
import { Timeline } from '../charts/Timeline'
import { exportCsv } from '../shared/format'
import { NotLoaded } from '../shared/ui'
import { Campus } from '../twin/Campus'
import { Alerts } from './Alerts'
import type { Health } from './analysis'
import { LoadBus } from './LoadBus'
import { Readouts } from './Readouts'

interface Props {
  /** Readings for the exact selection. Absent while that selection loads. */
  data?: Snapshot
  /** Building comparison for the whole campus, independent of the building filter. */
  health: Map<string, Health>
  pending: boolean
  updating: boolean
  failed: boolean
  /** States what could not be loaded or refreshed, with a way to try again. */
  notice: ReactNode
  scope: Scope
  site: Site
  building: string
  plates: Record<string, string>
  dark: boolean
  selectBuilding: (id: string) => void
  showAlerts: () => void
}

export function Dashboard({
  data,
  health,
  pending,
  updating,
  failed,
  notice,
  scope,
  site,
  building,
  plates,
  dark,
  selectBuilding,
  showAlerts,
}: Props) {
  const [opened, setOpened] = useState<string>()
  const canExport = !!data && !pending && !updating && !failed
  const shared = { plates, active: scope.building, select: selectBuilding, health }
  const inspect = (id: string) => {
    // This shortcut leaves with the selection it makes, so hand focus to the feeder.
    document.getElementById('feeder-' + id)?.focus()
    selectBuilding(id)
  }
  return (
    <div className="board" data-updating={updating && !!data}>
      {notice}
      <Readouts data={data} period={scope.period} />
      <LoadBus buildings={site.buildings} {...shared} />
      <Timeline
        data={data}
        period={scope.period}
        buildings={site.buildings}
        plates={plates}
        dark={dark}
        selection={JSON.stringify(scope)}
        opened={opened}
      >
        <button
          className="btn"
          aria-disabled={!canExport}
          onClick={() => {
            if (canExport) exportCsv(data, site.name, building, scope.period)
          }}
        >
          <Download size={14} aria-hidden />
          Export CSV
        </button>
      </Timeline>
      <section className="queue">
        <header>
          <h2>Alerts by priority</h2>
          <button className="text-btn" onClick={showAlerts}>
            View all
          </button>
        </header>
        {data ? (
          <Alerts
            data={data}
            buildings={site.buildings}
            plates={plates}
            opened={opened}
            onOpen={setOpened}
            inspect={scope.building === 'all' ? inspect : undefined}
          />
        ) : (
          <NotLoaded what="Alerts" />
        )}
      </section>
      <section className="site">
        <header>
          <h2>Campus</h2>
          <Link className="icon-btn" to="/digital-twin" aria-label="Expand campus preview">
            <Maximize2 size={15} aria-hidden />
          </Link>
        </header>
        <Campus site={site} {...shared} />
      </section>
    </div>
  )
}
