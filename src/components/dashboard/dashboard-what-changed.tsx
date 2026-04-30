import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'
import { DeltaBadge } from '@/components/dashboard/delta-badge'
import { StatusBadge } from '@/components/dashboard/status-badge'
import { formatDashboardCurrency, formatDashboardDelta, formatDashboardPercent, getMeaningLabel } from '@/lib/dashboard-formatters'
import type { DashboardPriorityAction, DashboardWhatChanged as DashboardWhatChangedData } from '@/types/api-contract'

interface DashboardWhatChangedProps {
  whatChanged: DashboardWhatChangedData
  priorityActions: DashboardPriorityAction[]
}

function ChangeList({ title, items }: { title: string; items: DashboardWhatChangedData['improved'] }) {
  return (
    <Card>
      <CardHeader className="pb-3">
        <CardTitle className="text-base">{title}</CardTitle>
      </CardHeader>
      <CardContent className="space-y-3">
        {items.length === 0 ? (
          <div className="text-sm text-muted-foreground">Нет выраженных изменений.</div>
        ) : (
          items.map((item) => (
            <div key={item.key} className="space-y-1">
              <div className="text-sm font-medium">{item.label}</div>
              <DeltaBadge meaning={item.meaning}>{formatDashboardDelta(item.value, formatDashboardCurrency)}</DeltaBadge>
              <div className="text-xs text-muted-foreground">
                {getMeaningLabel(item.meaning)} · {formatDashboardDelta(item.pct, formatDashboardPercent)}
              </div>
            </div>
          ))
        )}
      </CardContent>
    </Card>
  )
}

export function DashboardWhatChanged({ whatChanged, priorityActions }: DashboardWhatChangedProps) {
  return (
    <div className="grid gap-4 xl:grid-cols-[minmax(0,2fr)_minmax(0,1fr)]">
      <div className="grid gap-4 md:grid-cols-2">
        <ChangeList title="Что улучшилось" items={whatChanged.improved} />
        <ChangeList title="Что ухудшилось" items={whatChanged.worsened} />
      </div>
      <Card>
        <CardHeader className="pb-3">
          <CardTitle className="text-base">Что делать в первую очередь</CardTitle>
        </CardHeader>
        <CardContent className="space-y-3">
          {priorityActions.map((action) => (
            <div key={`${action.source_key}-${action.title}`} className="space-y-2 rounded-lg border p-3">
              <div className="flex items-start justify-between gap-3">
                <div className="text-sm font-medium">{action.title}</div>
                <StatusBadge status={action.severity} />
              </div>
              <div className="text-xs text-muted-foreground">{action.description}</div>
            </div>
          ))}
        </CardContent>
      </Card>
    </div>
  )
}
