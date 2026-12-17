import { Link } from 'react-router-dom'
import type { Release, RouteInfo } from './routes'

const releases: { id: Release; name: string }[] = [
  { id: 'R0', name: 'Prototype' },
  { id: 'R1', name: 'Core' },
  { id: 'R2', name: 'Advanced' },
  { id: 'R3', name: 'Extended' },
]

/** An unbuilt module states what it will do, in which release, and what works today. */
export function Planned({ route }: { route: RouteInfo }) {
  return (
    <div className="planned">
      <header>
        <h2>{route.name} is planned</h2>
        <p>{route.info}</p>
        {route.today && <p>Available now: {route.today}</p>}
        <Link to="/" className="btn">
          Back to overview
        </Link>
      </header>
      <ol className="track" aria-label="Planned releases">
        {releases.map(({ id, name }) => {
          const items = route.plan?.[id]
          return (
            <li key={id} className={items ? '' : 'none'}>
              <h3>
                {id} <span>{name}</span>
              </h3>
              {items ? (
                <ul>
                  {items.map((item) => (
                    <li key={item}>{item}</li>
                  ))}
                </ul>
              ) : (
                <p>Nothing scheduled</p>
              )}
            </li>
          )
        })}
      </ol>
    </div>
  )
}
