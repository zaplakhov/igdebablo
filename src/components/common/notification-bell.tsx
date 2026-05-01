"use client"

import * as React from "react"
import { AlertTriangle, Bell, ExternalLink, ShieldAlert } from "lucide-react"
import { useRouter } from "next/navigation"

import { Button } from "@/components/ui/button"
import { useLanguage } from "@/contexts/LanguageContext"
import { api } from "@/lib/api"
import type {
  NotificationLogResponse,
  NotificationUnreadSummaryResponse,
} from "@/types/api-contract"

export const NOTIFICATION_BACKOFF_MS = 60_000
const NOTIFICATION_BACKOFF_STORAGE_KEY = "notification-api-backoff-until"
export const NOTIFICATION_REQUEST_LOCK_MS = 10_000
const NOTIFICATION_REQUEST_LOCK_STORAGE_KEY = "notification-api-request-lock-until"

export function getNotificationBackoffUntil(): number {
  if (typeof window === "undefined") {
    return 0
  }

  const rawValue = window.sessionStorage.getItem(NOTIFICATION_BACKOFF_STORAGE_KEY)
  const parsedValue = Number(rawValue)

  return Number.isFinite(parsedValue) ? parsedValue : 0
}

export function setNotificationBackoffUntil(value: number) {
  if (typeof window === "undefined") {
    return
  }

  if (value <= 0) {
    window.sessionStorage.removeItem(NOTIFICATION_BACKOFF_STORAGE_KEY)
    return
  }

  window.sessionStorage.setItem(NOTIFICATION_BACKOFF_STORAGE_KEY, String(value))
}

export function getNotificationRequestLockUntil(): number {
  if (typeof window === "undefined") {
    return 0
  }

  const rawValue = window.sessionStorage.getItem(NOTIFICATION_REQUEST_LOCK_STORAGE_KEY)
  const parsedValue = Number(rawValue)

  return Number.isFinite(parsedValue) ? parsedValue : 0
}

export function setNotificationRequestLockUntil(value: number) {
  if (typeof window === "undefined") {
    return
  }

  if (value <= 0) {
    window.sessionStorage.removeItem(NOTIFICATION_REQUEST_LOCK_STORAGE_KEY)
    return
  }

  window.sessionStorage.setItem(NOTIFICATION_REQUEST_LOCK_STORAGE_KEY, String(value))
}

function BellButton({ unreadTotal, onClick }: { unreadTotal: number; onClick?: () => void }) {
  const { t } = useLanguage()

  return (
    <Button
      variant="ghost"
      size="icon"
      className="relative h-9 w-9 rounded-full"
      onClick={onClick}
      aria-label={t("notifications.openCenter")}
    >
      <Bell className="h-5 w-5" />
      {unreadTotal > 0 ? (
        <span className="absolute -right-1 -top-1 inline-flex min-w-5 items-center justify-center rounded-full bg-red-600 px-1.5 text-[10px] font-semibold text-white">
          {unreadTotal > 9 ? "9+" : unreadTotal}
        </span>
      ) : null}
    </Button>
  )
}

function getImportantNotifications(history: NotificationLogResponse[]) {
  return history
    .filter((item) => item.state !== "recovered" && !item.read_at && (item.severity === "critical" || item.severity === "warning"))
    .sort((left, right) => {
      const leftSeverity = left.severity === "critical" ? 2 : 1
      const rightSeverity = right.severity === "critical" ? 2 : 1
      if (leftSeverity !== rightSeverity) return rightSeverity - leftSeverity

      return new Date(right.triggered_at).getTime() - new Date(left.triggered_at).getTime()
    })
    .slice(0, 3)
}

function NotificationCard({ item }: { item: NotificationLogResponse }) {
  const isCritical = item.severity === "critical"
  const Icon = isCritical ? ShieldAlert : AlertTriangle

  return (
    <div
      className={`rounded-lg border p-3 ${
        isCritical
          ? "border-red-200 bg-red-50 text-red-950 dark:border-red-900/50 dark:bg-red-950/25 dark:text-red-100"
          : "border-amber-200 bg-amber-50 text-amber-950 dark:border-amber-900/50 dark:bg-amber-950/25 dark:text-amber-100"
      }`}
    >
      <div className="flex gap-3">
        <Icon className="mt-0.5 h-4 w-4 shrink-0" />
        <div className="min-w-0">
          <div className="line-clamp-2 text-sm font-semibold leading-5">{item.title}</div>
          <div className="mt-1 line-clamp-2 text-xs leading-5 opacity-85">
            {item.what_happened || item.summary}
          </div>
        </div>
      </div>
    </div>
  )
}

function NotificationQuickPanel({
  history,
  summary,
  isLoading,
  onOpenCenter,
}: {
  history: NotificationLogResponse[]
  summary: NotificationUnreadSummaryResponse | null
  isLoading: boolean
  onOpenCenter: () => void
}) {
  const importantItems = React.useMemo(() => getImportantNotifications(history), [history])
  const importantUnread = summary ? summary.unread_critical + summary.unread_warning : importantItems.length

  return (
    <div className="w-[360px] max-w-[calc(100vw-2rem)] rounded-lg border bg-popover p-3 text-popover-foreground shadow-lg">
      <div className="flex items-start justify-between gap-3">
        <div>
          <div className="text-sm font-semibold">Важные уведомления</div>
          <div className="mt-1 text-xs leading-5 text-muted-foreground">
            Только то, что требует внимания сейчас.
          </div>
        </div>
        {importantUnread > 0 ? (
          <span className="rounded-full border border-red-200 bg-red-50 px-2 py-1 text-xs font-medium text-red-700">
            {importantUnread}
          </span>
        ) : null}
      </div>

      <div className="mt-3 space-y-2">
        {isLoading ? (
          <>
            <div className="h-20 animate-pulse rounded-lg bg-muted" />
            <div className="h-20 animate-pulse rounded-lg bg-muted" />
          </>
        ) : importantItems.length > 0 ? (
          importantItems.map((item) => <NotificationCard key={item.id} item={item} />)
        ) : (
          <div className="rounded-lg border border-dashed px-4 py-5 text-center">
            <div className="text-sm font-medium">Важных уведомлений нет</div>
            <div className="mt-1 text-xs text-muted-foreground">Если появится критичный сигнал, он будет здесь.</div>
          </div>
        )}
      </div>

      <Button className="mt-3 w-full justify-center gap-2" variant="outline" size="sm" onClick={onOpenCenter}>
        В центр уведомлений
        <ExternalLink className="h-4 w-4" />
      </Button>
    </div>
  )
}

export function NotificationBell() {
  const router = useRouter()
  const [open, setOpen] = React.useState(false)
  const [isDesktop, setIsDesktop] = React.useState(false)
  const [isLoading, setIsLoading] = React.useState(true)
  const [history, setHistory] = React.useState<NotificationLogResponse[]>([])
  const [summary, setSummary] = React.useState<NotificationUnreadSummaryResponse | null>(null)
  const isLoadingRef = React.useRef(false)
  const bellRef = React.useRef<HTMLDivElement | null>(null)

  const loadNotifications = React.useCallback(async (options?: { force?: boolean }) => {
    if (!options?.force && Date.now() < getNotificationBackoffUntil()) {
      setIsLoading(false)
      return
    }

    if (isLoadingRef.current) {
      return
    }

    isLoadingRef.current = true
    if (!options?.force) {
      setNotificationRequestLockUntil(Date.now() + NOTIFICATION_REQUEST_LOCK_MS)
    }
    setIsLoading(true)

    try {
      const [nextSummary, nextHistory] = await Promise.all([
        api.notifications.getUnreadSummary(),
        api.notifications.getHistory(12),
      ])

      setNotificationBackoffUntil(0)
      setSummary(nextSummary)
      setHistory(nextHistory)
    } catch {
      setNotificationBackoffUntil(Date.now() + NOTIFICATION_BACKOFF_MS)
      setSummary(null)
      setHistory([])
    } finally {
      if (!options?.force) {
        setNotificationRequestLockUntil(0)
      }
      isLoadingRef.current = false
      setIsLoading(false)
    }
  }, [])

  React.useEffect(() => {
    void loadNotifications()

    const mediaQuery = window.matchMedia("(min-width: 768px)")
    const syncViewport = () => setIsDesktop(mediaQuery.matches)
    syncViewport()

    const refreshOnFocus = () => {
      void loadNotifications()
    }
    const intervalId = window.setInterval(() => {
      void loadNotifications()
    }, 60000)

    mediaQuery.addEventListener("change", syncViewport)
    window.addEventListener("focus", refreshOnFocus)

    return () => {
      window.clearInterval(intervalId)
      mediaQuery.removeEventListener("change", syncViewport)
      window.removeEventListener("focus", refreshOnFocus)
    }
  }, [loadNotifications])

  React.useEffect(() => {
    if (!open) {
      return undefined
    }

    const handlePointerDown = (event: PointerEvent) => {
      if (!bellRef.current?.contains(event.target as Node)) {
        setOpen(false)
      }
    }

    const handleEscape = (event: KeyboardEvent) => {
      if (event.key === "Escape") {
        setOpen(false)
      }
    }

    document.addEventListener("pointerdown", handlePointerDown)
    document.addEventListener("keydown", handleEscape)

    return () => {
      document.removeEventListener("pointerdown", handlePointerDown)
      document.removeEventListener("keydown", handleEscape)
    }
  }, [open])

  const handleOpenCenter = React.useCallback(() => {
    setOpen(false)
    router.push("/settings#notification-control-center")
  }, [router])

  const handleToggleDesktopPopover = React.useCallback(() => {
    setOpen((currentOpen) => {
      const nextOpen = !currentOpen
      if (nextOpen) {
        void loadNotifications({ force: true })
      }
      return nextOpen
    })
  }, [loadNotifications])

  const handleToggleMobilePanel = React.useCallback(() => {
    setOpen((currentOpen) => {
      const nextOpen = !currentOpen
      if (nextOpen) {
        void loadNotifications({ force: true })
      }
      return nextOpen
    })
  }, [loadNotifications])

  if (isDesktop) {
    const importantUnread = summary ? summary.unread_critical + summary.unread_warning : 0

    return (
      <div ref={bellRef} className="relative">
        <BellButton unreadTotal={importantUnread} onClick={handleToggleDesktopPopover} />
        {open ? (
          <div className="absolute right-0 top-full z-[80] mt-2">
            <NotificationQuickPanel
              history={history}
              summary={summary}
              isLoading={isLoading}
              onOpenCenter={handleOpenCenter}
            />
          </div>
        ) : null}
      </div>
    )
  }

  return (
    <div ref={bellRef}>
      <BellButton unreadTotal={summary ? summary.unread_critical + summary.unread_warning : 0} onClick={handleToggleMobilePanel} />
      {open ? (
        <div className="fixed inset-x-3 top-16 z-[80]">
          <NotificationQuickPanel
            history={history}
            summary={summary}
            isLoading={isLoading}
            onOpenCenter={handleOpenCenter}
          />
        </div>
      ) : null}
    </div>
  )
}
