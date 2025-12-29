"use client"

import * as React from "react"
import { format } from "date-fns"
import { DateRange } from "react-day-picker"
import { api, DashboardKPIs, SalesData, WBAccount } from "@/lib/api"
import { useToast } from "@/hooks/use-toast"

interface UseDashboardDataOptions {
  date: DateRange | undefined
  selectedAccount: string
  selectedModel: string
  enabled?: boolean
}

/**
 * Кастомный хук для загрузки и кэширования данных дашборда
 * Использует мемоизацию для оптимизации повторных запросов
 */
export function useDashboardData({
  date,
  selectedAccount,
  selectedModel,
  enabled = true,
}: UseDashboardDataOptions) {
  const { toast } = useToast()
  const [kpis, setKpis] = React.useState<DashboardKPIs | null>(null)
  const [prevKpis, setPrevKpis] = React.useState<DashboardKPIs | null>(null)
  const [salesData, setSalesData] = React.useState<SalesData[]>([])
  const [wbAccounts, setWbAccounts] = React.useState<WBAccount[]>([])
  const [isLoading, setIsLoading] = React.useState(true)
  const [isRefreshing, setIsRefreshing] = React.useState(false)

  // Мемоизация параметров запроса
  const queryParams = React.useMemo(() => {
    if (!date?.from || !date?.to || !enabled) return null
    return {
      dateFrom: format(date.from, "yyyy-MM-dd"),
      dateTo: format(date.to, "yyyy-MM-dd"),
      accountId: selectedAccount !== "all" ? parseInt(selectedAccount) : undefined,
      deliveryType: selectedModel !== "all" ? selectedModel : undefined,
    }
  }, [date, selectedAccount, selectedModel, enabled])

  // Загрузка KPI
  const loadKPIs = React.useCallback(async () => {
    if (!queryParams) return

    try {
      const data = await api.wb.getDashboardKPIs(
        queryParams.dateFrom,
        queryParams.dateTo,
        queryParams.accountId,
        queryParams.deliveryType
      )
      setKpis(data)

      // Загружаем данные за предыдущий период для сравнения
      const periodDays = Math.ceil(
        (date!.to!.getTime() - date!.from!.getTime()) / (1000 * 60 * 60 * 24)
      ) + 1
      const prevDateFrom = new Date(date!.from!)
      prevDateFrom.setDate(prevDateFrom.getDate() - periodDays)
      const prevDateTo = new Date(date!.from!)
      prevDateTo.setDate(prevDateTo.getDate() - 1)

      const prevData = await api.wb.getDashboardKPIs(
        format(prevDateFrom, "yyyy-MM-dd"),
        format(prevDateTo, "yyyy-MM-dd"),
        queryParams.accountId,
        queryParams.deliveryType
      )
      setPrevKpis(prevData)
    } catch (error: any) {
      console.error("Ошибка загрузки KPI:", error)
      if (error.message?.includes("401")) {
        toast({
          title: "Ошибка авторизации",
          description: "Необходимо войти в систему",
          variant: "destructive",
        })
      }
    }
  }, [queryParams, date, toast])

  // Загрузка данных о продажах
  const loadSalesData = React.useCallback(async () => {
    if (!queryParams) return

    try {
      const sales = await api.wb.getSales({
        dateFrom: queryParams.dateFrom,
        dateTo: queryParams.dateTo,
        accountId: queryParams.accountId,
        deliveryType: queryParams.deliveryType,
      })
      setSalesData(sales)
    } catch (error: any) {
      console.error("Ошибка загрузки продаж:", error)
    }
  }, [queryParams])

  // Загрузка аккаунтов WB
  const loadAccounts = React.useCallback(async () => {
    try {
      const accounts = await api.wb.getAccounts()
      setWbAccounts(accounts)
    } catch (error: any) {
      console.error("Ошибка загрузки аккаунтов:", error)
    }
  }, [])

  // Основной эффект загрузки данных
  React.useEffect(() => {
    if (!enabled || !queryParams) {
      setIsLoading(false)
      return
    }

    const loadAll = async () => {
      setIsLoading(true)
      await Promise.all([loadKPIs(), loadSalesData(), loadAccounts()])
      setIsLoading(false)
    }

    loadAll()
  }, [enabled, queryParams, loadKPIs, loadSalesData, loadAccounts])

  // Функция обновления данных
  const refresh = React.useCallback(async () => {
    if (!queryParams) return
    setIsRefreshing(true)
    try {
      await Promise.all([loadKPIs(), loadSalesData()])
      toast({
        title: "Данные обновлены",
        description: "KPI и графики обновлены с последними данными",
        variant: "default",
        duration: 2000,
      })
    } catch (error: any) {
      toast({
        title: "Ошибка обновления",
        description: error.message || "Не удалось обновить данные",
        variant: "destructive",
      })
    } finally {
      setIsRefreshing(false)
    }
  }, [queryParams, loadKPIs, loadSalesData, toast])

  return {
    kpis,
    prevKpis,
    salesData,
    wbAccounts,
    isLoading,
    isRefreshing,
    refresh,
  }
}

