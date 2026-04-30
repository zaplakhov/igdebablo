import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'
import { StatusBadge } from '@/components/dashboard/status-badge'
import { formatDashboardCurrency, formatDashboardPercent } from '@/lib/dashboard-formatters'
import type { DashboardTopLeaksV2 } from '@/types/api-contract'

interface DashboardTopLeaksSectionProps {
  data: DashboardTopLeaksV2
}

export function DashboardTopLeaksSection({ data }: DashboardTopLeaksSectionProps) {
  return (
    <Card>
      <CardHeader>
        <CardTitle>Топ утечек</CardTitle>
      </CardHeader>
      <CardContent className="space-y-3">
        {data.items.length === 0 ? (
          <div className="text-sm text-muted-foreground">Недостаточно данных для построения утечек.</div>
        ) : (
          data.items.map((item) => (
            <div key={item.id} className="rounded-md border p-3">
              <div className="flex items-start justify-between gap-3">
                <div>
                  <div className="text-sm font-medium">{item.name}</div>
                  <div className="text-xs text-muted-foreground">{item.reason}</div>
                </div>
                <StatusBadge status={item.status} />
              </div>
              <div className="mt-2 grid grid-cols-2 gap-2 text-xs">
                <div>Выручка: <span className="font-medium text-foreground">{formatDashboardCurrency(item.revenue)}</span></div>
                <div>Прибыль: <span className="font-medium text-foreground">{formatDashboardCurrency(item.gross_profit)}</span></div>
                <div>Маржа: <span className="font-medium text-foreground">{formatDashboardPercent(item.margin_pct)}</span></div>
                <div>DRR: <span className="font-medium text-foreground">{formatDashboardPercent(item.drr_pct)}</span></div>
                <div>Логистика: <span className="font-medium text-foreground">{formatDashboardPercent(item.logistics_pct)}</span></div>
                <div>Возвраты: <span className="font-medium text-foreground">{formatDashboardPercent(item.returns_pct)}</span></div>
              </div>
            </div>
          ))
        )}
      </CardContent>
    </Card>
  )
}
