"use client"

import * as React from "react"
import { format } from "date-fns"
import { ru } from "date-fns/locale"
import { Calendar as CalendarIcon, ChevronUp, ChevronDown, BarChart3, Package, RefreshCw, ShieldAlert } from "lucide-react"
import {
  getNotificationBackoffUntil,
  getNotificationRequestLockUntil,
  NOTIFICATION_BACKOFF_MS,
  setNotificationBackoffUntil,
} from "@/components/common/notification-bell"
import {
  formatNotificationDate,
  getNotificationLifecycleKey,
  prioritizeNotificationHistory,
} from "@/components/common/notification-center-sheet"
import { DateRange } from "react-day-picker"
import {
  AreaChart,
  Area,
  BarChart,
  Bar,
  PieChart,
  Pie,
  Cell,
  XAxis,
  YAxis,
  Tooltip as RechartsTooltip,
  CartesianGrid,
  Legend,
  Sector,
} from "recharts"
import {
  Card,
  CardContent,
  CardHeader,
  CardTitle,
  CardDescription,
} from "@/components/ui/card"
import { Badge } from "@/components/ui/badge"
import {
  ChartContainer,
  ChartTooltipContent,
} from "@/components/ui/chart"
import { Button } from "@/components/ui/button"
import { Calendar } from "@/components/ui/calendar"
import {
  Popover,
  PopoverContent,
  PopoverTrigger,
} from "@/components/ui/popover"
import {
  Tooltip,
  TooltipContent,
  TooltipProvider,
  TooltipTrigger,
} from "@/components/ui/tooltip"
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select"
import {
  Tabs,
  TabsContent,
  TabsList,
  TabsTrigger,
} from "@/components/ui/tabs"
import { cn } from "@/lib/utils"
import { api, DashboardKPIs, SalesData, User } from "@/lib/api"
import { useToast } from "@/hooks/use-toast"
import { useRouter } from "next/navigation"
import { checkAuth } from "@/lib/auth"
import { useLanguage } from "@/contexts/LanguageContext"
import type { NotificationLogResponse, NotificationUnreadSummaryResponse } from "@/types/api-contract"

// Конфигурация для графиков
const accrualsChartConfig = {
  Продажи: { color: "#3b82f6" },
  Выручка: { color: "#8b5cf6" },
  Расходы: { color: "#ec4899" },
  Себестоимость: { color: "#f9a8d4" },
  "Валовая прибыль": { color: "#10b981" },
  Возвраты: { color: "#f59e0b" },
};

const expensesChartConfig = {
  Себестоимость: { label: "Себестоимость", color: "#d8b4fe" },
  Логистика: { label: "Логистика", color: "#be185d" },
  Комиссии: { label: "Комиссии", color: "#0d9488" },
  Хранение: { label: "Хранение", color: "#facc15" },
  Реклама: { label: "Реклама", color: "#a3e635" },
  Эквайринг: { label: "Эквайринг", color: "#22d3ee" },
  Штрафы: { label: "Штрафы", color: "#ef4444" },
};

type AccrualChartPoint = {
  week: string
  "Продажи": number
  "Выручка": number
  "Расходы": number
  "Себестоимость": number
  "Валовая прибыль": number
  "Возвраты": number
}

type ExpensesChartPoint = {
  week: string
  "Себестоимость": number
  "Логистика": number
  "Комиссии": number
  "Хранение": number
  "Реклама": number
  "Эквайринг": number
  "Штрафы": number
}


export default function DashboardPage() {
  const router = useRouter()
  const { toast } = useToast()
  const { t, language } = useLanguage()
  const [date, setDate] = React.useState<DateRange | undefined>(undefined)
  const [isCalendarOpen, setIsCalendarOpen] = React.useState(false)
  const [isSelectingRange, setIsSelectingRange] = React.useState(false)
  const [kpis, setKpis] = React.useState<DashboardKPIs | null>(null)
  const [prevKpis, setPrevKpis] = React.useState<DashboardKPIs | null>(null)
  const [isLoading, setIsLoading] = React.useState(true)
  const [selectedAccount, setSelectedAccount] = React.useState<string>("all")
  const [selectedModel, setSelectedModel] = React.useState<string>("all")
  const [aggregation, setAggregation] = React.useState<string>("week")
  const [accrualsChartData, setAccrualsChartData] = React.useState<AccrualChartPoint[]>([])
  const [expensesChartData, setExpensesChartData] = React.useState<ExpensesChartPoint[]>([])
  const [activeSeries, setActiveSeries] = React.useState<Set<string>>(
    new Set(["Продажи", "Выручка", "Расходы", "Себестоимость", "Валовая прибыль", "Возвраты"])
  )
  const [activeExpensesSeries, setActiveExpensesSeries] = React.useState<Set<string>>(
    new Set(["Себестоимость", "Логистика", "Комиссии", "Хранение", "Реклама", "Эквайринг", "Штрафы"])
  )
  const [activePieSegment, setActivePieSegment] = React.useState<string | null>(null)

  // Данные для селекторов
  const [salesData, setSalesData] = React.useState<SalesData[]>([])
  const [models, setModels] = React.useState<{ sku: string, name: string }[]>([])
  const [user, setUser] = React.useState<User | null>(null)
  const [notificationHistory, setNotificationHistory] = React.useState<NotificationLogResponse[]>([])
  const [notificationSummary, setNotificationSummary] = React.useState<NotificationUnreadSummaryResponse | null>(null)
  const [isNotificationsLoading, setIsNotificationsLoading] = React.useState(true)
  const [notificationHistoryLimit, setNotificationHistoryLimit] = React.useState(50)
  const isNotificationRequestInFlightRef = React.useRef(false)
  const notificationRetryTimeoutRef = React.useRef<number | null>(null)
  const segmentation = kpis?.segmentation
  const supportsGlobalSegmentFilter = segmentation?.supports_global_segment_filter ?? false
  const canApplySegmentFilter = supportsGlobalSegmentFilter && models.length > 0

  // Вспомогательная функция для логирования (только для админов)
  const debugLog = React.useCallback((...args: any[]) => {
    if (user?.is_admin) {
      console.log(...args)
    }
  }, [user?.is_admin])

  // Инициализируем состояние фильтров из localStorage при первой загрузке
  const [isFiltersCollapsed, setIsFiltersCollapsed] = React.useState(() => {
    if (typeof window === 'undefined') return false
    try {
      const savedFiltersCollapsed = localStorage.getItem('dashboard_filtersCollapsed')
      if (savedFiltersCollapsed !== null) {
        return JSON.parse(savedFiltersCollapsed)
      }
    } catch (error) {
      console.error('Ошибка загрузки состояния фильтров из localStorage:', error)
    }
    return false
  })

  // Ref для отслеживания предыдущего состояния диапазона
  const prevDateRef = React.useRef<DateRange | undefined>(date)
  // Ref для хранения последней кликнутой даты (используем ref для синхронного доступа)
  const lastClickedDateRef = React.useRef<Date | null>(null)
  // Флаг для отслеживания, что мы начали новый выбор из onDayClick
  const isResettingFromDayClickRef = React.useRef<boolean>(false)
  // Флаг для отслеживания, что мы загрузили состояния из localStorage
  const hasLoadedFromStorageRef = React.useRef<boolean>(false)
  // Ref для хранения времени последнего обновления данных
  const lastUpdateTimeRef = React.useRef<number>(Date.now())
  // Флаг для отслеживания процесса обновления
  const [isRefreshing, setIsRefreshing] = React.useState(false)

  React.useEffect(() => {
    const nextModels = (segmentation?.available_segments ?? []).map((segment) => ({
      sku: segment.code,
      name: segment.label,
    }))

    setModels(nextModels)

    if (!supportsGlobalSegmentFilter && selectedModel !== "all") {
      setSelectedModel("all")
    }
  }, [segmentation, selectedModel, supportsGlobalSegmentFilter])

  const loadNotifications = React.useCallback(async (options?: { force?: boolean }) => {
    if (!options?.force) {
      const lockUntil = getNotificationRequestLockUntil()
      if (lockUntil > Date.now()) {
        if (notificationRetryTimeoutRef.current === null) {
          notificationRetryTimeoutRef.current = window.setTimeout(() => {
            notificationRetryTimeoutRef.current = null
            void loadNotifications()
          }, Math.min(lockUntil - Date.now(), 300))
        }
        setIsNotificationsLoading(false)
        return
      }
    }

    if (!options?.force && Date.now() < getNotificationBackoffUntil()) {
      setIsNotificationsLoading(false)
      return
    }

    if (isNotificationRequestInFlightRef.current) {
      return
    }

    isNotificationRequestInFlightRef.current = true
    setIsNotificationsLoading(true)

    try {
      const [summary, history] = await Promise.all([
        api.notifications.getUnreadSummary(),
        api.notifications.getHistory(notificationHistoryLimit, 0),
      ])
      setNotificationBackoffUntil(0)
      setNotificationSummary(summary)
      setNotificationHistory(history)
    } catch {
      setNotificationBackoffUntil(Date.now() + NOTIFICATION_BACKOFF_MS)
      setNotificationSummary(null)
      setNotificationHistory([])
    } finally {
      isNotificationRequestInFlightRef.current = false
      setIsNotificationsLoading(false)
    }
  }, [notificationHistoryLimit])

  React.useEffect(() => {
    void loadNotifications()

    return () => {
      if (notificationRetryTimeoutRef.current !== null) {
        window.clearTimeout(notificationRetryTimeoutRef.current)
      }
    }
  }, [loadNotifications])

  // Загрузка сохраненных состояний из localStorage
  React.useEffect(() => {
    try {
      // Состояние фильтров уже загружено при инициализации useState
      // Устанавливаем флаг сразу, так как фильтры уже загружены
      hasLoadedFromStorageRef.current = true

      // Загружаем выбранный интервал дат
      const savedDate = localStorage.getItem('dashboard_date')
      if (savedDate) {
        const parsedDate = JSON.parse(savedDate)
        if (parsedDate.from && parsedDate.to) {
          const dateRange = {
            from: new Date(parsedDate.from),
            to: new Date(parsedDate.to),
          }
          setDate(dateRange)
          prevDateRef.current = dateRange
        }
      } else {
        // Если нет сохраненной даты, устанавливаем дефолтную
        const initialDate = {
          from: new Date(new Date().setDate(new Date().getDate() - 30)),
          to: new Date(),
        }
        setDate(initialDate)
        prevDateRef.current = initialDate
      }

      // Загружаем выбранный аккаунт
      const savedAccount = localStorage.getItem('dashboard_selectedAccount')
      if (savedAccount !== null) {
        setSelectedAccount(savedAccount)
      }

      // Загружаем выбранную модель
      const savedModel = localStorage.getItem('dashboard_selectedModel')
      if (savedModel !== null) {
        setSelectedModel(savedModel)
      }

      // Загружаем тип агрегации
      const savedAggregation = localStorage.getItem('dashboard_aggregation')
      if (savedAggregation !== null) {
        setAggregation(savedAggregation)
      }
    } catch (error) {
      console.error('Ошибка загрузки состояний из localStorage:', error)
      // В случае ошибки устанавливаем дефолтные значения
      const initialDate = {
        from: new Date(new Date().setDate(new Date().getDate() - 30)),
        to: new Date(),
      }
      setDate(initialDate)
      prevDateRef.current = initialDate
    }
  }, [])

  // Синхронизация ref с состоянием date
  React.useEffect(() => {
    prevDateRef.current = date
  }, [date])

  // Сохранение состояния фильтров в localStorage
  React.useEffect(() => {
    // Не сохраняем при первой загрузке, только после того как загрузили из localStorage
    if (!hasLoadedFromStorageRef.current) return

    try {
      localStorage.setItem('dashboard_filtersCollapsed', JSON.stringify(isFiltersCollapsed))
    } catch (error) {
      console.error('Ошибка сохранения состояния фильтров:', error)
    }
  }, [isFiltersCollapsed])

  // Сохранение выбранного интервала дат в localStorage
  React.useEffect(() => {
    try {
      if (date?.from && date?.to) {
        localStorage.setItem('dashboard_date', JSON.stringify({
          from: date.from.toISOString(),
          to: date.to.toISOString(),
        }))
      }
    } catch (error) {
      console.error('Ошибка сохранения даты:', error)
    }
  }, [date])

  // Сохранение выбранного аккаунта в localStorage
  React.useEffect(() => {
    try {
      localStorage.setItem('dashboard_selectedAccount', selectedAccount)
    } catch (error) {
      console.error('Ошибка сохранения аккаунта:', error)
    }
  }, [selectedAccount])

  // Сохранение выбранной модели в localStorage
  React.useEffect(() => {
    try {
      localStorage.setItem('dashboard_selectedModel', selectedModel)
    } catch (error) {
      console.error('Ошибка сохранения модели:', error)
    }
  }, [selectedModel])

  // Сохранение типа агрегации в localStorage
  React.useEffect(() => {
    try {
      localStorage.setItem('dashboard_aggregation', aggregation)
    } catch (error) {
      console.error('Ошибка сохранения агрегации:', error)
    }
  }, [aggregation])

  // Обработчик выбора дат в календаре
  const handleDateSelect = React.useCallback((range: DateRange | undefined) => {
    const prevDate = prevDateRef.current

    // Нормализуем время для сравнения (только дата, без времени)
    const normalizeDate = (d: Date) => {
      const normalized = new Date(d)
      normalized.setHours(0, 0, 0, 0)
      return normalized.getTime()
    }

    // Если мы начали новый выбор из onDayClick, игнорируем этот вызов из onSelect
    if (isResettingFromDayClickRef.current) {
      isResettingFromDayClickRef.current = false
      // Проверяем, что range соответствует нашему новому выбору
      if (range?.from && lastClickedDateRef.current &&
        normalizeDate(range.from) === normalizeDate(lastClickedDateRef.current)) {
        // Это правильный вызов, продолжаем обработку
        lastClickedDateRef.current = null
      } else {
        // Игнорируем этот вызов, так как мы уже установили новый диапазон из onDayClick
        return
      }
    }

    // Если уже есть полный диапазон и пользователь кликает на новую дату (не продолжая текущий выбор),
    // ВСЕГДА начинаем новый выбор с кликнутой даты
    if (prevDate?.from && prevDate?.to && range?.from && !isSelectingRange) {
      // Если to был сброшен (undefined) - это означает, что react-day-picker сбросил диапазон,
      // ВСЕГДА начинаем новый выбор с кликнутой даты
      if (!range.to) {
        // Используем кликнутую дату из lastClickedDateRef, если она есть
        // Если ее еще нет (onDayClick еще не вызван), используем range.from
        // Но если range.from равен предыдущей дате начала, это означает, что react-day-picker
        // вернул старую дату, и нам нужно подождать onDayClick
        const clickedDate = lastClickedDateRef.current
        const prevFromTimeNormalized = normalizeDate(prevDate.from)
        const rangeFromTimeNormalized = normalizeDate(range.from)

        if (clickedDate) {
          // Используем кликнутую дату из onDayClick
          setDate({ from: clickedDate, to: undefined })
          setIsSelectingRange(true)
          prevDateRef.current = { from: clickedDate, to: undefined }
          lastClickedDateRef.current = null
          return
        } else if (rangeFromTimeNormalized !== prevFromTimeNormalized) {
          // range.from отличается от предыдущей даты начала, используем его
          setDate({ from: range.from, to: undefined })
          setIsSelectingRange(true)
          prevDateRef.current = { from: range.from, to: undefined }
          return
        } else {
          // range.from остался старым, но to стал undefined
          // Это означает, что onDayClick еще не вызван или был вызван после onSelect
          // В этом случае не делаем ничего, ждем следующего вызова с lastClickedDateRef
          // Или используем range.from временно (хотя он старый)
          // Но лучше подождать onDayClick - не делаем ничего здесь
          return
        }
      }

      // Если to был установлен, но отличается от предыдущего to - также начинаем новый выбор
      if (range.to && normalizeDate(range.to) !== normalizeDate(prevDate.to)) {
        const clickedDate = lastClickedDateRef.current || range.from
        setDate({ from: clickedDate, to: undefined })
        setIsSelectingRange(true)
        prevDateRef.current = { from: clickedDate, to: undefined }
        lastClickedDateRef.current = null
        return
      }
    }

    setDate(range)
    prevDateRef.current = range

    // Логика: первый клик устанавливает from (и сбрасывает to),
    // второй клик устанавливает to и закрывает календарь
    if (range?.from && !range?.to) {
      // Первый клик - начало выбора диапазона
      setIsSelectingRange(true)
    } else if (range?.from && range?.to && isSelectingRange) {
      // Второй клик - конец диапазона, закрываем календарь
      setIsSelectingRange(false)
      setTimeout(() => setIsCalendarOpen(false), 300)
    }
  }, [isSelectingRange])

  // Проверка аутентификации и загрузка данных
  // Загрузка данных пользователя
  React.useEffect(() => {
    const loadUserData = async () => {
      const isAuth = await checkAuth()
      if (!isAuth) {
        router.push("/")
        return
      }

      try {
        const userData = await api.auth.getMe()
        setUser(userData)
      } catch (error: any) {
        console.error("Ошибка загрузки данных пользователя:", error)
        if (error.message?.includes('401') || error.message?.includes('Not authenticated')) {
          router.push("/")
        }
      }
    }
    loadUserData()
  }, [router])

  // Загрузка данных о продажах для получения моделей
  React.useEffect(() => {
    if (!date?.from || !date?.to) return

    const loadSalesData = async () => {
      // Проверяем авторизацию перед загрузкой данных
      const isAuth = await checkAuth()
      if (!isAuth) {
        router.push("/")
        return
      }

      try {
        const dateFrom = format(date.from!, "yyyy-MM-dd")
        const dateTo = format(date.to!, "yyyy-MM-dd")
        const accountId = selectedAccount !== "all" ? parseInt(selectedAccount) : undefined
        const deliveryType = canApplySegmentFilter && selectedModel !== "all" ? selectedModel : undefined
        const sales = await api.wb.getSales({
          dateFrom: dateFrom,
          dateTo: dateTo,
          accountId: accountId,
          deliveryType: deliveryType,
        })
        debugLog("Продажи загружены для периода:", {
          dateFrom,
          dateTo,
          count: sales.length,
          dates: sales.slice(0, 5).map(s => s.sale_dt)
        })
        setSalesData(sales)
        // Обновляем время последнего обновления
        lastUpdateTimeRef.current = Date.now()
      } catch (error: any) {
        console.error("Ошибка загрузки продаж:", error)
        // Если ошибка авторизации, перенаправляем на страницу входа
        if (error.message?.includes('401') || error.message?.includes('Not authenticated') || error.message?.includes('Не удалось подтвердить')) {
          router.push("/")
        }
      }
    }
    loadSalesData()
  }, [canApplySegmentFilter, date, selectedAccount, selectedModel])

  // Загрузка KPI (с индикатором загрузки)
  React.useEffect(() => {
    if (!date?.from || !date?.to) return

    const loadData = async () => {
      setIsLoading(true)
      try {
        const dateFrom = format(date.from!, "yyyy-MM-dd")
        const dateTo = format(date.to!, "yyyy-MM-dd")
        const accountId = selectedAccount !== "all" ? parseInt(selectedAccount) : undefined
        const deliveryType = canApplySegmentFilter && selectedModel !== "all" ? selectedModel : undefined

        // Загружаем данные за текущий период
        const data = await api.wb.getDashboardKPIs(dateFrom, dateTo, accountId, deliveryType)
        debugLog("KPI загружены для периода:", {
          dateFrom,
          dateTo,
          accountId,
          deliveryType,
          sales: data.sales,
          revenue: data.revenue,
          expenses: data.expenses
        })
        setKpis(data)
        // Обновляем время последнего обновления
        lastUpdateTimeRef.current = Date.now()

        // Если данных нет, показываем подсказку о синхронизации
        if (data.sales === 0 && data.revenue === 0 && data.expenses === 0) {
          console.warn(`Нет данных для периода ${dateFrom} - ${dateTo}. Возможно, нужно синхронизировать данные.`)
          toast({
            title: "Нет данных за выбранный период",
            description: `Для периода ${dateFrom} - ${dateTo} нет данных. Данные синхронизируются автоматически.`,
            variant: "default",
            duration: 5000,
          })
        }

        // Загружаем данные за предыдущий период для сравнения
        // Вычисляем длительность текущего периода в днях (включая оба дня)
        const periodDays = Math.ceil((date.to!.getTime() - date.from!.getTime()) / (1000 * 60 * 60 * 24)) + 1

        // Предыдущий период: от (date.from - periodDays) до (date.from - 1)
        // Например: если текущий период 15.12-21.12 (7 дней), то предыдущий 08.12-14.12 (7 дней)
        const prevDateTo = new Date(date.from!)
        prevDateTo.setDate(prevDateTo.getDate() - 1)
        const prevDateFrom = new Date(date.from!)
        prevDateFrom.setDate(prevDateFrom.getDate() - periodDays)

        try {
          const prevData = await api.wb.getDashboardKPIs(
            format(prevDateFrom, "yyyy-MM-dd"),
            format(prevDateTo, "yyyy-MM-dd"),
            accountId,
            deliveryType
          )
          debugLog("Предыдущий период загружен:", {
            from: format(prevDateFrom, "yyyy-MM-dd"),
            to: format(prevDateTo, "yyyy-MM-dd"),
            sales: prevData.sales
          })
          setPrevKpis(prevData)
        } catch (error) {
          // Игнорируем ошибки загрузки предыдущего периода
          console.error("Ошибка загрузки предыдущего периода:", {
            from: format(prevDateFrom, "yyyy-MM-dd"),
            to: format(prevDateTo, "yyyy-MM-dd"),
            error
          })
          setPrevKpis(null)
        }
      } catch (error: any) {
        toast({
          title: "Ошибка загрузки данных",
          description: error.message || "Не удалось загрузить данные",
          variant: "destructive",
        })
      } finally {
        setIsLoading(false)
      }
    }

    loadData()
  }, [canApplySegmentFilter, date, selectedAccount, selectedModel, toast])

  // Функция для перезагрузки всех данных
  const refreshData = React.useCallback(async () => {
    if (!date?.from || !date?.to) return

    setIsRefreshing(true)
    try {
      const dateFrom = format(date.from!, "yyyy-MM-dd")
      const dateTo = format(date.to!, "yyyy-MM-dd")
      const accountId = selectedAccount !== "all" ? parseInt(selectedAccount) : undefined
      const deliveryType = canApplySegmentFilter && selectedModel !== "all" ? selectedModel : undefined

      // Загружаем KPI и продажи параллельно
      const [kpiData, sales] = await Promise.all([
        api.wb.getDashboardKPIs(dateFrom, dateTo, accountId, deliveryType),
        api.wb.getSales({
          date_from: dateFrom,
          date_to: dateTo,
          wb_account_id: accountId,
          deliveryType,
        })
      ])

      debugLog("Обновление данных через refreshData:", {
        kpiData,
        advertising: kpiData?.advertising,
        expenses: kpiData?.expenses,
        salesCount: sales.length
      })

      setKpis(kpiData)
      setSalesData(sales)

      // Загружаем данные за предыдущий период для сравнения
      const periodDays = Math.ceil((date.to!.getTime() - date.from!.getTime()) / (1000 * 60 * 60 * 24)) + 1
      const prevDateTo = new Date(date.from!)
      prevDateTo.setDate(prevDateTo.getDate() - 1)
      const prevDateFrom = new Date(date.from!)
      prevDateFrom.setDate(prevDateFrom.getDate() - periodDays)

      try {
        const prevData = await api.wb.getDashboardKPIs(
          format(prevDateFrom, "yyyy-MM-dd"),
          format(prevDateTo, "yyyy-MM-dd"),
          accountId
        )
        setPrevKpis(prevData)
      } catch (error) {
        console.error("Ошибка загрузки предыдущего периода:", error)
        setPrevKpis(null)
      }

      // Обновляем время последнего обновления
      lastUpdateTimeRef.current = Date.now()

      toast({
        title: "Данные обновлены",
        description: "KPI и графики обновлены с последними данными",
        variant: "default",
        duration: 2000,
      })
    } catch (error: any) {
      console.error("Ошибка обновления данных:", error)
      toast({
        title: "Ошибка обновления",
        description: error.message || "Не удалось обновить данные",
        variant: "destructive",
      })
    } finally {
      setIsRefreshing(false)
    }
  }, [canApplySegmentFilter, date, selectedAccount, selectedModel, toast])

  // Автоматическое обновление при фокусе на вкладку (если прошло более 30 секунд)
  React.useEffect(() => {
    const handleFocus = () => {
      const timeSinceLastUpdate = Date.now() - lastUpdateTimeRef.current
      // Обновляем только если прошло более 30 секунд с последнего обновления
      if (timeSinceLastUpdate > 30000) {
        refreshData()
      }
    }

    window.addEventListener('focus', handleFocus)
    return () => window.removeEventListener('focus', handleFocus)
  }, [refreshData])

  // Формирование данных для графиков на основе salesData
  React.useEffect(() => {
    if (salesData.length === 0) {
      setAccrualsChartData([])
      setExpensesChartData([])
      return
    }

    // Сначала фильтруем дубликаты (та же логика, что и в KPI на бэкенде)
    // Используем operation_type для определения типа операции
    const uniqueSalesDataForChart = new Map<string, SalesData>()
    salesData.forEach(sale => {
      // Пропускаем записи с пустым nm_id
      if (!sale.nm_id || sale.nm_id.trim() === "") return

      // Определяем тип операции на основе классификации
      const opType = sale.operation_type || 'sale'
      const isSale = opType === 'sale'
      const isReturn = opType === 'return'
      const isLogisticsDelivery = opType === 'logistics_delivery'
      const isStorage = opType === 'storage'
      const isPenalty = opType === 'penalty'

      // Используем srid как самый надежный ключ, если он есть
      let recordKey = ''
      if (sale.srid) {
        recordKey = `${sale.srid}_${opType}`
      } else {
        recordKey = isSale || isReturn || isLogisticsDelivery || isStorage || isPenalty
          ? `${sale.nm_id || '0'}_${sale.sale_dt}_${opType}_${sale.id}`
          : `${sale.nm_id || '0'}_${sale.sale_dt}_${sale.quantity}_${sale.id}`
      }

      const salePrice = Number(sale.price) || 0

      // Если запись с таким ключом уже есть, выбираем ту, у которой больше цена
      if (uniqueSalesDataForChart.has(recordKey)) {
        const existing = uniqueSalesDataForChart.get(recordKey)!
        const existingPrice = Number(existing.price) || 0

        if (isReturn) {
          // Для возвратов выбираем запись с большим абсолютным значением суммы
          const existingAmount = Math.abs(existingPrice * (Number(existing.quantity) || 0))
          const currentAmount = Math.abs(salePrice * (Number(sale.quantity) || 0))
          if (currentAmount > existingAmount) {
            uniqueSalesDataForChart.set(recordKey, sale)
          }
        } else if (salePrice > existingPrice) {
          // Для остальных выбираем с большей ценой (актуально для продаж)
          uniqueSalesDataForChart.set(recordKey, sale)
        }
      } else {
        uniqueSalesDataForChart.set(recordKey, sale)
      }
    })

    // Группируем данные в зависимости от выбранной агрегации
    const groupedData = new Map<string, {
      sales: number;
      revenue: number;
      expenses: number;
      costPrice: number;
      profit: number;
      returns: number;
    }>()

    uniqueSalesDataForChart.forEach(sale => {
      const saleDate = new Date(sale.sale_dt)
      let groupKey: string

      if (aggregation === "day") {
        // Группировка по дням
        groupKey = format(saleDate, "dd.MM", { locale: ru })
      } else if (aggregation === "week") {
        // Группировка по неделям (понедельник)
        const weekStart = new Date(saleDate)
        const day = saleDate.getDay()
        const diff = saleDate.getDate() - day + (day === 0 ? -6 : 1)
        weekStart.setDate(diff)
        weekStart.setHours(0, 0, 0, 0)
        // Вычисляем конец недели (воскресенье)
        const weekEnd = new Date(weekStart)
        weekEnd.setDate(weekStart.getDate() + 6)
        weekEnd.setHours(23, 59, 59, 999)

        // Фильтруем: включаем только те недели, которые пересекаются с выбранным интервалом
        if (date?.from && date?.to) {
          const dateFrom = new Date(date.from)
          dateFrom.setHours(0, 0, 0, 0)
          const dateTo = new Date(date.to)
          dateTo.setHours(23, 59, 59, 999)

          // Проверяем пересечение: неделя пересекается с интервалом, если
          // weekStart <= dateTo && weekEnd >= dateFrom
          if (weekStart > dateTo || weekEnd < dateFrom) {
            return // Пропускаем эту запись, так как неделя не пересекается с выбранным интервалом
          }
        }

        // Формат: только дата начала недели (старый формат)
        groupKey = format(weekStart, "dd.MM", { locale: ru })
      } else {
        // Группировка по месяцам
        const saleMonth = new Date(saleDate.getFullYear(), saleDate.getMonth(), 1)
        const saleMonthEnd = new Date(saleDate.getFullYear(), saleDate.getMonth() + 1, 0, 23, 59, 59, 999)

        // Фильтруем: включаем только те месяцы, которые пересекаются с выбранным интервалом
        if (date?.from && date?.to) {
          const dateFrom = new Date(date.from)
          dateFrom.setHours(0, 0, 0, 0)
          const dateTo = new Date(date.to)
          dateTo.setHours(23, 59, 59, 999)

          // Проверяем пересечение: месяц пересекается с интервалом, если
          // saleMonth <= dateTo && saleMonthEnd >= dateFrom
          if (saleMonth > dateTo || saleMonthEnd < dateFrom) {
            return // Пропускаем эту запись, так как месяц не пересекается с выбранным интервалом
          }
        }

        groupKey = format(saleDate, "MM.yyyy", { locale: ru })
      }

      const existing = groupedData.get(groupKey) || {
        sales: 0, revenue: 0, expenses: 0, costPrice: 0, profit: 0, returns: 0
      }

      // Определяем тип операции на основе классификации
      const opType = sale.operation_type || 'sale'
      const isSale = opType === 'sale' && Number(sale.quantity) > 0
      const isReturn = opType === 'return' || (sale.quantity && Number(sale.quantity) < 0)
      const isStorage = opType === 'storage'
      const isPenalty = opType === 'penalty'
      const isReimbursement = opType === 'reimbursement' || opType === 'pvz_reimbursement'


      const quantity = Math.abs(Number(sale.quantity)) || 0
      const salePrice = Number(sale.price) || 0
      const saleAmount = salePrice * quantity

      // Извлекаем расходы
      // Используем Math.max чтобы избежать двойного счета между logistics и delivery_rub
      const logistics = Math.max(Number(sale.logistics) || 0, Number(sale.delivery_rub) || 0)
      const commission = Number(sale.commission) || 0
      const storageFee = (Number(sale.storage_fee) || 0) + (isStorage && Number(sale.storage_fee) === 0 ? Math.abs(salePrice) : 0)
      const penalty = Math.abs(Number(sale.penalty) || 0) + (isPenalty && Number(sale.penalty) === 0 ? Math.abs(salePrice) : 0)
      const advertising = Number(sale.advertising) || 0
      const acquiring = Number(sale.acquiring_fee) || 0
      const cashback = Number(sale.cashback_commission_change) || 0

      let costPrice = 0
      if (sale.cost_price) {
        costPrice = Number(sale.cost_price) * quantity
      }

      // Общие расходы по данной записи
      const totalRecordExpenses = (isReturn ? -costPrice : costPrice) + logistics + commission + storageFee + penalty + advertising + acquiring + cashback

      let newSales = existing.sales
      let newRevenue = existing.revenue
      let newReturns = existing.returns
      const newExpenses = existing.expenses + totalRecordExpenses
      const newCostPrice = existing.costPrice + (isReturn ? -costPrice : costPrice)

      if (isSale) {
        newSales += saleAmount
        newRevenue += saleAmount
      } else if (isReturn) {
        // Для возвратов saleAmount обычно отрицательный в quantity, но мы взяли abs выше
        newReturns += Math.abs(saleAmount)
        newRevenue -= Math.abs(saleAmount)
      } else if (isReimbursement) {
        // Компенсация - это доход
        const reimbAmount = saleAmount !== 0 ? Math.abs(saleAmount) : Math.abs(Number(sale.for_pay_amount) || 0)
        newSales += reimbAmount
        newRevenue += reimbAmount
      }

      groupedData.set(groupKey, {
        sales: newSales,
        revenue: newRevenue,
        expenses: newExpenses,
        costPrice: newCostPrice,
        profit: newRevenue - newExpenses, // Валовая прибыль = Выручка - Все расходы
        returns: newReturns,
      })
    })

    // Преобразуем в массив для графика начислений с правильными ключами
    let accrualsData = Array.from(groupedData.entries())
      .map(([key, data]) => ({
        week: key,
        "Продажи": Math.round(data.sales),
        "Выручка": Math.round(data.revenue), // Выручка уже рассчитана как продажи - возвраты выше
        "Расходы": Math.round(data.expenses),
        "Себестоимость": Math.round(data.costPrice),
        "Валовая прибыль": Math.round(data.profit),
        "Возвраты": Math.round(data.returns),
      }))
      .sort((a, b) => {
        if (aggregation === "month") {
          // Для месяцев сортируем по дате
          const [monthA, yearA] = a.week.split('.').map(Number)
          const [monthB, yearB] = b.week.split('.').map(Number)
          if (yearA !== yearB) return yearA - yearB
          return monthA - monthB
        } else if (aggregation === "week") {
          // Для недель сортируем по дате начала недели
          const [dayA, monthA] = a.week.split('.').map(Number)
          const [dayB, monthB] = b.week.split('.').map(Number)
          if (monthA !== monthB) return monthA - monthB
          return dayA - dayB
        } else {
          // Для дней сортируем по дате
          const [dayA, monthA] = a.week.split('.').map(Number)
          const [dayB, monthB] = b.week.split('.').map(Number)
          if (monthA !== monthB) return monthA - monthB
          return dayA - dayB
        }
      })

    // Если агрегация по дням и данных мало, заполняем пропущенные дни нулями
    if (aggregation === "day" && date?.from && date?.to) {
      const allDays: string[] = []
      const currentDate = new Date(date.from)
      const endDate = new Date(date.to)

      while (currentDate <= endDate) {
        allDays.push(format(currentDate, "dd.MM", { locale: ru }))
        currentDate.setDate(currentDate.getDate() + 1)
      }

      // Создаем мапу существующих данных
      const dataMap = new Map(accrualsData.map(item => [item.week, item]))

      // Заполняем пропущенные дни нулями
      accrualsData = allDays.map(day => {
        const existing = dataMap.get(day)
        if (existing) {
          return existing
        }
        return {
          week: day,
          "Продажи": 0,
          "Выручка": 0,
          "Расходы": 0,
          "Себестоимость": 0,
          "Валовая прибыль": 0,
          "Возвраты": 0,
        }
      })
    }

    // Если агрегация по неделям, заполняем пропущенные недели нулями в выбранном интервале
    if (aggregation === "week" && date?.from && date?.to) {
      const allWeeks: string[] = []
      const dateFrom = new Date(date.from)
      dateFrom.setHours(0, 0, 0, 0)
      const dateTo = new Date(date.to)
      dateTo.setHours(23, 59, 59, 999)

      // Находим начало первой недели, которая пересекается с интервалом
      const currentWeekStart = new Date(dateFrom)
      const day = currentWeekStart.getDay()
      const diff = currentWeekStart.getDate() - day + (day === 0 ? -6 : 1)
      currentWeekStart.setDate(diff)
      currentWeekStart.setHours(0, 0, 0, 0)

      // Генерируем все недели, которые пересекаются с выбранным интервалом
      while (currentWeekStart <= dateTo) {
        const weekEnd = new Date(currentWeekStart)
        weekEnd.setDate(currentWeekStart.getDate() + 6)
        weekEnd.setHours(23, 59, 59, 999)

        // Включаем неделю только если она пересекается с интервалом
        if (currentWeekStart <= dateTo && weekEnd >= dateFrom) {
          // Формат: только дата начала недели (старый формат)
          const weekKey = format(currentWeekStart, "dd.MM", { locale: ru })
          allWeeks.push(weekKey)
        }

        // Переходим к следующей неделе
        currentWeekStart.setDate(currentWeekStart.getDate() + 7)
      }

      // Создаем мапу существующих данных
      const dataMap = new Map(accrualsData.map(item => [item.week, item]))

      // Заполняем пропущенные недели нулями
      accrualsData = allWeeks.map(week => {
        const existing = dataMap.get(week)
        if (existing) {
          return existing
        }
        return {
          week: week,
          "Продажи": 0,
          "Выручка": 0,
          "Расходы": 0,
          "Себестоимость": 0,
          "Валовая прибыль": 0,
          "Возвраты": 0,
        }
      })
    }

    // Если агрегация по месяцам, заполняем пропущенные месяцы нулями в выбранном интервале
    if (aggregation === "month" && date?.from && date?.to) {
      const allMonths: string[] = []
      const dateFrom = new Date(date.from)
      dateFrom.setHours(0, 0, 0, 0)
      const dateTo = new Date(date.to)
      dateTo.setHours(23, 59, 59, 999)

      // Находим первый месяц, который пересекается с интервалом
      let currentMonth = new Date(dateFrom.getFullYear(), dateFrom.getMonth(), 1)
      currentMonth.setHours(0, 0, 0, 0)

      // Генерируем все месяцы, которые пересекаются с выбранным интервалом
      while (currentMonth <= dateTo) {
        const monthEnd = new Date(currentMonth.getFullYear(), currentMonth.getMonth() + 1, 0, 23, 59, 59, 999)

        // Включаем месяц только если он пересекается с интервалом
        if (currentMonth <= dateTo && monthEnd >= dateFrom) {
          const monthKey = format(currentMonth, "MM.yyyy", { locale: ru })
          allMonths.push(monthKey)
        }

        // Переходим к следующему месяцу
        currentMonth = new Date(currentMonth.getFullYear(), currentMonth.getMonth() + 1, 1)
      }

      // Создаем мапу существующих данных
      const dataMap = new Map(accrualsData.map(item => [item.week, item]))

      // Заполняем пропущенные месяцы нулями
      accrualsData = allMonths.map(month => {
        const existing = dataMap.get(month)
        if (existing) {
          return existing
        }
        return {
          week: month,
          "Продажи": 0,
          "Выручка": 0,
          "Расходы": 0,
          "Себестоимость": 0,
          "Валовая прибыль": 0,
          "Возвраты": 0,
        }
      })
    }

    setAccrualsChartData(accrualsData)

    // Формируем данные для графика структуры расходов
    // Используем вычисленный accrualsData для распределения расходов на рекламу
    // Используем operation_type для правильной фильтрации
    const uniqueSalesData = new Map<string, SalesData>()
    salesData.forEach(sale => {
      // Пропускаем записи с пустым nm_id
      if (!sale.nm_id || sale.nm_id.trim() === "") return

      // Определяем тип операции на основе классификации
      const opType = sale.operation_type || 'sale'
      const isSale = opType === 'sale'
      const isReturn = opType === 'return'
      const isLogisticsDelivery = opType === 'logistics_delivery'
      const isStorage = opType === 'storage'
      const isPenalty = opType === 'penalty'

      // Пропускаем возвраты (только для структуры расходов)
      if (isReturn) return

      // Для разных типов операций используем разные ключи дедупликации
      // Если есть srid, используем его как самый надежный идентификатор
      let recordKey = ''
      if (sale.srid) {
        recordKey = `${sale.srid}_${opType}`
      } else {
        // Если srid нет, используем комбинацию полей
        recordKey = isSale || isLogisticsDelivery || isStorage || isPenalty
          ? `${sale.nm_id || '0'}_${sale.sale_dt}_${opType}_${sale.id}`
          : `${sale.nm_id || '0'}_${sale.sale_dt}_${sale.quantity}_${sale.id}`
      }

      const salePrice = Number(sale.price) || 0

      // Если запись с таким ключом уже есть, выбираем ту, у которой больше цена
      // Но для storage/penalty/logistics_delivery мы хотим сохранить ВСЕ записи
      if (uniqueSalesData.has(recordKey)) {
        const existing = uniqueSalesData.get(recordKey)!
        const existingPrice = Number(existing.price) || 0
        if (salePrice > existingPrice) {
          uniqueSalesData.set(recordKey, sale)
        }
      } else {
        uniqueSalesData.set(recordKey, sale)
      }
    })

    const expensesGroupedData = new Map<string, {
      costPrice: number;
      logistics: number;
      commission: number;
      storage: number;
      advertising: number;
      acquiring: number;
      penalty: number;
    }>()

    uniqueSalesData.forEach(sale => {

      const saleDate = new Date(sale.sale_dt)
      let groupKey: string

      if (aggregation === "day") {
        // Группировка по дням
        groupKey = format(saleDate, "dd.MM", { locale: ru })
      } else if (aggregation === "week") {
        // Группировка по неделям (понедельник)
        const weekStart = new Date(saleDate)
        const day = saleDate.getDay()
        const diff = saleDate.getDate() - day + (day === 0 ? -6 : 1)
        weekStart.setDate(diff)
        weekStart.setHours(0, 0, 0, 0)
        // Вычисляем конец недели (воскресенье)
        const weekEnd = new Date(weekStart)
        weekEnd.setDate(weekStart.getDate() + 6)
        weekEnd.setHours(23, 59, 59, 999)

        // Фильтруем: включаем только те недели, которые пересекаются с выбранным интервалом
        if (date?.from && date?.to) {
          const dateFrom = new Date(date.from)
          dateFrom.setHours(0, 0, 0, 0)
          const dateTo = new Date(date.to)
          dateTo.setHours(23, 59, 59, 999)

          // Проверяем пересечение
          if (weekStart > dateTo || weekEnd < dateFrom) {
            return
          }
        }

        groupKey = format(weekStart, "dd.MM", { locale: ru })
      } else {
        // Группировка по месяцам
        const saleMonth = new Date(saleDate.getFullYear(), saleDate.getMonth(), 1)
        const saleMonthEnd = new Date(saleDate.getFullYear(), saleDate.getMonth() + 1, 0, 23, 59, 59, 999)

        if (date?.from && date?.to) {
          const dateFrom = new Date(date.from)
          dateFrom.setHours(0, 0, 0, 0)
          const dateTo = new Date(date.to)
          dateTo.setHours(23, 59, 59, 999)

          if (saleMonth > dateTo || saleMonthEnd < dateFrom) {
            return
          }
        }

        groupKey = format(saleDate, "MM.yyyy", { locale: ru })
      }

      const existing = expensesGroupedData.get(groupKey) || {
        costPrice: 0,
        logistics: 0,
        commission: 0,
        storage: 0,
        advertising: 0,
        acquiring: 0,
        penalty: 0,
      }

      // Определяем тип операции
      const opType = sale.operation_type || 'sale'
      const isReturn = opType === 'return'
      const isStorage = opType === 'storage'
      const isPenalty = opType === 'penalty'
      const isReimbursement = opType === 'reimbursement' || opType === 'pvz_reimbursement'

      let costPrice = 0, logistics = 0, commission = 0, storage = 0, advertising = 0, acquiring = 0, penalty = 0

      const quantity = Math.abs(Number(sale.quantity)) || 0

      // Агрегируем расходы из соответствующих полей
      // Используем Math.max чтобы избежать двойного счета между logistics и delivery_rub
      logistics = Math.max(Number(sale.logistics) || 0, Number(sale.delivery_rub) || 0)
      commission = Number(sale.commission) || 0
      storage = Number(sale.storage_fee) || 0
      advertising = Number(sale.advertising) || 0
      acquiring = Number(sale.acquiring_fee) || 0
      penalty = Math.abs(Number(sale.penalty) || 0)

      // Дополнительная обработка для специфических типов, если поля пустые
      if (isStorage && storage === 0) {
        storage = Math.abs(Number(sale.price)) || 0
      }
      if (isPenalty && penalty === 0) {
        penalty = Math.abs(Number(sale.price)) || 0
      }

      // Себестоимость
      if (sale.cost_price) {
        const cpTotal = Number(sale.cost_price) * quantity
        if (isReturn) costPrice = -cpTotal
        else costPrice = cpTotal
      }

      // Если это компенсация от WB, она может уменьшать расходы или увеличивать выручку
      // В данном контексте мы считаем расходы, поэтому если это компенсация, она не добавляет расходов
      if (isReimbursement) {
        // Можно ничего не делать или вычитать из общей суммы
      }

      expensesGroupedData.set(groupKey, {
        costPrice: existing.costPrice + costPrice,
        logistics: existing.logistics + logistics,
        commission: existing.commission + commission,
        storage: existing.storage + storage,
        advertising: existing.advertising + advertising,
        acquiring: existing.acquiring + acquiring,
        penalty: existing.penalty + penalty,
      })
    })


    // Показываем график если есть данные (даже если расходы = 0, но есть продажи)
    if (expensesGroupedData.size > 0) {
      // Получаем расходы на рекламу из KPI (из WBAdvertStats)
      const totalAdvertisingFromStats = kpis ? Number(kpis.advertising) || 0 : 0

      // Вычисляем общую выручку по периодам для пропорционального распределения рекламы
      // Используем вычисленный accrualsData для более точного расчета
      let totalRevenueByPeriod = 0
      const revenueByPeriod = new Map<string, number>()

      if (accrualsData.length > 0) {
        // Используем данные из графика начислений для более точного расчета
        accrualsData.forEach(item => {
          const week = item.week || ''
          const itemRevenue = Number(item.Выручка) || 0
          revenueByPeriod.set(week, itemRevenue)
          totalRevenueByPeriod += itemRevenue
        })
      } else {
        // Приблизительная выручка = себестоимость + комиссия + логистика + хранение + эквайринг + штрафы
        expensesGroupedData.forEach((data, key) => {
          const periodRevenue = data.costPrice + data.commission + data.logistics +
            data.storage + data.acquiring + data.penalty
          revenueByPeriod.set(key, periodRevenue)
          totalRevenueByPeriod += periodRevenue
        })
      }

      // Преобразуем в массив для графика структуры расходов
      let expensesData = Array.from(expensesGroupedData.entries())
        .map(([key, data]) => {
          const costPrice = Math.round(data.costPrice)
          const logistics = Math.round(data.logistics)
          const commission = Math.round(data.commission)
          const storage = Math.round(data.storage)
          const acquiring = Math.round(data.acquiring)
          const penalty = Math.round(data.penalty)

          // Добавляем расходы на рекламу из WBAdvertStats пропорционально выручке периода
          const advertisingFromSales = Math.round(data.advertising) // Из SalesData (старые данные)
          let advertisingFromStats = 0

          if (totalAdvertisingFromStats > 0) {
            if (totalRevenueByPeriod > 0) {
              // Используем выручку из revenueByPeriod если доступна, иначе вычисляем из данных
              const periodRevenue = revenueByPeriod.get(key) || (costPrice + commission + logistics + storage + acquiring + penalty)
              // Распределяем пропорционально выручке периода
              advertisingFromStats = Math.round((totalAdvertisingFromStats * periodRevenue) / totalRevenueByPeriod)
            } else {
              // Распределяем равномерно по всем периодам
              advertisingFromStats = Math.round(totalAdvertisingFromStats / expensesGroupedData.size)
            }
          }

          const advertising = advertisingFromSales + advertisingFromStats

          return {
            week: key,
            "Себестоимость": costPrice,
            "Логистика": logistics,
            "Комиссии": commission,
            "Хранение": storage,
            "Реклама": advertising,
            "Эквайринг": acquiring,
            "Штрафы": penalty,
          }
        })
        .sort((a, b) => {
          if (aggregation === "month") {
            // Для месяцев сортируем по дате
            const [monthA, yearA] = a.week.split('.').map(Number)
            const [monthB, yearB] = b.week.split('.').map(Number)
            if (yearA !== yearB) return yearA - yearB
            return monthA - monthB
          } else if (aggregation === "week") {
            // Для недель сортируем по дате начала недели
            const [dayA, monthA] = a.week.split('.').map(Number)
            const [dayB, monthB] = b.week.split('.').map(Number)
            if (monthA !== monthB) return monthA - monthB
            return dayA - dayB
          } else {
            // Для дней сортируем по дате
            const [dayA, monthA] = a.week.split('.').map(Number)
            const [dayB, monthB] = b.week.split('.').map(Number)
            if (monthA !== monthB) return monthA - monthB
            return dayA - dayB
          }
        })

      // Если агрегация по дням и данных мало, заполняем пропущенные дни нулями
      if (aggregation === "day" && date?.from && date?.to) {
        const allDays: string[] = []
        const currentDate = new Date(date.from)
        const endDate = new Date(date.to)

        while (currentDate <= endDate) {
          allDays.push(format(currentDate, "dd.MM", { locale: ru }))
          currentDate.setDate(currentDate.getDate() + 1)
        }

        // Создаем мапу существующих данных
        const dataMap = new Map(expensesData.map(item => [item.week, item]))

        // Заполняем пропущенные дни нулями
        expensesData = allDays.map(day => {
          const existing = dataMap.get(day)
          if (existing) {
            return existing
          }
          return {
            week: day,
            "Себестоимость": 0,
            "Логистика": 0,
            "Комиссии": 0,
            "Хранение": 0,
            "Реклама": 0,
            "Эквайринг": 0,
            "Штрафы": 0,
          }
        })
      }

      // Если агрегация по неделям, заполняем пропущенные недели нулями в выбранном интервале
      if (aggregation === "week" && date?.from && date?.to) {
        const allWeeks: string[] = []
        const dateFrom = new Date(date.from)
        dateFrom.setHours(0, 0, 0, 0)
        const dateTo = new Date(date.to)
        dateTo.setHours(23, 59, 59, 999)

        // Находим начало первой недели, которая пересекается с интервалом
        const currentWeekStart = new Date(dateFrom)
        const day = currentWeekStart.getDay()
        const diff = currentWeekStart.getDate() - day + (day === 0 ? -6 : 1)
        currentWeekStart.setDate(diff)
        currentWeekStart.setHours(0, 0, 0, 0)

        // Генерируем все недели, которые пересекаются с выбранным интервалом
        while (currentWeekStart <= dateTo) {
          const weekEnd = new Date(currentWeekStart)
          weekEnd.setDate(currentWeekStart.getDate() + 6)
          weekEnd.setHours(23, 59, 59, 999)

          // Включаем неделю только если она пересекается с интервалом
          if (currentWeekStart <= dateTo && weekEnd >= dateFrom) {
            // Формат: только дата начала недели (старый формат)
            const weekKey = format(currentWeekStart, "dd.MM", { locale: ru })
            allWeeks.push(weekKey)
          }

          // Переходим к следующей неделе
          currentWeekStart.setDate(currentWeekStart.getDate() + 7)
        }

        // Создаем мапу существующих данных
        const dataMap = new Map(expensesData.map(item => [item.week, item]))

        // Заполняем пропущенные недели нулями
        expensesData = allWeeks.map(week => {
          const existing = dataMap.get(week)
          if (existing) {
            return existing
          }
          return {
            week: week,
            "Себестоимость": 0,
            "Логистика": 0,
            "Комиссии": 0,
            "Хранение": 0,
            "Реклама": 0,
            "Эквайринг": 0,
            "Штрафы": 0,
          }
        })
      }

      // Если агрегация по месяцам, заполняем пропущенные месяцы нулями в выбранном интервале
      if (aggregation === "month" && date?.from && date?.to) {
        const allMonths: string[] = []
        const dateFrom = new Date(date.from)
        dateFrom.setHours(0, 0, 0, 0)
        const dateTo = new Date(date.to)
        dateTo.setHours(23, 59, 59, 999)

        // Находим первый месяц, который пересекается с интервалом
        let currentMonth = new Date(dateFrom.getFullYear(), dateFrom.getMonth(), 1)
        currentMonth.setHours(0, 0, 0, 0)

        // Генерируем все месяцы, которые пересекаются с выбранным интервалом
        while (currentMonth <= dateTo) {
          const monthEnd = new Date(currentMonth.getFullYear(), currentMonth.getMonth() + 1, 0, 23, 59, 59, 999)

          // Включаем месяц только если он пересекается с интервалом
          if (currentMonth <= dateTo && monthEnd >= dateFrom) {
            const monthKey = format(currentMonth, "MM.yyyy", { locale: ru })
            allMonths.push(monthKey)
          }

          // Переходим к следующему месяцу
          currentMonth = new Date(currentMonth.getFullYear(), currentMonth.getMonth() + 1, 1)
        }

        // Создаем мапу существующих данных
        const dataMap = new Map(expensesData.map(item => [item.week, item]))

        // Заполняем пропущенные месяцы нулями
        expensesData = allMonths.map(month => {
          const existing = dataMap.get(month)
          if (existing) {
            return existing
          }
          return {
            week: month,
            "Себестоимость": 0,
            "Логистика": 0,
            "Комиссии": 0,
            "Хранение": 0,
            "Реклама": 0,
            "Эквайринг": 0,
            "Штрафы": 0,
          }
        })
      }

      // Убеждаемся, что в данных нет поля "Продажи"
      // Также убеждаемся, что нет дублирующихся записей по week
      const uniqueExpensesData = Array.from(
        new Map(expensesData.map(item => [item.week, item])).values()
      )

      const finalExpensesData = uniqueExpensesData.map((item): ExpensesChartPoint => ({
        week: item.week,
        "Себестоимость": item["Себестоимость"],
        "Логистика": item["Логистика"],
        "Комиссии": item["Комиссии"],
        "Хранение": item["Хранение"],
        "Реклама": item["Реклама"],
        "Эквайринг": item["Эквайринг"],
        "Штрафы": item["Штрафы"],
      }))

      // Дополнительная проверка на уникальность week
      const seenWeeks = new Set<string>()
      const deduplicatedData = finalExpensesData.filter(item => {
        if (seenWeeks.has(item.week)) {
          console.warn(`Дубликат week обнаружен: ${item.week}`)
          return false
        }
        seenWeeks.add(item.week)
        return true
      })

      setExpensesChartData(deduplicatedData)
    } else {
      // График структуры расходов должен показывать только расходы, не продажи
      setExpensesChartData([])
    }
  }, [salesData, aggregation, date, kpis])

  // Данные для круговой диаграммы расходов
  const pieChartData = React.useMemo(() => {
    if (!expensesChartData || expensesChartData.length === 0) return []

    const totals: Record<string, number> = {}

    // Инициализируем нулями
    Object.keys(expensesChartConfig).forEach(key => totals[key] = 0)

    // Суммируем
    expensesChartData.forEach(item => {
      Object.keys(expensesChartConfig).forEach(key => {
        const value = item[key as keyof ExpensesChartPoint]
        if (typeof value === 'number') {
          totals[key] += value
        }
      })
    })

    // Преобразуем в массив и фильтруем нулевые значения
    return Object.entries(totals)
      .filter(([, value]) => value > 0)
      .map(([name, value]) => ({ name, value }))
      .sort((a, b) => b.value - a.value) // Сортируем по убыванию
  }, [expensesChartData])

  const totalExpensesSum = React.useMemo(() => {
    return pieChartData.reduce((acc, curr) => acc + curr.value, 0)
  }, [pieChartData])

  const prioritizedNotifications = React.useMemo(
    () => prioritizeNotificationHistory(notificationHistory).slice(0, 4),
    [notificationHistory]
  )

  const fullNotificationHistory = React.useMemo(
    () => prioritizeNotificationHistory(notificationHistory),
    [notificationHistory]
  )

  // Функция для расчета налога в зависимости от типа налогового учета
  const calculateTax = React.useCallback((revenue: number, taxAccounting: string | null | undefined): number | null => {
    if (!taxAccounting || taxAccounting === 'none' || revenue <= 0) {
      return null
    }

    switch (taxAccounting) {
      case 'simplified_6_no_vat':
        // Упрощенный 6% без НДС: 6% от оборота
        return revenue * 0.06
      case 'simplified_6_vat_22':
        // Упрощенный 6% с НДС 22%: 6% налог + 22% НДС от оборота
        return revenue * 0.06 + revenue * 0.22
      case 'general_vat_22':
        // Общий режим, НДС 22%: 22% НДС от оборота
        return revenue * 0.22
      default:
        return null
    }
  }, [])

  // Форматирование данных для KPI карточек
  const kpiCards = React.useMemo(() => {
    // Если kpis нет, показываем карточки с нулевыми значениями
    // Безопасное преобразование значений в числа
    const sales = kpis ? Number(kpis.sales) || 0 : 0
    const revenue = kpis ? Number(kpis.revenue) || 0 : 0
    const cost = kpis ? Number(kpis.cost) || 0 : 0
    const expenses = kpis ? Number(kpis.expenses) || 0 : 0
    const gross_profit = kpis ? Number(kpis.gross_profit) || 0 : 0
    const returns = kpis ? Number(kpis.returns) || 0 : 0
    const returns_percent = kpis ? Number(kpis.returns_percent) || 0 : 0
    const returns_quantity = kpis ? Number(kpis.returns_quantity) || 0 : 0

    // Вычисляем общую сумму рекламы: из SalesData + из WBAdvertStats (как в графике)
    const advertisingFromStats = kpis ? Number(kpis.advertising) || 0 : 0  // Расходы на рекламу из WBAdvertStats
    // Суммируем рекламу из SalesData за выбранный период (используем ту же логику фильтрации, что и в графике)
    let advertisingFromSales = 0

    debugLog("Расчет рекламы для KPI карточки:", {
      advertisingFromStats,
      kpis: kpis ? { ...kpis, advertising: (kpis as any).advertising } : null,
      salesDataLength: salesData.length
    })
    if (date?.from && date?.to && salesData.length > 0) {
      const dateFrom = date.from.getTime()
      const dateTo = date.to.getTime() + 24 * 60 * 60 * 1000 - 1

      // Используем ту же логику фильтрации дубликатов, что и в графике расходов
      const uniqueSalesDataMap = new Map<string, SalesData>()

      salesData.forEach(sale => {
        if (!sale.nm_id || sale.nm_id.trim() === "") return

        const saleDate = new Date(sale.sale_dt).getTime()
        if (saleDate >= dateFrom && saleDate <= dateTo) {
          const opType = sale.operation_type
          const isSale = opType === 'sale'
          const isLogisticsDelivery = opType === 'logistics_delivery'

          // Пропускаем возвраты (как в графике расходов)
          if (opType === 'return') return

          // Используем тот же ключ, что и в графике расходов
          const recordKey = isSale || isLogisticsDelivery
            ? `${sale.nm_id}_${sale.sale_dt}_${opType}`
            : `${sale.nm_id}_${sale.sale_dt}_${sale.quantity}`
          const salePrice = Number(sale.price) || 0

          // Если запись с таким ключом уже есть, выбираем ту, у которой больше цена
          if (uniqueSalesDataMap.has(recordKey)) {
            const existing = uniqueSalesDataMap.get(recordKey)!
            const existingPrice = Number(existing.price) || 0
            if (salePrice > existingPrice) {
              uniqueSalesDataMap.set(recordKey, sale)
            }
          } else {
            uniqueSalesDataMap.set(recordKey, sale)
          }
        }
      })

      // Суммируем рекламу из уникальных записей
      uniqueSalesDataMap.forEach(sale => {
        advertisingFromSales += Number((sale as any).advertising) || 0
      })
    }
    const advertising = advertisingFromSales + advertisingFromStats  // Общая сумма рекламы

    debugLog("Итоговая реклама для карточки:", {
      advertisingFromSales,
      advertisingFromStats,
      advertising,
      total: advertising.toLocaleString("ru-RU", { minimumFractionDigits: 2, maximumFractionDigits: 2 })
    })

    // Расчет метрик из salesData (уже отфильтрованного по датам)
    // Дополнительно фильтруем по выбранному периоду для безопасности
    let totalQuantity = 0
    if (date?.from && date?.to) {
      const dateFrom = date.from.getTime()
      const dateTo = date.to.getTime() + 24 * 60 * 60 * 1000 - 1 // Конец дня

      // Фильтруем дубликаты по ключу (nm_id, sale_dt, quantity) - та же логика, что и в графиках
      const uniqueSalesDataMap = new Map<string, SalesData>()

      salesData.forEach(sale => {
        // Пропускаем записи с пустым nm_id
        if (!sale.nm_id || sale.nm_id.trim() === "") return

        // Проверяем, что продажа попадает в выбранный период
        const saleDate = new Date(sale.sale_dt).getTime()
        if (saleDate >= dateFrom && saleDate <= dateTo) {
          const recordKey = `${sale.nm_id}_${sale.sale_dt}_${sale.quantity}`
          const salePrice = Number(sale.price) || 0

          // Если запись с таким ключом уже есть, выбираем ту, у которой больше цена
          if (uniqueSalesDataMap.has(recordKey)) {
            const existing = uniqueSalesDataMap.get(recordKey)!
            const existingPrice = Number(existing.price) || 0
            if (salePrice > existingPrice) {
              uniqueSalesDataMap.set(recordKey, sale)
            }
          } else {
            uniqueSalesDataMap.set(recordKey, sale)
          }
        }
      })

      // Считаем количество и сумму из уникальных записей
      uniqueSalesDataMap.forEach(sale => {
        const quantity = Number(sale.quantity) || 0
        if (quantity > 0) {
          totalQuantity += quantity
        }
      })

      const duplicatesCount = salesData.length - uniqueSalesDataMap.size
      if (duplicatesCount > 0) {
        console.warn(`Обнаружено ${duplicatesCount} дубликатов в данных продаж (уникальных: ${uniqueSalesDataMap.size})`)
      }
    } else {
      // Если даты не выбраны, используем все данные (не должно происходить)
      // Применяем ту же фильтрацию дубликатов
      const uniqueSalesDataMap = new Map<string, SalesData>()

      salesData.forEach(sale => {
        if (!sale.nm_id || sale.nm_id.trim() === "") return

        const recordKey = `${sale.nm_id}_${sale.sale_dt}_${sale.quantity}`
        const salePrice = Number(sale.price) || 0

        if (uniqueSalesDataMap.has(recordKey)) {
          const existing = uniqueSalesDataMap.get(recordKey)!
          const existingPrice = Number(existing.price) || 0
          if (salePrice > existingPrice) {
            uniqueSalesDataMap.set(recordKey, sale)
          }
        } else {
          uniqueSalesDataMap.set(recordKey, sale)
        }
      })

      uniqueSalesDataMap.forEach(sale => {
        const quantity = Number(sale.quantity) || 0
        if (quantity > 0) {
          totalQuantity += quantity
        }
      })
    }

    // Средняя цена = общая сумма продаж / общее количество
    // Используем sales из KPI, так как это уже правильная сумма всех продаж
    const avgPrice = totalQuantity > 0 ? sales / totalQuantity : 0
    const salesWithoutReturns = sales - returns

    // Расчет изменения по сравнению с предыдущим периодом
    const prevSales = prevKpis ? Number(prevKpis.sales) || 0 : null
    const salesChange = prevSales !== null && prevSales !== 0 ? ((sales - prevSales) / prevSales) * 100 : (prevSales === 0 && sales > 0 ? 100 : null)
    const salesChangeAmount = prevSales !== null ? sales - prevSales : null

    const prevRevenue = prevKpis ? Number(prevKpis.revenue) || 0 : null
    const revenueChange = prevRevenue !== null && prevRevenue !== 0 ? ((revenue - prevRevenue) / prevRevenue) * 100 : (prevRevenue === 0 && revenue > 0 ? 100 : null)
    const revenueChangeAmount = prevRevenue !== null ? revenue - prevRevenue : null

    const prevGrossProfit = prevKpis ? Number(prevKpis.gross_profit) || 0 : null
    const grossProfitChange = prevGrossProfit !== null && prevGrossProfit !== 0 ? ((gross_profit - prevGrossProfit) / Math.abs(prevGrossProfit)) * 100 : (prevGrossProfit === 0 && gross_profit !== 0 ? (gross_profit > 0 ? 100 : -100) : null)
    const grossProfitChangeAmount = prevGrossProfit !== null ? gross_profit - prevGrossProfit : null

    const prevExpenses = prevKpis ? Number(prevKpis.expenses) || 0 : null
    const expensesChange = prevExpenses !== null && prevExpenses !== 0 ? ((expenses - prevExpenses) / prevExpenses) * 100 : (prevExpenses === 0 && expenses > 0 ? 100 : null)
    const expensesChangeAmount = prevExpenses !== null ? expenses - prevExpenses : null

    const prevReturns = prevKpis ? Number(prevKpis.returns) || 0 : null
    const returnsChange = prevReturns !== null && prevReturns !== 0 ? ((returns - prevReturns) / prevReturns) * 100 : (prevReturns === 0 && returns > 0 ? 100 : null)
    const returnsChangeAmount = prevReturns !== null ? returns - prevReturns : null

    // Данные для "Заказано" из KPI (реальные данные из v1/supplier/orders)
    const orderedAmount = kpis ? Number(kpis.ordered) || 0 : 0
    const orderedQuantity = kpis ? Number(kpis.ordered_quantity) || 0 : 0

    // Если реальных данных по заказам нет (например, за старый период), можно оставить заглушку или показывать 0
    // Но так как мы внедрили синхронизацию, лучше показывать реальные данные.
    // Если нужно для красоты оставить 10%, можно сделать fallback:
    // const orderedAmount = kpis && kpis.ordered ? Number(kpis.ordered) : (sales || 0) * 1.1

    const orderedWithoutCancellations = orderedAmount * 0.94 // 94% без отмен (оценка)
    const orderedWithoutCancellationsQuantity = Math.round(orderedQuantity * 0.94)

    // Расчет изменения заказов
    let prevOrdered = prevKpis ? Number(prevKpis.ordered) || 0 : null

    // Если продаж в прошлом периоде не было (магазин не работал/нет данных),
    // но есть "хвосты" заказов (артефакты синхронизации или отмены),
    // считаем предыдущее значение заказов нулевым для корректного сравнения (чтобы было +100%)
    if (prevSales === 0 && prevOrdered !== null && prevOrdered > 0) {
      prevOrdered = 0
    }

    const orderedChange = prevOrdered !== null && prevOrdered !== 0 ? ((orderedAmount - prevOrdered) / prevOrdered) * 100 : (prevOrdered === 0 && orderedAmount > 0 ? 100 : null)
    const orderedChangeAmount = prevOrdered !== null ? orderedAmount - prevOrdered : null



    return [
      {
        title: "Заказано",
        value: orderedAmount.toLocaleString("ru-RU") + "₽",
        secondaryValue: `${orderedQuantity.toLocaleString("ru-RU")} шт.`,
        details: orderedQuantity > 0
          ? `без отмен: ${orderedWithoutCancellations.toLocaleString("ru-RU")}₽ | ${((orderedWithoutCancellationsQuantity / orderedQuantity) * 100).toFixed(0)}% / ${orderedWithoutCancellationsQuantity.toLocaleString("ru-RU")} шт.`
          : `без отмен: 0₽ | 0% / 0 шт.`,
        change: {
          value: orderedChange !== null && orderedChange !== 0 ? `${orderedChange > 0 ? '+' : ''}${orderedChange.toFixed(0)}%` : "",
          amount: orderedChangeAmount !== null && orderedChangeAmount !== 0 ? orderedChangeAmount.toLocaleString("ru-RU") + "₽" : "",
          positive: orderedChange === null ? true : orderedChange >= 0,
        },
        isWide: true,
      },
      {
        title: "Продано",
        value: sales.toLocaleString("ru-RU") + "₽",
        secondaryValue: totalQuantity > 0 ? `${totalQuantity.toLocaleString("ru-RU")} шт. / Ср. цена ${Math.round(avgPrice).toLocaleString("ru-RU")}₽` : "",
        details: salesWithoutReturns > 0 ? `без возвратов: ${salesWithoutReturns.toLocaleString("ru-RU")}₽` : "",
        change: {
          value: salesChange !== null && salesChange !== 0 ? `${salesChange > 0 ? '+' : ''}${salesChange.toFixed(0)}%` : "",
          amount: salesChangeAmount !== null && salesChangeAmount !== 0 ? salesChangeAmount.toLocaleString("ru-RU") + "₽" : "",
          positive: salesChange === null ? true : salesChange >= 0,
        },
        isWide: false,
      },
      {
        title: "Выручка",
        value: revenue.toLocaleString("ru-RU") + "₽",
        secondaryValue: `${cost.toLocaleString("ru-RU")}₽ себестоимость`,
        details: "",
        change: {
          value: revenueChange !== null && revenueChange !== 0 ? `${revenueChange > 0 ? '+' : ''}${revenueChange.toFixed(0)}%` : "",
          amount: revenueChangeAmount !== null && revenueChangeAmount !== 0 ? revenueChangeAmount.toLocaleString("ru-RU") + "₽" : "",
          positive: revenueChange === null ? true : revenueChange >= 0,
        },
        isPeriod: true,
        isWide: false,
      },
      {
        title: "Валовая прибыль",
        value: gross_profit.toLocaleString("ru-RU") + "₽",
        secondaryValue: (() => {
          const percentFromRevenue = (revenue > 0 ? (gross_profit / revenue * 100) : 0).toFixed(1)
          const tax = calculateTax(revenue, user?.tax_accounting)
          if (tax !== null && tax > 0) {
            return `${percentFromRevenue}% от оборота / из них налог ${tax.toLocaleString("ru-RU", { minimumFractionDigits: 2, maximumFractionDigits: 2 })}₽`
          }
          return `${percentFromRevenue}% от оборота`
        })(),
        details: "",
        change: {
          value: grossProfitChange !== null && grossProfitChange !== 0 ? `${grossProfitChange > 0 ? '+' : ''}${grossProfitChange.toFixed(0)}%` : "",
          amount: grossProfitChangeAmount !== null && grossProfitChangeAmount !== 0 ? grossProfitChangeAmount.toLocaleString("ru-RU") + "₽" : "",
          positive: grossProfitChange === null ? true : grossProfitChange >= 0,
        },
        isWide: true,
        isProfit: true,
      },
      {
        title: "Расходы",
        value: expenses.toLocaleString("ru-RU") + "₽",
        secondaryValue: (() => {
          const expensesPercent = (revenue > 0 ? (expenses / revenue * 100) : 0).toFixed(1)
          const expensesPercentStr = `${expensesPercent}% от оборота`
          if (advertising > 0 && revenue > 0) {
            const advertisingPercent = ((advertising / revenue) * 100).toFixed(1)
            return `${expensesPercentStr} / из них ${advertisingPercent}% реклама ${advertising.toLocaleString("ru-RU", { minimumFractionDigits: 2, maximumFractionDigits: 2 })}₽`
          }
          return expensesPercentStr
        })(),
        details: "",
        change: {
          value: expensesChange !== null && expensesChange !== 0 ? `${expensesChange > 0 ? '+' : ''}${expensesChange.toFixed(0)}%` : "",
          amount: expensesChangeAmount !== null && expensesChangeAmount !== 0 ? expensesChangeAmount.toLocaleString("ru-RU") + "₽" : "",
          positive: expensesChange === null ? false : expensesChange <= 0, // Для расходов положительное изменение - это плохо
        },
        isWide: false,
      },
      {
        title: "Возвраты",
        value: returns.toLocaleString("ru-RU") + "₽",
        secondaryValue: `${returns_percent.toFixed(2)}% от оборота${returns_quantity > 0 ? ` / ${returns_quantity.toLocaleString("ru-RU")} шт.` : ''}`,
        details: "",
        change: {
          value: returnsChange !== null && returnsChange !== 0 ? `${returnsChange > 0 ? '+' : ''}${returnsChange.toFixed(0)}%` : "",
          amount: returnsChangeAmount !== null && returnsChangeAmount !== 0 ? returnsChangeAmount.toLocaleString("ru-RU") + "₽" : "",
          positive: returnsChange === null ? true : returnsChange <= 0, // Для возвратов уменьшение - это хорошо
        },
        isWide: false,
      },
    ]
  }, [kpis, salesData, prevKpis, date, user, calculateTax])

  return (
    <div className="flex flex-col gap-1">
      {isFiltersCollapsed ? (
        <TooltipProvider>
          <div className="flex flex-wrap items-center gap-2 justify-end">
            <Tooltip>
              <TooltipTrigger asChild>
                <Popover open={isCalendarOpen} onOpenChange={setIsCalendarOpen}>
                  <PopoverTrigger asChild>
                    <Button
                      id="date"
                      variant={"outline"}
                      size="icon"
                      className={cn(
                        !date && "text-muted-foreground"
                      )}
                    >
                      <CalendarIcon className="h-4 w-4" />
                    </Button>
                  </PopoverTrigger>
                  <PopoverContent
                    className="w-auto p-0"
                    align="start"
                  >
                    <Calendar
                      initialFocus
                      mode="range"
                      defaultMonth={date?.from}
                      selected={date}
                      onSelect={handleDateSelect}
                      onDayClick={(day) => {
                        // Сохраняем кликнутую дату для использования в handleDateSelect
                        lastClickedDateRef.current = day

                        // Если уже есть полный диапазон и мы не в процессе выбора,
                        // начинаем новый выбор сразу из onDayClick
                        if (date?.from && date?.to && !isSelectingRange) {
                          // Устанавливаем флаг, чтобы handleDateSelect знал, что мы начали новый выбор
                          isResettingFromDayClickRef.current = true
                          // Устанавливаем новый диапазон напрямую
                          setDate({ from: day, to: undefined })
                          setIsSelectingRange(true)
                          prevDateRef.current = { from: day, to: undefined }
                        }
                      }}
                      numberOfMonths={2}
                      locale={ru}
                    />
                  </PopoverContent>
                </Popover>
              </TooltipTrigger>
              <TooltipContent>
                <p>Дата начисления: {date?.from ? (date.to ? `${format(date.from, "dd.MM.yyyy")} - ${format(date.to, "dd.MM.yyyy")}` : format(date.from, "dd.MM.yyyy")) : "Не выбрано"}</p>
              </TooltipContent>
            </Tooltip>

            <Tooltip>
              <TooltipTrigger asChild>
                <Select value={aggregation} onValueChange={setAggregation}>
                  <SelectTrigger className="w-10 h-10 p-0">
                    <BarChart3 className="h-4 w-4" />
                  </SelectTrigger>
                  <SelectContent>
                    <SelectItem value="day">{t('aggregation.day')}</SelectItem>
                    <SelectItem value="week">{t('aggregation.week')}</SelectItem>
                    <SelectItem value="month">{t('aggregation.month')}</SelectItem>
                  </SelectContent>
                </Select>
              </TooltipTrigger>
              <TooltipContent>
                <p>Агрегация: {aggregation === 'day' ? 'День' : aggregation === 'week' ? 'Неделя' : 'Месяц'}</p>
              </TooltipContent>
            </Tooltip>

            {canApplySegmentFilter && (
              <Tooltip>
                <TooltipTrigger asChild>
                  <Select
                    value={selectedModel}
                    onValueChange={setSelectedModel}
                  >
                    <SelectTrigger className="w-10 h-10 p-0">
                      <Package className="h-4 w-4" />
                    </SelectTrigger>
                    <SelectContent>
                      <SelectItem value="all">Все сегменты</SelectItem>
                      {models.filter(model => model.sku && model.sku.trim() !== "").map((model) => (
                        <SelectItem key={model.sku} value={model.sku}>
                          {model.name}
                        </SelectItem>
                      ))}
                    </SelectContent>
                  </Select>
                </TooltipTrigger>
                <TooltipContent>
                  <p>Сегмент: {selectedModel === "all" ? "Все сегменты" : models.find(m => m.sku === selectedModel)?.name || "Выбран сегмент"}</p>
                </TooltipContent>
              </Tooltip>
            )}

            <Tooltip>
              <TooltipTrigger asChild>
                <Button
                  variant="ghost"
                  size="sm"
                  onClick={refreshData}
                  disabled={isRefreshing || !date?.from || !date?.to}
                  className="h-7 w-7 p-0"
                  title="Обновить данные"
                >
                  <RefreshCw className={cn("h-4 w-4", isRefreshing && "animate-spin")} />
                </Button>
              </TooltipTrigger>
              <TooltipContent>
                <p>Обновить данные</p>
              </TooltipContent>
            </Tooltip>

            <Button
              variant="ghost"
              size="sm"
              onClick={() => setIsFiltersCollapsed(!isFiltersCollapsed)}
              className="h-7 w-7 p-0"
              title={isFiltersCollapsed ? "Развернуть фильтры" : "Свернуть фильтры"}
            >
              {isFiltersCollapsed ? (
                <ChevronDown className="h-4 w-4" />
              ) : (
                <ChevronUp className="h-4 w-4" />
              )}
            </Button>
          </div>
        </TooltipProvider>
      ) : (
        <div className="flex flex-col gap-3">
          {/* Первая строка: Дата, агрегация и сегмент */}
          <div className="flex flex-wrap items-center gap-3">
            <div className="flex items-center gap-2">
              <span className="text-sm text-muted-foreground whitespace-nowrap">Дата начисления</span>
              <Popover open={isCalendarOpen} onOpenChange={setIsCalendarOpen}>
                <PopoverTrigger asChild>
                  <Button
                    id="date"
                    variant={"outline"}
                    className={cn(
                      "w-[260px] justify-start text-left font-normal",
                      !date && "text-muted-foreground"
                    )}
                  >
                    <CalendarIcon className="mr-2 h-4 w-4" />
                    {date?.from ? (
                      date.to ? (
                        <>
                          {format(date.from, "dd.MM.yyyy")} -{" "}
                          {format(date.to, "dd.MM.yyyy")}
                        </>
                      ) : (
                        format(date.from, "dd.MM.yyyy")
                      )
                    ) : (
                      <span>Выберите дату</span>
                    )}
                  </Button>
                </PopoverTrigger>
                <PopoverContent
                  className="w-auto p-0"
                  align="start"
                >
                  <Calendar
                    initialFocus
                    mode="range"
                    defaultMonth={date?.from}
                    selected={date}
                    onSelect={handleDateSelect}
                    onDayClick={(day) => {
                      // Сохраняем кликнутую дату для использования в handleDateSelect
                      lastClickedDateRef.current = day

                      // Если уже есть полный диапазон и мы не в процессе выбора,
                      // начинаем новый выбор сразу из onDayClick
                      if (date?.from && date?.to && !isSelectingRange) {
                        // Устанавливаем флаг, чтобы handleDateSelect знал, что мы начали новый выбор
                        isResettingFromDayClickRef.current = true
                        // Устанавливаем новый диапазон напрямую
                        setDate({ from: day, to: undefined })
                        setIsSelectingRange(true)
                        prevDateRef.current = { from: day, to: undefined }
                      }
                    }}
                    numberOfMonths={2}
                    locale={ru}
                  />
                </PopoverContent>
              </Popover>
            </div>
            <div className="flex items-center gap-2">
              <span className="text-sm text-muted-foreground whitespace-nowrap">Агрегация</span>
              <Select value={aggregation} onValueChange={setAggregation}>
                <SelectTrigger className="w-[120px]">
                  <SelectValue />
                </SelectTrigger>
                <SelectContent>
                  <SelectItem value="day">{t('aggregation.day')}</SelectItem>
                  <SelectItem value="week">{t('aggregation.week')}</SelectItem>
                  <SelectItem value="month">{t('aggregation.month')}</SelectItem>
                </SelectContent>
              </Select>
            </div>
            {canApplySegmentFilter && (
              <div className="flex items-center gap-2">
                <span className="text-sm text-muted-foreground whitespace-nowrap">Сегмент исполнения</span>
                <Select
                  value={selectedModel}
                  onValueChange={setSelectedModel}
                >
                  <SelectTrigger className="w-[200px]">
                    <SelectValue placeholder="Все сегменты" />
                  </SelectTrigger>
                  <SelectContent>
                    <SelectItem value="all">Все сегменты</SelectItem>
                    {models.filter(model => model.sku && model.sku.trim() !== "").map((model) => (
                      <SelectItem key={model.sku} value={model.sku}>
                        {model.name}
                      </SelectItem>
                    ))}
                  </SelectContent>
                </Select>
              </div>
            )}
            <div className="flex items-center gap-2 ml-auto">
              <Tooltip>
                <TooltipTrigger asChild>
                  <Button
                    variant="ghost"
                    size="sm"
                    onClick={refreshData}
                    disabled={isRefreshing || !date?.from || !date?.to}
                    className="h-7 w-7 p-0"
                    title="Обновить данные"
                  >
                    <RefreshCw className={cn("h-4 w-4", isRefreshing && "animate-spin")} />
                  </Button>
                </TooltipTrigger>
                <TooltipContent>
                  <p>Обновить данные</p>
                </TooltipContent>
              </Tooltip>
              <Button
                variant="ghost"
                size="sm"
                onClick={() => setIsFiltersCollapsed(!isFiltersCollapsed)}
                className="h-7 w-7 p-0"
                title={isFiltersCollapsed ? "Развернуть фильтры" : "Свернуть фильтры"}
              >
                {isFiltersCollapsed ? (
                  <ChevronDown className="h-4 w-4" />
                ) : (
                  <ChevronUp className="h-4 w-4" />
                )}
              </Button>
            </div>
          </div>
        </div>
      )}
      {isLoading ? (
        <div className="flex items-center justify-center p-8">
          <p className="text-muted-foreground">Загрузка данных...</p>
        </div>
      ) : kpiCards.length > 0 ? (
        <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-4">
          {/* Обычные кубики (не прибыль) */}
          {kpiCards.filter(kpi => !kpi.isProfit).map((kpi) => (
            <Card key={kpi.title} className={`flex flex-col justify-between min-w-0 ${kpi.isWide ? 'md:col-span-2' : ''}`}>
              <CardHeader className="pb-2 min-w-0">
                <CardDescription className="truncate">{kpi.title}</CardDescription>
                <CardTitle className="text-base sm:text-lg md:text-xl lg:text-2xl xl:text-3xl font-bold break-words overflow-hidden leading-tight">{kpi.value}</CardTitle>
                <p className="text-xs text-muted-foreground break-words">{kpi.secondaryValue}</p>
              </CardHeader>
              <CardContent className="min-w-0">
                {kpi.details && (
                  <p className="text-xs text-muted-foreground mb-2 break-words">{kpi.details}</p>
                )}
                {kpi.change.value && (
                  <div
                    className={`text-sm font-semibold flex items-center ${kpi.isPeriod ? 'justify-center' : ''} ${kpi.change.positive ? "text-green-500" : "text-red-500"}`}
                  >
                    {kpi.change.value} ({kpi.change.amount})
                  </div>
                )}
              </CardContent>
            </Card>
          ))}
          {/* Кубики прибыли справа внизу */}
          {kpiCards.filter(kpi => kpi.isProfit).map((kpi) => (
            <Card key={kpi.title} className={`flex flex-col justify-between min-w-0 ${kpi.isWide ? 'md:col-span-2' : ''}`}>
              <CardHeader className="pb-2 min-w-0">
                <CardDescription className="truncate">{kpi.title}</CardDescription>
                <CardTitle className="text-base sm:text-lg md:text-xl lg:text-2xl xl:text-3xl font-bold break-words overflow-hidden leading-tight">{kpi.value}</CardTitle>
                <p className="text-xs text-muted-foreground break-words">{kpi.secondaryValue}</p>
              </CardHeader>
              <CardContent className="min-w-0">
                {kpi.details && (
                  <p className="text-xs text-muted-foreground mb-2 break-words">{kpi.details}</p>
                )}
                {kpi.change.value && (
                  <div
                    className={`text-sm font-semibold flex items-center ${kpi.isPeriod ? 'justify-center' : ''} ${kpi.change.positive ? "text-green-500" : "text-red-500"}`}
                  >
                    {kpi.change.value} ({kpi.change.amount})
                  </div>
                )}
              </CardContent>
            </Card>
          ))}
        </div>
      ) : (
        <div className="flex items-center justify-center p-8">
          <p className="text-muted-foreground">Нет данных для отображения. Выберите период и синхронизируйте данные.</p>
        </div>
      )}

      <Card className="mt-4 overflow-hidden">
        <CardHeader className="flex flex-col gap-3 sm:flex-row sm:items-start sm:justify-between">
          <div>
            <CardTitle className="flex items-center gap-2">
              <ShieldAlert className="h-5 w-5 text-primary" />
              {t('notifications.dashboardTitle')}
            </CardTitle>
            <CardDescription>{t('notifications.dashboardDescription')}</CardDescription>
          </div>
          <div className="flex flex-wrap items-center gap-2">
            {notificationSummary?.unread_total ? (
              <Button
                variant="secondary"
                size="sm"
                onClick={async () => {
                  try {
                    const response = await api.notifications.markAllRead()
                    setNotificationSummary(response.unread_summary)
                    await loadNotifications({ force: true })
                    toast({
                      title: t('common.success'),
                      description: t('notifications.markedReadToast'),
                    })
                  } catch (error: any) {
                    toast({
                      title: t('common.error'),
                      description: error.message || t('notifications.loadError'),
                      variant: 'destructive',
                    })
                  }
                }}
              >
                {t('notifications.markAllRead')}
              </Button>
            ) : null}
            <Button
              variant="outline"
              size="sm"
              onClick={async () => {
                if (!notificationHistory.length || !confirm('Вы уверены, что хотите очистить историю уведомлений из dashboard inbox? Аудит и дедупликация сохранятся.')) {
                  return
                }

                try {
                  const response = await api.notifications.clearHistory()
                  setNotificationSummary(response.unread_summary)
                  await loadNotifications({ force: true })
                  toast({
                    title: t('common.success'),
                    description: t('notifications.clearedToast'),
                  })
                } catch (error: any) {
                  toast({
                    title: t('common.error'),
                    description: error.message || t('notifications.loadError'),
                    variant: 'destructive',
                  })
                }
              }}
              disabled={!notificationHistory.length}
            >
              {t('notifications.clearHistory')}
            </Button>
            <Button variant="outline" size="sm" onClick={() => router.push('/dashboard#notification-history')}>
              {t('notifications.openAll')}
            </Button>
            <div className="sm:hidden">
            </div>
          </div>
        </CardHeader>
        <CardContent>
          {isNotificationsLoading ? (
            <div className="grid gap-3 md:grid-cols-2">
              {Array.from({ length: 2 }).map((_, index) => (
                <div key={index} className="rounded-xl border p-4">
                  <div className="h-4 w-1/3 animate-pulse rounded bg-muted" />
                  <div className="mt-3 h-3 w-full animate-pulse rounded bg-muted" />
                  <div className="mt-2 h-3 w-2/3 animate-pulse rounded bg-muted" />
                </div>
              ))}
            </div>
          ) : prioritizedNotifications.length === 0 ? (
            <div className="rounded-2xl border border-dashed px-6 py-10 text-center">
              <p className="text-sm font-medium">{t('notifications.emptyTitle')}</p>
              <p className="mt-1 text-sm text-muted-foreground">{t('notifications.dashboardEmptyDescription')}</p>
            </div>
          ) : (
            <div className="space-y-4">
              <div className="grid gap-3 sm:grid-cols-3">
                <div className="rounded-xl border p-3">
                  <p className="text-xs uppercase tracking-wide text-muted-foreground">{t('notifications.unread')}</p>
                  <p className="mt-2 text-2xl font-semibold">{notificationSummary?.unread_total ?? 0}</p>
                </div>
                <div className="rounded-xl border border-red-200 bg-red-50/60 p-3 dark:border-red-900/40 dark:bg-red-950/20">
                  <p className="text-xs uppercase tracking-wide text-red-700 dark:text-red-200">{t('notifications.critical')}</p>
                  <p className="mt-2 text-2xl font-semibold text-red-900 dark:text-red-100">{notificationSummary?.unread_critical ?? 0}</p>
                </div>
                <div className="rounded-xl border border-amber-200 bg-amber-50/60 p-3 dark:border-amber-900/40 dark:bg-amber-950/20">
                  <p className="text-xs uppercase tracking-wide text-amber-700 dark:text-amber-200">{t('notifications.warning')}</p>
                  <p className="mt-2 text-2xl font-semibold text-amber-900 dark:text-amber-100">{notificationSummary?.unread_warning ?? 0}</p>
                </div>
              </div>
              <div className="grid gap-3 md:grid-cols-2">
                {prioritizedNotifications.map((item) => {
                  const unread = !item.read_at
                  const lifecycleKey = getNotificationLifecycleKey(item)
                  const tone = item.severity === 'critical'
                    ? 'border-red-200 bg-red-50/70 dark:border-red-900/40 dark:bg-red-950/20'
                    : item.severity === 'warning'
                      ? 'border-amber-200 bg-amber-50/70 dark:border-amber-900/40 dark:bg-amber-950/20'
                      : 'border-border bg-muted/40'

                  return (
                    <div key={item.id} className={`rounded-xl border p-4 ${tone}`}>
                      <div className="flex items-start justify-between gap-3">
                        <div className="min-w-0 flex-1">
                          <div className="flex items-center gap-2">
                            <p className="truncate text-sm font-semibold">{item.title}</p>
                            {unread ? <span className="h-2 w-2 shrink-0 rounded-full bg-current" /> : null}
                          </div>
                          <p className="mt-2 text-sm text-muted-foreground">{item.summary}</p>
                        </div>
                        <div className="flex shrink-0 flex-col items-end gap-1">
                          <Badge variant="outline" className="bg-background/70 text-[10px] uppercase tracking-wide">
                            {t(`notifications.state.${lifecycleKey}`)}
                          </Badge>
                          <Badge variant="outline" className="bg-background/70 text-[10px] uppercase tracking-wide">
                            {t(`notifications.delivery.${item.delivery_mode}`)}
                          </Badge>
                        </div>
                      </div>
                      <div className="mt-3 flex items-center justify-between gap-3 text-xs text-muted-foreground">
                        <span>{item.scope_label || item.scope_key || item.rule_code}</span>
                        <span>{formatNotificationDate(item.triggered_at, language)}</span>
                      </div>
                    </div>
                  )
                })}
              </div>
              <div id="notification-history" className="rounded-2xl border p-4">
                <div className="flex flex-col gap-2 sm:flex-row sm:items-center sm:justify-between">
                  <div>
                    <h3 className="text-sm font-semibold">{t('notifications.fullHistoryTitle')}</h3>
                    <p className="mt-1 text-xs text-muted-foreground">{t('notifications.fullHistoryDescription')}</p>
                  </div>
                  <Badge variant="outline">{fullNotificationHistory.length}</Badge>
                </div>
                <div className="mt-4 space-y-3">
                  {fullNotificationHistory.map((item) => {
                    const unread = !item.read_at
                    const lifecycleKey = getNotificationLifecycleKey(item)
                    const tone = item.severity === 'critical'
                      ? 'border-red-200 bg-red-50/70 dark:border-red-900/40 dark:bg-red-950/20'
                      : item.severity === 'warning'
                        ? 'border-amber-200 bg-amber-50/70 dark:border-amber-900/40 dark:bg-amber-950/20'
                        : 'border-border bg-muted/40'

                    return (
                      <div key={`full-${item.id}`} className={`rounded-xl border p-4 ${tone}`}>
                        <div className="flex items-start justify-between gap-3">
                          <div className="min-w-0 flex-1">
                            <div className="flex items-center gap-2">
                              <p className="truncate text-sm font-semibold">{item.title}</p>
                              {unread ? <span className="h-2 w-2 shrink-0 rounded-full bg-current" /> : null}
                            </div>
                            <p className="mt-2 text-sm text-muted-foreground">{item.summary}</p>
                          </div>
                          <div className="flex shrink-0 flex-col items-end gap-1">
                            <Badge variant="outline" className="bg-background/70 text-[10px] uppercase tracking-wide">
                              {t(`notifications.state.${lifecycleKey}`)}
                            </Badge>
                            <Badge variant="outline" className="bg-background/70 text-[10px] uppercase tracking-wide">
                              {t(`notifications.delivery.${item.delivery_mode}`)}
                            </Badge>
                          </div>
                        </div>
                        <div className="mt-3 flex items-center justify-between gap-3 text-xs text-muted-foreground">
                          <span>{item.scope_label || item.scope_key || item.rule_code}</span>
                          <span>{formatNotificationDate(item.triggered_at, language)}</span>
                        </div>
                      </div>
                    )
                  })}
                </div>
                {fullNotificationHistory.length >= notificationHistoryLimit ? (
                  <Button variant="outline" className="mt-4 w-full" onClick={() => setNotificationHistoryLimit((current) => current + 50)}>
                    {t('notifications.loadMoreHistory')}
                  </Button>
                ) : null}
              </div>
            </div>
          )}
        </CardContent>
      </Card>

      <Card className="mt-4">
        <CardHeader>
          <CardTitle>Начисления</CardTitle>
        </CardHeader>
        <CardContent className="h-[400px] w-full">
          {accrualsChartData.length === 0 ? (
            <div className="flex items-center justify-center h-full text-muted-foreground">
              <p>Нет данных для отображения. Подключите аккаунт Wildberries и синхронизируйте данные.</p>
            </div>
          ) : (
            <ChartContainer config={accrualsChartConfig} className="w-full h-full">
              <AreaChart data={accrualsChartData} margin={{ top: 10, right: 30, left: 30, bottom: 0 }}>
                <CartesianGrid strokeDasharray="3 3" vertical={false} stroke="hsl(var(--muted-foreground) / 0.2)" />
                <XAxis
                  dataKey="week"
                  tick={{ fill: 'hsl(var(--muted-foreground))', fontSize: 12 }}
                  axisLine={false}
                  tickLine={false}
                  interval={aggregation === "day" ? 0 : aggregation === "week" ? 0 : "preserveStartEnd"}
                />
                <YAxis tickFormatter={(value) => `${value / 1000}K`} tick={{ fill: 'hsl(var(--muted-foreground))' }} axisLine={false} tickLine={false} />
                <RechartsTooltip
                  content={
                    <ChartTooltipContent
                      indicator="line"
                      formatter={(value, name) => (
                        <div className="flex items-center gap-2">
                          <div
                            className="w-2.5 h-2.5 rounded-full"
                            style={{ backgroundColor: accrualsChartConfig[name as keyof typeof accrualsChartConfig].color }}
                          />
                          <span className="text-muted-foreground">{name}:</span>
                          <span className="font-bold">{value.toLocaleString("ru-RU")}₽</span>
                        </div>
                      )}
                    />
                  }
                />
                <Legend
                  wrapperStyle={{ paddingTop: '20px', cursor: 'pointer' }}
                  onClick={(e: any) => {
                    const dataKey = e.dataKey || e.value
                    if (dataKey) {
                      setActiveSeries(prev => {
                        const newSet = new Set(prev)
                        if (newSet.has(dataKey)) {
                          newSet.delete(dataKey)
                        } else {
                          newSet.add(dataKey)
                        }
                        return newSet
                      })
                    }
                  }}
                  formatter={(value: string, entry: any) => {
                    const dataKey = entry.dataKey || value
                    const isActive = activeSeries.has(dataKey)
                    return (
                      <span style={{
                        cursor: 'pointer',
                        color: isActive ? 'inherit' : '#999',
                        opacity: isActive ? 1 : 0.5,
                        userSelect: 'none'
                      }}>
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
                  stroke={accrualsChartConfig['Валовая прибыль'].color}
                  fill={accrualsChartConfig['Валовая прибыль'].color}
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

      <Card className="mt-4">
        <Tabs defaultValue="structure" className="w-full">
          <CardHeader className="flex flex-col sm:flex-row items-center justify-between pb-2 gap-4">
            <CardTitle>Структура расходов</CardTitle>
            <TabsList>
              <TabsTrigger value="structure">Распределение</TabsTrigger>
              <TabsTrigger value="dynamics">Динамика</TabsTrigger>
            </TabsList>
          </CardHeader>
          <CardContent className="w-full pt-2">
            {expensesChartData.length === 0 ? (
              <div className="flex items-center justify-center h-[400px] text-muted-foreground">
                <p>Нет данных для отображения. Подключите аккаунт Wildberries и синхронизируйте данные.</p>
              </div>
            ) : (
              <>
                <TabsContent value="dynamics" className="mt-0">
                  <div className="h-[400px] w-full">
                    <ChartContainer config={expensesChartConfig} className="w-full h-full">
                      <BarChart
                        key={`expenses-chart-${expensesChartData.length}`}
                        data={expensesChartData}
                        layout="vertical"
                        margin={{ top: 10, right: 30, left: 0, bottom: 20 }}
                      >
                        <CartesianGrid strokeDasharray="3 3" horizontal={false} stroke="hsl(var(--muted-foreground) / 0.2)" />
                        <YAxis
                          type="category"
                          dataKey="week"
                          tickLine={false}
                          axisLine={false}
                          tick={{ fill: 'hsl(var(--muted-foreground))', fontSize: 12 }}
                          width={80}
                        />
                        <XAxis
                          type="number"
                          tickFormatter={(value) => `${(value / 1000).toFixed(0)}K`}
                          tickLine={false}
                          axisLine={false}
                          tick={{ fill: 'hsl(var(--muted-foreground))' }}
                        />
                        <RechartsTooltip
                          content={
                            <ChartTooltipContent
                              formatter={(value, name) => {
                                const config = expensesChartConfig[name as keyof typeof expensesChartConfig]
                                return (
                                  <div className="flex items-center gap-2">
                                    <div
                                      className="w-2.5 h-2.5 rounded-full"
                                      style={{ backgroundColor: config?.color || '#000' }}
                                    />
                                    <span className="text-muted-foreground">{config?.label || name}:</span>
                                    <span className="font-bold">{Number(value).toLocaleString("ru-RU")}₽</span>
                                  </div>
                                )
                              }}
                            />
                          }
                        />
                        <Legend
                          content={({ payload }) => (
                            <div className="flex justify-center items-center gap-4 pt-4 flex-wrap">
                              {payload?.map((entry, index) => {
                                const dataKey = entry.dataKey || entry.value
                                const isActive = activeExpensesSeries.has(dataKey as string)
                                return (
                                  <div
                                    key={`item-${index}`}
                                    className="flex items-center gap-2 cursor-pointer"
                                    onClick={() => {
                                      setActiveExpensesSeries(prev => {
                                        const newSet = new Set(prev)
                                        if (newSet.has(dataKey as string)) {
                                          newSet.delete(dataKey as string)
                                        } else {
                                          newSet.add(dataKey as string)
                                        }
                                        return newSet
                                      })
                                    }}
                                  >
                                    <div
                                      className="w-2.5 h-2.5 rounded-full"
                                      style={{
                                        backgroundColor: entry.color,
                                        opacity: isActive ? 1 : 0.5
                                      }}
                                    />
                                    <span
                                      className="text-sm"
                                      style={{
                                        color: isActive ? 'inherit' : '#999',
                                        opacity: isActive ? 1 : 0.5
                                      }}
                                    >
                                      {entry.value}
                                    </span>
                                  </div>
                                )
                              })}
                            </div>
                          )}
                        />
                        {Object.keys(expensesChartConfig).map((key) => {
                          const isActive = activeExpensesSeries.has(key)
                          return (
                            <Bar
                              key={`expense-${key}`}
                              dataKey={key}
                              stackId="a"
                              fill={expensesChartConfig[key as keyof typeof expensesChartConfig].color}
                              fillOpacity={isActive ? 1 : 0}
                              hide={!isActive}
                            />
                          )
                        })}
                      </BarChart>
                    </ChartContainer>
                  </div>
                </TabsContent>

                <TabsContent value="structure" className="mt-0">
                  <div className="flex flex-col md:flex-row items-center justify-center gap-8 h-full min-h-[400px]">
                    <div className="flex-1 h-[450px] w-full min-w-[280px]">
                      <ChartContainer config={expensesChartConfig} className="w-full h-full mx-auto">
                        <PieChart>
                          <Pie
                            data={pieChartData}
                            cx="50%"
                            cy="50%"
                            labelLine={false}
                            outerRadius={190}
                            fill="#8884d8"
                            dataKey="value"
                            isAnimationActive={false}
                            activeIndex={pieChartData.findIndex(item => item.name === activePieSegment)}
                            activeShape={({ cx, cy, midAngle, innerRadius, outerRadius, startAngle, endAngle, fill }: any) => {
                              const RADIAN = Math.PI / 180
                              const shift = 10
                              const x = cx + shift * Math.cos(-midAngle * RADIAN)
                              const y = cy + shift * Math.sin(-midAngle * RADIAN)

                              return (
                                <g>
                                  <Sector
                                    cx={x}
                                    cy={y}
                                    innerRadius={innerRadius}
                                    outerRadius={outerRadius}
                                    startAngle={startAngle}
                                    endAngle={endAngle}
                                    fill={fill}
                                  />
                                </g>
                              )
                            }}
                            label={({ cx, cy, midAngle, innerRadius, outerRadius, percent, index }) => {
                              const isSelected = pieChartData[index].name === activePieSegment

                              const RADIAN = Math.PI / 180
                              // Если выбран, сдвигаем текст вместе с сектором
                              const shift = isSelected ? 10 : 0
                              const xCenter = cx + shift * Math.cos(-midAngle * RADIAN)
                              const yCenter = cy + shift * Math.sin(-midAngle * RADIAN)

                              const radius = innerRadius + (outerRadius - innerRadius) * 0.5
                              const x = xCenter + radius * Math.cos(-midAngle * RADIAN)
                              const y = yCenter + radius * Math.sin(-midAngle * RADIAN)

                              if (percent < 0.05 && !isSelected) return null

                              return (
                                <text
                                  x={x}
                                  y={y}
                                  fill="white"
                                  textAnchor="middle"
                                  dominantBaseline="central"
                                  fontSize={12}
                                  fontWeight={isSelected ? "900" : "bold"}
                                >
                                  {`${(percent * 100).toFixed(0)}%`}
                                </text>
                              )
                            }}
                            onClick={(data) => {
                              setActivePieSegment(prev => prev === data.name ? null : data.name)
                            }}
                          >
                            {pieChartData.map((entry, index) => (
                              <Cell
                                key={`cell-${index}`}
                                fill={expensesChartConfig[entry.name as keyof typeof expensesChartConfig]?.color || "#8884d8"}
                                stroke="hsl(var(--background))"
                                strokeWidth={2}
                              />
                            ))}
                          </Pie>
                          <RechartsTooltip
                            content={
                              <ChartTooltipContent
                                hideLabel
                                formatter={(value, name) => {
                                  const percent = totalExpensesSum > 0 ? (Number(value) / totalExpensesSum * 100).toFixed(1) : "0"
                                  const config = expensesChartConfig[name as keyof typeof expensesChartConfig]
                                  return (
                                    <div className="flex items-center gap-2">
                                      <div
                                        className="w-2.5 h-2.5 rounded-full"
                                        style={{ backgroundColor: config?.color || '#000' }}
                                      />
                                      <span className="text-muted-foreground">{name}:</span>
                                      <span className="font-bold">{Number(value).toLocaleString("ru-RU")}₽ ({percent}%)</span>
                                    </div>
                                  )
                                }}
                              />
                            }
                          />
                        </PieChart>
                      </ChartContainer>
                    </div>
                    {/* Кастомная легенда справа (или снизу на мобилке) */}
                    <div className="flex flex-col gap-2 w-full md:w-auto p-4 bg-muted/20 rounded-lg">
                      {pieChartData.map((entry, index) => {
                        const config = expensesChartConfig[entry.name as keyof typeof expensesChartConfig]
                        const percent = totalExpensesSum > 0 ? (entry.value / totalExpensesSum * 100).toFixed(1) : "0"
                        const isActive = activePieSegment === entry.name
                        return (
                          <div
                            key={`legend-${index}`}
                            className={cn(
                              "flex items-center justify-between gap-4 text-sm w-full md:min-w-[200px] cursor-pointer transition-all p-1 rounded-sm",
                              activePieSegment && !isActive ? "opacity-50" : "hover:bg-muted/50"
                            )}
                            onClick={() => setActivePieSegment(isActive ? null : entry.name)}
                          >
                            <div className="flex items-center gap-2">
                              <div
                                className="w-3 h-3 rounded-full shrink-0"
                                style={{ backgroundColor: config?.color || '#8884d8' }}
                              />
                              <span className={cn("font-medium", isActive ? "text-foreground font-bold" : "text-muted-foreground")}>{entry.name}</span>
                            </div>
                            <div className="flex items-center gap-2">
                              <span className="font-bold">{entry.value.toLocaleString("ru-RU")}₽</span>
                              <span className="text-xs text-muted-foreground w-12 text-right">({percent}%)</span>
                            </div>
                          </div>
                        )
                      })}
                      <div className="border-t pt-2 mt-2 flex items-center justify-between gap-4">
                        <span className="font-bold">Итого</span>
                        <span className="font-bold">{totalExpensesSum.toLocaleString("ru-RU")}₽</span>
                      </div>
                    </div>
                  </div>
                </TabsContent>
              </>
            )}
          </CardContent>
        </Tabs>
      </Card>
    </div>
  )
}
