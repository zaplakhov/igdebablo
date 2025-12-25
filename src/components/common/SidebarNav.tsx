'use client'

import {
  SidebarContent,
  SidebarMenu,
  SidebarMenuItem,
  SidebarMenuButton,
  useSidebar,
} from "@/components/ui/sidebar"
import { LayoutDashboard, Users, Settings, Calculator } from "lucide-react"
import { usePathname } from "next/navigation"
import Link from "next/link"
import { User } from "@/lib/api"
import { useLanguage } from "@/contexts/LanguageContext"
import { cn } from "@/lib/utils"

interface SidebarNavProps {
  user?: User | null
}

export function SidebarNav({ user }: SidebarNavProps) {
  const pathname = usePathname()
  const { t } = useLanguage()
  const { state } = useSidebar()
  const isCollapsed = state === "collapsed"

  const menuItems = [
    { href: "/dashboard", label: t('nav.dashboard'), icon: LayoutDashboard },
    { href: "/unit-economics", label: t('nav.unitEconomics'), icon: Calculator },
    { href: "/settings", label: t('nav.settings'), icon: Settings },
    ...(user?.is_admin ? [{ href: "/admin", label: t('nav.adminPanel'), icon: Users }] : []),
  ]

  return (
    <SidebarContent className={cn(isCollapsed && "items-center pt-4")}>
      <SidebarMenu className={cn(isCollapsed && "items-center")}>
        {menuItems.map((item) => (
          <SidebarMenuItem key={item.href} className={cn(isCollapsed && "flex justify-center")}>
            <SidebarMenuButton 
              asChild={true} 
              isActive={pathname.startsWith(item.href)} 
              tooltip={item.label}
              className={cn(
                isCollapsed && "[&]:!w-8 [&]:!h-8 [&]:!mx-auto [&]:!p-0 [&]:justify-center [&]:items-center [&>svg]:!size-6 [&>span]:hidden"
              )}
            >
              <Link href={item.href} className={cn(isCollapsed && "flex items-center justify-center w-full h-full")}>
                <item.icon />
                <span>{item.label}</span>
              </Link>
            </SidebarMenuButton>
          </SidebarMenuItem>
        ))}
      </SidebarMenu>
    </SidebarContent>
  )
}
