"use client"

import * as React from "react"

import { Card } from "@/components/ui/card"
import { cn } from "@/lib/utils"
import type { DashboardTopLeaksItem } from "@/types/api-contract"

import { StatusBadge } from "./dashboard-page-status-badge"
import {
  formatNullablePercent,
  isVisibleTopLeakItem,
  money,
  parseAmount,
} from "./dashboard-page-utils"

export function TopLeaksTable({ items }: { items: DashboardTopLeaksItem[] }) {
  const visibleItems = React.useMemo(() => items.filter(isVisibleTopLeakItem), [items])

  return (
    <Card className="rounded-lg border-slate-200 bg-white shadow-sm dark:border-border dark:bg-card">
      <div className="p-6">
        <div className="flex items-center justify-between gap-4">
          <div>
            <h2 className="text-xl font-semibold">SKU, где теряются деньги</h2>
            <p className="mt-1 text-sm text-slate-500">Диагноз по товару и конкретная причина</p>
          </div>
          <StatusBadge status="warn">{visibleItems.length} товаров</StatusBadge>
        </div>
        <div className="mt-5 overflow-x-auto rounded-lg border border-slate-200 dark:border-border">
          <table className="w-full min-w-[760px] text-left text-sm">
            <thead className="bg-slate-50 text-xs uppercase text-slate-500 dark:bg-muted/40">
              <tr>
                <th className="px-4 py-3">Товар</th>
                <th className="px-4 py-3">Проблема</th>
                <th className="px-4 py-3">Прибыль</th>
                <th className="px-4 py-3">Маржа</th>
                <th className="px-4 py-3">Выручка</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-200 bg-white dark:divide-border dark:bg-card">
              {visibleItems.length > 0 ? visibleItems.map((item) => (
                <tr key={item.id}>
                  <td className="px-4 py-4 font-medium">{item.name}</td>
                  <td className="px-4 py-4"><StatusBadge status={item.status}>{item.reason}</StatusBadge></td>
                  <td className={cn("px-4 py-4 font-semibold", parseAmount(item.gross_profit) < 0 ? "text-rose-600" : "text-slate-900 dark:text-foreground")}>{money(parseAmount(item.gross_profit))}</td>
                  <td className="px-4 py-4">{formatNullablePercent(item.margin_pct)}</td>
                  <td className="px-4 py-4 text-slate-600 dark:text-muted-foreground">{money(parseAmount(item.revenue))}</td>
                </tr>
              )) : (
                <tr>
                  <td colSpan={5} className="px-4 py-8 text-center text-slate-500">Проблемные SKU за период не найдены.</td>
                </tr>
              )}
            </tbody>
          </table>
        </div>
      </div>
    </Card>
  )
}
