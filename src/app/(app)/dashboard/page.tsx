"use client"

import * as React from "react"
import { differenceInCalendarDays } from "date-fns"
import type { DateRange } from "react-day-picker"

import { AccrualsChart } from "@/components/dashboard/dashboard-accruals-chart"
import { ExpenseStructure } from "@/components/dashboard/dashboard-expense-structure"
import { DashboardPeriodHeader } from "@/components/dashboard/dashboard-period-header"
import { PeriodReview } from "@/components/dashboard/dashboard-period-review"
import { ProfitWaterfallCard } from "@/components/dashboard/dashboard-profit-waterfall-card"
import { HeroCard, KpiCard, PriorityActions } from "@/components/dashboard/dashboard-summary-cards"
import { TopLeaksTable } from "@/components/dashboard/dashboard-top-leaks-table"
import {
  buildAccrualDataFromDynamics,
  getAggregationOptions,
  getCurrentPeriodPresets,
  getRangeDays,
  isAggregationAvailable,
  type Aggregation,
  type CalendarSelectionStep,
  type DatePreset,
} from "@/components/dashboard/dashboard-page-utils"
import { useDashboardV2 } from "@/hooks/use-dashboard-v2"
import { api, type WBAccount } from "@/lib/api"
import type { DashboardSegmentationMetadata } from "@/types/api-contract"

export default function DashboardPage() {
  const [date, setDate] = React.useState<DateRange | undefined>(() => ({
    from: new Date(new Date().setDate(new Date().getDate() - 30)),
    to: new Date(),
  }))
  const [draftDate, setDraftDate] = React.useState<DateRange | undefined>(date)
  const [calendarSelectionStep, setCalendarSelectionStep] = React.useState<CalendarSelectionStep>("start")
  const [isCalendarOpen, setIsCalendarOpen] = React.useState(false)
  const [selectedAccount, setSelectedAccount] = React.useState("all")
  const [selectedSegment, setSelectedSegment] = React.useState("all")
  const [aggregation, setAggregation] = React.useState<Aggregation>("day")
  const [accounts, setAccounts] = React.useState<WBAccount[]>([])
  const [dashboardSegmentation, setDashboardSegmentation] = React.useState<DashboardSegmentationMetadata | null>(null)
  const [refreshKey, setRefreshKey] = React.useState(0)
  const rangeDays = React.useMemo(() => getRangeDays(date), [date])
  const aggregationOptions = React.useMemo(() => getAggregationOptions(rangeDays), [rangeDays])
  const effectiveAggregation = isAggregationAvailable(aggregation, rangeDays) ? aggregation : "day"

  React.useEffect(() => {
    if (!isAggregationAvailable(aggregation, rangeDays)) {
      setAggregation("day")
    }
  }, [aggregation, rangeDays])

  const canApplySegmentFilter = Boolean(dashboardSegmentation?.supports_global_segment_filter)
  const activeSegment = canApplySegmentFilter ? selectedSegment : "all"
  const dashboardV2 = useDashboardV2({
    date,
    selectedAccount,
    selectedModel: activeSegment,
    canApplySegmentFilter,
    salesBucket: effectiveAggregation,
    refreshKey,
  })

  React.useEffect(() => {
    if (dashboardV2.summary?.segmentation) {
      setDashboardSegmentation(dashboardV2.summary.segmentation)
    }
  }, [dashboardV2.summary?.segmentation])

  React.useEffect(() => {
    if (!canApplySegmentFilter && selectedSegment !== "all") {
      setSelectedSegment("all")
    }
  }, [canApplySegmentFilter, selectedSegment])

  React.useEffect(() => {
    api.wb.getAccounts().then(setAccounts).catch(() => setAccounts([]))
  }, [])

  const accrualData = React.useMemo(
    () => buildAccrualDataFromDynamics(dashboardV2.salesDynamics),
    [dashboardV2.salesDynamics],
  )

  const handleRefresh = () => {
    setRefreshKey((current) => current + 1)
  }

  const calendarPresets = React.useMemo(() => getCurrentPeriodPresets(), [])

  const handleCalendarOpenChange = React.useCallback((open: boolean) => {
    setIsCalendarOpen(open)
    if (open) {
      setDraftDate(date)
      setCalendarSelectionStep("start")
    }
  }, [date])

  const handleCalendarDayClick = React.useCallback((day: Date) => {
    if (calendarSelectionStep === "start" || !draftDate?.from || draftDate.to) {
      setDraftDate({ from: day, to: undefined })
      setCalendarSelectionStep("end")
      return
    }

    const nextRange = differenceInCalendarDays(day, draftDate.from) < 0
      ? { from: day, to: draftDate.from }
      : { from: draftDate.from, to: day }

    setDraftDate(nextRange)
    setDate(nextRange)
    setCalendarSelectionStep("start")
    setIsCalendarOpen(false)
  }, [calendarSelectionStep, draftDate])

  const handlePresetClick = React.useCallback((preset: DatePreset) => {
    const nextRange = preset.getRange()
    setDraftDate(nextRange)
    setDate(nextRange)
    setCalendarSelectionStep("start")
    setIsCalendarOpen(false)
  }, [])

  const segmentOptions = dashboardSegmentation?.available_segments ?? []
  const isBusy = dashboardV2.isLoading

  return (
    <div className="space-y-5">
      <DashboardPeriodHeader
        date={date}
        draftDate={draftDate}
        calendarSelectionStep={calendarSelectionStep}
        calendarPresets={calendarPresets}
        isCalendarOpen={isCalendarOpen}
        accounts={accounts}
        selectedAccount={selectedAccount}
        selectedSegment={selectedSegment}
        segmentOptions={segmentOptions}
        canApplySegmentFilter={canApplySegmentFilter}
        isBusy={isBusy}
        onCalendarOpenChange={handleCalendarOpenChange}
        onCalendarDayClick={handleCalendarDayClick}
        onPresetClick={handlePresetClick}
        onSelectedAccountChange={setSelectedAccount}
        onSelectedSegmentChange={setSelectedSegment}
        onRefresh={handleRefresh}
      />

      {dashboardV2.error ? (
        <div className="rounded-lg border border-amber-200 bg-amber-50 px-4 py-3 text-sm text-amber-800">
          {dashboardV2.error}
        </div>
      ) : null}

      <section className="grid gap-4 xl:grid-cols-[minmax(0,1fr)_minmax(420px,0.78fr)] 2xl:grid-cols-[minmax(0,1.08fr)_minmax(440px,0.82fr)]">
        <div className="contents xl:col-start-1 xl:block xl:space-y-4">
          <HeroCard summary={dashboardV2.summary} className="order-1" />
          {dashboardV2.summary ? (
            <section className="order-3 grid gap-4 md:grid-cols-2">
              {dashboardV2.summary.cards.slice(0, 4).map((item) => (
                <KpiCard key={item.key} item={item} />
              ))}
            </section>
          ) : null}
        </div>
        <PriorityActions
          actions={dashboardV2.summary?.priority_actions ?? []}
          hasSummary={Boolean(dashboardV2.summary)}
          className="order-2 xl:col-start-2 xl:row-start-1"
        />
      </section>

      <AccrualsChart
        data={accrualData}
        aggregation={effectiveAggregation}
        aggregationOptions={aggregationOptions}
        onAggregationChange={setAggregation}
      />

      {dashboardV2.summary ? (
        <PeriodReview
          improved={dashboardV2.summary.what_changed.improved}
          worsened={dashboardV2.summary.what_changed.worsened}
          topLeaks={dashboardV2.topLeaks?.items ?? []}
        />
      ) : null}

      {dashboardV2.waterfall ? (
        <ProfitWaterfallCard waterfall={dashboardV2.waterfall} />
      ) : null}

      <ExpenseStructure rows={dashboardV2.expenseStructure?.rows ?? []} />
      <TopLeaksTable items={dashboardV2.topLeaks?.items ?? []} />
    </div>
  )
}
