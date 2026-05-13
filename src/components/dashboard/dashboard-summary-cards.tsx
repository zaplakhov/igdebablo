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
  toneClass,
} from "./dashboard-page-utils"

const loadingActions: DashboardPriorityAction[] = [{
  title: "Собираем рекомендации по периоду",
  description: "Проверяем KPI, проблемные SKU, расходы, рекламу и динамику продаж.",
  severity: "warn",
  source_key: "loading",
  evidence: [],
  steps: [],
  impact: null,
  confidence: "low",
}]

const fallbackActions: DashboardPriorityAction[] = [
  "Разобрать падение выручки по SKU, остаткам, цене и рекламе",
  "Проверить товары с маржей ниже целевого порога",
  "Масштабировать товары с высокой маржей и низкими возвратами",
].map((title) => ({
  title,
  description: "",
  severity: "warn",
  source_key: title,
  evidence: [],
  steps: [],
  impact: null,
  confidence: "low",
}))

const confidenceLabel = {
  high: "высокая",
  medium: "средняя",
  low: "мало данных",
}

function normalizeAction(action: DashboardPriorityAction): DashboardPriorityAction {
  return {
    ...action,
    evidence: action.evidence ?? [],
    steps: action.steps ?? [],
    impact: action.impact ?? null,
    confidence: action.confidence ?? "low",
  }
}

function isRepeatedKpiEvidence(label: string) {
  const normalized = label.toLowerCase()

  return (
    normalized.includes("маржа") ||
    normalized.includes("изменение") ||
    normalized.includes("логистика %") ||
    normalized.includes("дрр") ||
    normalized.includes("roi") ||
    normalized.includes("возвраты") ||
    normalized.includes("валовая прибыль")
  )
}

function getOperationalEvidence(action: DashboardPriorityAction) {
  return action.evidence.filter((fact) => !isRepeatedKpiEvidence(fact.label))
}

function getActionFocus(action: DashboardPriorityAction) {
  const firstFact = getOperationalEvidence(action)[0]
  if (firstFact) {
    return firstFact.value
  }

  return action.description || action.impact || ""
}

function PrioritySignalCard({ action, index, isPrimary }: {
  action: DashboardPriorityAction
  index: number
  isPrimary: boolean
}) {
  const focus = getActionFocus(action)
  const firstStep = action.steps[0]

  return (
    <div
      className={cn(
        "flex min-w-0 gap-3 rounded-lg border p-3 dark:border-border",
        isPrimary ? "border-rose-100 bg-rose-50/45" : "border-slate-200 bg-white dark:bg-card"
      )}
    >
      <div
        className={cn(
          "flex h-7 w-7 shrink-0 items-center justify-center rounded-full text-xs font-bold",
          isPrimary
            ? "bg-slate-950 text-white dark:bg-primary dark:text-primary-foreground"
            : "bg-slate-100 text-slate-700 dark:bg-muted dark:text-muted-foreground"
        )}
      >
        {index + 1}
      </div>
      <div className="min-w-0 flex-1">
        <div className="flex flex-wrap items-start justify-between gap-2">
          <h3 className="min-w-0 text-sm font-semibold leading-5 text-slate-950 dark:text-foreground">
            {action.title}
          </h3>
          <span className={cn("shrink-0 rounded-full border px-2 py-0.5 text-[11px] font-medium", toneClass(action.severity))}>
            {confidenceLabel[action.confidence]}
          </span>
        </div>
        {focus ? (
          <p className="mt-1 text-xs leading-5 text-slate-600 dark:text-muted-foreground">
            <span className="font-medium text-slate-800 dark:text-foreground">Фокус: </span>
            {focus}
          </p>
        ) : null}
        {isPrimary && firstStep ? (
          <p className="mt-1 text-xs leading-5 text-slate-600 dark:text-muted-foreground">
            <span className="font-medium text-slate-800 dark:text-foreground">Шаг: </span>
            {firstStep}
          </p>
        ) : null}
      </div>
    </div>
  )
}

export function PriorityActions({ actions, hasSummary, className }: {
  actions: DashboardPriorityAction[]
  hasSummary: boolean
  className?: string
}) {
  const visibleActions = (!hasSummary ? loadingActions : actions.length > 0 ? actions : fallbackActions).map(normalizeAction)
  const displayedActions = visibleActions.slice(0, 3)

  return (
    <Card className={cn("h-fit rounded-lg border-slate-200 bg-white shadow-sm dark:border-border dark:bg-card", className)}>
      <div className="p-5 sm:p-6">
        <div className="flex flex-wrap items-start justify-between gap-3">
          <div>
            <h2 className="text-xl font-semibold leading-7 text-slate-950 dark:text-foreground">Что сделать первым</h2>
            <p className="mt-1 text-sm text-slate-500 dark:text-muted-foreground">Конкретный разбор по текущему периоду</p>
          </div>
          <StatusBadge status="critical">{visibleActions.length} сигнала</StatusBadge>
        </div>
        <div className="mt-4 space-y-2">
          {displayedActions.map((action, index) => (
            <PrioritySignalCard
              key={`${action.source_key}-${index}`}
              action={action}
              index={index}
              isPrimary={index === 0}
            />
          ))}
        </div>
      </div>
    </Card>
  )
}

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

export function HeroCard({ summary, className }: { summary: DashboardKpiSummaryV2 | null; className?: string }) {
  const grossProfit = parseAmount(summary?.hero_summary.gross_profit)
  const delta = summary?.hero_summary.delta_abs
  const deltaAmount = parseAmount(delta)

  return (
    <Card className={cn("rounded-lg border-rose-100 bg-gradient-to-br from-white to-rose-50 shadow-sm dark:border-border dark:from-card dark:to-card", className)}>
      <div className="p-5 sm:p-6 lg:p-7">
        <StatusBadge status={summary?.hero_summary.status ?? "warn"}>
          {summary?.hero_summary.status === "ok" ? "Бизнес в норме" : "Есть точки внимания"}
        </StatusBadge>
        <div className="mt-5 text-sm font-medium text-slate-500 dark:text-muted-foreground">Валовая прибыль</div>
        <div className="mt-1 text-4xl font-semibold tracking-tight sm:text-5xl">{money(grossProfit)}</div>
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
