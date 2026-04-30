import { Badge } from '@/components/ui/badge'
import { cn } from '@/lib/utils'
import { getStatusLabel } from '@/lib/dashboard-formatters'
import type { DashboardMetricStatus } from '@/types/api-contract'

interface StatusBadgeProps {
  status: DashboardMetricStatus
}

export function StatusBadge({ status }: StatusBadgeProps) {
  return (
    <Badge
      variant="outline"
      className={cn(
        'border-transparent',
        status === 'ok' && 'bg-emerald-50 text-emerald-700',
        status === 'warn' && 'bg-amber-50 text-amber-700',
        status === 'critical' && 'bg-rose-50 text-rose-700'
      )}
    >
      {getStatusLabel(status)}
    </Badge>
  )
}
