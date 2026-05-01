"use client"

import * as React from "react"
import Link from "next/link"
import { usePathname, useRouter } from "next/navigation"
import {
  BarChart3,
  Bell,
  BotMessageSquare,
  Loader2,
  LogOut,
  Settings,
  Shield,
  User as UserIcon,
} from "lucide-react"

import { NotificationBell } from "@/components/common/notification-bell"
import { ThemeToggle } from "@/components/common/theme-toggle"
import { Avatar, AvatarFallback } from "@/components/ui/avatar"
import { Badge } from "@/components/ui/badge"
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuLabel,
  DropdownMenuSeparator,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu"
import { api, User } from "@/lib/api"
import { canBypassOnboarding } from "@/lib/auth-routing"
import { checkAuth } from "@/lib/auth"
import { cn } from "@/lib/utils"
import { useLanguage } from "@/contexts/LanguageContext"

function getUserInitials(user: User | null) {
  if (!user?.email) return "U"
  return user.email.substring(0, 2).toUpperCase()
}

export default function AppLayout({ children }: { children: React.ReactNode }) {
  const router = useRouter()
  const pathname = usePathname()
  const { t } = useLanguage()
  const [user, setUser] = React.useState<User | null>(null)
  const [isLoading, setIsLoading] = React.useState(true)
  const [canRenderRoute, setCanRenderRoute] = React.useState(false)

  React.useEffect(() => {
    const loadUser = async () => {
      setIsLoading(true)
      setCanRenderRoute(false)
      const isAuth = await checkAuth()
      if (!isAuth) {
        router.replace("/")
        return
      }

      try {
        const userData = await api.auth.getMe()
        setUser(userData)

        const shouldBypassOnboarding = canBypassOnboarding(userData)

        if (!shouldBypassOnboarding && !userData.onboarding_completed && pathname !== "/onboarding") {
          router.replace("/onboarding")
          return
        }

        if ((shouldBypassOnboarding || userData.onboarding_completed) && pathname === "/onboarding") {
          router.replace("/dashboard")
          return
        }

        setCanRenderRoute(true)
      } catch {
        router.replace("/")
      } finally {
        setIsLoading(false)
      }
    }

    loadUser()
  }, [router, pathname])

  const handleLogout = async () => {
    try {
      const payload = await api.auth.logout()

      if (payload.mode === "restored_admin" && payload.user) {
        setUser(payload.user)
        router.push("/admin")
        return
      }

      setUser(null)
      router.push("/")
    } catch {
      setUser(null)
      router.push("/")
    }
  }

  const userInitials = getUserInitials(user)
  const isImpersonating = Boolean(user?.is_impersonating)
  const canReturnToAdmin = Boolean(user?.is_impersonating && user.can_return_to_impersonator)
  const requiresOnboarding = Boolean(user && !canBypassOnboarding(user) && !user.onboarding_completed)
  const homeHref = requiresOnboarding ? "/onboarding" : "/dashboard"

  if (isLoading || !canRenderRoute) {
    return (
      <div className="flex min-h-screen items-center justify-center bg-slate-50 text-slate-950 dark:bg-background dark:text-foreground">
        <div className="flex flex-col items-center gap-3 text-sm text-muted-foreground">
          <Loader2 className="h-8 w-8 animate-spin text-primary" />
          <span>Проверяем доступ...</span>
        </div>
      </div>
    )
  }

  return (
    <div className="min-h-screen bg-slate-50 text-slate-950 dark:bg-background dark:text-foreground">
      <header className="sticky top-0 z-40 border-b border-slate-200 bg-white/90 backdrop-blur dark:border-border dark:bg-background/90">
        <div className="mx-auto flex min-h-16 w-full max-w-[1600px] items-center justify-between gap-3 px-4 sm:px-6 lg:px-8">
          <Link
            href={homeHref}
            className="flex min-w-0 items-center gap-3 rounded-lg outline-none ring-offset-background transition-opacity hover:opacity-85 focus-visible:ring-2 focus-visible:ring-ring focus-visible:ring-offset-2"
            aria-label={requiresOnboarding ? "Открыть онбординг" : "Открыть дашборд"}
          >
            <span className="flex h-10 w-10 shrink-0 items-center justify-center rounded-2xl bg-violet-100 text-violet-700 dark:bg-violet-500/15 dark:text-violet-300">
              <BotMessageSquare className="h-5 w-5" />
            </span>
            <span className="min-w-0">
              <span className="block truncate text-sm font-semibold leading-5">И где бабло?</span>
              <span className="hidden truncate text-xs text-muted-foreground sm:block">Главный дашборд WB</span>
            </span>
          </Link>

          <div className="flex items-center gap-2">
            {requiresOnboarding ? null : <NotificationBell />}
            <ThemeToggle />

            {isLoading ? (
              <div className="h-9 w-9 animate-pulse rounded-full bg-muted" />
            ) : user ? (
              <DropdownMenu>
                <DropdownMenuTrigger asChild>
                  <button
                    type="button"
                    className="flex max-w-[220px] items-center gap-2 rounded-xl border border-slate-200 bg-white px-2 py-1.5 text-left text-sm transition-colors hover:bg-slate-50 dark:border-border dark:bg-background dark:hover:bg-muted"
                  >
                    <Avatar className="h-8 w-8 shrink-0">
                      <AvatarFallback className="text-xs">{userInitials}</AvatarFallback>
                    </Avatar>
                    <span className="hidden min-w-0 sm:block">
                      <span className="block truncate font-medium">{user.nickname || user.email}</span>
                      <span className="block truncate text-xs text-muted-foreground">
                        {user.is_admin ? t("common.admin") : t("common.user")}
                      </span>
                    </span>
                  </button>
                </DropdownMenuTrigger>
                <DropdownMenuContent align="end" className="w-72">
                  <DropdownMenuLabel>
                    <span className="block truncate">{user.email}</span>
                    <span className="mt-1 block text-xs font-normal text-muted-foreground">
                      {user.is_admin ? t("common.admin") : t("common.user")}
                    </span>
                    {isImpersonating ? (
                      <Badge variant="outline" className="mt-2 max-w-full truncate border-amber-500/40 bg-amber-500/10 text-[10px] text-amber-700">
                        {canReturnToAdmin && user.impersonator_email
                          ? `${t("auth.impersonationBadge")} ${user.impersonator_email}`
                          : t("auth.impersonationBadgeMissingReturn")}
                      </Badge>
                    ) : null}
                  </DropdownMenuLabel>
                  <DropdownMenuSeparator />
                  {requiresOnboarding ? (
                    <>
                      <DropdownMenuItem onClick={() => router.push("/onboarding")}>
                        <BarChart3 className="mr-2 h-4 w-4" />
                        Завершить онбординг
                      </DropdownMenuItem>
                      <DropdownMenuSeparator />
                    </>
                  ) : (
                    <>
                      <DropdownMenuItem onClick={() => router.push("/dashboard")}>
                        <BarChart3 className="mr-2 h-4 w-4" />
                        Дашборд
                      </DropdownMenuItem>
                      <DropdownMenuItem onClick={() => router.push("/settings#profile")}>
                        <UserIcon className="mr-2 h-4 w-4" />
                        {t("settings.profile")}
                      </DropdownMenuItem>
                      <DropdownMenuItem onClick={() => router.push("/settings#wildberries")}>
                        <Settings className="mr-2 h-4 w-4" />
                        Wildberries
                      </DropdownMenuItem>
                      <DropdownMenuItem onClick={() => router.push("/settings#notification-control-center")}>
                        <Bell className="mr-2 h-4 w-4" />
                        Уведомления
                      </DropdownMenuItem>
                      {user.is_admin ? (
                        <DropdownMenuItem onClick={() => router.push("/admin")}>
                          <Shield className="mr-2 h-4 w-4" />
                          {t("nav.adminPanel")}
                        </DropdownMenuItem>
                      ) : null}
                      <DropdownMenuSeparator />
                    </>
                  )}
                  <DropdownMenuItem
                    onClick={handleLogout}
                    className={cn(isImpersonating && "text-amber-700 focus:text-amber-700")}
                  >
                    <LogOut className="mr-2 h-4 w-4" />
                    {isImpersonating
                      ? canReturnToAdmin
                        ? t("auth.returnToAdmin")
                        : t("auth.endImpersonationSession")
                      : t("common.logout")}
                  </DropdownMenuItem>
                </DropdownMenuContent>
              </DropdownMenu>
            ) : null}
          </div>
        </div>
      </header>

      <main className="mx-auto w-full max-w-[1600px] px-4 py-4 sm:px-6 sm:py-5 lg:px-8 lg:py-6">
        {children}
      </main>
    </div>
  )
}
