import { init, use as registerCharts, graphic } from 'echarts/core'
import { LineChart } from 'echarts/charts'
import { GridComponent, TooltipComponent } from 'echarts/components'
import { SVGRenderer } from 'echarts/renderers'
import type { Sample } from '../api/contracts'
registerCharts([LineChart, GridComponent, TooltipComponent, SVGRenderer])
export function draw(el: HTMLElement, series: Sample[], dark: boolean) {
  const chart = init(el, undefined, { renderer: 'svg' })
  const color = dark ? '#acbdcd' : '#5f7086'
  const teal = dark ? '#36dfc4' : '#00988a'
  chart.setOption({
    animation: false,
    textStyle: { fontFamily: 'Inter Variable, sans-serif', color },
    grid: { top: 14, left: 45, right: 19, bottom: 32 },
    tooltip: {
      trigger: 'axis',
      confine: true,
      valueFormatter: (v: number) => v.toFixed(2) + ' kWh',
    },
    xAxis: {
      type: 'category',
      boundaryGap: false,
      data: series.map((s) => s.label),
      axisLine: { show: false },
      axisTick: { show: false },
      axisLabel: { color, fontSize: 11, margin: 13, hideOverlap: true },
    },
    yAxis: {
      type: 'value',
      splitNumber: 4,
      axisLabel: { color, fontSize: 11 },
      splitLine: { lineStyle: { type: 'dashed', color: dark ? '#334459' : '#dee6ee' } },
    },
    series: [
      {
        type: 'line',
        name: 'Current period',
        smooth: 0.35,
        showSymbol: false,
        color: teal,
        lineStyle: { width: 3 },
        data: series.map((s) => s.current),
        areaStyle: {
          color: new graphic.LinearGradient(0, 0, 0, 1, [
            { offset: 0, color: 'rgba(4,184,163,.34)' },
            { offset: 1, color: 'rgba(4,184,163,.01)' },
          ]),
        },
      },
      {
        type: 'line',
        name: 'Previous period',
        smooth: 0.35,
        showSymbol: false,
        color: '#96a9c1',
        lineStyle: { width: 2, type: 'dashed' },
        data: series.map((s) => s.previous),
      },
    ],
  })
  const observer = new ResizeObserver(() => chart.resize())
  observer.observe(el)
  return () => {
    observer.disconnect()
    chart.dispose()
  }
}
