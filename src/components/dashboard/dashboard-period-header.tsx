"use client"

import { Calendar as CalendarIcon, RefreshCw } from "lucide-react"
import type { DateRange } from "react-day-picker"

import { Button } from "@/components/ui/button"
import { Calendar } from "@/components/ui/calendar"
import {
  Popover,
  PopoverContent,
  PopoverTrigger,
} from "@/components/ui/popover"
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select"
import { cn } from "@/lib/utils"
import type { DashboardSegmentOption, WBAccount } from "@/types/api-contract"

import {
  formatPeriod,
  type CalendarSelectionStep,
  type DatePreset,
} from "./dashboard-page-utils"

type DashboardPeriodHeaderProps = {
  date: DateRange | undefined
  draftDate: DateRange | undefined
  calendarSelectionStep: CalendarSelectionStep
  calendarPresets: DatePreset[]
  isCalendarOpen: boolean
  accounts: WBAccount[]
  selectedAccount: string
  selectedSegment: string
  segmentOptions: DashboardSegmentOption[]
  canApplySegmentFilter: boolean
  isBusy: boolean
  onCalendarOpenChange: (open: boolean) => void
  onCalendarDayClick: (day: Date) => void
  onPresetClick: (preset: DatePreset) => void
  onSelectedAccountChange: (value: string) => void
  onSelectedSegmentChange: (value: string) => void
  onRefresh: () => void
}

export function DashboardPeriodHeader({
  date,
  draftDate,
  calendarSelectionStep,
  calendarPresets,
  isCalendarOpen,
  accounts,
  selectedAccount,
  selectedSegment,
  segmentOptions,
  canApplySegmentFilter,
  isBusy,
  onCalendarOpenChange,
  onCalendarDayClick,
  onPresetClick,
  onSelectedAccountChange,
  onSelectedSegmentChange,
  onRefresh,
}: DashboardPeriodHeaderProps) {
  return (
    <section className="rounded-lg border border-slate-200 bg-white p-4 shadow-sm dark:border-border dark:bg-card">
      <div className="flex flex-col justify-between gap-4 xl:flex-row xl:items-center">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight sm:text-3xl">Состояние бизнеса на WB</h1>
          <p className="mt-1 text-sm text-slate-500">
            {formatPeriod(date)} · сравнение с прошлым периодом
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <Popover open={isCalendarOpen} onOpenChange={onCalendarOpenChange}>
            <PopoverTrigger asChild>
              <Button variant="outline" className="justify-start gap-2">
                <CalendarIcon className="h-4 w-4" />
                {formatPeriod(date)}
              </Button>
            </PopoverTrigger>
            <PopoverContent className="w-auto p-0" align="start">
              <div className="flex flex-col md:flex-row">
                <div className="border-b p-3 md:w-44 md:border-b-0 md:border-r">
                  <div className="px-2 pb-2 text-xs font-medium uppercase tracking-wide text-muted-foreground">
                    Быстрый период
                  </div>
                  <div className="grid gap-1 sm:grid-cols-2 md:grid-cols-1">
                    {calendarPresets.map((preset) => (
                      <Button
                        key={preset.key}
                        type="button"
                        variant="ghost"
                        size="sm"
                        className="justify-start"
                        onClick={() => onPresetClick(preset)}
                      >
                        {preset.label}
                      </Button>
                    ))}
                  </div>
                </div>
                <div>
                  <div className="border-b px-4 py-3 text-sm text-muted-foreground">
                    {calendarSelectionStep === "start"
                      ? "Выберите начало периода"
                      : "Выберите конец периода"}
                  </div>
                  <Calendar
                    initialFocus
                    mode="range"
                    defaultMonth={draftDate?.from ?? date?.from}
                    selected={draftDate}
                    onDayClick={onCalendarDayClick}
                    numberOfMonths={2}
                  />
                </div>
              </div>
            </PopoverContent>
          </Popover>

          {accounts.length > 1 ? (
            <Select value={selectedAccount} onValueChange={onSelectedAccountChange}>
              <SelectTrigger className="w-[180px]">
                <SelectValue placeholder="Аккаунт" />
              </SelectTrigger>
              <SelectContent>
                <SelectItem value="all">Все аккаунты</SelectItem>
                {accounts.map((account) => (
                  <SelectItem key={account.id} value={String(account.id)}>
                    {account.seller_id || `Аккаунт ${account.id}`}
                  </SelectItem>
                ))}
              </SelectContent>
            </Select>
          ) : null}

          {canApplySegmentFilter && segmentOptions.length > 0 ? (
            <Select value={selectedSegment} onValueChange={onSelectedSegmentChange}>
              <SelectTrigger className="w-[180px]">
                <SelectValue placeholder="Сегмент" />
              </SelectTrigger>
              <SelectContent>
                <SelectItem value="all">Все сегменты</SelectItem>
                {segmentOptions.map((segment) => (
                  <SelectItem key={segment.code} value={segment.code}>{segment.label}</SelectItem>
                ))}
              </SelectContent>
            </Select>
          ) : null}

          <Button onClick={onRefresh} disabled={isBusy} className="gap-2">
            <RefreshCw className={cn("h-4 w-4", isBusy && "animate-spin")} />
            Обновить
          </Button>
        </div>
      </div>
    </section>
  )
}
