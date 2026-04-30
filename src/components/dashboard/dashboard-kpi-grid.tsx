import { MetricCard } from '@/components/dashboard/metric-card'
import { formatDashboardCurrency, formatDashboardDelta, formatDashboardPercent } from '@/lib/dashboard-formatters'
import type { DashboardKpiV2Card } from '@/types/api-contract'

interface DashboardKpiGridProps {
  cards: DashboardKpiV2Card[]
}

function getCardFormatter(key: DashboardKpiV2Card['key']) {
  return key === 'gross_profit' ? formatDashboardCurrency : formatDashboardPercent
}

export function DashboardKpiGrid({ cards }: DashboardKpiGridProps) {
  return (
    <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-3">
      {cards.map((card) => {
        const formatter = getCardFormatter(card.key)

        return (
          <MetricCard
            key={card.key}
            card={card}
            formattedValue={formatter(card.current)}
            formattedDelta={formatDashboardDelta(card.delta_abs, formatter)}
            formattedDeltaPct={formatDashboardDelta(card.delta_pct, formatDashboardPercent)}
          />
        )
      })}
    </div>
  )
}
