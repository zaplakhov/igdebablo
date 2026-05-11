"use client"

import * as React from "react"

import { Card } from "@/components/ui/card"
import { cn } from "@/lib/utils"
import type { DashboardExpenseStructureRow } from "@/types/api-contract"

import {
  buildExpenseSlicesFromRows,
  getExpenseColor,
  getExpenseDisplayName,
  money,
  type ExpenseSlice,
} from "./dashboard-page-utils"

function ExpensePie({
  data,
  activeIndex,
  onToggleActive,
}: {
  data: ExpenseSlice[]
  activeIndex: number | null
  onToggleActive: (index: number) => void
}) {
  const [hoveredIndex, setHoveredIndex] = React.useState<number | null>(null)
  const total = data.reduce((sum, item) => sum + item.share, 0)
  const size = 360
  const center = size / 2
  const radius = 145
  const labelRadius = 95
  const explode = 18

  const polarToCartesian = (angle: number, r: number) => {
    const rad = ((angle - 90) * Math.PI) / 180
    return { x: center + r * Math.cos(rad), y: center + r * Math.sin(rad) }
  }

  let currentAngle = 0
  const segments = data.map((item, index) => {
    const angle = total > 0 ? (item.share / total) * 360 : 0
    const startAngle = currentAngle
    const endAngle = currentAngle + angle
    currentAngle = endAngle
    const start = polarToCartesian(startAngle, radius)
    const end = polarToCartesian(endAngle, radius)
    const largeArcFlag = angle > 180 ? 1 : 0
    const midAngle = startAngle + angle / 2
    const label = polarToCartesian(midAngle, labelRadius)
    const tooltip = polarToCartesian(midAngle, radius + 28)
    const shouldExplode = index === activeIndex
    const offset = shouldExplode ? polarToCartesian(midAngle, explode) : { x: center, y: center }

    return {
      ...item,
      color: getExpenseColor(item.name),
      d: [`M ${center} ${center}`, `L ${start.x} ${start.y}`, `A ${radius} ${radius} 0 ${largeArcFlag} 1 ${end.x} ${end.y}`, "Z"].join(" "),
      label,
      tooltip,
      offsetX: offset.x - center,
      offsetY: offset.y - center,
    }
  })

  const tooltipSegment = hoveredIndex !== null ? segments[hoveredIndex] : null

  return (
    <div className="relative mx-auto flex w-full max-w-[420px] justify-center lg:mx-0">
      <svg viewBox={`0 0 ${size} ${size}`} className="h-72 w-72 overflow-visible sm:h-80 sm:w-80 lg:h-96 lg:w-96">
        <filter id="pieShadow" x="-20%" y="-20%" width="140%" height="140%">
          <feDropShadow dx="0" dy="6" stdDeviation="5" floodOpacity="0.18" />
        </filter>
        {segments.map((segment, index) => (
          <g
            key={segment.name}
            onClick={() => onToggleActive(index)}
            onMouseEnter={() => setHoveredIndex(index)}
            onMouseLeave={() => setHoveredIndex(null)}
            className="cursor-pointer transition-transform duration-200 ease-out"
            style={{ transform: `translate(${segment.offsetX}px, ${segment.offsetY}px)` }}
            filter={index === activeIndex || index === hoveredIndex ? "url(#pieShadow)" : undefined}
          >
            <path d={segment.d} fill={segment.color} stroke="white" strokeWidth="2" />
          </g>
        ))}
        {segments.map((segment) => (
          <text
            key={`${segment.name}-label`}
            x={segment.label.x + segment.offsetX}
            y={segment.label.y + segment.offsetY}
            textAnchor="middle"
            dominantBaseline="middle"
            className="pointer-events-none select-none fill-white text-sm font-bold"
          >
            {segment.share}%
          </text>
        ))}
      </svg>
      {tooltipSegment ? (
        <div
          className="pointer-events-none absolute z-10 flex min-w-[230px] items-center gap-2 rounded-xl border border-slate-200 bg-white/95 px-3 py-2 text-sm shadow-xl backdrop-blur dark:border-border dark:bg-card/95"
          style={{
            left: Math.min(Math.max(tooltipSegment.tooltip.x + tooltipSegment.offsetX - 95, 12), size - 230),
            top: Math.min(Math.max(tooltipSegment.tooltip.y + tooltipSegment.offsetY - 22, 12), size - 58),
          }}
        >
          <span className="h-3 w-3 shrink-0 rounded-full" style={{ backgroundColor: tooltipSegment.color }} />
          <span className="text-slate-500">{getExpenseDisplayName(tooltipSegment.name)}:</span>
          <span className="font-semibold">{money(tooltipSegment.value)} ({tooltipSegment.share}%)</span>
        </div>
      ) : null}
    </div>
  )
}

export function ExpenseStructure({ rows }: { rows: DashboardExpenseStructureRow[] }) {
  const slices = React.useMemo(() => buildExpenseSlicesFromRows(rows), [rows])
  const [activeIndex, setActiveIndex] = React.useState<number | null>(null)
  const total = slices.reduce((sum, item) => sum + item.value, 0)
  const toggleActiveIndex = React.useCallback((index: number) => {
    setActiveIndex((current) => (current === index ? null : index))
  }, [])

  React.useEffect(() => {
    if (activeIndex !== null && activeIndex >= slices.length) {
      setActiveIndex(null)
    }
  }, [activeIndex, slices.length])

  return (
    <Card className="rounded-lg border-slate-200 bg-white shadow-sm dark:border-border dark:bg-card">
      <div className="p-6">
        <h2 className="text-xl font-semibold">Структура расходов</h2>
        <p className="mt-1 text-sm text-slate-500">Визуально понятно, куда уходят деньги</p>
        {slices.length > 0 ? (
          <div className="mt-8 grid gap-10 lg:grid-cols-[minmax(320px,420px)_minmax(360px,1fr)] lg:items-center">
            <ExpensePie data={slices} activeIndex={activeIndex} onToggleActive={toggleActiveIndex} />
            <div className="min-w-0 space-y-0 rounded-lg bg-slate-50/70 p-4 dark:bg-muted/40">
              {slices.map((item, index) => (
                <button
                  key={item.name}
                  type="button"
                  onClick={() => toggleActiveIndex(index)}
                  className={cn(
                    "grid w-full grid-cols-[minmax(0,1fr)_auto_auto] items-center gap-4 border-b border-slate-200 px-0 py-4 text-left text-sm last:border-b-0 dark:border-border",
                    activeIndex === index && "rounded-lg bg-white px-3 shadow-sm ring-1 ring-slate-200 dark:bg-card dark:ring-border"
                  )}
                >
                  <div className="flex min-w-0 items-center gap-2">
                    <div className="h-3 w-3 shrink-0 rounded-full" style={{ backgroundColor: getExpenseColor(item.name) }} />
                    <span className="truncate text-base text-slate-700 dark:text-foreground">{getExpenseDisplayName(item.name)}</span>
                  </div>
                  <span className="whitespace-nowrap text-right text-base font-semibold leading-5">{money(item.value)}</span>
                  <span className="w-14 text-right text-base text-slate-500">({item.share}%)</span>
                </button>
              ))}
              <div className="pt-5">
                <div className="flex items-center justify-between gap-4">
                  <span className="text-lg font-semibold">Итого</span>
                  <span className="text-xl font-semibold">{money(total)}</span>
                </div>
              </div>
            </div>
          </div>
        ) : (
          <div className="mt-5 rounded-lg border border-dashed border-slate-200 p-8 text-center text-sm text-slate-500">
            Расходы за выбранный период не найдены.
          </div>
        )}
      </div>
    </Card>
  )
}
