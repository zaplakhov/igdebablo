import type { DashboardDeltaMeaning, DashboardMetricStatus } from '@/types/api-contract'

export function formatDashboardCurrency(value: string | null | undefined): string {
  if (value === null || value === undefined) return '—'
  const numericValue = Number(value)
  if (Number.isNaN(numericValue)) return '—'
  return `${numericValue.toLocaleString('ru-RU', { maximumFractionDigits: 2 })} ₽`
}

export function formatDashboardPercent(value: string | null | undefined): string {
  if (value === null || value === undefined) return '—'
  const numericValue = Number(value)
  if (Number.isNaN(numericValue)) return '—'
  return `${numericValue.toLocaleString('ru-RU', { maximumFractionDigits: 2 })}%`
}

export function formatDashboardDelta(value: string | null | undefined, formatter: (value: string | null | undefined) => string): string {
  if (value === null || value === undefined) return '—'
  const numericValue = Number(value)
  if (Number.isNaN(numericValue)) return '—'
  const prefix = numericValue > 0 ? '+' : ''
  return `${prefix}${formatter(value)}`
}

export function getStatusLabel(status: DashboardMetricStatus): string {
  if (status === 'critical') return 'Критично'
  if (status === 'warn') return 'Внимание'
  return 'Норма'
}

export function getMeaningLabel(meaning: DashboardDeltaMeaning): string {
  if (meaning === 'improved') return 'Улучшилось'
  if (meaning === 'worsened') return 'Ухудшилось'
  return 'Без изменений'
}
