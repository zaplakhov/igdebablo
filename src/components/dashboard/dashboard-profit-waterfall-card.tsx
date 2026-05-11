"use client"

import { Info } from "lucide-react"

import { Card } from "@/components/ui/card"
import {
  Popover,
  PopoverContent,
  PopoverTrigger,
} from "@/components/ui/popover"
import { cn } from "@/lib/utils"
import type {
  DashboardProfitWaterfallV2,
  DashboardWaterfallFactor,
} from "@/types/api-contract"

import { StatusBadge } from "./dashboard-page-status-badge"
import { formatMoney, parseAmount } from "./dashboard-page-utils"

function WaterfallSummary({
  factors,
}: {
  factors: DashboardWaterfallFactor[]
}) {
  const positiveFactors = factors.filter((item) => parseAmount(item.impact) > 0)
  const positiveTotal = factors.reduce((sum, item) => {
    const value = parseAmount(item.impact)
    return value > 0 ? sum + value : sum
  }, 0)
  const negativeFactors = factors.filter((item) => parseAmount(item.impact) < 0)
  const negativeTotal = factors.reduce((sum, item) => {
    const value = parseAmount(item.impact)
    return value < 0 ? sum + value : sum
  }, 0)
  const max = Math.max(1, positiveTotal, Math.abs(negativeTotal))
  const positiveWidth = `${Math.max(8, (positiveTotal / max) * 100)}%`
  const negativeWidth = `${Math.max(8, (Math.abs(negativeTotal) / max) * 100)}%`

  return (
    <div className="mt-6 rounded-lg border border-slate-200 bg-slate-50/80 p-5 dark:border-border dark:bg-muted/30">
      <div className="space-y-5">
        <div className="space-y-2">
          <SummaryBar
            label="Плюсы"
            value={positiveTotal}
            width={positiveWidth}
            tone="positive"
          />
        </div>
        {positiveFactors.length > 0 ? (
          <div className="rounded-md border border-emerald-100 bg-white/80 px-3 py-2.5 shadow-sm dark:border-emerald-900/50 dark:bg-card/70">
            <div className="mb-2 grid grid-cols-[72px_1fr] gap-3 sm:grid-cols-[90px_1fr_140px]">
              <div />
              <div className="text-[11px] font-semibold uppercase tracking-wide text-emerald-700 dark:text-emerald-300">
                Из чего сложились плюсы
              </div>
            </div>
            <div className="space-y-2.5">
              {positiveFactors.map((item) => (
                <FactorRow key={item.key} item={item} max={max} tone="positive" />
              ))}
            </div>
          </div>
        ) : null}
        <div className="space-y-2">
          <SummaryBar
            label="Минусы"
            value={negativeTotal}
            width={negativeWidth}
            tone="negative"
          />
        </div>
        {negativeFactors.length > 0 ? (
          <div className="rounded-md border border-rose-100 bg-white/80 px-3 py-2.5 shadow-sm dark:border-rose-900/50 dark:bg-card/70">
            <div className="mb-2 grid grid-cols-[72px_1fr] gap-3 sm:grid-cols-[90px_1fr_140px]">
              <div />
              <div className="text-[11px] font-semibold uppercase tracking-wide text-rose-700 dark:text-rose-300">
                Из чего сложились минусы
              </div>
            </div>
            <div className="space-y-2.5">
              {negativeFactors.map((item) => (
                <FactorRow key={item.key} item={item} max={max} tone="negative" />
              ))}
            </div>
          </div>
        ) : null}
      </div>
    </div>
  )
}

function SummaryBar({
  label,
  value,
  width,
  tone,
}: {
  label: string
  value: number
  width: string
  tone: "positive" | "negative"
}) {
  const positive = tone === "positive"

  return (
    <div className="grid grid-cols-[72px_1fr] items-center gap-3 text-sm sm:grid-cols-[90px_1fr_140px]">
      <div className="font-semibold text-slate-700 dark:text-muted-foreground">{label}</div>
      <div className="h-10 rounded-lg bg-white shadow-inner dark:bg-card">
        <div className={cn("h-10 rounded-lg", positive ? "bg-emerald-500" : "bg-rose-500")} style={{ width }} />
      </div>
      <div className={cn("col-start-2 text-right font-semibold tabular-nums sm:col-start-auto", positive ? "text-emerald-700" : "text-rose-700")}>
        {formatMoney(value, { signed: true })}
      </div>
    </div>
  )
}

function FactorRow({
  item,
  max,
  tone,
}: {
  item: DashboardWaterfallFactor
  max: number
  tone: "positive" | "negative"
}) {
  const value = parseAmount(item.impact)
  const width = `${Math.max(8, (Math.abs(value) / Math.max(max, 1)) * 100)}%`
  const positive = tone === "positive"

  return (
    <div className="grid grid-cols-[72px_1fr] items-center gap-3 text-xs sm:grid-cols-[90px_1fr_140px]">
      <div className="truncate font-medium text-slate-600 dark:text-muted-foreground">{item.label}</div>
      <div className="h-2.5 rounded-full bg-slate-100 dark:bg-muted">
        <div className={cn("h-2.5 rounded-full", positive ? "bg-emerald-400" : "bg-rose-400")} style={{ width }} />
      </div>
      <div className={cn("col-start-2 text-right font-semibold tabular-nums sm:col-start-auto", positive ? "text-emerald-700" : "text-rose-700")}>
        {formatMoney(value, { signed: true })}
      </div>
    </div>
  )
}

export function ProfitWaterfallCard({ waterfall }: { waterfall: DashboardProfitWaterfallV2 }) {
  const isProfitDown = parseAmount(waterfall.delta_profit_total) < 0

  return (
    <Card className="rounded-lg border-slate-200 bg-white shadow-sm dark:border-border dark:bg-card">
      <div className="p-6">
        <div className="flex items-start justify-between gap-4">
          <div>
            <div className="flex items-center gap-2">
              <h2 className="text-xl font-semibold">Вклад факторов в прибыль</h2>
              <Popover>
                <PopoverTrigger asChild>
                  <button
                    type="button"
                    className="inline-flex h-6 w-6 items-center justify-center rounded-full border border-slate-300 text-slate-500 transition hover:border-sky-300 hover:bg-sky-50 hover:text-sky-700 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring focus-visible:ring-offset-2 dark:border-border dark:text-muted-foreground dark:hover:bg-muted dark:hover:text-foreground"
                    aria-label="Пояснение к графику вклада факторов"
                  >
                    <Info className="h-4 w-4" aria-hidden="true" />
                  </button>
                </PopoverTrigger>
                <PopoverContent align="start" className="w-80 text-sm leading-6 text-slate-700 dark:text-slate-200">
                  Каждая строка показывает вклад фактора в изменение прибыли. Зеленый плюс поднял прибыль,
                  красный минус уменьшил ее: например, рост комиссии или логистики съедает часть выручки.
                  Сумма строк дает итоговое изменение валовой прибыли.
                </PopoverContent>
              </Popover>
            </div>
            <p className="mt-1 text-sm text-slate-500">Почему валовая прибыль изменилась к прошлому периоду</p>
          </div>
          <StatusBadge status={isProfitDown ? "critical" : "ok"}>
            {isProfitDown ? "прибыль ниже" : "прибыль выше"} на{" "}
            {formatMoney(waterfall.delta_profit_total, { signed: true })}
          </StatusBadge>
        </div>
        <WaterfallSummary factors={waterfall.factors} />
      </div>
    </Card>
  )
}
