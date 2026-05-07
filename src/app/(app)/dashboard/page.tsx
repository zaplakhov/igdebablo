"use client"

import * as React from "react"
import {
  differenceInCalendarDays,
  endOfMonth,
  endOfQuarter,
  endOfWeek,
  endOfYear,
  format,
  startOfMonth,
  startOfQuarter,
  startOfWeek,
  startOfYear,
} from "date-fns"
import { AlertTriangle, Calendar as CalendarIcon, CheckCircle2, Info, RefreshCw, Search } from "lucide-react"
import type { DateRange } from "react-day-picker"
import {
  Area,
  AreaChart,
  CartesianGrid,
  Legend,
  Tooltip as RechartsTooltip,
  XAxis,
  YAxis,
} from "recharts"

import { Button } from "@/components/ui/button"
import { Calendar } from "@/components/ui/calendar"
import {
  Card,
  CardContent,
  CardHeader,
  CardTitle,
} from "@/components/ui/card"
import {
  ChartContainer,
  ChartTooltipContent,
} from "@/components/ui/chart"
import {
  Popover,
  PopoverContent,
  PopoverTrigger,
} from "@/components/ui/popover"
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select"
import { api, WBAccount } from "@/lib/api"
import { cn } from "@/lib/utils"
import { useToast } from "@/hooks/use-toast"
import { useDashboardV2 } from "@/hooks/use-dashboard-v2"
import type {
  DashboardChangeItem,
  DashboardExpenseStructureRow,
  DashboardKpiV2Card,
  DashboardPriorityAction,
  DashboardSalesDynamicsV2,
  DashboardSegmentationMetadata,
  DashboardTopLeaksItem,
  DashboardWaterfallFactor,
} from "@/types/api-contract"

type Aggregation = "day" | "week" | "month"

type AggregationOption = {
  value: Aggregation
  label: string
  disabled: boolean
}

type CalendarSelectionStep = "start" | "end"

type DatePreset = {
  key: string
  label: string
  getRange: () => DateRange
}

type AccrualChartPoint = {
  week: string
  "Продажи": number
  "Выручка": number
  "Расходы": number
  "Себестоимость": number
  "Валовая прибыль": number
  "Возвраты": number
}

type ExpenseSlice = {
  name: string
  value: number
  share: number
}

const money = (value: number) =>
  new Intl.NumberFormat("ru-RU", {
    style: "currency",
    currency: "RUB",
    maximumFractionDigits: 0,
  }).format(value)

const numberFormatter = new Intl.NumberFormat("ru-RU", {
  maximumFractionDigits: 2,
})

const signedNumberFormatter = new Intl.NumberFormat("ru-RU", {
  maximumFractionDigits: 2,
  signDisplay: "exceptZero",
})

const parseAmount = (value: string | number | null | undefined) => {
  if (typeof value === "number") return Number.isFinite(value) ? value : 0
  if (!value) return 0
  const normalized = String(value).replace(/\s/g, "").replace(",", ".")
  const parsed = Number(normalized)
  return Number.isFinite(parsed) ? parsed : 0
}

const invalidSkuKeys = new Set(["", "none", "null", "unknown", "nan", "0", "unknown-sku"])

function isVisibleTopLeakItem(item: DashboardTopLeaksItem) {
  const skuKey = String(item.name || item.id || "").trim().toLowerCase()
  if (invalidSkuKeys.has(skuKey)) return false
  if (item.status === "ok" && parseAmount(item.gross_profit) >= 0) return false

  return [
    item.revenue,
    item.gross_profit,
    item.drr_pct,
    item.logistics_pct,
    item.returns_pct,
  ].some((value) => parseAmount(value) !== 0)
}

const isPercentMetric = (key: string, label: string) => {
  const normalized = `${key} ${label}`.toLowerCase()
  return normalized.includes("%") || normalized.includes("pct") || normalized.includes("roi") || normalized.includes("margin") || normalized.includes("drr")
}

function formatPercent(value: string | number | null | undefined, options: { signed?: boolean } = {}) {
  const amount = parseAmount(value)
  const formatter = options.signed ? signedNumberFormatter : numberFormatter
  return `${formatter.format(amount)}%`
}

function formatPercentPoints(value: string | number | null | undefined) {
  return `${signedNumberFormatter.format(parseAmount(value))} п.п.`
}

function formatMoney(value: string | number | null | undefined, options: { signed?: boolean } = {}) {
  const amount = parseAmount(value)
  if (!options.signed) return money(amount)
  return `${amount > 0 ? "+" : amount < 0 ? "-" : ""}${money(Math.abs(amount))}`
}

function formatKpiCurrent(item: DashboardKpiV2Card) {
  if (isPercentMetric(item.key, item.label)) return formatPercent(item.current)
  return formatMoney(item.current)
}

function formatKpiDeltaAbs(item: DashboardKpiV2Card) {
  if (isPercentMetric(item.key, item.label)) return formatPercentPoints(item.delta_abs)
  return formatMoney(item.delta_abs, { signed: true })
}

function formatChangeDelta(item: DashboardChangeItem) {
  if (isPercentMetric(item.key, item.label)) return formatPercentPoints(item.value)
  return formatMoney(item.value, { signed: true })
}

function formatNullablePercent(value: string | null | undefined, options: { signed?: boolean } = {}) {
  if (value === null || value === undefined) return "—"
  return formatPercent(value, options)
}

const accrualsChartConfig = {
  Продажи: { color: "#3b82f6" },
  Выручка: { color: "#8b5cf6" },
  Расходы: { color: "#ec4899" },
  Себестоимость: { color: "#f9a8d4" },
  "Валовая прибыль": { color: "#10b981" },
  Возвраты: { color: "#f59e0b" },
}

const expensesChartConfig = {
  Комиссии: { label: "Комиссия", color: "#0f766e" },
  Логистика: { label: "Логистика", color: "#be185d" },
  Себестоимость: { label: "Себестоимость", color: "#a855f7" },
  Реклама: { label: "Реклама", color: "#84cc16" },
  Эквайринг: { label: "Эквайринг", color: "#06b6d4" },
  Хранение: { label: "Хранение", color: "#facc15" },
  Штрафы: { label: "Штрафы", color: "#ef4444" },
}

function formatPeriod(date: DateRange | undefined) {
  if (!date?.from || !date?.to) return "Выберите период"
  return `${format(date.from, "dd.MM.yyyy")} - ${format(date.to, "dd.MM.yyyy")}`
}

function todayDate() {
  const now = new Date()
  return new Date(now.getFullYear(), now.getMonth(), now.getDate())
}

function startOfHalfYear(date: Date) {
  const halfYearStartMonth = date.getMonth() < 6 ? 0 : 6
  return new Date(date.getFullYear(), halfYearStartMonth, 1)
}

function endOfHalfYear(date: Date) {
  const halfYearEndMonth = date.getMonth() < 6 ? 5 : 11
  return new Date(date.getFullYear(), halfYearEndMonth + 1, 0)
}

function getCurrentPeriodPresets(): DatePreset[] {
  const today = todayDate()

  return [
    {
      key: "week",
      label: "Текущая неделя",
      getRange: () => ({ from: startOfWeek(today, { weekStartsOn: 1 }), to: endOfWeek(today, { weekStartsOn: 1 }) }),
    },
    {
      key: "month",
      label: "Текущий месяц",
      getRange: () => ({ from: startOfMonth(today), to: endOfMonth(today) }),
    },
    {
      key: "quarter",
      label: "Текущий квартал",
      getRange: () => ({ from: startOfQuarter(today), to: endOfQuarter(today) }),
    },
    {
      key: "half-year",
      label: "Текущее полугодие",
      getRange: () => ({ from: startOfHalfYear(today), to: endOfHalfYear(today) }),
    },
    {
      key: "year",
      label: "Текущий год",
      getRange: () => ({ from: startOfYear(today), to: endOfYear(today) }),
    },
  ]
}

function getRangeDays(date: DateRange | undefined) {
  if (!date?.from || !date.to) return 0
  return Math.max(1, differenceInCalendarDays(date.to, date.from) + 1)
}

function getAggregationOptions(rangeDays: number): AggregationOption[] {
  return [
    { value: "day", label: "Агрегация: день", disabled: false },
    { value: "week", label: "Агрегация: неделя", disabled: rangeDays <= 14 },
    { value: "month", label: "Агрегация: месяц", disabled: rangeDays <= 62 },
  ]
}

function isAggregationAvailable(aggregation: Aggregation, rangeDays: number) {
  return !getAggregationOptions(rangeDays).find((option) => option.value === aggregation)?.disabled
}

function buildAccrualDataFromDynamics(dynamics: DashboardSalesDynamicsV2 | null): AccrualChartPoint[] {
  return (dynamics?.series ?? []).map((item) => ({
    week: item.label,
    "Продажи": Math.round(parseAmount(item.sales)),
    "Выручка": Math.round(parseAmount(item.revenue)),
    "Расходы": Math.round(parseAmount(item.expenses)),
    "Себестоимость": Math.round(parseAmount(item.cost)),
    "Валовая прибыль": Math.round(parseAmount(item.gross_profit)),
    "Возвраты": Math.round(parseAmount(item.returns)),
  }))
}

function getExpenseColor(name: string) {
  const directEntry = expensesChartConfig[name as keyof typeof expensesChartConfig]
  if (directEntry) return directEntry.color

  const entry = Object.values(expensesChartConfig).find((item) => item.label === name)
  return entry?.color ?? "#8884d8"
}

function getExpenseDisplayName(name: string) {
  return expensesChartConfig[name as keyof typeof expensesChartConfig]?.label ?? name
}

function buildExpenseSlicesFromRows(rows: DashboardExpenseStructureRow[]): ExpenseSlice[] {
  const total = rows.reduce((sum, row) => sum + Math.max(0, parseAmount(row.current_rub)), 0)
  return rows
    .map((row) => {
      const value = Math.round(Math.max(0, parseAmount(row.current_rub)))
      return {
        name: row.label,
        value,
        share: total > 0 ? Math.round((value / total) * 100) : 0,
      }
    })
    .filter((item) => item.value > 0)
    .sort((a, b) => b.value - a.value)
}

function toneClass(status: string) {
  if (status === "ok") return "border-emerald-100 bg-emerald-50 text-emerald-700"
  if (status === "critical") return "border-rose-100 bg-rose-50 text-rose-700"
  return "border-amber-100 bg-amber-50 text-amber-700"
}

function StatusBadge({ status, children }: { status: string; children?: React.ReactNode }) {
  return (
    <span className={cn("inline-flex items-center justify-center rounded-full border px-2.5 py-1 text-center text-xs font-medium leading-tight", toneClass(status))}>
      {children ?? (status === "ok" ? "Норма" : status === "critical" ? "Критично" : "Внимание")}
    </span>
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

function KpiCard({ item }: { item: DashboardKpiV2Card }) {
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

function HeroCard({
  summary,
}: {
  summary: ReturnType<typeof useDashboardV2>["summary"]
}) {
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

function PriorityActions({ actions }: { actions: DashboardPriorityAction[] }) {
  const fallback = [
    "Разобрать падение выручки по SKU, остаткам, цене и рекламе",
    "Проверить товары с маржей ниже целевого порога",
    "Масштабировать товары с высокой маржей и низкими возвратами",
  ]
  const visibleActions = actions.length > 0 ? actions : fallback.map((title) => ({ title, description: "", severity: "warn", source_key: title }))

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

function AccrualsChart({
  data,
  aggregation,
  aggregationOptions,
  onAggregationChange,
}: {
  data: AccrualChartPoint[]
  aggregation: Aggregation
  aggregationOptions: AggregationOption[]
  onAggregationChange: (aggregation: Aggregation) => void
}) {
  const [activeSeries, setActiveSeries] = React.useState<Set<string>>(
    new Set(["Продажи", "Выручка", "Расходы", "Себестоимость", "Валовая прибыль", "Возвраты"])
  )

  return (
    <Card className="rounded-lg border-slate-200 bg-white shadow-sm dark:border-border dark:bg-card">
      <CardHeader className="gap-4 sm:flex-row sm:items-center sm:justify-between">
        <CardTitle>Динамика продаж</CardTitle>
        <Select value={aggregation} onValueChange={(value) => onAggregationChange(value as Aggregation)}>
          <SelectTrigger className="w-full sm:w-[170px]">
            <SelectValue placeholder="Агрегация" />
          </SelectTrigger>
          <SelectContent>
            {aggregationOptions.map((option) => (
              <SelectItem key={option.value} value={option.value} disabled={option.disabled}>
                {option.label}
              </SelectItem>
            ))}
          </SelectContent>
        </Select>
      </CardHeader>
      <CardContent className="h-[400px] w-full">
        {data.length === 0 ? (
          <div className="flex h-full items-center justify-center text-muted-foreground">
            <p>Нет данных для отображения. Подключите аккаунт Wildberries и синхронизируйте данные.</p>
          </div>
        ) : (
          <ChartContainer config={accrualsChartConfig} className="h-full w-full">
            <AreaChart data={data} margin={{ top: 10, right: 30, left: 30, bottom: 0 }}>
              <CartesianGrid strokeDasharray="3 3" vertical={false} stroke="hsl(var(--muted-foreground) / 0.2)" />
              <XAxis
                dataKey="week"
                tick={{ fill: "hsl(var(--muted-foreground))", fontSize: 12 }}
                axisLine={false}
                tickLine={false}
                interval={aggregation === "day" ? 0 : aggregation === "week" ? 0 : "preserveStartEnd"}
              />
              <YAxis
                tickFormatter={(value) => `${Math.round(Number(value) / 1000)}K`}
                tick={{ fill: "hsl(var(--muted-foreground))" }}
                axisLine={false}
                tickLine={false}
              />
              <RechartsTooltip
                content={
                  <ChartTooltipContent
                    indicator="line"
                    formatter={(value, name) => (
                      <div className="flex items-center gap-2">
                        <div
                          className="h-2.5 w-2.5 rounded-full"
                          style={{
                            backgroundColor:
                              accrualsChartConfig[name as keyof typeof accrualsChartConfig].color,
                          }}
                        />
                        <span className="text-muted-foreground">{name}:</span>
                        <span className="font-bold">{money(Number(value) || 0)}</span>
                      </div>
                    )}
                  />
                }
              />
              <Legend
                wrapperStyle={{ paddingTop: "20px", cursor: "pointer" }}
                onClick={(event) => {
                  const dataKey = String(event.dataKey || event.value || "")
                  if (!dataKey) return
                  setActiveSeries((previous) => {
                    const next = new Set(previous)
                    if (next.has(dataKey)) {
                      next.delete(dataKey)
                    } else {
                      next.add(dataKey)
                    }
                    return next
                  })
                }}
                formatter={(value: string, entry) => {
                  const dataKey = String(entry.dataKey || value)
                  const isActive = activeSeries.has(dataKey)
                  return (
                    <span
                      style={{
                        cursor: "pointer",
                        color: isActive ? "inherit" : "#999",
                        opacity: isActive ? 1 : 0.5,
                        userSelect: "none",
                      }}
                    >
                      {value}
                    </span>
                  )
                }}
              />
              <Area
                key="area-продажи"
                type={aggregation === "day" ? "linear" : "monotone"}
                dataKey="Продажи"
                stackId="1"
                stroke={accrualsChartConfig.Продажи.color}
                fill={accrualsChartConfig.Продажи.color}
                fillOpacity={activeSeries.has("Продажи") ? 0.6 : 0}
                strokeOpacity={activeSeries.has("Продажи") ? 1 : 0}
                hide={!activeSeries.has("Продажи")}
              />
              <Area
                key="area-выручка"
                type={aggregation === "day" ? "linear" : "monotone"}
                dataKey="Выручка"
                stackId="1"
                stroke={accrualsChartConfig.Выручка.color}
                fill={accrualsChartConfig.Выручка.color}
                fillOpacity={activeSeries.has("Выручка") ? 0.6 : 0}
                strokeOpacity={activeSeries.has("Выручка") ? 1 : 0}
                hide={!activeSeries.has("Выручка")}
              />
              <Area
                key="area-расходы"
                type={aggregation === "day" ? "linear" : "monotone"}
                dataKey="Расходы"
                stackId="1"
                stroke={accrualsChartConfig.Расходы.color}
                fill={accrualsChartConfig.Расходы.color}
                fillOpacity={activeSeries.has("Расходы") ? 0.6 : 0}
                strokeOpacity={activeSeries.has("Расходы") ? 1 : 0}
                hide={!activeSeries.has("Расходы")}
              />
              <Area
                key="area-себестоимость"
                type={aggregation === "day" ? "linear" : "monotone"}
                dataKey="Себестоимость"
                stackId="1"
                stroke={accrualsChartConfig.Себестоимость.color}
                fill={accrualsChartConfig.Себестоимость.color}
                fillOpacity={activeSeries.has("Себестоимость") ? 0.6 : 0}
                strokeOpacity={activeSeries.has("Себестоимость") ? 1 : 0}
                hide={!activeSeries.has("Себестоимость")}
              />
              <Area
                key="area-валовая-прибыль"
                type={aggregation === "day" ? "linear" : "monotone"}
                dataKey="Валовая прибыль"
                stackId="1"
                stroke={accrualsChartConfig["Валовая прибыль"].color}
                fill={accrualsChartConfig["Валовая прибыль"].color}
                fillOpacity={activeSeries.has("Валовая прибыль") ? 0.6 : 0}
                strokeOpacity={activeSeries.has("Валовая прибыль") ? 1 : 0}
                hide={!activeSeries.has("Валовая прибыль")}
              />
              <Area
                key="area-возвраты"
                type={aggregation === "day" ? "linear" : "monotone"}
                dataKey="Возвраты"
                stackId="1"
                stroke={accrualsChartConfig.Возвраты.color}
                fill={accrualsChartConfig.Возвраты.color}
                fillOpacity={activeSeries.has("Возвраты") ? 0.6 : 0}
                strokeOpacity={activeSeries.has("Возвраты") ? 1 : 0}
                hide={!activeSeries.has("Возвраты")}
              />
            </AreaChart>
          </ChartContainer>
        )}
      </CardContent>
    </Card>
  )
}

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

function ExpenseStructure({ rows }: { rows: DashboardExpenseStructureRow[] }) {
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

function TopLeaksTable({ items }: { items: DashboardTopLeaksItem[] }) {
  const visibleItems = React.useMemo(() => items.filter(isVisibleTopLeakItem), [items])

  return (
    <Card className="rounded-lg border-slate-200 bg-white shadow-sm dark:border-border dark:bg-card">
      <div className="p-6">
        <div className="flex items-center justify-between gap-4">
          <div>
            <h2 className="text-xl font-semibold">SKU, где теряются деньги</h2>
            <p className="mt-1 text-sm text-slate-500">Диагноз по товару и конкретная причина</p>
          </div>
          <StatusBadge status="warn">{visibleItems.length} товаров</StatusBadge>
        </div>
        <div className="mt-5 overflow-x-auto rounded-lg border border-slate-200 dark:border-border">
          <table className="w-full min-w-[760px] text-left text-sm">
            <thead className="bg-slate-50 text-xs uppercase text-slate-500 dark:bg-muted/40">
              <tr>
                <th className="px-4 py-3">Товар</th>
                <th className="px-4 py-3">Проблема</th>
                <th className="px-4 py-3">Прибыль</th>
                <th className="px-4 py-3">Маржа</th>
                <th className="px-4 py-3">Выручка</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-200 bg-white dark:divide-border dark:bg-card">
              {visibleItems.length > 0 ? visibleItems.map((item) => (
                <tr key={item.id}>
                  <td className="px-4 py-4 font-medium">{item.name}</td>
                  <td className="px-4 py-4"><StatusBadge status={item.status}>{item.reason}</StatusBadge></td>
                  <td className={cn("px-4 py-4 font-semibold", parseAmount(item.gross_profit) < 0 ? "text-rose-600" : "text-slate-900 dark:text-foreground")}>{money(parseAmount(item.gross_profit))}</td>
                  <td className="px-4 py-4">{formatNullablePercent(item.margin_pct)}</td>
                  <td className="px-4 py-4 text-slate-600 dark:text-muted-foreground">{money(parseAmount(item.revenue))}</td>
                </tr>
              )) : (
                <tr>
                  <td colSpan={5} className="px-4 py-8 text-center text-slate-500">Проблемные SKU за период не найдены.</td>
                </tr>
              )}
            </tbody>
          </table>
        </div>
      </div>
    </Card>
  )
}

function PeriodReview({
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

export default function DashboardPage() {
  const { toast } = useToast()
  const [date, setDate] = React.useState<DateRange | undefined>(() => ({
    from: new Date(new Date().setDate(new Date().getDate() - 30)),
    to: new Date(),
  }))
  const [draftDate, setDraftDate] = React.useState<DateRange | undefined>(date)
  const [calendarSelectionStep, setCalendarSelectionStep] = React.useState<CalendarSelectionStep>("start")
  const [isCalendarOpen, setIsCalendarOpen] = React.useState(false)
  const [selectedAccount, setSelectedAccount] = React.useState("all")
  const [selectedSegment, setSelectedSegment] = React.useState("all")
  const [aggregation, setAggregation] = React.useState<Aggregation>("day")
  const [accounts, setAccounts] = React.useState<WBAccount[]>([])
  const [dashboardSegmentation, setDashboardSegmentation] = React.useState<DashboardSegmentationMetadata | null>(null)
  const [salesDynamics, setSalesDynamics] = React.useState<DashboardSalesDynamicsV2 | null>(null)
  const [isLoading, setIsLoading] = React.useState(false)
  const [refreshKey, setRefreshKey] = React.useState(0)
  const rangeDays = React.useMemo(() => getRangeDays(date), [date])
  const aggregationOptions = React.useMemo(() => getAggregationOptions(rangeDays), [rangeDays])
  const effectiveAggregation = isAggregationAvailable(aggregation, rangeDays) ? aggregation : "day"

  React.useEffect(() => {
    if (!isAggregationAvailable(aggregation, rangeDays)) {
      setAggregation("day")
    }
  }, [aggregation, rangeDays])

  const canApplySegmentFilter = Boolean(dashboardSegmentation?.supports_global_segment_filter)
  const activeSegment = canApplySegmentFilter ? selectedSegment : "all"
  const dashboardV2 = useDashboardV2({
    date,
    selectedAccount,
    selectedModel: activeSegment,
    canApplySegmentFilter,
    refreshKey,
  })

  React.useEffect(() => {
    if (dashboardV2.summary?.segmentation) {
      setDashboardSegmentation(dashboardV2.summary.segmentation)
    }
  }, [dashboardV2.summary?.segmentation])

  React.useEffect(() => {
    if (!canApplySegmentFilter && selectedSegment !== "all") {
      setSelectedSegment("all")
    }
  }, [canApplySegmentFilter, selectedSegment])

  React.useEffect(() => {
    api.wb.getAccounts().then(setAccounts).catch(() => setAccounts([]))
  }, [])

  React.useEffect(() => {
    if (!date?.from || !date.to) return

    const loadData = async () => {
      setIsLoading(true)
      const dateFrom = format(date.from!, "yyyy-MM-dd")
      const dateTo = format(date.to!, "yyyy-MM-dd")
      const accountId = selectedAccount !== "all" ? Number(selectedAccount) : undefined
      const deliveryType = activeSegment !== "all" ? activeSegment : undefined

      try {
        const salesDynamicsResult = await api.dashboard.getSalesDynamics({
          period: { from: dateFrom, to: dateTo },
          account_id: accountId,
          delivery_type: deliveryType,
          bucket: effectiveAggregation,
        })
        setSalesDynamics(salesDynamicsResult)
      } catch (error: any) {
        toast({
          title: "Ошибка загрузки дашборда",
          description: error.message || "Не удалось загрузить данные",
          variant: "destructive",
        })
      } finally {
        setIsLoading(false)
      }
    }

    loadData()
  }, [activeSegment, date, effectiveAggregation, selectedAccount, refreshKey, toast])

  const accrualData = React.useMemo(() => buildAccrualDataFromDynamics(salesDynamics), [salesDynamics])

  const handleRefresh = () => {
    setRefreshKey((current) => current + 1)
  }

  const calendarPresets = React.useMemo(() => getCurrentPeriodPresets(), [])

  const handleCalendarOpenChange = React.useCallback((open: boolean) => {
    setIsCalendarOpen(open)
    if (open) {
      setDraftDate(date)
      setCalendarSelectionStep("start")
    }
  }, [date])

  const handleCalendarDayClick = React.useCallback((day: Date) => {
    if (calendarSelectionStep === "start" || !draftDate?.from || draftDate.to) {
      setDraftDate({ from: day, to: undefined })
      setCalendarSelectionStep("end")
      return
    }

    const nextRange = differenceInCalendarDays(day, draftDate.from) < 0
      ? { from: day, to: draftDate.from }
      : { from: draftDate.from, to: day }

    setDraftDate(nextRange)
    setDate(nextRange)
    setCalendarSelectionStep("start")
    setIsCalendarOpen(false)
  }, [calendarSelectionStep, draftDate])

  const handlePresetClick = React.useCallback((preset: DatePreset) => {
    const nextRange = preset.getRange()
    setDraftDate(nextRange)
    setDate(nextRange)
    setCalendarSelectionStep("start")
    setIsCalendarOpen(false)
  }, [])

  const segmentOptions = dashboardSegmentation?.available_segments ?? []
  const isBusy = isLoading || dashboardV2.isLoading

  return (
    <div className="space-y-5">
      <section className="rounded-lg border border-slate-200 bg-white p-4 shadow-sm dark:border-border dark:bg-card">
        <div className="flex flex-col justify-between gap-4 xl:flex-row xl:items-center">
          <div>
            <h1 className="text-2xl font-semibold tracking-tight sm:text-3xl">Состояние бизнеса на WB</h1>
            <p className="mt-1 text-sm text-slate-500">
              {formatPeriod(date)} · сравнение с прошлым периодом
            </p>
          </div>
          <div className="flex flex-wrap items-center gap-2">
            <Popover open={isCalendarOpen} onOpenChange={handleCalendarOpenChange}>
              <PopoverTrigger asChild>
                <Button variant="outline" className="justify-start gap-2">
                  <CalendarIcon className="h-4 w-4" />
                  {formatPeriod(date)}
                </Button>
              </PopoverTrigger>
              <PopoverContent className="w-auto p-0" align="start">
                <div className="flex flex-col md:flex-row">
                  <div className="border-b p-3 md:w-44 md:border-b-0 md:border-r">
                    <div className="px-2 pb-2 text-xs font-medium uppercase tracking-wide text-muted-foreground">
                      Быстрый период
                    </div>
                    <div className="grid gap-1 sm:grid-cols-2 md:grid-cols-1">
                      {calendarPresets.map((preset) => (
                        <Button
                          key={preset.key}
                          type="button"
                          variant="ghost"
                          size="sm"
                          className="justify-start"
                          onClick={() => handlePresetClick(preset)}
                        >
                          {preset.label}
                        </Button>
                      ))}
                    </div>
                  </div>
                  <div>
                    <div className="border-b px-4 py-3 text-sm text-muted-foreground">
                      {calendarSelectionStep === "start"
                        ? "Выберите начало периода"
                        : "Выберите конец периода"}
                    </div>
                    <Calendar
                      initialFocus
                      mode="range"
                      defaultMonth={draftDate?.from ?? date?.from}
                      selected={draftDate}
                      onDayClick={handleCalendarDayClick}
                      numberOfMonths={2}
                    />
                  </div>
                </div>
              </PopoverContent>
            </Popover>

            {accounts.length > 1 ? (
              <Select value={selectedAccount} onValueChange={setSelectedAccount}>
                <SelectTrigger className="w-[180px]">
                  <SelectValue placeholder="Аккаунт" />
                </SelectTrigger>
                <SelectContent>
                  <SelectItem value="all">Все аккаунты</SelectItem>
                  {accounts.map((account) => (
                    <SelectItem key={account.id} value={String(account.id)}>
                      {account.seller_id || `Аккаунт ${account.id}`}
                    </SelectItem>
                  ))}
                </SelectContent>
              </Select>
            ) : null}

            {canApplySegmentFilter && segmentOptions.length > 0 ? (
              <Select value={selectedSegment} onValueChange={setSelectedSegment}>
                <SelectTrigger className="w-[180px]">
                  <SelectValue placeholder="Сегмент" />
                </SelectTrigger>
                <SelectContent>
                  <SelectItem value="all">Все сегменты</SelectItem>
                  {segmentOptions.map((segment) => (
                    <SelectItem key={segment.code} value={segment.code}>{segment.label}</SelectItem>
                  ))}
                </SelectContent>
              </Select>
            ) : null}

            <Button onClick={handleRefresh} disabled={isBusy} className="gap-2">
              <RefreshCw className={cn("h-4 w-4", isBusy && "animate-spin")} />
              Обновить
            </Button>
          </div>
        </div>
      </section>

      {dashboardV2.error ? (
        <div className="rounded-lg border border-amber-200 bg-amber-50 px-4 py-3 text-sm text-amber-800">
          {dashboardV2.error}
        </div>
      ) : null}

      <section className="grid gap-4 xl:grid-cols-[1.4fr_0.9fr]">
        <HeroCard summary={dashboardV2.summary} />
        <PriorityActions actions={dashboardV2.summary?.priority_actions ?? []} />
      </section>

      {dashboardV2.summary ? (
        <section className="grid gap-4 md:grid-cols-2 xl:grid-cols-4">
          {dashboardV2.summary.cards.slice(0, 4).map((item) => (
            <KpiCard key={item.key} item={item} />
          ))}
        </section>
      ) : null}

      <AccrualsChart
        data={accrualData}
        aggregation={effectiveAggregation}
        aggregationOptions={aggregationOptions}
        onAggregationChange={setAggregation}
      />

      {dashboardV2.summary ? (
        <PeriodReview
          improved={dashboardV2.summary.what_changed.improved}
          worsened={dashboardV2.summary.what_changed.worsened}
          topLeaks={dashboardV2.topLeaks?.items ?? []}
        />
      ) : null}

      {dashboardV2.waterfall ? (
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
              <StatusBadge status={parseAmount(dashboardV2.waterfall.delta_profit_total) < 0 ? "critical" : "ok"}>
                {parseAmount(dashboardV2.waterfall.delta_profit_total) < 0 ? "прибыль ниже" : "прибыль выше"} на{" "}
                {formatMoney(dashboardV2.waterfall.delta_profit_total, { signed: true })}
              </StatusBadge>
            </div>
            <WaterfallSummary factors={dashboardV2.waterfall.factors} />
          </div>
        </Card>
      ) : null}

      <ExpenseStructure rows={dashboardV2.expenseStructure?.rows ?? []} />
      <TopLeaksTable items={dashboardV2.topLeaks?.items ?? []} />
    </div>
  )
}
