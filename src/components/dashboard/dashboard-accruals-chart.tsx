"use client"

import * as React from "react"
import {
  Area,
  AreaChart,
  CartesianGrid,
  Legend,
  Tooltip as RechartsTooltip,
  XAxis,
  YAxis,
} from "recharts"

import {
  Card,
  CardContent,
  CardHeader,
  CardTitle,
} from "@/components/ui/card"
import {
  ChartContainer,
  ChartTooltipContent,
} from "@/components/ui/chart"
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select"

import {
  accrualsChartConfig,
  money,
  type AccrualChartPoint,
  type Aggregation,
  type AggregationOption,
} from "./dashboard-page-utils"

export function AccrualsChart({
  data,
  aggregation,
  aggregationOptions,
  onAggregationChange,
}: {
  data: AccrualChartPoint[]
  aggregation: Aggregation
  aggregationOptions: AggregationOption[]
  onAggregationChange: (aggregation: Aggregation) => void
}) {
  const [activeSeries, setActiveSeries] = React.useState<Set<string>>(
    new Set(["Продажи", "Выручка", "Расходы", "Себестоимость", "Валовая прибыль", "Возвраты"])
  )

  return (
    <Card className="rounded-lg border-slate-200 bg-white shadow-sm dark:border-border dark:bg-card">
      <CardHeader className="gap-4 sm:flex-row sm:items-center sm:justify-between">
        <CardTitle>Динамика продаж</CardTitle>
        <Select value={aggregation} onValueChange={(value) => onAggregationChange(value as Aggregation)}>
          <SelectTrigger className="w-full sm:w-[170px]">
            <SelectValue placeholder="Агрегация" />
          </SelectTrigger>
          <SelectContent>
            {aggregationOptions.map((option) => (
              <SelectItem key={option.value} value={option.value} disabled={option.disabled}>
                {option.label}
              </SelectItem>
            ))}
          </SelectContent>
        </Select>
      </CardHeader>
      <CardContent className="h-[400px] w-full">
        {data.length === 0 ? (
          <div className="flex h-full items-center justify-center text-muted-foreground">
            <p>Нет данных для отображения. Подключите аккаунт Wildberries и синхронизируйте данные.</p>
          </div>
        ) : (
          <ChartContainer config={accrualsChartConfig} className="h-full w-full">
            <AreaChart data={data} margin={{ top: 10, right: 30, left: 30, bottom: 0 }}>
              <CartesianGrid strokeDasharray="3 3" vertical={false} stroke="hsl(var(--muted-foreground) / 0.2)" />
              <XAxis
                dataKey="week"
                tick={{ fill: "hsl(var(--muted-foreground))", fontSize: 12 }}
                axisLine={false}
                tickLine={false}
                interval={aggregation === "day" ? 0 : aggregation === "week" ? 0 : "preserveStartEnd"}
              />
              <YAxis
                tickFormatter={(value) => `${Math.round(Number(value) / 1000)}K`}
                tick={{ fill: "hsl(var(--muted-foreground))" }}
                axisLine={false}
                tickLine={false}
              />
              <RechartsTooltip
                content={
                  <ChartTooltipContent
                    indicator="line"
                    formatter={(value, name) => (
                      <div className="flex items-center gap-2">
                        <div
                          className="h-2.5 w-2.5 rounded-full"
                          style={{
                            backgroundColor:
                              accrualsChartConfig[name as keyof typeof accrualsChartConfig].color,
                          }}
                        />
                        <span className="text-muted-foreground">{name}:</span>
                        <span className="font-bold">{money(Number(value) || 0)}</span>
                      </div>
                    )}
                  />
                }
              />
              <Legend
                wrapperStyle={{ paddingTop: "20px", cursor: "pointer" }}
                onClick={(event) => {
                  const dataKey = String(event.dataKey || event.value || "")
                  if (!dataKey) return
                  setActiveSeries((previous) => {
                    const next = new Set(previous)
                    if (next.has(dataKey)) {
                      next.delete(dataKey)
                    } else {
                      next.add(dataKey)
                    }
                    return next
                  })
                }}
                formatter={(value: string, entry) => {
                  const dataKey = String(entry.dataKey || value)
                  const isActive = activeSeries.has(dataKey)
                  return (
                    <span
                      style={{
                        cursor: "pointer",
                        color: isActive ? "inherit" : "#999",
                        opacity: isActive ? 1 : 0.5,
                        userSelect: "none",
                      }}
                    >
                      {value}
                    </span>
                  )
                }}
              />
              <Area
                key="area-продажи"
                type={aggregation === "day" ? "linear" : "monotone"}
                dataKey="Продажи"
                stackId="1"
                stroke={accrualsChartConfig.Продажи.color}
                fill={accrualsChartConfig.Продажи.color}
                fillOpacity={activeSeries.has("Продажи") ? 0.6 : 0}
                strokeOpacity={activeSeries.has("Продажи") ? 1 : 0}
                hide={!activeSeries.has("Продажи")}
              />
              <Area
                key="area-выручка"
                type={aggregation === "day" ? "linear" : "monotone"}
                dataKey="Выручка"
                stackId="1"
                stroke={accrualsChartConfig.Выручка.color}
                fill={accrualsChartConfig.Выручка.color}
                fillOpacity={activeSeries.has("Выручка") ? 0.6 : 0}
                strokeOpacity={activeSeries.has("Выручка") ? 1 : 0}
                hide={!activeSeries.has("Выручка")}
              />
              <Area
                key="area-расходы"
                type={aggregation === "day" ? "linear" : "monotone"}
                dataKey="Расходы"
                stackId="1"
                stroke={accrualsChartConfig.Расходы.color}
                fill={accrualsChartConfig.Расходы.color}
                fillOpacity={activeSeries.has("Расходы") ? 0.6 : 0}
                strokeOpacity={activeSeries.has("Расходы") ? 1 : 0}
                hide={!activeSeries.has("Расходы")}
              />
              <Area
                key="area-себестоимость"
                type={aggregation === "day" ? "linear" : "monotone"}
                dataKey="Себестоимость"
                stackId="1"
                stroke={accrualsChartConfig.Себестоимость.color}
                fill={accrualsChartConfig.Себестоимость.color}
                fillOpacity={activeSeries.has("Себестоимость") ? 0.6 : 0}
                strokeOpacity={activeSeries.has("Себестоимость") ? 1 : 0}
                hide={!activeSeries.has("Себестоимость")}
              />
              <Area
                key="area-валовая-прибыль"
                type={aggregation === "day" ? "linear" : "monotone"}
                dataKey="Валовая прибыль"
                stackId="1"
                stroke={accrualsChartConfig["Валовая прибыль"].color}
                fill={accrualsChartConfig["Валовая прибыль"].color}
                fillOpacity={activeSeries.has("Валовая прибыль") ? 0.6 : 0}
                strokeOpacity={activeSeries.has("Валовая прибыль") ? 1 : 0}
                hide={!activeSeries.has("Валовая прибыль")}
              />
              <Area
                key="area-возвраты"
                type={aggregation === "day" ? "linear" : "monotone"}
                dataKey="Возвраты"
                stackId="1"
                stroke={accrualsChartConfig.Возвраты.color}
                fill={accrualsChartConfig.Возвраты.color}
                fillOpacity={activeSeries.has("Возвраты") ? 0.6 : 0}
                strokeOpacity={activeSeries.has("Возвраты") ? 1 : 0}
                hide={!activeSeries.has("Возвраты")}
              />
            </AreaChart>
          </ChartContainer>
        )}
      </CardContent>
    </Card>
  )
}
