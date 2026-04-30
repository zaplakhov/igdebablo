import { Card, CardHeader, CardTitle } from '@/components/ui/card'
import { StatusBadge } from '@/components/dashboard/status-badge'
import { NarrativeSummary } from '@/components/dashboard/narrative-summary'
import { formatDashboardCurrency, formatDashboardDelta, formatDashboardPercent } from '@/lib/dashboard-formatters'
import type { DashboardHeroSummary as DashboardHeroSummaryData } from '@/types/api-contract'

interface DashboardHeroSummaryProps {
  summary: DashboardHeroSummaryData
}

export function DashboardHeroSummary({ summary }: DashboardHeroSummaryProps) {
  return (
    <div className="grid gap-4 lg:grid-cols-[minmax(0,2fr)_minmax(0,1fr)]">
      <Card>
        <CardHeader className="space-y-4">
          <div className="flex items-start justify-between gap-3">
            <div>
              <div className="text-sm text-muted-foreground">Валовая прибыль</div>
              <CardTitle className="mt-2 text-3xl leading-tight sm:text-4xl">
                {formatDashboardCurrency(summary.gross_profit)}
              </CardTitle>
            </div>
            <StatusBadge status={summary.status} />
          </div>
          <div className="grid gap-3 sm:grid-cols-3">
            <div>
              <div className="text-xs text-muted-foreground">Маржа</div>
              <div className="mt-1 text-lg font-semibold">{formatDashboardPercent(summary.margin_pct)}</div>
            </div>
            <div>
              <div className="text-xs text-muted-foreground">ROI</div>
              <div className="mt-1 text-lg font-semibold">{formatDashboardPercent(summary.roi_pct)}</div>
            </div>
            <div>
              <div className="text-xs text-muted-foreground">Изменение прибыли</div>
              <div className="mt-1 text-lg font-semibold">{formatDashboardDelta(summary.delta_abs, formatDashboardCurrency)}</div>
              <div className="text-xs text-muted-foreground">{formatDashboardDelta(summary.delta_pct, formatDashboardPercent)}</div>
            </div>
          </div>
        </CardHeader>
      </Card>
      <NarrativeSummary summary={summary.summary} />
    </div>
  )
}
