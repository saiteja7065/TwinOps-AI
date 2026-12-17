import { useRef } from 'react'
import { Link } from 'react-router-dom'
import { Expand } from 'lucide-react'
import type { Building, Snapshot } from '../api/contracts'
import { number } from '../shared/format'

interface Props {
  buildings: Building[]
  active: string
  select: (id: string) => void
  data?: Snapshot
  expanded?: boolean
}
// Project a local roof plane and two vertical facades onto the same isometric grid.
const blocks = [
  [178, 12, 94, 51, 5],
  [344, 49, 77, 58, 4],
  [98, 99, 94, 52, 3],
  [260, 120, 98, 51, 4],
]
const plane = 'matrix(1 .42 -1 .42 0 0)'
const trees = [
  [81, 100],
  [98, 90],
  [112, 85],
  [137, 70],
  [62, 121],
  [36, 136],
  [24, 147],
  [54, 181],
  [81, 194],
  [99, 200],
  [154, 208],
  [181, 198],
  [194, 186],
  [218, 161],
  [234, 151],
  [258, 128],
  [273, 116],
  [300, 93],
  [317, 84],
  [268, 63],
  [285, 72],
  [388, 159],
  [372, 170],
  [352, 182],
  [335, 195],
  [319, 205],
  [290, 220],
  [265, 231],
  [230, 220],
  [419, 139],
  [431, 125],
  [440, 112],
  [405, 79],
  [390, 73],
  [341, 151],
  [357, 158],
  [130, 191],
]
function Block({ w, d, floors }: { w: number; d: number; floors: number }) {
  const height = floors * 11
  function face(width: number, shade: boolean) {
    return (
      <>
        <rect width={width} height={height} fill={shade ? '#a0b6cc' : '#f3f9ff'} />
        {Array.from({ length: floors }, (_, i) => (
          <g key={i} transform={'translate(0 ' + (i * 11 + 2) + ')'}>
            <rect x="3" width={width - 6} height="8" fill={shade ? '#254d70' : '#447697'} />
            <rect x="3" y="2" width={width - 6} height="5" fill={shade ? '#3c6587' : '#76a4c1'} />
            {Array.from({ length: Math.floor((width - 6) / 6) }, (_, j) => (
              <path key={j} d={'M' + (j * 6 + 4) + ' 0v8'} stroke={shade ? '#233f61' : '#325b7b'} />
            ))}
          </g>
        ))}
        {[0.12, 0.5, 0.88].map((pos) => (
          <rect
            key={pos}
            x={pos * width}
            width="3"
            height={height}
            fill={shade ? '#c2d1dc' : 'white'}
          />
        ))}
        <path d={'M0 1h' + width} stroke="#7694b0" strokeWidth="2" />
      </>
    )
  }
  return (
    <>
      <g transform={'translate(0 ' + height + ')'}>
        <g transform={plane}>
          <rect x="-8" y="-8" width={w + 16} height={d + 16} fill="#f4f8fa" />
          <rect x="4" y="5" width={w + 12} height={d} fill="#355e81" opacity=".18" />
        </g>
      </g>
      <g transform={'translate(' + -d + ' ' + d * 0.42 + ') skewY(22.7824)'}>
        {face(w, false)}
        <rect x={w * 0.42} y={height - 13} width="18" height="13" fill="#234263" />
        <rect x={w * 0.42 - 2} y={height - 14} width="22" height="3" fill="#08a69c" />
      </g>
      <g transform={'translate(' + (w - d) + ' ' + (d + w) * 0.42 + ') skewY(-22.7824)'}>
        {face(d, true)}
      </g>
      <g transform={plane}>
        <rect width={w} height={d} fill="#fff" stroke="#91aaba" />
        <rect x="4" y="4" width={w - 8} height={d - 8} fill="#dce6ef" stroke="#b7c9d9" />
        {Array.from({ length: 15 }, (_, i) => (
          <rect
            key={i}
            x={9 + (i % 5) * 8}
            y={9 + Math.floor(i / 5) * 11}
            width="7"
            height="10"
            fill={i % 3 ? '#39618c' : '#487aa3'}
          />
        ))}
        {[10, 26].map((y) => (
          <g key={y}>
            <rect x={w - 22} y={y} width="15" height="14" fill="#9daec3" />
            <rect x={w - 24} y={y + 2} width="14" height="12" fill="white" />
            <circle cx={w - 17} cy={y + 8} r="4" fill="#a0b5c7" />
          </g>
        ))}
      </g>
    </>
  )
}
export function Campus({ buildings, active, select, data, expanded }: Props) {
  const selectedBlock = useRef<SVGGElement>(null)
  const count = data?.usage.filter((b) => b.attention).length ?? 0
  return (
    <section className="card campus">
      <div className="card-head">
        <h2>Campus overview</h2>
        {expanded ? (
          <Link className="text-btn" to="/">
            Energy overview
          </Link>
        ) : (
          <Link className="icon-btn" to="/digital-twin" aria-label="Expand campus preview">
            <Expand size={17} />
          </Link>
        )}
      </div>
      <div className="map">
        <svg
          viewBox="0 0 460 250"
          aria-label="Synthetic campus. Select a building to filter."
          role="group"
        >
          <defs>
            <pattern id="grid" width="44" height="18.48" patternUnits="userSpaceOnUse">
              <path
                d="M0 0L44 18.48M0 18.48L44 0"
                stroke="#87a2b7"
                opacity=".18"
                strokeWidth=".7"
              />
            </pattern>
          </defs>
          <rect x="-220" width="900" height="250" fill="url(#grid)" />
          <path
            d="M14 152L198 42 448 116 264 241Z"
            fill="#adc5d3"
            stroke="#adc5d3"
            strokeLinejoin="round"
            strokeWidth="12"
          />
          <path
            d="M14 146L198 36 448 110 264 235Z"
            fill="#b7dbc5"
            stroke="#edf5f4"
            strokeLinejoin="round"
            strokeWidth="11"
          />
          {['M-460 -24L650 305', 'M92 277L396 -27', 'M-220 286L300 -24', 'M163 276L712 -53'].map(
            (d) => (
              <g key={d}>
                <path d={d} stroke="#eff6f9" strokeWidth="18" />
                <path d={d} stroke="#b8cad7" strokeWidth="13" />
                <path d={d} stroke="white" strokeDasharray="7 5" strokeWidth="1.3" />
              </g>
            ),
          )}
          {blocks.map(([x, y, w, d, floors], i) => {
            const b = buildings[i]
            if (!b) return null
            const selected = b.id === active
            const choose = () => select(selected ? 'all' : b.id)
            const alert = data?.usage.find((item) => item.id === b.id)?.attention
            return (
              <g
                key={b.id}
                ref={selected ? selectedBlock : undefined}
                className="block-model"
                role="button"
                tabIndex={0}
                aria-label={b.name}
                aria-pressed={selected}
                opacity={active === 'all' || selected ? 1 : 0.42}
                transform={'translate(' + x + ' ' + y + ')'}
                onClick={choose}
                onKeyDown={(e) => {
                  if (e.key === 'Enter' || e.key === ' ') {
                    e.preventDefault()
                    choose()
                  }
                }}
              >
                <title>{b.name}</title>
                <Block w={w} d={d} floors={floors} />
                {alert !== undefined && (selected || active === 'all') && (
                  <g transform={'translate(' + (w - d) / 2 + ' 7)'}>
                    <circle r="12" fill={alert ? '#fbab24' : '#009e89'} opacity=".22" />
                    <circle
                      r="7"
                      fill={alert ? '#ed9410' : '#009e89'}
                      stroke="white"
                      strokeWidth="3"
                    />
                  </g>
                )}
              </g>
            )
          })}
          <g pointerEvents="none">
            {trees.map(([x, y], i) => {
              // Occlude landscaping behind the nearest facade.
              if (
                blocks.some(
                  ([bx, by, w, d, n]) =>
                    x > bx - d - 4 &&
                    x < bx + w + 4 &&
                    y < by + n * 11 + Math.min(x - bx + 2 * d, bx - x + 2 * w) * 0.42 + 11,
                )
              )
                return null
              return (
                <g
                  key={i}
                  transform={
                    'translate(' + x + ' ' + y + ') scale(' + ((i % 3) * 0.14 + 0.74) + ')'
                  }
                >
                  <ellipse cx="4" rx="9" ry="3" fill="#396c69" opacity=".2" />
                  <path d="M0 0v-10" stroke="#526560" strokeWidth="2" />
                  <ellipse cy="-11" rx="6" ry="9" fill={i % 2 ? '#388c78' : '#519b7b'} />
                  <ellipse cx="-2" cy="-13" rx="4.5" ry="7" fill={i % 2 ? '#75bd8c' : '#95ce91'} />
                </g>
              )
            })}
          </g>
        </svg>
      </div>
      <div className="status">
        {!data ? null : active === 'all' ? (
          <>
            <b>{data.usage.length} buildings</b>
            <span>
              <i className="dot" />
              {data.usage.length - count} operational
            </span>
            <span>
              <i className="dot attention" />
              {count} attention
            </span>
          </>
        ) : (
          <>
            <b>{data.usage[0].name}</b>
            <span>
              <i className={'dot ' + (count ? 'attention' : '')} />
              {count ? 'Needs attention' : 'Operational'}
            </span>
            <button
              className="text-btn"
              onClick={() => {
                selectedBlock.current?.focus()
                select('all')
              }}
            >
              Reset
            </button>
          </>
        )}
      </div>
      {expanded &&
        data?.usage.map((b) => (
          <button
            key={b.id}
            className="rank"
            onClick={() => select(active === b.id ? 'all' : b.id)}
          >
            {b.name}
            <span />
            {number(b.kWh)} kWh
          </button>
        ))}
    </section>
  )
}
