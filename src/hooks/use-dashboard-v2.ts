"use client"

import * as React from 'react'
import { format } from 'date-fns'
import { DateRange } from 'react-day-picker'

import { api, DashboardKpiSummaryV2 } from '@/lib/api'
import {
  DashboardAdsMiniPnlV2,
  DashboardExpenseStructureV2,
  DashboardProfitWaterfallV2,
  DashboardTopLeaksV2,
} from '@/types/api-contract'

interface UseDashboardV2Options {
  date: DateRange | undefined
  selectedAccount: string
  selectedModel: string
  canApplySegmentFilter: boolean
  refreshKey?: number
}

export function useDashboardV2({
  date,
  selectedAccount,
  selectedModel,
  canApplySegmentFilter,
  refreshKey = 0,
}: UseDashboardV2Options) {
  const [summary, setSummary] = React.useState<DashboardKpiSummaryV2 | null>(null)
  const [waterfall, setWaterfall] = React.useState<DashboardProfitWaterfallV2 | null>(null)
  const [expenseStructure, setExpenseStructure] = React.useState<DashboardExpenseStructureV2 | null>(null)
  const [topLeaks, setTopLeaks] = React.useState<DashboardTopLeaksV2 | null>(null)
  const [adsMiniPnl, setAdsMiniPnl] = React.useState<DashboardAdsMiniPnlV2 | null>(null)
  const [isLoading, setIsLoading] = React.useState(false)
  const [error, setError] = React.useState<string | null>(null)

  React.useEffect(() => {
    if (!date?.from || !date?.to) {
      setSummary(null)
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

        const [
          summaryResult,
          waterfallResult,
          expenseResult,
          topLeaksResult,
          adsMiniPnlResult,
        ] = await Promise.allSettled([
          api.dashboard.getKpiSummary(requestPayload),
          api.dashboard.getProfitWaterfall(requestPayload),
          api.dashboard.getExpenseStructure(requestPayload),
          api.dashboard.getTopLeaks({
            ...requestPayload,
            dimension: 'sku',
            limit: 5,
            offset: 0,
            sort: { field: 'gross_profit', direction: 'asc' },
          }),
          api.dashboard.getAdsMiniPnl({
            ...requestPayload,
            bucket: 'week',
          }),
        ])

        if (!isMounted) return

        if (summaryResult.status === 'fulfilled') {
          setSummary(summaryResult.value)
        } else {
          setSummary(null)
          throw summaryResult.reason
        }

        setWaterfall(waterfallResult.status === 'fulfilled' ? waterfallResult.value : null)
        setExpenseStructure(expenseResult.status === 'fulfilled' ? expenseResult.value : null)
        setTopLeaks(topLeaksResult.status === 'fulfilled' ? topLeaksResult.value : null)
        setAdsMiniPnl(adsMiniPnlResult.status === 'fulfilled' ? adsMiniPnlResult.value : null)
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
  }, [date, selectedAccount, selectedModel, canApplySegmentFilter, refreshKey])

  return {
    summary,
    waterfall,
    expenseStructure,
    topLeaks,
    adsMiniPnl,
    isLoading,
    error,
  }
}
