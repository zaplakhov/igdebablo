"use client"

import * as React from "react"
import Link from "next/link"
import {
  BellRing,
  CheckCheck,
  Clock3,
  ShieldAlert,
  Trash2,
} from "lucide-react"

import { Badge } from "@/components/ui/badge"
import { Button } from "@/components/ui/button"
import { ScrollArea } from "@/components/ui/scroll-area"
import {
  Sheet,
  SheetContent,
} from "@/components/ui/sheet"
import { useLanguage } from "@/contexts/LanguageContext"
import type {
  NotificationLogResponse,
  NotificationUnreadSummaryResponse,
} from "@/types/api-contract"

export function prioritizeNotificationHistory(history: NotificationLogResponse[]): NotificationLogResponse[] {
  return [...history].sort((left, right) => {
    const leftScore = (left.read_at ? 0 : 20) + (left.severity === "critical" ? 10 : left.severity === "warning" ? 5 : 1)
    const rightScore = (right.read_at ? 0 : 20) + (right.severity === "critical" ? 10 : right.severity === "warning" ? 5 : 1)

    if (leftScore !== rightScore) {
      return rightScore - leftScore
    }

    return new Date(right.triggered_at).getTime() - new Date(left.triggered_at).getTime()
  })
}

export function formatNotificationDate(value: string | null, language: "ru" | "en"): string {
  if (!value) {
    return "-"
  }

  return new Intl.DateTimeFormat(language === "ru" ? "ru-RU" : "en-US", {
    day: "2-digit",
    month: "short",
    hour: "2-digit",
    minute: "2-digit",
  }).format(new Date(value))
}

export function getNotificationLifecycleKey(item: NotificationLogResponse): string {
  if (item.state === "recovered") {
    return "recovered"
  }

  if (!item.read_at && item.repeat_count > 0) {
    return "repeat"
  }

  if (!item.read_at) {
    return "new"
  }

  return "active"
}

function getSeverityClasses(severity: NotificationLogResponse["severity"], unread: boolean): string {
  if (severity === "critical") {
    return unread
      ? "border-red-300 bg-red-50 text-red-900 dark:border-red-900/60 dark:bg-red-950/30 dark:text-red-100"
      : "border-red-200/70 bg-red-50/70 text-red-900 dark:border-red-900/40 dark:bg-red-950/20 dark:text-red-100"
  }

  if (severity === "warning") {
    return unread
      ? "border-amber-300 bg-amber-50 text-amber-900 dark:border-amber-900/60 dark:bg-amber-950/30 dark:text-amber-100"
      : "border-amber-200/70 bg-amber-50/70 text-amber-900 dark:border-amber-900/40 dark:bg-amber-950/20 dark:text-amber-100"
  }

  return unread
    ? "border-sky-300 bg-sky-50 text-sky-900 dark:border-sky-900/60 dark:bg-sky-950/30 dark:text-sky-100"
    : "border-border bg-muted/40 text-foreground"
}

function NotificationEventList({ history }: { history: NotificationLogResponse[] }) {
  const { t, language } = useLanguage()
  const prioritized = React.useMemo(() => prioritizeNotificationHistory(history), [history])

  if (prioritized.length === 0) {
    return (
      <div className="rounded-xl border border-dashed p-6 text-center">
        <BellRing className="mx-auto h-8 w-8 text-muted-foreground" />
        <p className="mt-3 text-sm font-medium">{t("notifications.emptyTitle")}</p>
        <p className="mt-1 text-xs text-muted-foreground">{t("notifications.emptyDescription")}</p>
      </div>
    )
  }

  const urgent = prioritized.filter((item) => item.state !== "recovered" && item.severity === "critical" && !item.read_at)
  const check = prioritized.filter((item) => item.state !== "recovered" && item.severity !== "critical" && !item.read_at)
  const archive = prioritized.filter((item) => item.read_at || item.state === "recovered")

  const renderCard = (item: NotificationLogResponse) => {
    const unread = !item.read_at
    const lifecycleKey = getNotificationLifecycleKey(item)
    const actions = Array.isArray(item.actions) ? item.actions.slice(0, 3) : []
    return (
      <div key={item.id} className={`rounded-xl border p-3 transition-colors ${getSeverityClasses(item.severity, unread)}`}>
        <div className="flex items-start justify-between gap-3">
          <div className="min-w-0 flex-1">
            <div className="flex items-center gap-2">
              <p className="truncate text-sm font-semibold">{item.title}</p>
              {unread ? <span className="h-2 w-2 shrink-0 rounded-full bg-current" /> : null}
            </div>
            <p className="mt-2 text-xs font-medium opacity-95">{item.what_happened || item.summary}</p>
            {item.why_it_matters ? <p className="mt-1 text-xs opacity-85">{item.why_it_matters}</p> : null}
            {actions.length > 0 ? (
              <ul className="mt-2 list-disc space-y-1 pl-4 text-xs opacity-90">
                {actions.map((action, index) => <li key={`${item.id}-${index}`}>{action}</li>)}
              </ul>
            ) : null}
            {item.cta?.label && item.cta?.route ? (
              <Button asChild className="mt-2 h-auto px-0 text-xs" size="sm" variant="link">
                <Link href={item.cta.route}>{item.cta.label}</Link>
              </Button>
            ) : null}
          </div>
          <Badge variant="outline" className="bg-background/70 text-[10px] uppercase tracking-wide">
            {t(`notifications.state.${lifecycleKey}`)}
          </Badge>
        </div>
        <div className="mt-3 flex items-center justify-between gap-3 text-[11px] opacity-80">
          <span>{item.scope_label || item.scope_key || item.rule_code}</span>
          <span>{formatNotificationDate(item.triggered_at, language)}</span>
        </div>
      </div>
    )
  }

  const renderSection = (title: string, items: NotificationLogResponse[]) => {
    if (items.length === 0) return null
    return (
      <section className="space-y-3">
        <p className="text-xs font-semibold uppercase tracking-wide text-muted-foreground">{title}</p>
        {items.map(renderCard)}
      </section>
    )
  }

  return (
    <div className="space-y-5">
      {renderSection("Что требует внимания сейчас", urgent)}
      {renderSection("Что стоит проверить", check)}
      {renderSection("История", archive)}
    </div>
  )
}

interface NotificationCenterContentProps {
  history: NotificationLogResponse[]
  summary: NotificationUnreadSummaryResponse | null
  isLoading: boolean
  isMutating?: boolean
  onRefresh: () => void
  onMarkAllRead: () => void
  onClearHistory?: () => void
  onOpenSettings?: () => void
  embedded?: boolean
}

export function NotificationCenterContent({
  history,
  summary,
  isLoading,
  isMutating = false,
  onRefresh,
  onMarkAllRead,
  onClearHistory,
  onOpenSettings,
  embedded = false,
}: NotificationCenterContentProps) {
  const { t } = useLanguage()
  const [isConfirmingClear, setIsConfirmingClear] = React.useState(false)
  const hasHistory = history.length > 0
  const hasUnread = (summary?.unread_total ?? 0) > 0

  React.useEffect(() => {
    if (!isConfirmingClear) {
      return undefined
    }

    const timeoutId = window.setTimeout(() => setIsConfirmingClear(false), 4000)
    return () => window.clearTimeout(timeoutId)
  }, [isConfirmingClear])

  const handleClearClick = React.useCallback(() => {
    if (!onClearHistory) {
      return
    }

    if (!isConfirmingClear) {
      setIsConfirmingClear(true)
      return
    }

    setIsConfirmingClear(false)
    onClearHistory()
  }, [isConfirmingClear, onClearHistory])

  return (
    <div className={embedded ? "flex h-full flex-col" : "flex flex-col"}>
      <div className="border-b px-4 py-4">
        <div className="flex items-start justify-between gap-3">
          <div>
            <p className="text-sm font-semibold">{t("notifications.title")}</p>
            <p className="text-xs text-muted-foreground">{t("notifications.description")}</p>
          </div>
          <Button variant="ghost" size="sm" onClick={onRefresh} disabled={isLoading || isMutating}>
            {t("notifications.refresh")}
          </Button>
        </div>
        {hasHistory ? (
          <>
            <div className="mt-4 grid grid-cols-3 gap-2">
              <div className="rounded-xl border p-3">
                <div className="flex items-center gap-2 text-muted-foreground">
                  <ShieldAlert className="h-4 w-4" />
                  <span className="text-[11px] uppercase tracking-wide">{t("notifications.unread")}</span>
                </div>
                <p className="mt-2 text-xl font-semibold">{summary?.unread_total ?? 0}</p>
              </div>
              <div className="rounded-xl border border-red-200 bg-red-50/70 p-3 dark:border-red-900/40 dark:bg-red-950/20">
                <p className="text-[11px] uppercase tracking-wide text-red-700 dark:text-red-200">{t("notifications.critical")}</p>
                <p className="mt-2 text-xl font-semibold text-red-900 dark:text-red-100">{summary?.unread_critical ?? 0}</p>
              </div>
              <div className="rounded-xl border border-amber-200 bg-amber-50/70 p-3 dark:border-amber-900/40 dark:bg-amber-950/20">
                <p className="text-[11px] uppercase tracking-wide text-amber-700 dark:text-amber-200">{t("notifications.warning")}</p>
                <p className="mt-2 text-xl font-semibold text-amber-900 dark:text-amber-100">{summary?.unread_warning ?? 0}</p>
              </div>
            </div>
            <div className="mt-4 flex flex-wrap gap-2">
              {hasUnread ? (
                <Button size="sm" variant="secondary" onClick={onMarkAllRead} disabled={isMutating}>
                  <CheckCheck className="mr-2 h-4 w-4" />
                  {t("notifications.markAllRead")}
                </Button>
              ) : null}
              {onClearHistory ? (
                <Button size="sm" variant="outline" onClick={handleClearClick} disabled={isMutating}>
                  <Trash2 className="mr-2 h-4 w-4" />
                  {isConfirmingClear ? t("notifications.clearHistoryConfirm") : t("notifications.clearHistory")}
                </Button>
              ) : null}
              {onOpenSettings ? (
                <Button size="sm" variant="outline" onClick={onOpenSettings}>
                  {t("notifications.openInbox")}
                </Button>
              ) : null}
            </div>
          </>
        ) : null}
      </div>

      <ScrollArea className={embedded ? "h-[calc(100vh-16rem)]" : "max-h-[26rem]"}>
        <div className="space-y-4 px-4 py-4">
          {hasHistory ? (
            <div className="flex items-center justify-between text-xs text-muted-foreground">
              <span>{t("notifications.latest")}</span>
              {summary?.latest_event_at ? (
                <span className="inline-flex items-center gap-1">
                  <Clock3 className="h-3.5 w-3.5" />
                  {t("notifications.updatedRecently")}
                </span>
              ) : null}
            </div>
          ) : null}

          {isLoading ? (
            <div className="space-y-3">
              {Array.from({ length: 3 }).map((_, index) => (
                <div key={index} className="rounded-xl border p-3">
                  <div className="h-4 w-2/3 animate-pulse rounded bg-muted" />
                  <div className="mt-2 h-3 w-full animate-pulse rounded bg-muted" />
                  <div className="mt-2 h-3 w-1/3 animate-pulse rounded bg-muted" />
                </div>
              ))}
            </div>
          ) : !hasHistory ? (
            <div className="rounded-xl border border-dashed px-4 py-6 text-center">
              <BellRing className="mx-auto h-7 w-7 text-muted-foreground" />
              <p className="mt-3 text-sm font-medium">{t("notifications.emptyTitle")}</p>
              <p className="mt-1 text-xs text-muted-foreground">{t("notifications.emptyDescription")}</p>
              {onOpenSettings ? (
                <Button className="mt-4" size="sm" variant="outline" onClick={onOpenSettings}>
                  {t("notifications.openInbox")}
                </Button>
              ) : null}
            </div>
          ) : (
            <NotificationEventList history={history} />
          )}
        </div>
      </ScrollArea>
    </div>
  )
}

interface NotificationCenterSheetProps extends NotificationCenterContentProps {
  open: boolean
  onOpenChange: (open: boolean) => void
}

export function NotificationCenterSheet({ open, onOpenChange, ...props }: NotificationCenterSheetProps) {
  return (
    <Sheet open={open} onOpenChange={onOpenChange}>
      <SheetContent side="right" className="w-full p-0 sm:max-w-lg">
        <NotificationCenterContent {...props} embedded />
      </SheetContent>
    </Sheet>
  )
}
