import { AlertTriangle, CheckCircle2, Search } from "lucide-react"

import { Card } from "@/components/ui/card"
import type {
  DashboardChangeItem,
  DashboardTopLeaksItem,
} from "@/types/api-contract"

import { StatusBadge } from "./dashboard-page-status-badge"
import {
  formatChangeDelta,
  formatNullablePercent,
  isVisibleTopLeakItem,
} from "./dashboard-page-utils"

export function PeriodReview({
  improved,
  worsened,
  topLeaks,
}: {
  improved: DashboardChangeItem[]
  worsened: DashboardChangeItem[]
  topLeaks: DashboardTopLeaksItem[]
}) {
  const visible = [...worsened.slice(0, 3), ...improved.slice(0, 2)]
  if (visible.length === 0) return null

  const primaryRisk = worsened[0] ?? null
  const primarySupport = improved[0] ?? null
  const visibleLeaks = topLeaks.filter(isVisibleTopLeakItem)
  const hasWorsening = worsened.length > 0
  const reviewText = hasWorsening
    ? primarySupport
      ? `${primarySupport.label} улучшилась, но эффективность периода просела: показатель ${primaryRisk?.label ?? "части метрик"} ухудшился.`
      : `В периоде есть просадка: показатель ${primaryRisk?.label ?? "части метрик"} ухудшился относительно прошлого периода.`
    : "Ключевые показатели улучшились относительно прошлого периода, критичных просадок в динамике не видно."

  return (
    <Card className="rounded-lg border-slate-200 bg-white shadow-sm dark:border-border dark:bg-card">
      <div className="p-6">
        <div className="flex items-start justify-between gap-4">
          <div>
            <h2 className="text-xl font-semibold">Разбор периода</h2>
            <p className="mt-1 max-w-3xl text-sm leading-6 text-slate-500">{reviewText}</p>
          </div>
          <StatusBadge status={worsened.length > 0 ? "critical" : "ok"}>
            {worsened.length > 0 ? "есть точки внимания" : "период лучше"}
          </StatusBadge>
        </div>
        <div className="mt-5 grid gap-3 lg:grid-cols-3">
          <div className="rounded-lg border border-slate-200 p-4 dark:border-border">
            <div className="flex items-center gap-2 text-sm font-medium text-rose-600">
              <AlertTriangle className="h-4 w-4" />
              Главный риск
            </div>
            {primaryRisk ? (
              <div className="mt-3">
                <div className="text-sm text-slate-500">{primaryRisk.label}</div>
                <div className="mt-1 text-xl font-semibold">{formatChangeDelta(primaryRisk)}</div>
                <div className="mt-2 text-sm text-rose-600">↓ {formatNullablePercent(primaryRisk.pct, { signed: true })}</div>
              </div>
            ) : (
              <div className="mt-3 text-sm leading-6 text-slate-500">Выраженной просадки к прошлому периоду нет.</div>
            )}
          </div>

          <div className="rounded-lg border border-slate-200 p-4 dark:border-border">
            <div className="flex items-center gap-2 text-sm font-medium text-emerald-600">
              <CheckCircle2 className="h-4 w-4" />
              Что поддержало период
            </div>
            {primarySupport ? (
              <div className="mt-3">
                <div className="text-sm text-slate-500">{primarySupport.label}</div>
                <div className="mt-1 text-xl font-semibold">{formatChangeDelta(primarySupport)}</div>
                <div className="mt-2 text-sm text-emerald-600">↑ {formatNullablePercent(primarySupport.pct, { signed: true })}</div>
              </div>
            ) : (
              <div className="mt-3 text-sm leading-6 text-slate-500">Сильного компенсирующего фактора не найдено.</div>
            )}
          </div>

          <div className="rounded-lg border border-slate-200 p-4 dark:border-border">
            <div className="flex items-center gap-2 text-sm font-medium text-slate-700 dark:text-muted-foreground">
              <Search className="h-4 w-4" />
              Где искать причину
            </div>
            <div className="mt-3">
              <div className="text-sm text-slate-500">Проблемные SKU</div>
              <div className="mt-1 text-xl font-semibold">{visibleLeaks.length} товаров</div>
              <div className="mt-2 text-sm leading-6 text-slate-500">
                {visibleLeaks.length > 0
                  ? "Смотрите таблицу ниже: там товары с минусовой прибылью или проблемными метриками."
                  : "Явных SKU-потерь за период не найдено."}
              </div>
            </div>
          </div>
        </div>
      </div>
    </Card>
  )
}
