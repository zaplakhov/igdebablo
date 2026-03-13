"use client"

import * as React from "react"
import { Bell } from "lucide-react"
import { useRouter } from "next/navigation"

import {
  NotificationCenterContent,
  NotificationCenterSheet,
} from "@/components/common/notification-center-sheet"
import { Button } from "@/components/ui/button"
import { Popover, PopoverContent, PopoverTrigger } from "@/components/ui/popover"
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

export function NotificationBell() {
  const router = useRouter()
  const [open, setOpen] = React.useState(false)
  const [isDesktop, setIsDesktop] = React.useState(false)
  const [isLoading, setIsLoading] = React.useState(true)
  const [isMutating, setIsMutating] = React.useState(false)
  const [history, setHistory] = React.useState<NotificationLogResponse[]>([])
  const [summary, setSummary] = React.useState<NotificationUnreadSummaryResponse | null>(null)
  const isLoadingRef = React.useRef(false)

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
        api.notifications.getHistory(6),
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

  const handleMarkAllRead = React.useCallback(async () => {
    setIsMutating(true)

    try {
      const response = await api.notifications.markAllRead()
      setSummary(response.unread_summary)
      await loadNotifications({ force: true })
    } finally {
      setIsMutating(false)
    }
  }, [loadNotifications])

  const handleClearHistory = React.useCallback(async () => {
    setIsMutating(true)

    try {
      const response = await api.notifications.clearHistory()
      setSummary(response.unread_summary)
      setHistory([])
      await loadNotifications({ force: true })
    } finally {
      setIsMutating(false)
    }
  }, [loadNotifications])

  const handleOpenSettings = React.useCallback(() => {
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

  const handleOpenMobileSheet = React.useCallback(() => {
    setOpen(true)
    void loadNotifications({ force: true })
  }, [loadNotifications])

  if (isDesktop) {
    return (
      <Popover
        open={open}
        onOpenChange={(nextOpen) => {
          setOpen(nextOpen)
          if (nextOpen) {
            void loadNotifications({ force: true })
          }
        }}
      >
        <PopoverTrigger asChild>
          <BellButton unreadTotal={summary?.unread_total ?? 0} onClick={handleToggleDesktopPopover} />
        </PopoverTrigger>
        <PopoverContent align="end" className="w-[380px] p-0">
          <NotificationCenterContent
            history={history}
            summary={summary}
            isLoading={isLoading}
            isMutating={isMutating}
            onRefresh={() => loadNotifications({ force: true })}
            onMarkAllRead={handleMarkAllRead}
            onClearHistory={handleClearHistory}
            onOpenSettings={handleOpenSettings}
          />
        </PopoverContent>
      </Popover>
    )
  }

  return (
    <>
      <BellButton unreadTotal={summary?.unread_total ?? 0} onClick={handleOpenMobileSheet} />
       <NotificationCenterSheet
         open={open}
         onOpenChange={setOpen}
        history={history}
        summary={summary}
        isLoading={isLoading}
        isMutating={isMutating}
         onRefresh={() => loadNotifications({ force: true })}
        onMarkAllRead={handleMarkAllRead}
        onClearHistory={handleClearHistory}
        onOpenSettings={handleOpenSettings}
      />
    </>
  )
}
