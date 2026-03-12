"use client"

import { SidebarNav } from '@/components/common/SidebarNav'
import {
  SidebarProvider,
  Sidebar,
  SidebarInset,
  SidebarTrigger,
  SidebarHeader,
  SidebarFooter,
  SidebarRail,
  useSidebar,
} from "@/components/ui/sidebar"
import { Avatar, AvatarFallback } from "@/components/ui/avatar"
import { Badge } from "@/components/ui/badge"
import { BotMessageSquare, LogOut, User as UserIcon } from "lucide-react"
import { ThemeToggle } from '@/components/common/theme-toggle';
import { NotificationBell } from '@/components/common/notification-bell';
import * as React from "react"
import { api, User } from "@/lib/api"
import { useRouter, usePathname } from "next/navigation"
import { checkAuth } from "@/lib/auth"
import { useLanguage } from "@/contexts/LanguageContext"
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu"

function SidebarContent({ user, userInitials, isLoading, t, router, handleLogout }: {
  user: User | null
  userInitials: string
  isLoading: boolean
  t: (key: string) => string
  router: ReturnType<typeof useRouter>
  handleLogout: () => void
}) {
  const { state, toggleSidebar } = useSidebar()
  const isCollapsed = state === "collapsed"
  const canReturnToAdmin = Boolean(user?.is_impersonating && user.can_return_to_impersonator)
  const isImpersonating = Boolean(user?.is_impersonating)

  return (
    <div className="flex flex-col h-full">
      <SidebarHeader>
        <div className={`flex items-center ${isCollapsed ? 'justify-center' : 'justify-between'} gap-2`}>
          <button
            onClick={toggleSidebar}
            className={`flex items-center gap-2 min-w-0 ${isCollapsed ? 'flex-none justify-center cursor-pointer hover:opacity-80 transition-opacity' : 'flex-1'} ${!isCollapsed ? '' : 'w-full justify-center'}`}
            aria-label="Toggle Sidebar"
          >
            <BotMessageSquare className={`text-primary shrink-0 ${isCollapsed ? 'w-6 h-6' : 'w-8 h-8'}`} />
            {!isCollapsed && (
              <span className="text-xl font-semibold truncate">И где бабло?</span>
            )}
          </button>
          {!isCollapsed && (
            <div className="flex items-center gap-2 shrink-0">
              <NotificationBell />
              <ThemeToggle />
              <SidebarTrigger className="hidden md:flex" />
            </div>
          )}
        </div>
        {isCollapsed ? (
          <div className="mt-2 flex items-center justify-center gap-2">
            <NotificationBell />
            <ThemeToggle />
          </div>
        ) : null}
      </SidebarHeader>
      <SidebarNav user={user} />
      <SidebarFooter className="mt-auto">
        {isLoading ? (
          <div className={`flex items-center gap-3 p-2 rounded-lg bg-secondary ${isCollapsed ? 'justify-center' : ''}`}>
            <div className={`rounded-full bg-muted animate-pulse shrink-0 ${isCollapsed ? 'h-8 w-8' : 'h-10 w-10'}`} />
            {!isCollapsed && (
              <div className="flex-1 space-y-2 min-w-0">
                <div className="h-4 w-24 bg-muted rounded animate-pulse" />
                <div className="h-3 w-32 bg-muted rounded animate-pulse" />
              </div>
            )}
          </div>
        ) : user ? (
            <DropdownMenu>
              <DropdownMenuTrigger asChild>
              <button type="button" className={`flex w-full items-center gap-3 rounded-lg bg-secondary p-2 text-left transition-colors hover:bg-secondary/80 ${isCollapsed ? 'justify-center gap-0' : ''}`}>
                <Avatar className={`shrink-0 ${isCollapsed ? 'h-8 w-8' : ''}`}>
                  <AvatarFallback className={isCollapsed ? 'text-xs' : ''}>{userInitials}</AvatarFallback>
                </Avatar>
                {!isCollapsed && (
                  <div className="flex-1 min-w-0">
                    <p className="font-semibold text-sm truncate">{user.email}</p>
                    <p className="text-xs text-muted-foreground">
                      {user.is_admin ? t('common.admin') : t('common.user')}
                    </p>
                    {isImpersonating ? (
                      <Badge variant="outline" className="mt-2 max-w-full truncate border-amber-500/40 bg-amber-500/10 text-[10px] text-amber-700">
                        {canReturnToAdmin && user.impersonator_email ? `${t('auth.impersonationBadge')} ${user.impersonator_email}` : t('auth.impersonationBadgeMissingReturn')}
                      </Badge>
                    ) : null}
                  </div>
                )}
              </button>
            </DropdownMenuTrigger>
            <DropdownMenuContent align="end" className="w-56">
              <DropdownMenuItem onClick={() => router.push('/settings')}>
                <UserIcon className="mr-2 h-4 w-4" />
                {t('settings.profile')}
              </DropdownMenuItem>
              <DropdownMenuItem onClick={handleLogout}>
                <LogOut className="mr-2 h-4 w-4" />
                {isImpersonating ? (canReturnToAdmin ? t('auth.returnToAdmin') : t('auth.endImpersonationSession')) : t('common.logout')}
              </DropdownMenuItem>
            </DropdownMenuContent>
          </DropdownMenu>
        ) : null}
      </SidebarFooter>
    </div>
  )
}

export default function AppLayout({ children }: { children: React.ReactNode }) {
  const router = useRouter()
  const pathname = usePathname()
  const { t } = useLanguage()
  const [user, setUser] = React.useState<User | null>(null)
  const [isLoading, setIsLoading] = React.useState(true)

  React.useEffect(() => {
    const loadUser = async () => {
      const isAuth = await checkAuth()
      if (!isAuth) {
        router.push("/")
        return
      }

      try {
        const userData = await api.auth.getMe()
        setUser(userData)

        const shouldBypassOnboarding = userData.is_admin && !userData.is_impersonating

        // Редирект на онбординг, если он не завершен (и мы не на странице онбординга)
        if (!shouldBypassOnboarding && !userData.onboarding_completed && pathname !== '/onboarding') {
          router.push("/onboarding")
          return
        }

        // Редирект с онбординга на dashboard, если онбординг уже завершён или пользователь администратор
        if ((shouldBypassOnboarding || userData.onboarding_completed) && pathname === '/onboarding') {
          router.push("/dashboard")
          return
        }
      } catch {
        router.push("/")
      } finally {
        setIsLoading(false)
      }
    }
    loadUser()
  }, [router, pathname])

  const handleLogout = async () => {
    try {
      const payload = await api.auth.logout()

      if (payload.mode === 'restored_admin' && payload.user) {
        setUser(payload.user)
        router.push('/admin')
        return
      }

      setUser(null)
      router.push("/")
    } catch {
      setUser(null)
      router.push("/")
    }
  }

  const userInitials = user?.email
    ? user.email.substring(0, 2).toUpperCase()
    : "U"

  return (
    <SidebarProvider>
      <Sidebar collapsible="icon">
        <SidebarRail />
        <SidebarContent
          user={user}
          userInitials={userInitials}
          isLoading={isLoading}
          t={t}
          router={router}
          handleLogout={handleLogout}
        />
      </Sidebar>
      <SidebarInset>
        <header className="flex items-center justify-between p-4 bg-background border-b sticky top-0 z-10 md:hidden">
          <div className='flex items-center gap-2'>
            <SidebarTrigger />
            <div className="font-semibold text-lg">И где бабло?</div>
          </div>
          <div className='flex items-center gap-2'>
            <NotificationBell />
            <ThemeToggle />
            {user && (
              <Avatar className="h-8 w-8">
                <AvatarFallback>{userInitials}</AvatarFallback>
              </Avatar>
            )}
          </div>
        </header>
        <main className="px-4 sm:px-6 lg:px-8 pt-1 sm:pt-2 lg:pt-3 pb-4 sm:pb-6 lg:pb-8">{children}</main>
      </SidebarInset>
    </SidebarProvider>
  )
}
