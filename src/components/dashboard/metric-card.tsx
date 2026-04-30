import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'
import { DeltaBadge } from '@/components/dashboard/delta-badge'
import { StatusBadge } from '@/components/dashboard/status-badge'
import type { DashboardKpiV2Card } from '@/types/api-contract'

interface MetricCardProps {
  card: DashboardKpiV2Card
  formattedValue: string
  formattedDelta: string
  formattedDeltaPct: string
}

export function MetricCard({ card, formattedValue, formattedDelta, formattedDeltaPct }: MetricCardProps) {
  return (
    <Card>
      <CardHeader className="space-y-3 pb-3">
        <div className="flex items-start justify-between gap-3">
          <CardTitle className="text-sm font-medium text-muted-foreground">{card.label}</CardTitle>
          <StatusBadge status={card.status} />
        </div>
        <div className="text-2xl font-bold leading-none">{formattedValue}</div>
      </CardHeader>
      <CardContent className="space-y-1">
        <DeltaBadge meaning={card.meaning}>{formattedDelta}</DeltaBadge>
        <div className="text-xs text-muted-foreground">{formattedDeltaPct}</div>
      </CardContent>
    </Card>
  )
}
