"use client"

import * as React from "react"
import { AlertTriangle, RefreshCw, ShieldCheck, UserPlus } from "lucide-react"
import { useRouter } from "next/navigation"

import { AdminDataMetrics } from "@/components/admin/admin-data-metrics"
import { AdminOverviewCards } from "@/components/admin/admin-overview-cards"
import { AdminSystemHealth } from "@/components/admin/admin-system-health"
import { AdminUsersWorkspace } from "@/components/admin/admin-users-workspace"
import { Badge } from "@/components/ui/badge"
import { Button } from "@/components/ui/button"
import { Card, CardContent } from "@/components/ui/card"
import { useLanguage } from "@/contexts/LanguageContext"
import { useToast } from "@/hooks/use-toast"
import { AdminDashboardResponse, ApiError, api, User } from "@/lib/api"
import { cn } from "@/lib/utils"

const statusStyles = {
  healthy: "border-emerald-500/30 bg-emerald-500/10 text-emerald-700",
  warning: "border-amber-500/30 bg-amber-500/10 text-amber-700",
  critical: "border-red-500/30 bg-red-500/10 text-red-700",
  unknown: "border-slate-400/30 bg-slate-500/10 text-slate-700",
} as const

const impersonationErrorMap: Record<string, string> = {
  missing_admin_session: "admin.impersonationMissingAdminSession",
  self_impersonation: "admin.impersonationBlockedSelf",
  nested_impersonation: "admin.impersonationBlockedNested",
  inactive_target: "admin.impersonationBlockedInactive",
  user_not_found: "admin.impersonationTargetNotFound",
}

export default function AdminPage() {
  const router = useRouter()
  const { toast } = useToast()
  const { t } = useLanguage()
  const [currentUser, setCurrentUser] = React.useState<User | null>(null)
  const [summary, setSummary] = React.useState<AdminDashboardResponse | null>(null)
  const [users, setUsers] = React.useState<User[]>([])
  const [summaryError, setSummaryError] = React.useState<string | null>(null)
  const [usersError, setUsersError] = React.useState<string | null>(null)
  const [isBootstrapping, setIsBootstrapping] = React.useState(true)
  const [isRefreshingSummary, setIsRefreshingSummary] = React.useState(false)
  const [isRefreshingUsers, setIsRefreshingUsers] = React.useState(false)
  const [createRequestVersion, setCreateRequestVersion] = React.useState(0)

  const getImpersonationErrorDescription = React.useCallback((issue: unknown) => {
    if (issue instanceof ApiError && issue.code) {
      const translationKey = impersonationErrorMap[issue.code]
      if (translationKey) {
        return t(translationKey)
      }
    }

    return t("admin.impersonationError")
  }, [t])

  const loadAdminPage = React.useCallback(async () => {
    setIsBootstrapping(true)
    try {
      const me = await api.auth.getMe()
      if (!me.is_admin) {
        toast({ title: t("admin.accessDenied"), description: t("admin.accessDeniedDescription"), variant: "destructive" })
        router.push("/dashboard")
        return
      }

      setCurrentUser(me)

      const [summaryResult, usersResult] = await Promise.allSettled([
        api.adminDashboard.getSummary(),
        api.users.getAll(),
      ])

      if (summaryResult.status === "fulfilled") {
        setSummary(summaryResult.value)
        setSummaryError(null)
      } else {
        setSummary(null)
        setSummaryError(summaryResult.reason instanceof Error ? summaryResult.reason.message : t("admin.summaryUnavailable"))
      }

      if (usersResult.status === "fulfilled") {
        setUsers(usersResult.value.users)
        setUsersError(null)
      } else {
        setUsers([])
        setUsersError(usersResult.reason instanceof Error ? usersResult.reason.message : t("admin.usersUnavailable"))
      }
    } catch {
      router.push("/")
      return
    }

    setIsBootstrapping(false)
  }, [router, t, toast])

  React.useEffect(() => {
    void loadAdminPage()
  }, [loadAdminPage])

  const reloadSummary = React.useCallback(async () => {
    setIsRefreshingSummary(true)
    try {
      const nextSummary = await api.adminDashboard.getSummary()
      setSummary(nextSummary)
      setSummaryError(null)
    } catch (issue: any) {
      setSummary(null)
      setSummaryError(issue.message || t("admin.summaryUnavailable"))
    } finally {
      setIsRefreshingSummary(false)
    }
  }, [t])

  const reloadUsers = React.useCallback(async () => {
    setIsRefreshingUsers(true)
    try {
      const nextUsers = await api.users.getAll()
      setUsers(nextUsers.users)
      setUsersError(null)
    } catch (issue: any) {
      setUsers([])
      setUsersError(issue.message || t("admin.usersUnavailable"))
    } finally {
      setIsRefreshingUsers(false)
    }
  }, [t])

  const handleRefreshAll = React.useCallback(async () => {
    await Promise.allSettled([reloadSummary(), reloadUsers()])
  }, [reloadSummary, reloadUsers])

  const handleImpersonate = React.useCallback(async (targetUser: User) => {
    try {
      const effectiveUser = await api.users.impersonate(targetUser.id)
      setCurrentUser(effectiveUser)
      toast({
        title: t("common.success"),
        description: `${t("admin.impersonationStarted")} ${targetUser.email}. ${t("admin.impersonationRedirect")}`,
      })
      router.push("/dashboard")
    } catch (issue: unknown) {
      toast({
        title: t("common.error"),
        description: getImpersonationErrorDescription(issue),
        variant: "destructive",
      })
    }
  }, [getImpersonationErrorDescription, router, t, toast])

  if (isBootstrapping || !currentUser) {
    return <Card><CardContent className="flex min-h-[240px] items-center justify-center text-muted-foreground">{t("admin.loading")}</CardContent></Card>
  }

  return (
    <div className="space-y-6">
      <section className="overflow-hidden rounded-3xl border border-border/70 bg-gradient-to-br from-slate-50 via-white to-slate-100 p-6 shadow-sm dark:from-slate-950 dark:via-slate-950 dark:to-slate-900">
        <div className="flex flex-col gap-6 xl:flex-row xl:items-end xl:justify-between">
          <div className="space-y-4">
            <Badge variant="outline" className={cn("w-fit", statusStyles[summary?.overall_status || "unknown"])}>
              <ShieldCheck className="mr-2 h-3.5 w-3.5" />
              {summary ? t(`admin.status${summary.overall_status.charAt(0).toUpperCase()}${summary.overall_status.slice(1)}`) : t("admin.statusUnknown")}
            </Badge>
            <div>
              <h1 className="text-3xl font-semibold tracking-tight md:text-4xl">{t("admin.title")}</h1>
              <p className="mt-2 max-w-2xl text-sm text-muted-foreground md:text-base">{t("admin.description")}</p>
            </div>
            <div className="flex flex-wrap gap-3 text-sm text-muted-foreground">
              <span>{t("admin.totalUsers")}: <strong className="text-foreground">{summary?.user_metrics.total_users ?? "--"}</strong></span>
              <span>{t("admin.degradedSections")}: <strong className="text-foreground">{summary?.summary.degraded_sections_count ?? "--"}</strong></span>
              <span>{t("admin.runningTasks")}: <strong className="text-foreground">{summary?.sync_metrics.running_tasks ?? "--"}</strong></span>
            </div>
            {summaryError ? (
              <div className="inline-flex items-center gap-2 rounded-full border border-amber-500/30 bg-amber-500/10 px-3 py-1 text-sm text-amber-700">
                <AlertTriangle className="h-4 w-4" />
                {t("admin.summaryUnavailable")}
              </div>
            ) : null}
          </div>

          <div className="flex flex-wrap gap-3">
            {currentUser.can_manage_users ? (
              <Button onClick={() => setCreateRequestVersion((value) => value + 1)}>
                <UserPlus className="mr-2 h-4 w-4" />
                {t("admin.createUser")}
              </Button>
            ) : null}
            <Button variant="outline" onClick={handleRefreshAll} disabled={isRefreshingSummary || isRefreshingUsers}>
              <RefreshCw className="mr-2 h-4 w-4" />
              {t("admin.refreshData")}
            </Button>
          </div>
        </div>
      </section>

      <AdminOverviewCards summary={summary} isLoading={isRefreshingSummary} error={summaryError} t={t} />
      <div className="grid gap-6 xl:grid-cols-[minmax(0,1.15fr)_minmax(0,0.85fr)]">
        <AdminSystemHealth summary={summary} isLoading={isRefreshingSummary} error={summaryError} onRetry={reloadSummary} t={t} />
        <AdminDataMetrics summary={summary} isLoading={isRefreshingSummary} error={summaryError} t={t} />
      </div>
      <AdminUsersWorkspace users={users} currentUser={currentUser} isLoading={isRefreshingUsers} error={usersError} createRequestVersion={createRequestVersion} onReload={reloadUsers} onSummaryRefresh={reloadSummary} onImpersonate={handleImpersonate} t={t} />
    </div>
  )
}
