import { init, use as registerCharts } from 'echarts/core'
import {
  BarChart,
  CustomChart,
  ScatterChart,
  type BarSeriesOption,
  type CustomSeriesOption,
  type ScatterSeriesOption,
} from 'echarts/charts'
import { GridComponent, TooltipComponent } from 'echarts/components'
import { SVGRenderer } from 'echarts/renderers'
import type { Building } from '../api/contracts'
import { intervalOf, peakIndex, type Interval, type Mark } from '../dashboard/analysis'
import { number, signed } from '../shared/format'
registerCharts([BarChart, CustomChart, ScatterChart, GridComponent, TooltipComponent, SVGRenderer])

type Render = NonNullable<CustomSeriesOption['renderItem']>
export interface Lane extends Building {
  code: string
}
export interface Drawing {
  /** Hold a band over one interval, for example when its alert is open. */
  mark: (index?: number) => void
  dispose: () => void
}

const AXIS = 26
const symbols = { High: 'diamond', Medium: 'triangle', Low: 'circle' }

type Pen = 'energy' | 'difference' | 'alerts'
/** Energy, difference and alerts share one time axis, like pens on a strip recorder. */
function layout(height: number, rows: number, pens: Pen[]) {
  const [title, row] = pens.includes('difference') ? [32, 19] : [31, 16]
  const alerts = Math.max(1, rows) * row
  const free = height - AXIS - title * pens.length - alerts
  const difference = pens.includes('difference') ? Math.max(60, Math.round(free * 0.25)) : 0
  const heights = { energy: Math.max(48, free - difference), difference, alerts }
  let top = 0
  return pens.map((pen) => {
    const lane = { left: 50, right: 12, top: top + title, height: heights[pen] }
    top = lane.top + lane.height
    return { ...lane, outerBoundsMode: 'none' as const }
  })
}

function readout(row: Interval, lanes: Lane[]) {
  const box = document.createElement('div')
  box.className = 'readout'
  const line = (label: string, value: string, key = '') => {
    const item = box.appendChild(document.createElement('div'))
    if (key) item.appendChild(document.createElement('i')).className = key
    // Names come from service data, so they are only ever set as text.
    item.appendChild(document.createElement('span')).textContent = label
    item.appendChild(document.createElement('b')).textContent = value
  }
  const title = box.appendChild(document.createElement('strong'))
  title.textContent = row.label
  line('Current', number(row.current, 1) + ' kWh', 'now')
  line('Previous', number(row.previous, 1) + ' kWh', 'before')
  line('Difference', signed(row.difference, 1) + ' kWh')
  for (const alert of row.alerts)
    line(alert.title, lanes.find((lane) => lane.id === alert.building)?.code ?? '')
  return box
}

export function draw(el: HTMLElement, rows: Interval[], lanes: Lane[], brief = false): Drawing {
  const pens: Pen[] = brief ? ['energy', 'alerts'] : ['energy', 'difference', 'alerts']
  const on = (pen: Pen) => ({ xAxisIndex: pens.indexOf(pen), yAxisIndex: pens.indexOf(pen) })
  const chart = init(el, undefined, { renderer: 'svg' })
  const css = getComputedStyle(el)
  const token = (name: string) => css.getPropertyValue('--' + name).trim()
  const [ink, soft, line, energy, previous] = ['ink', 'ink-3', 'line', 'energy', 'previous'].map(
    token,
  )
  const hourly = rows.length === 24
  const peak = peakIndex(rows)
  const font = css.fontFamily

  /** Interval energy is constant within its interval, so draw steps and never a spline. */
  const profile =
    (pick: (row: Interval) => number, stroke: string, width: number, fill?: string): Render =>
    (params, api) => {
      if (params.dataIndex) return
      const band = (api.size!([1, 0]) as number[])[0]
      const points = rows.flatMap((row, i) => {
        const [x, y] = api.coord([i, pick(row)])
        return [
          [x - band / 2, y],
          [x + band / 2, y],
        ]
      })
      const base = api.coord([0, 0])[1]
      const ends = [
        [points[points.length - 1][0], base],
        [points[0][0], base],
      ]
      const [px, py] = api.coord([peak, rows[peak].current])
      return {
        type: 'group',
        children: [
          ...(fill
            ? [
                {
                  type: 'polygon' as const,
                  shape: { points: [...points, ...ends] },
                  style: { fill },
                },
              ]
            : []),
          {
            type: 'polyline' as const,
            shape: { points },
            style: { stroke, lineWidth: width, fill: 'none', lineJoin: 'round' as const },
          },
          ...(fill
            ? [
                {
                  type: 'text' as const,
                  style: {
                    text: 'Peak ' + number(rows[peak].current),
                    x: Math.min(Math.max(px, points[0][0] + 30), ends[0][0] - 30),
                    y: py - 7,
                    align: 'center' as const,
                    verticalAlign: 'bottom' as const,
                    fill: ink,
                    // A halo, so a gridline never runs through the figure.
                    stroke: token('plate'),
                    lineWidth: 4,
                    font: '600 12px ' + font,
                  },
                },
              ]
            : []),
        ],
      }
    }
  const hold: Render = (params, api) => {
    const lane = params.coordSys as unknown as { y: number; height: number }
    const band = (api.size!([1, 0]) as number[])[0]
    const x = api.coord([api.value(0), 0])[0]
    return {
      type: 'rect',
      shape: { x: x - band / 2, y: lane.y, width: band, height: lane.height },
      style: { fill: token('hold') },
    }
  }

  const label = { color: soft, fontSize: 11.5, hideOverlap: true }
  const name = (text: string) => ({
    name: text,
    nameGap: text === 'Energy, kWh' ? 13 : 10,
    nameTextStyle: { ...label, align: 'left' as const, padding: [0, 0, 0, -44] },
  })
  const series: (BarSeriesOption | CustomSeriesOption | ScatterSeriesOption)[] = [
    ...pens.map((pen) => ({
      id: 'hold-' + pen,
      type: 'custom' as const,
      ...on(pen),
      renderItem: hold,
      silent: true,
      tooltip: { show: false },
      data: [],
      z: 0,
    })),
    {
      type: 'custom',
      name: 'Previous',
      renderItem: profile((row) => row.previous, previous, 1.5),
      data: rows.map((row, i) => [i, row.previous]),
      silent: true,
      z: 2,
    },
    {
      type: 'custom',
      name: 'Current',
      renderItem: profile((row) => row.current, energy, 2, token('energy-wash')),
      data: rows.map((row, i) => [i, row.current]),
      silent: true,
      z: 3,
    },
    ...(brief
      ? []
      : [
          {
            type: 'bar' as const,
            name: 'Difference',
            ...on('difference'),
            barMaxWidth: 22,
            barCategoryGap: '28%',
            data: rows.map((row, i) => ({
              value: [i, row.difference],
              itemStyle: { color: row.difference > 0 ? energy : previous },
            })),
            silent: true,
          },
        ]),
    {
      type: 'scatter',
      name: 'Alerts',
      ...on('alerts'),
      silent: true,
      symbolSize: brief ? 10 : 12,
      data: rows.flatMap((row, i) =>
        lanes.flatMap((lane, at) => {
          const [worst, ...rest] = row.alerts.filter((alert) => alert.building === lane.id)
          if (!worst) return []
          const color = token(
            worst.severity === 'Low' ? 'ink-3' : worst.severity.toLowerCase() + '-fill',
          )
          return [
            {
              value: [i, at],
              symbol: symbols[worst.severity],
              itemStyle: worst.active
                ? { color, opacity: 1 }
                : { color: 'transparent', borderColor: color, borderWidth: 1.5, opacity: 1 },
              label: {
                show: rest.length > 0,
                formatter: String(rest.length + 1),
                position: 'right' as const,
                distance: 3,
                color: ink,
                fontSize: 11,
                fontWeight: 600,
              },
            },
          ]
        }),
      ),
    },
  ]

  const scales = {
    energy: {
      type: 'value',
      splitNumber: brief ? 2 : 4,
      axisLabel: { ...label, formatter: (v: number) => number(v) },
      splitLine: { lineStyle: { color: line } },
      ...name('Energy, kWh'),
    },
    difference: {
      type: 'value',
      splitNumber: 2,
      // The lowest tick would sit on the next lane's title; the scale stays even without it.
      axisLabel: { ...label, formatter: (v: number, i: number) => (v < 0 && !i ? '' : signed(v)) },
      splitLine: { show: false },
      ...name('Difference, kWh'),
    },
    alerts: {
      type: 'category',
      inverse: true,
      data: lanes.map((lane) => lane.code),
      axisLine: { show: false },
      axisTick: { show: false },
      axisLabel: { color: ink, fontSize: 11, fontWeight: 600, interval: 0 },
      splitLine: { show: true, lineStyle: { color: line } },
      ...name('Alerts by building'),
      nameLocation: 'start',
    },
  }

  chart.setOption({
    animation: false,
    textStyle: { fontFamily: font, color: soft },
    grid: layout(el.clientHeight, lanes.length, pens),
    axisPointer: { link: [{ xAxisIndex: 'all' }] },
    tooltip: {
      trigger: 'axis',
      confine: true,
      axisPointer: { type: 'shadow', shadowStyle: { color: token('hover') } },
      backgroundColor: token('tag'),
      borderWidth: 0,
      padding: 0,
      extraCssText: 'border-radius:3px;box-shadow:none',
      // An empty string shows no tooltip.
      formatter: (marks: Mark[]) => {
        const row = intervalOf(marks, rows)
        return row ? readout(row, lanes) : ''
      },
    },
    xAxis: pens.map((pen, lane) => ({
      type: 'category',
      gridIndex: lane,
      data: rows.map((row) => row.label),
      axisTick: { show: false },
      axisLine: {
        show: pen !== 'alerts',
        onZero: true,
        lineStyle: { color: token('line-strong') },
      },
      axisLabel: {
        ...label,
        show: pen === 'alerts',
        margin: 10,
        hideOverlap: true,
        interval: hourly ? (i: number) => i % 3 === 0 : 'auto',
      },
      splitLine: {
        show: rows.length > 7,
        interval: (i: number) => i > 0 && (hourly ? i % 6 === 0 : (rows.length - i) % 7 === 0),
        lineStyle: { color: line },
      },
    })),
    yAxis: pens.map((pen) => ({ gridIndex: pens.indexOf(pen), ...scales[pen] })),
    series,
  })

  const observer = new ResizeObserver(() => {
    if (chart.getWidth() === el.clientWidth && chart.getHeight() === el.clientHeight) return
    chart.resize()
    chart.setOption({ grid: layout(el.clientHeight, lanes.length, pens) })
  })
  observer.observe(el)
  return {
    mark: (index) =>
      chart.setOption({
        series: pens.map((pen) => ({
          id: 'hold-' + pen,
          data: index === undefined || index < 0 ? [] : [[index, 0]],
        })),
      }),
    dispose: () => {
      observer.disconnect()
      chart.dispose()
    },
  }
}
