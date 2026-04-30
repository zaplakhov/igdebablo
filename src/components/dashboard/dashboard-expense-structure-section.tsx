import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'
import { StatusBadge } from '@/components/dashboard/status-badge'
import { formatDashboardCurrency, formatDashboardDelta, formatDashboardPercent } from '@/lib/dashboard-formatters'
import type { DashboardExpenseStructureV2 } from '@/types/api-contract'

interface DashboardExpenseStructureSectionProps {
  data: DashboardExpenseStructureV2
}

export function DashboardExpenseStructureSection({ data }: DashboardExpenseStructureSectionProps) {
  return (
    <Card>
      <CardHeader>
        <CardTitle>Структура расходов 2.0</CardTitle>
      </CardHeader>
      <CardContent className="space-y-3">
        <div className="grid gap-2 sm:grid-cols-3">
          <div className="rounded-md border p-3">
            <div className="text-xs text-muted-foreground">Текущий период</div>
            <div className="mt-1 text-sm font-semibold">{formatDashboardCurrency(data.totals.expenses_current)}</div>
          </div>
          <div className="rounded-md border p-3">
            <div className="text-xs text-muted-foreground">Прошлый период</div>
            <div className="mt-1 text-sm font-semibold">{formatDashboardCurrency(data.totals.expenses_previous)}</div>
          </div>
          <div className="rounded-md border p-3">
            <div className="text-xs text-muted-foreground">Дельта</div>
            <div className="mt-1 text-sm font-semibold">{formatDashboardDelta(data.totals.expenses_delta, formatDashboardCurrency)}</div>
          </div>
        </div>

        <div className="space-y-2">
          {data.rows.map((row) => (
            <div key={row.key} className="rounded-md border p-3">
              <div className="flex items-start justify-between gap-2">
                <div>
                  <div className="text-sm font-medium">{row.label}</div>
                  <div className="text-xs text-muted-foreground">
                    {formatDashboardPercent(row.current_pct_revenue)} · Δ {formatDashboardDelta(row.delta_pct_points, formatDashboardPercent)}
                  </div>
                </div>
                <StatusBadge status={row.status} />
              </div>
              <div className="mt-2 text-sm">
                {formatDashboardCurrency(row.current_rub)}
              </div>
              <div className="text-xs text-muted-foreground">
                к прошлому периоду: {formatDashboardDelta(row.delta_rub, formatDashboardCurrency)}
              </div>
            </div>
          ))}
        </div>

        {!data.totals.matches_kpi_expenses ? (
          <div className="rounded-md border border-amber-200 bg-amber-50 px-3 py-2 text-xs text-amber-800">
            Итого структуры расходов не совпадает с KPI «Расходы». Проверьте данные.
          </div>
        ) : null}
      </CardContent>
    </Card>
  )
}
