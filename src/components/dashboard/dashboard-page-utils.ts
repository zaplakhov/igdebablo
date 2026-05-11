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
import type { DateRange } from "react-day-picker"

import type {
  DashboardChangeItem,
  DashboardExpenseStructureRow,
  DashboardKpiV2Card,
  DashboardSalesDynamicsV2,
  DashboardTopLeaksItem,
} from "@/types/api-contract"

export type Aggregation = "day" | "week" | "month"

export type AggregationOption = {
  value: Aggregation
  label: string
  disabled: boolean
}

export type CalendarSelectionStep = "start" | "end"

export type DatePreset = {
  key: string
  label: string
  getRange: () => DateRange
}

export type AccrualChartPoint = {
  week: string
  "Продажи": number
  "Выручка": number
  "Расходы": number
  "Себестоимость": number
  "Валовая прибыль": number
  "Возвраты": number
}

export type ExpenseSlice = {
  name: string
  value: number
  share: number
}

export const money = (value: number) =>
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

export const parseAmount = (value: string | number | null | undefined) => {
  if (typeof value === "number") return Number.isFinite(value) ? value : 0
  if (!value) return 0
  const normalized = String(value).replace(/\s/g, "").replace(",", ".")
  const parsed = Number(normalized)
  return Number.isFinite(parsed) ? parsed : 0
}

const invalidSkuKeys = new Set(["", "none", "null", "unknown", "nan", "0", "unknown-sku"])

export function isVisibleTopLeakItem(item: DashboardTopLeaksItem) {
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

export function formatPercent(value: string | number | null | undefined, options: { signed?: boolean } = {}) {
  const amount = parseAmount(value)
  const formatter = options.signed ? signedNumberFormatter : numberFormatter
  return `${formatter.format(amount)}%`
}

export function formatPercentPoints(value: string | number | null | undefined) {
  return `${signedNumberFormatter.format(parseAmount(value))} п.п.`
}

export function formatMoney(value: string | number | null | undefined, options: { signed?: boolean } = {}) {
  const amount = parseAmount(value)
  if (!options.signed) return money(amount)
  return `${amount > 0 ? "+" : amount < 0 ? "-" : ""}${money(Math.abs(amount))}`
}

export function formatKpiCurrent(item: DashboardKpiV2Card) {
  if (isPercentMetric(item.key, item.label)) return formatPercent(item.current)
  return formatMoney(item.current)
}

export function formatKpiDeltaAbs(item: DashboardKpiV2Card) {
  if (isPercentMetric(item.key, item.label)) return formatPercentPoints(item.delta_abs)
  return formatMoney(item.delta_abs, { signed: true })
}

export function formatChangeDelta(item: DashboardChangeItem) {
  if (isPercentMetric(item.key, item.label)) return formatPercentPoints(item.value)
  return formatMoney(item.value, { signed: true })
}

export function formatNullablePercent(value: string | null | undefined, options: { signed?: boolean } = {}) {
  if (value === null || value === undefined) return "—"
  return formatPercent(value, options)
}

export const accrualsChartConfig = {
  Продажи: { color: "#3b82f6" },
  Выручка: { color: "#8b5cf6" },
  Расходы: { color: "#ec4899" },
  Себестоимость: { color: "#f9a8d4" },
  "Валовая прибыль": { color: "#10b981" },
  Возвраты: { color: "#f59e0b" },
}

export const expensesChartConfig = {
  Комиссии: { label: "Комиссия", color: "#0f766e" },
  Логистика: { label: "Логистика", color: "#be185d" },
  Себестоимость: { label: "Себестоимость", color: "#a855f7" },
  Реклама: { label: "Реклама", color: "#84cc16" },
  Эквайринг: { label: "Эквайринг", color: "#06b6d4" },
  Хранение: { label: "Хранение", color: "#facc15" },
  Штрафы: { label: "Штрафы", color: "#ef4444" },
}

export function formatPeriod(date: DateRange | undefined) {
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

export function getCurrentPeriodPresets(): DatePreset[] {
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

export function getRangeDays(date: DateRange | undefined) {
  if (!date?.from || !date.to) return 0
  return Math.max(1, differenceInCalendarDays(date.to, date.from) + 1)
}

export function getAggregationOptions(rangeDays: number): AggregationOption[] {
  return [
    { value: "day", label: "Агрегация: день", disabled: false },
    { value: "week", label: "Агрегация: неделя", disabled: rangeDays <= 14 },
    { value: "month", label: "Агрегация: месяц", disabled: rangeDays <= 62 },
  ]
}

export function isAggregationAvailable(aggregation: Aggregation, rangeDays: number) {
  return !getAggregationOptions(rangeDays).find((option) => option.value === aggregation)?.disabled
}

export function buildAccrualDataFromDynamics(dynamics: DashboardSalesDynamicsV2 | null): AccrualChartPoint[] {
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

export function getExpenseColor(name: string) {
  const directEntry = expensesChartConfig[name as keyof typeof expensesChartConfig]
  if (directEntry) return directEntry.color

  const entry = Object.values(expensesChartConfig).find((item) => item.label === name)
  return entry?.color ?? "#8884d8"
}

export function getExpenseDisplayName(name: string) {
  return expensesChartConfig[name as keyof typeof expensesChartConfig]?.label ?? name
}

export function buildExpenseSlicesFromRows(rows: DashboardExpenseStructureRow[]): ExpenseSlice[] {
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

export function toneClass(status: string) {
  if (status === "ok") return "border-emerald-100 bg-emerald-50 text-emerald-700"
  if (status === "critical") return "border-rose-100 bg-rose-50 text-rose-700"
  return "border-amber-100 bg-amber-50 text-amber-700"
}
