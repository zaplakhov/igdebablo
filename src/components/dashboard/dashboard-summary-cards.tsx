import { Card } from "@/components/ui/card"
import { cn } from "@/lib/utils"
import type {
  DashboardKpiSummaryV2,
  DashboardKpiV2Card,
  DashboardPriorityAction,
} from "@/types/api-contract"

import { StatusBadge } from "./dashboard-page-status-badge"
import {
  formatKpiCurrent,
  formatKpiDeltaAbs,
  formatMoney,
  formatPercent,
  money,
  parseAmount,
} from "./dashboard-page-utils"

function KpiStatusBadge({ item }: { item: DashboardKpiV2Card }) {
  if (item.status === "ok" && item.meaning === "worsened") {
    return <StatusBadge status="warn">хуже периода</StatusBadge>
  }

  if (item.status === "ok" && item.meaning === "improved") {
    return <StatusBadge status="ok">лучше периода</StatusBadge>
  }

  return <StatusBadge status={item.status} />
}

export function KpiCard({ item }: { item: DashboardKpiV2Card }) {
  const worsened = item.meaning === "worsened"
  const improved = item.meaning === "improved"
  const current = formatKpiCurrent(item)
  const deltaAbs = formatKpiDeltaAbs(item)
  const deltaPct = item.delta_pct ? formatPercent(item.delta_pct, { signed: true }) : null

  return (
    <Card className="rounded-lg border-slate-200 bg-white shadow-sm dark:border-border dark:bg-card">
      <div className="p-5">
        <div className="flex items-start justify-between gap-3">
          <div>
            <div className="text-sm text-slate-500 dark:text-muted-foreground">{item.label}</div>
            <div className="mt-1 text-2xl font-semibold tracking-tight">{current}</div>
          </div>
          <KpiStatusBadge item={item} />
        </div>
        <div
          className={cn(
            "mt-4 flex flex-wrap items-center gap-2 text-sm font-medium",
            worsened && "text-rose-600",
            improved && "text-emerald-600",
            !worsened && !improved && "text-slate-500"
          )}
        >
          <span>{worsened ? "↓" : improved ? "↑" : "•"}</span>
          <span>{deltaAbs}</span>
          {deltaPct ? <span className="font-normal text-slate-500">{deltaPct}</span> : null}
        </div>
      </div>
    </Card>
  )
}

export function HeroCard({ summary }: { summary: DashboardKpiSummaryV2 | null }) {
  const grossProfit = parseAmount(summary?.hero_summary.gross_profit)
  const delta = summary?.hero_summary.delta_abs
  const deltaAmount = parseAmount(delta)

  return (
    <Card className="rounded-lg border-rose-100 bg-gradient-to-br from-white to-rose-50 shadow-sm dark:border-border dark:from-card dark:to-card">
      <div className="p-6">
        <StatusBadge status={summary?.hero_summary.status ?? "warn"}>
          {summary?.hero_summary.status === "ok" ? "Бизнес в норме" : "Есть точки внимания"}
        </StatusBadge>
        <div className="mt-4 text-4xl font-semibold tracking-tight sm:text-5xl">{money(grossProfit)}</div>
        <p className="mt-3 max-w-3xl text-sm leading-6 text-slate-600 dark:text-muted-foreground sm:text-base">
          {summary?.hero_summary.summary ??
            "Валовая прибыль считается по текущим данным Wildberries. Выберите период и обновите данные, чтобы увидеть динамику."}
          {delta ? (
            <span className={cn("font-semibold", deltaAmount >= 0 ? "text-emerald-600" : "text-rose-600")}>
              {" "}
              {formatMoney(delta, { signed: true })} к прошлому периоду.
            </span>
          ) : null}
        </p>
      </div>
    </Card>
  )
}

export function PriorityActions({ actions }: { actions: DashboardPriorityAction[] }) {
  const fallback: DashboardPriorityAction[] = [
    "Разобрать падение выручки по SKU, остаткам, цене и рекламе",
    "Проверить товары с маржей ниже целевого порога",
    "Масштабировать товары с высокой маржей и низкими возвратами",
  ].map((title) => ({ title, description: "", severity: "warn", source_key: title }))
  const visibleActions = actions.length > 0 ? actions : fallback

  return (
    <Card className="rounded-lg border-slate-200 bg-white shadow-sm dark:border-border dark:bg-card">
      <div className="p-6">
        <div className="flex items-center justify-between">
          <h2 className="text-lg font-semibold">Что сделать первым</h2>
          <StatusBadge status="critical">приоритет</StatusBadge>
        </div>
        <div className="mt-4 space-y-3">
          {visibleActions.slice(0, 4).map((action, index) => (
            <div key={`${action.source_key}-${index}`} className="flex gap-3 rounded-lg border border-slate-200 p-3 dark:border-border">
              <div className="flex h-7 w-7 shrink-0 items-center justify-center rounded-full bg-slate-950 text-xs font-bold text-white dark:bg-primary dark:text-primary-foreground">
                {index + 1}
              </div>
              <div>
                <div className="text-sm font-medium leading-5 text-slate-800 dark:text-foreground">{action.title}</div>
                {action.description ? <div className="mt-1 text-xs leading-5 text-slate-500">{action.description}</div> : null}
              </div>
            </div>
          ))}
        </div>
      </div>
    </Card>
  )
}
