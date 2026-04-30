import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'
import { formatDashboardCurrency, formatDashboardPercent } from '@/lib/dashboard-formatters'
import type { DashboardAdsMiniPnlV2 } from '@/types/api-contract'

interface DashboardAdsMiniPnlSectionProps {
  data: DashboardAdsMiniPnlV2
}

export function DashboardAdsMiniPnlSection({ data }: DashboardAdsMiniPnlSectionProps) {
  return (
    <Card>
      <CardHeader>
        <CardTitle>Рекламный mini-PnL</CardTitle>
      </CardHeader>
      <CardContent className="space-y-3">
        <div className="text-xs text-muted-foreground">Источник: WBAdvertStats</div>
        {!data.has_data ? (
          <div className="rounded-md border border-amber-200 bg-amber-50 px-3 py-2 text-xs text-amber-800">
            Нет данных WBAdvertStats за выбранный период. Проверьте подключение источника и синхронизацию рекламы.
          </div>
        ) : null}
        <div className="grid gap-2 sm:grid-cols-2 xl:grid-cols-4">
          <div className="rounded-md border p-3">
            <div className="text-xs text-muted-foreground">Ad Spend</div>
            <div className="mt-1 text-sm font-semibold">{formatDashboardCurrency(data.totals.ad_spend)}</div>
          </div>
          <div className="rounded-md border p-3">
            <div className="text-xs text-muted-foreground">DRR</div>
            <div className="mt-1 text-sm font-semibold">{formatDashboardPercent(data.totals.drr_pct)}</div>
          </div>
          <div className="rounded-md border p-3">
            <div className="text-xs text-muted-foreground">ROAS</div>
            <div className="mt-1 text-sm font-semibold">{data.totals.roas ? Number(data.totals.roas).toLocaleString('ru-RU', { maximumFractionDigits: 2 }) : '—'}</div>
          </div>
          <div className="rounded-md border p-3">
            <div className="text-xs text-muted-foreground">Вклад в прибыль</div>
            <div className="mt-1 text-sm font-semibold">{formatDashboardCurrency(data.totals.profit_contribution)}</div>
          </div>
        </div>

        <div className="space-y-2">
          {data.series.slice(0, 4).map((seriesItem) => (
            <div key={seriesItem.bucket_start} className="rounded-md border p-3 text-xs">
              <div className="font-medium">{seriesItem.bucket_start}</div>
              <div className="mt-1 grid grid-cols-3 gap-2 text-muted-foreground">
                <div>Spend: {formatDashboardCurrency(seriesItem.ad_spend)}</div>
                <div>Revenue: {formatDashboardCurrency(seriesItem.revenue)}</div>
                <div>Profit: {formatDashboardCurrency(seriesItem.gross_profit)}</div>
              </div>
            </div>
          ))}
        </div>
      </CardContent>
    </Card>
  )
}
