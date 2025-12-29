"use client"

import * as React from "react"
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card"
import { DashboardKPIs as DashboardKPIsType } from "@/lib/api"
import { useLanguage } from "@/contexts/LanguageContext"

interface DashboardKPIsProps {
  kpis: DashboardKPIsType | null
  prevKpis?: DashboardKPIsType | null
  isLoading?: boolean
}

/**
 * Компонент для отображения KPI карточек на дашборде
 * Оптимизирован с использованием useMemo для вычислений
 */
export function DashboardKPIs({ kpis, prevKpis, isLoading }: DashboardKPIsProps) {
  const { t } = useLanguage()

  // Мемоизация вычислений для KPI карточек
  const kpiCards = React.useMemo(() => {
    if (!kpis) return []

    const sales = Number(kpis.sales) || 0
    const revenue = Number(kpis.revenue) || 0
    const cost = Number(kpis.cost) || 0
    const expenses = Number(kpis.expenses) || 0
    const gross_profit = Number(kpis.gross_profit) || 0
    const returns = Number(kpis.returns) || 0
    const returns_percent = Number(kpis.returns_percent) || 0

    // Вычисляем изменения по сравнению с предыдущим периодом
    const getChange = (current: number, prev: number | null | undefined): number | null => {
      if (prev === null || prev === undefined) return null
      const prevValue = Number(prev) || 0
      if (prevValue === 0) return null
      return ((current - prevValue) / prevValue) * 100
    }

    const prevSales = prevKpis ? Number(prevKpis.sales) || 0 : null
    const prevRevenue = prevKpis ? Number(prevKpis.revenue) || 0 : null
    const prevGrossProfit = prevKpis ? Number(prevKpis.gross_profit) || 0 : null
    const prevReturns = prevKpis ? Number(prevKpis.returns) || 0 : null

    return [
      {
        title: "Продажи",
        value: sales.toLocaleString("ru-RU", { style: "currency", currency: "RUB", minimumFractionDigits: 0 }),
        change: getChange(sales, prevSales),
        description: "Общая сумма продаж",
      },
      {
        title: "Выручка",
        value: revenue.toLocaleString("ru-RU", { style: "currency", currency: "RUB", minimumFractionDigits: 0 }),
        change: getChange(revenue, prevRevenue),
        description: "Выручка за вычетом возвратов",
      },
      {
        title: "Валовая прибыль",
        value: gross_profit.toLocaleString("ru-RU", { style: "currency", currency: "RUB", minimumFractionDigits: 0 }),
        change: getChange(gross_profit, prevGrossProfit),
        description: "Выручка минус расходы",
      },
      {
        title: "Возвраты",
        value: `${returns.toLocaleString("ru-RU", { style: "currency", currency: "RUB", minimumFractionDigits: 0 })} (${returns_percent.toFixed(1)}%)`,
        change: getChange(returns, prevReturns),
        description: "Сумма и процент возвратов",
      },
      {
        title: "Расходы",
        value: expenses.toLocaleString("ru-RU", { style: "currency", currency: "RUB", minimumFractionDigits: 0 }),
        change: null,
        description: "Все расходы (комиссии, логистика, реклама и др.)",
      },
      {
        title: "Себестоимость",
        value: cost.toLocaleString("ru-RU", { style: "currency", currency: "RUB", minimumFractionDigits: 0 }),
        change: null,
        description: "Себестоимость проданных товаров",
      },
    ]
  }, [kpis, prevKpis])

  if (isLoading) {
    return (
      <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-3">
        {[...Array(6)].map((_, i) => (
          <Card key={i}>
            <CardHeader className="flex flex-row items-center justify-between space-y-0 pb-2">
              <CardTitle className="text-sm font-medium">Загрузка...</CardTitle>
            </CardHeader>
            <CardContent>
              <div className="text-2xl font-bold">—</div>
            </CardContent>
          </Card>
        ))}
      </div>
    )
  }

  return (
    <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-3">
      {kpiCards.map((kpi, index) => (
        <Card key={index}>
          <CardHeader className="flex flex-row items-center justify-between space-y-0 pb-2">
            <CardTitle className="text-sm font-medium">{kpi.title}</CardTitle>
          </CardHeader>
          <CardContent>
            <div className="text-2xl font-bold">{kpi.value}</div>
            {kpi.change !== null && (
              <p className={`text-xs ${kpi.change >= 0 ? "text-green-600" : "text-red-600"}`}>
                {kpi.change >= 0 ? "+" : ""}
                {kpi.change.toFixed(1)}% к предыдущему периоду
              </p>
            )}
            <p className="text-xs text-muted-foreground mt-1">{kpi.description}</p>
          </CardContent>
        </Card>
      ))}
    </div>
  )
}

