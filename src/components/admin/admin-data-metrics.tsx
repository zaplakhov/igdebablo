"use client"

import type { AdminDashboardResponse } from "@/lib/api"
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card"

interface AdminDataMetricsProps {
  summary: AdminDashboardResponse | null
  isLoading: boolean
  error: string | null
  t: (key: string) => string
}

export function AdminDataMetrics({ summary, isLoading, error, t }: AdminDataMetricsProps) {
  const metrics = summary ? [
    { label: t("admin.pendingTasks"), value: summary.sync_metrics.pending_tasks },
    { label: t("admin.failedTasks"), value: summary.sync_metrics.failed_tasks },
    { label: t("admin.completedToday"), value: summary.sync_metrics.completed_today },
    { label: t("admin.connectedWbUsers"), value: summary.sync_metrics.connected_wb_users },
    { label: t("admin.onboardingPendingUsers"), value: summary.user_metrics.onboarding_pending_users },
    { label: t("dashboard.sales"), value: summary.data_metrics.sales_rows_total },
    { label: t("dashboard.orders"), value: summary.data_metrics.orders_rows_total },
  ] : []

  return (
    <Card className="border-border/70 bg-card/80">
      <CardHeader>
        <CardTitle>{t("admin.applicationLoad")}</CardTitle>
        <CardDescription>{t("admin.applicationLoadDescription")}</CardDescription>
      </CardHeader>
      <CardContent>
        {isLoading ? <div className="h-28 animate-pulse rounded-lg bg-muted/40" /> : null}
        {!isLoading && error ? <div className="rounded-lg border border-dashed p-4 text-sm text-muted-foreground">{t("admin.summaryUnavailableDescription")}</div> : null}
        {!isLoading && !error && summary ? (
          <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
            {metrics.map((metric) => (
              <div key={metric.label} className="rounded-lg border border-border/70 p-4">
                <div className="text-sm text-muted-foreground">{metric.label}</div>
                <div className="mt-2 text-2xl font-semibold tracking-tight">{metric.value.toLocaleString()}</div>
              </div>
            ))}
          </div>
        ) : null}
      </CardContent>
    </Card>
  )
}
