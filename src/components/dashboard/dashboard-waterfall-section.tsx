import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'
import { formatDashboardCurrency } from '@/lib/dashboard-formatters'
import type { DashboardProfitWaterfallV2 } from '@/types/api-contract'

interface DashboardWaterfallSectionProps {
  data: DashboardProfitWaterfallV2
}

export function DashboardWaterfallSection({ data }: DashboardWaterfallSectionProps) {
  return (
    <Card>
      <CardHeader>
        <CardTitle>Почему изменилась прибыль</CardTitle>
      </CardHeader>
      <CardContent className="space-y-3">
        <div className="text-sm text-muted-foreground">
          Δ прибыли: <span className="font-semibold text-foreground">{formatDashboardCurrency(data.delta_profit_total)}</span>
        </div>
        <div className="grid gap-2 sm:grid-cols-2 xl:grid-cols-3">
          {data.factors.map((factor) => {
            const value = Number(factor.impact)
            const tone = value > 0 ? 'text-emerald-600' : value < 0 ? 'text-rose-600' : 'text-muted-foreground'
            const prefix = value > 0 ? '+' : ''
            return (
              <div key={factor.key} className="rounded-md border p-3">
                <div className="text-xs text-muted-foreground">{factor.label}</div>
                <div className={`mt-1 text-sm font-semibold ${tone}`}>
                  {prefix}{formatDashboardCurrency(factor.impact)}
                </div>
              </div>
            )
          })}
        </div>
        {!data.balance_check.is_balanced ? (
          <div className="rounded-md border border-amber-200 bg-amber-50 px-3 py-2 text-xs text-amber-800">
            Обнаружен residual: {formatDashboardCurrency(data.balance_check.residual)}. Проверьте качество исходных данных.
          </div>
        ) : null}
      </CardContent>
    </Card>
  )
}
