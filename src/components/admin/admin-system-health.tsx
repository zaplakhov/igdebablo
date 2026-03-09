"use client"

import type { AdminDashboardHealthCheck, AdminDashboardResponse, AdminDashboardStatus } from "@/lib/api"
import { Badge } from "@/components/ui/badge"
import { Button } from "@/components/ui/button"
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card"
import { cn } from "@/lib/utils"

interface AdminSystemHealthProps {
  summary: AdminDashboardResponse | null
  isLoading: boolean
  error: string | null
  onRetry: () => void
  t: (key: string) => string
}

const statusStyles: Record<AdminDashboardStatus, string> = {
  healthy: "border-emerald-500/30 bg-emerald-500/10 text-emerald-700",
  warning: "border-amber-500/30 bg-amber-500/10 text-amber-700",
  critical: "border-red-500/30 bg-red-500/10 text-red-700",
  unknown: "border-slate-400/30 bg-slate-500/10 text-slate-700",
}

function localizeHealthLabel(item: AdminDashboardHealthCheck, t: (key: string) => string) {
  if (item.label === "API") return t("admin.healthApi")
  if (item.label === "Database") return t("admin.healthDatabase")
  if (item.label === "Cache") return t("admin.healthCache")
  return item.label
}

function localizeHealthDetail(item: AdminDashboardHealthCheck, t: (key: string) => string) {
  if (item.label === "API") {
    return t("admin.healthApiDetail")
  }

  if (item.label === "Database") {
    return item.status === "healthy"
      ? t("admin.healthDatabaseHealthy")
      : t("admin.healthDatabaseCritical")
  }

  if (item.label === "Cache") {
    return item.status === "healthy"
      ? item.detail || t("admin.healthCacheHealthy")
      : t("admin.healthCacheFallback")
  }

  return item.detail || t("admin.statusUnknown")
}

function localizeDegradedSection(section: string, t: (key: string) => string) {
  if (section === "cache") return t("admin.degradedCache")
  if (section === "feature_flags") return t("admin.degradedFeatureFlags")
  if (section === "database_size") return t("admin.degradedDatabaseSize")
  return section
}

function localizeDegradedMessage(section: string, message: string, t: (key: string) => string) {
  if (section === "cache") return t("admin.degradedCacheMessage")
  if (section === "feature_flags") return t("admin.degradedFeatureFlagsMessage")
  if (section === "database_size") return t("admin.degradedDatabaseSizeMessage")
  return message
}

function HealthRow({ item, t }: { item: AdminDashboardHealthCheck; t: (key: string) => string }) {
  return (
    <div className="flex items-start justify-between gap-3 rounded-lg border border-border/70 p-4">
      <div>
        <div className="text-sm font-medium">{localizeHealthLabel(item, t)}</div>
        <div className="mt-1 text-sm text-muted-foreground">{localizeHealthDetail(item, t)}</div>
      </div>
      <Badge variant="outline" className={cn(statusStyles[item.status])}>
        {t(`admin.status${item.status.charAt(0).toUpperCase()}${item.status.slice(1)}`)}
      </Badge>
    </div>
  )
}

export function AdminSystemHealth({ summary, isLoading, error, onRetry, t }: AdminSystemHealthProps) {
  const featureFlagsUnavailable = Boolean(
    summary && summary.feature_flags.status === "unknown" && summary.degraded_sections.some((section) => section.section === "feature_flags")
  )

  return (
    <Card className="border-border/70 bg-card/80">
      <CardHeader className="flex flex-col gap-3 lg:flex-row lg:items-start lg:justify-between">
        <div>
          <CardTitle>{t("admin.systemHealth")}</CardTitle>
          <CardDescription>{t("admin.systemHealthDescription")}</CardDescription>
        </div>
        {error ? <Button variant="outline" onClick={onRetry}>{t("admin.retrySummary")}</Button> : null}
      </CardHeader>
      <CardContent className="space-y-4">
        {isLoading ? <div className="h-40 animate-pulse rounded-lg bg-muted/40" /> : null}
        {!isLoading && error ? <div className="rounded-lg border border-dashed p-4 text-sm text-muted-foreground">{t("admin.summaryUnavailableDescription")}</div> : null}
        {!isLoading && !error && summary ? (
          <>
            <div className="grid gap-3 lg:grid-cols-3">
              <HealthRow item={summary.health.api} t={t} />
              <HealthRow item={summary.health.database} t={t} />
              <HealthRow item={summary.health.cache} t={t} />
            </div>
            <div className="grid gap-4 lg:grid-cols-[minmax(0,1fr)_280px]">
              <div className="rounded-lg border border-border/70 p-4">
                <div className="flex items-center justify-between gap-3">
                  <div className="text-sm font-medium">{t("admin.featureFlags")}</div>
                  <Badge variant="outline" className={cn(statusStyles[summary.feature_flags.status])}>
                    {t(`admin.status${summary.feature_flags.status.charAt(0).toUpperCase()}${summary.feature_flags.status.slice(1)}`)}
                  </Badge>
                </div>
                {featureFlagsUnavailable ? (
                  <div className="mt-4 rounded-lg border border-dashed p-4 text-sm text-muted-foreground">
                    {t("admin.featureFlagsUnavailable")}
                  </div>
                ) : (
                  <div className="mt-4 grid gap-3 sm:grid-cols-3">
                    <div>
                      <div className="text-xs uppercase text-muted-foreground">{t("admin.featureFlagsTotal")}</div>
                      <div className="mt-1 text-xl font-semibold">{summary.feature_flags.total_flags}</div>
                    </div>
                    <div>
                      <div className="text-xs uppercase text-muted-foreground">{t("admin.featureFlagsForce")}</div>
                      <div className="mt-1 text-xl font-semibold">{summary.feature_flags.force_enabled_flags}</div>
                    </div>
                    <div>
                      <div className="text-xs uppercase text-muted-foreground">{t("admin.featureFlagsPartial")}</div>
                      <div className="mt-1 text-xl font-semibold">{summary.feature_flags.partial_rollout_flags}</div>
                    </div>
                  </div>
                )}
              </div>
              <div className="rounded-lg border border-border/70 p-4">
                <div className="text-sm font-medium">{t("admin.degradedSections")}</div>
                <div className="mt-3 space-y-3">
                  {summary.degraded_sections.length === 0 ? (
                    <div className="text-sm text-muted-foreground">{t("admin.statusHealthy")}</div>
                  ) : (
                    summary.degraded_sections.map((section) => (
                      <div key={section.section} className="rounded-lg bg-muted/40 p-3">
                        <div className="flex items-center justify-between gap-2 text-sm font-medium">
                          <span>{localizeDegradedSection(section.section, t)}</span>
                          <Badge variant="outline" className={cn(statusStyles[section.status])}>
                            {t(`admin.status${section.status.charAt(0).toUpperCase()}${section.status.slice(1)}`)}
                          </Badge>
                        </div>
                        <div className="mt-2 text-sm text-muted-foreground">{localizeDegradedMessage(section.section, section.message, t)}</div>
                      </div>
                    ))
                  )}
                </div>
              </div>
            </div>
          </>
        ) : null}
      </CardContent>
    </Card>
  )
}
