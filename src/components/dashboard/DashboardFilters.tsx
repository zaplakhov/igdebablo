"use client"

import * as React from "react"
import { DateRange } from "react-day-picker"
import { Calendar as CalendarIcon, ChevronUp, ChevronDown } from "lucide-react"
import { format } from "date-fns"
import { ru } from "date-fns/locale"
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
import { Collapsible, CollapsibleContent, CollapsibleTrigger } from "@/components/ui/collapsible"
import { cn } from "@/lib/utils"
import { WBAccount } from "@/lib/api"
import { useLanguage } from "@/contexts/LanguageContext"

interface DashboardFiltersProps {
  date: DateRange | undefined
  onDateChange: (date: DateRange | undefined) => void
  selectedAccount: string
  onAccountChange: (account: string) => void
  selectedModel: string
  onModelChange: (model: string) => void
  aggregation: string
  onAggregationChange: (aggregation: string) => void
  wbAccounts: WBAccount[]
  models: { sku: string; name: string }[]
  isCollapsed?: boolean
  onCollapsedChange?: (collapsed: boolean) => void
}

/**
 * Компонент фильтров для дашборда
 * Вынесен в отдельный компонент для улучшения поддерживаемости
 */
export function DashboardFilters({
  date,
  onDateChange,
  selectedAccount,
  onAccountChange,
  selectedModel,
  onModelChange,
  aggregation,
  onAggregationChange,
  wbAccounts,
  models,
  isCollapsed = false,
  onCollapsedChange,
}: DashboardFiltersProps) {
  const { t } = useLanguage()

  return (
    <Collapsible open={!isCollapsed} onOpenChange={(open) => onCollapsedChange?.(!open)}>
      <div className="flex items-center justify-between mb-4">
        <h2 className="text-2xl font-bold">Фильтры</h2>
        <CollapsibleTrigger asChild>
          <Button variant="ghost" size="sm">
            {isCollapsed ? <ChevronDown className="h-4 w-4" /> : <ChevronUp className="h-4 w-4" />}
          </Button>
        </CollapsibleTrigger>
      </div>

      <CollapsibleContent>
        <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-4 mb-4">
          {/* Выбор дат */}
          <div className="space-y-2">
            <label className="text-sm font-medium">Период</label>
            <Popover>
              <PopoverTrigger asChild>
                <Button
                  id="date"
                  variant={"outline"}
                  className={cn(
                    "w-full justify-start text-left font-normal",
                    !date && "text-muted-foreground"
                  )}
                >
                  <CalendarIcon className="mr-2 h-4 w-4" />
                  {date?.from ? (
                    date.to ? (
                      <>
                        {format(date.from, "dd.MM.yyyy", { locale: ru })} -{" "}
                        {format(date.to, "dd.MM.yyyy", { locale: ru })}
                      </>
                    ) : (
                      format(date.from, "dd.MM.yyyy", { locale: ru })
                    )
                  ) : (
                    <span>Выберите период</span>
                  )}
                </Button>
              </PopoverTrigger>
              <PopoverContent className="w-auto p-0" align="start">
                <Calendar
                  initialFocus
                  mode="range"
                  defaultMonth={date?.from}
                  selected={date}
                  onSelect={onDateChange}
                  numberOfMonths={2}
                  locale={ru}
                />
              </PopoverContent>
            </Popover>
          </div>

          {/* Выбор аккаунта */}
          <div className="space-y-2">
            <label className="text-sm font-medium">Аккаунт WB</label>
            <Select value={selectedAccount} onValueChange={onAccountChange}>
              <SelectTrigger>
                <SelectValue placeholder="Все аккаунты" />
              </SelectTrigger>
              <SelectContent>
                <SelectItem value="all">Все аккаунты</SelectItem>
                {wbAccounts.map((account) => (
                  <SelectItem key={account.id} value={account.id.toString()}>
                    {account.seller_id || `Аккаунт #${account.id}`}
                  </SelectItem>
                ))}
              </SelectContent>
            </Select>
          </div>

          {/* Выбор модели */}
          <div className="space-y-2">
            <label className="text-sm font-medium">Тип доставки</label>
            <Select value={selectedModel} onValueChange={onModelChange}>
              <SelectTrigger>
                <SelectValue placeholder="Все типы" />
              </SelectTrigger>
              <SelectContent>
                <SelectItem value="all">Все типы</SelectItem>
                {models.map((model) => (
                  <SelectItem key={model.sku} value={model.sku}>
                    {model.name}
                  </SelectItem>
                ))}
              </SelectContent>
            </Select>
          </div>

          {/* Агрегация */}
          <div className="space-y-2">
            <label className="text-sm font-medium">Агрегация</label>
            <Select value={aggregation} onValueChange={onAggregationChange}>
              <SelectTrigger>
                <SelectValue />
              </SelectTrigger>
              <SelectContent>
                <SelectItem value="day">По дням</SelectItem>
                <SelectItem value="week">По неделям</SelectItem>
                <SelectItem value="month">По месяцам</SelectItem>
              </SelectContent>
            </Select>
          </div>
        </div>
      </CollapsibleContent>
    </Collapsible>
  )
}

