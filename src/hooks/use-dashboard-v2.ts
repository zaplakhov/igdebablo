"use client"

import * as React from 'react'
import { format } from 'date-fns'
import { DateRange } from 'react-day-picker'

import { api, DashboardKpiSummaryV2 } from '@/lib/api'
import {
  DashboardAdsMiniPnlV2,
  DashboardExpenseStructureV2,
  DashboardProfitWaterfallV2,
  DashboardSalesDynamicsV2,
  DashboardTopLeaksV2,
} from '@/types/api-contract'

interface UseDashboardV2Options {
  date: DateRange | undefined
  selectedAccount: string
  selectedModel: string
  canApplySegmentFilter: boolean
  salesBucket?: 'day' | 'week' | 'month'
  refreshKey?: number
}

export function useDashboardV2({
  date,
  selectedAccount,
  selectedModel,
  canApplySegmentFilter,
  salesBucket = 'day',
  refreshKey = 0,
}: UseDashboardV2Options) {
  const [summary, setSummary] = React.useState<DashboardKpiSummaryV2 | null>(null)
  const [waterfall, setWaterfall] = React.useState<DashboardProfitWaterfallV2 | null>(null)
  const [expenseStructure, setExpenseStructure] = React.useState<DashboardExpenseStructureV2 | null>(null)
  const [topLeaks, setTopLeaks] = React.useState<DashboardTopLeaksV2 | null>(null)
  const [adsMiniPnl, setAdsMiniPnl] = React.useState<DashboardAdsMiniPnlV2 | null>(null)
  const [salesDynamics, setSalesDynamics] = React.useState<DashboardSalesDynamicsV2 | null>(null)
  const [isLoading, setIsLoading] = React.useState(false)
  const [error, setError] = React.useState<string | null>(null)

  React.useEffect(() => {
    if (!date?.from || !date?.to) {
      setSummary(null)
      setWaterfall(null)
      setExpenseStructure(null)
      setTopLeaks(null)
      setAdsMiniPnl(null)
      setSalesDynamics(null)
      return
    }

    const dateFrom = date.from
    const dateTo = date.to

    let isMounted = true

    const loadSummary = async () => {
      setIsLoading(true)
      setError(null)

      try {
        const requestPayload = {
          period: {
            from: format(dateFrom, 'yyyy-MM-dd'),
            to: format(dateTo, 'yyyy-MM-dd'),
          },
          compare: 'previous_period',
          account_id: selectedAccount !== 'all' ? parseInt(selectedAccount, 10) : undefined,
          delivery_type: canApplySegmentFilter && selectedModel !== 'all' ? selectedModel : undefined,
        } as const

        const overview = await api.dashboard.getOverview({
          ...requestPayload,
          sales_bucket: salesBucket,
          ads_bucket: 'week',
          top_leaks: {
            dimension: 'sku',
            limit: 5,
            offset: 0,
            sort: { field: 'gross_profit', direction: 'asc' },
          },
        })

        if (!isMounted) return

        setSummary(overview.summary)
        setWaterfall(overview.waterfall)
        setExpenseStructure(overview.expense_structure)
        setTopLeaks(overview.top_leaks)
        setAdsMiniPnl(overview.ads_mini_pnl)
        setSalesDynamics(overview.sales_dynamics)
      } catch (loadError: any) {
        if (!isMounted) return
        setError(loadError.message || 'Не удалось загрузить управленческий summary')
      } finally {
        if (isMounted) {
          setIsLoading(false)
        }
      }
    }

    loadSummary()

    return () => {
      isMounted = false
    }
  }, [date, selectedAccount, selectedModel, canApplySegmentFilter, salesBucket, refreshKey])

  return {
    summary,
    waterfall,
    expenseStructure,
    topLeaks,
    adsMiniPnl,
    salesDynamics,
    isLoading,
    error,
  }
}
