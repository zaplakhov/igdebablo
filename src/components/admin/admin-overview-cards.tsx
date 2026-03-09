"use client"

import { Activity, Database, ShieldAlert, Users, Waves } from "lucide-react"

import type { AdminDashboardResponse } from "@/lib/api"
import { Badge } from "@/components/ui/badge"
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card"
import { cn } from "@/lib/utils"

interface AdminOverviewCardsProps {
  summary: AdminDashboardResponse | null
  isLoading: boolean
  error: string | null
  t: (key: string) => string
}

const statusStyles = {
  healthy: "border-emerald-500/30 bg-emerald-500/10 text-emerald-700",
  warning: "border-amber-500/30 bg-amber-500/10 text-amber-700",
  critical: "border-red-500/30 bg-red-500/10 text-red-700",
  unknown: "border-slate-400/30 bg-slate-500/10 text-slate-700",
} as const

function formatValue(value: number | string) {
  return typeof value === "number" ? value.toLocaleString() : value
}

export function AdminOverviewCards({ summary, isLoading, error, t }: AdminOverviewCardsProps) {
  if (isLoading) {
    return <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-6">{Array.from({ length: 6 }).map((_, index) => <Card key={index} className="h-32 animate-pulse bg-muted/40" />)}</div>
  }

  if (!summary || error) {
    return (
      <Card className="border-dashed">
        <CardHeader>
          <CardTitle>{t("admin.summaryUnavailable")}</CardTitle>
        </CardHeader>
        <CardContent className="text-sm text-muted-foreground">{t("admin.summaryUnavailableDescription")}</CardContent>
      </Card>
    )
  }

  const cards = [
    { icon: Users, label: t("admin.totalUsers"), value: summary.user_metrics.total_users },
    { icon: ShieldAlert, label: t("admin.blockedUsers"), value: summary.user_metrics.blocked_users },
    { icon: Waves, label: t("admin.connectedWbAccounts"), value: summary.data_metrics.wb_accounts_active },
    { icon: Activity, label: t("admin.runningTasks"), value: summary.sync_metrics.running_tasks },
    { icon: Database, label: t("admin.databaseSize"), value: summary.data_metrics.database_size_human },
    { icon: ShieldAlert, label: t("admin.degradedSections"), value: summary.summary.degraded_sections_count },
  ]

  return (
    <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-6">
      {cards.map((card) => (
        <Card key={card.label} className="border-border/70 bg-card/80">
          <CardHeader className="flex flex-row items-start justify-between space-y-0 pb-3">
            <CardTitle className="text-sm font-medium text-muted-foreground">{card.label}</CardTitle>
            <card.icon className="h-4 w-4 text-muted-foreground" />
          </CardHeader>
          <CardContent>
            <div className="text-2xl font-semibold tracking-tight">{formatValue(card.value)}</div>
            {card.label === t("admin.degradedSections") && summary.summary.degraded_sections_count > 0 ? (
              <Badge variant="outline" className={cn("mt-3", statusStyles[summary.overall_status])}>
                {t(`admin.status${summary.overall_status.charAt(0).toUpperCase()}${summary.overall_status.slice(1)}`)}
              </Badge>
            ) : null}
          </CardContent>
        </Card>
      ))}
    </div>
  )
}
