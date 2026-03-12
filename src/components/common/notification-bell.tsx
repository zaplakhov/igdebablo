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

  const loadNotifications = React.useCallback(async () => {
    setIsLoading(true)

    try {
      const [nextSummary, nextHistory] = await Promise.all([
        api.notifications.getUnreadSummary(),
        api.notifications.getHistory(6),
      ])

      setSummary(nextSummary)
      setHistory(nextHistory)
    } catch {
      setSummary(null)
      setHistory([])
    } finally {
      setIsLoading(false)
    }
  }, [])

  React.useEffect(() => {
    loadNotifications()

    const mediaQuery = window.matchMedia("(min-width: 768px)")
    const syncViewport = () => setIsDesktop(mediaQuery.matches)
    syncViewport()

    const refreshOnFocus = () => loadNotifications()
    const intervalId = window.setInterval(loadNotifications, 60000)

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
      await loadNotifications()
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
      await loadNotifications()
    } finally {
      setIsMutating(false)
    }
  }, [loadNotifications])

  const handleOpenSettings = React.useCallback(() => {
    setOpen(false)
    router.push("/dashboard#notification-history")
  }, [router])

  if (isDesktop) {
    return (
      <Popover
        open={open}
        onOpenChange={(nextOpen) => {
          setOpen(nextOpen)
          if (nextOpen) {
            loadNotifications()
          }
        }}
      >
        <PopoverTrigger asChild>
          <BellButton unreadTotal={summary?.unread_total ?? 0} />
        </PopoverTrigger>
        <PopoverContent align="end" className="w-[380px] p-0">
          <NotificationCenterContent
            history={history}
            summary={summary}
            isLoading={isLoading}
            isMutating={isMutating}
            onRefresh={loadNotifications}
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
      <BellButton unreadTotal={summary?.unread_total ?? 0} onClick={() => setOpen(true)} />
      <NotificationCenterSheet
        open={open}
        onOpenChange={setOpen}
        history={history}
        summary={summary}
        isLoading={isLoading}
        isMutating={isMutating}
        onRefresh={loadNotifications}
        onMarkAllRead={handleMarkAllRead}
        onClearHistory={handleClearHistory}
        onOpenSettings={handleOpenSettings}
      />
    </>
  )
}
