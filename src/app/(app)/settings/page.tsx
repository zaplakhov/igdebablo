"use client"

import { Button } from "@/components/ui/button"
import {
  Accordion,
  AccordionContent,
  AccordionItem,
  AccordionTrigger,
} from "@/components/ui/accordion"
import {
  Card,
  CardContent,
  CardDescription,
  CardFooter,
  CardHeader,
  CardTitle,
} from "@/components/ui/card"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
import {
  BellRing,
  Check,
  CheckCircle2,
  Copy,
  ExternalLink,
  Loader2,
  MessageSquare,
  ShieldAlert,
  TestTube2,
  Upload,
  XCircle,
  Zap,
} from "lucide-react"
import { Progress } from "@/components/ui/progress"
import * as React from "react"
import {
  getNotificationBackoffUntil,
  getNotificationRequestLockUntil,
  NOTIFICATION_BACKOFF_MS,
  setNotificationBackoffUntil,
} from "@/components/common/notification-bell"
import { api, KPIThresholdsUpdate, WBAccount, User, SyncTask } from "@/lib/api"
import {
  formatNotificationDate,
  getNotificationLifecycleKey,
  prioritizeNotificationHistory,
} from "@/components/common/notification-center-sheet"
import { useToast } from "@/hooks/use-toast"
import { useRouter } from "next/navigation"
import { checkAuth } from "@/lib/auth"
import { useLanguage } from "@/contexts/LanguageContext"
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
import { Badge } from "@/components/ui/badge"
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog"
import { ScrollArea } from "@/components/ui/scroll-area"
import { Separator } from "@/components/ui/separator"
import { Switch } from "@/components/ui/switch"
import {
  Tooltip,
  TooltipContent,
  TooltipProvider,
  TooltipTrigger,
} from "@/components/ui/tooltip"
import type {
  NotificationCheckResponse,
  NotificationDeliveryMode,
  NotificationLogResponse,
  NotificationRuleConfig,
  NotificationSettingsResponse,
  NotificationSettingsUpdate,
  NotificationUnreadSummaryResponse,
} from "@/types/api-contract"

const NOTIFICATION_RULE_GROUPS: Record<string, "health" | "marketing" | "catalog"> = {
  critical_net_loss: "health",
  profit_drop: "health",
  ad_cost_overrun: "marketing",
  expense_spike: "marketing",
  returns_spike: "catalog",
  sku_bleeding: "catalog",
  silent_profit_erosion: "health",
}

type SettingsTabValue = "profile" | "wildberries" | "notifications"

const NOTIFICATION_HASH_TABS: Record<string, SettingsTabValue> = {
  '#profile': 'profile',
  '#wildberries': 'wildberries',
  '#notifications': 'notifications',
  '#notification-control-center': 'notifications',
  '#notification-history': 'notifications',
}

function getSettingsTabFromHash(hash: string): SettingsTabValue | null {
  return NOTIFICATION_HASH_TABS[hash] ?? null
}

function cloneNotificationSettings(settings: NotificationSettingsResponse): NotificationSettingsResponse {
  return {
    ...settings,
    quiet_hours: { ...settings.quiet_hours },
    digest: { ...settings.digest },
    channel: { ...settings.channel },
    summary: {
      ...settings.summary,
      enabled_rules: [...settings.summary.enabled_rules],
      instant_rules: [...settings.summary.instant_rules],
      business_hours_rules: [...settings.summary.business_hours_rules],
      digest_rules: [...settings.summary.digest_rules],
      quiet_hours: { ...settings.summary.quiet_hours },
      digest: { ...settings.summary.digest },
    },
    rules: settings.rules.map((rule) => ({ ...rule })),
  }
}

function applyNotificationPreset(settings: NotificationSettingsResponse, preset: string): NotificationSettingsResponse {
  const next = cloneNotificationSettings(settings)
  next.preset = preset

  if (preset === "always_on") {
    next.is_active = true
    next.critical_override = true
    next.quiet_hours.enabled = false
    next.digest.enabled = true
    next.rules = next.rules.map((rule) => ({
      ...rule,
      is_enabled: true,
      delivery_mode: rule.rule_code === "silent_profit_erosion" ? "digest" : "instant",
    }))
    return next
  }

  if (preset === "working_day") {
    next.is_active = true
    next.critical_override = true
    next.quiet_hours.enabled = true
    next.digest.enabled = true
    next.rules = next.rules.map((rule) => ({
      ...rule,
      is_enabled: true,
      delivery_mode:
        rule.rule_code === "critical_net_loss"
          ? "instant"
          : rule.rule_code === "sku_bleeding" || rule.rule_code === "silent_profit_erosion"
            ? "digest"
            : rule.rule_code === "ad_cost_overrun" || rule.rule_code === "profit_drop" || rule.rule_code === "expense_spike" || rule.rule_code === "returns_spike"
            ? "business_hours"
            : rule.delivery_mode,
    }))
    return next
  }

  if (preset === "critical_only") {
    next.is_active = true
    next.critical_override = true
    next.digest.enabled = false
    next.rules = next.rules.map((rule) => ({
      ...rule,
      is_enabled: rule.rule_code === "critical_net_loss",
      delivery_mode: rule.rule_code === "critical_net_loss" ? "instant" : "digest",
    }))
    return next
  }

  if (preset === "digest_only") {
    next.is_active = true
    next.critical_override = false
    next.quiet_hours.enabled = false
    next.digest.enabled = true
    next.rules = next.rules.map((rule) => ({
      ...rule,
      is_enabled: true,
      delivery_mode: "digest",
    }))
  }

  return next
}

function buildNotificationPayload(settings: NotificationSettingsResponse): NotificationSettingsUpdate {
  return {
    is_active: settings.is_active,
    preset: settings.preset,
    critical_override: settings.critical_override,
    quiet_hours: settings.quiet_hours,
    digest: settings.digest,
    rules: Object.fromEntries(
      settings.rules.map((rule) => [
        rule.rule_code,
        {
          is_enabled: rule.is_enabled,
          delivery_mode: rule.delivery_mode,
          threshold: rule.threshold,
          recovery_threshold: rule.recovery_threshold,
          cooldown_hours: rule.cooldown_hours,
          lookback_days: rule.lookback_days,
          sample_guard: rule.sample_guard,
        },
      ])
    ),
  }
}

function formatPolicyRuleList(ruleCodes: string[], settings: NotificationSettingsResponse | null, t: (key: string) => string) {
  if (!settings) {
    return t('notifications.policyNone')
  }

  const labels = settings.rules
    .filter((rule) => ruleCodes.includes(rule.rule_code) && rule.is_enabled)
    .map((rule) => rule.title)

  return labels.length > 0 ? labels.join(', ') : t('notifications.policyNone')
}

function buildNotificationPolicySummary(settings: NotificationSettingsResponse | null, t: (key: string) => string) {
  if (!settings) {
    return []
  }

  const quietHours = settings.quiet_hours.enabled
    ? `${settings.quiet_hours.start}-${settings.quiet_hours.end}`
    : t('notifications.policyDisabled')

  const digestTime = settings.digest.enabled
    ? settings.digest.time
    : t('notifications.policyDisabled')

  const instantRules = settings.rules.filter((rule) => rule.is_enabled && rule.delivery_mode === 'instant').map((rule) => rule.rule_code)
  const businessHoursRules = settings.rules.filter((rule) => rule.is_enabled && rule.delivery_mode === 'business_hours').map((rule) => rule.rule_code)
  const digestRules = settings.rules.filter((rule) => rule.is_enabled && rule.delivery_mode === 'digest').map((rule) => rule.rule_code)

  return [
    t('notifications.policyInstant').replace('{value}', formatPolicyRuleList(instantRules, settings, t)),
    t('notifications.policyBusinessHours').replace('{value}', formatPolicyRuleList(businessHoursRules, settings, t)),
    t('notifications.policyDigest').replace('{value}', formatPolicyRuleList(digestRules, settings, t)),
    t('notifications.policyQuietHours').replace('{value}', quietHours),
    t('notifications.policyDigestTime').replace('{value}', digestTime),
    t('notifications.policyCriticalOverride').replace('{value}', settings.critical_override ? t('notifications.policyEnabled') : t('notifications.policyDisabled')),
  ]
}

export default function SettingsPage() {
  const router = useRouter()
  const { toast } = useToast()
  const { language, setLanguage, t } = useLanguage()
  const [user, setUser] = React.useState<User | null>(null)
  const [wbApiKey, setWbApiKey] = React.useState("")
  const [wbAccounts, setWbAccounts] = React.useState<WBAccount[]>([])
  const [isLoading, setIsLoading] = React.useState(false)
  const [isLoadingAccounts, setIsLoadingAccounts] = React.useState(true)
  const [deletingAccountId, setDeletingAccountId] = React.useState<number | null>(null)
  const [csvFile, setCsvFile] = React.useState<File | null>(null)
  const [lastCostPriceUpload, setLastCostPriceUpload] = React.useState<Date | null>(null)
  const [lastCostPriceFileName, setLastCostPriceFileName] = React.useState<string | null>(null)
  const [syncTasks, setSyncTasks] = React.useState<Record<number, SyncTask>>({})
  const [primarySyncDates, setPrimarySyncDates] = React.useState<Record<number, string>>(() => {
    if (typeof window === 'undefined') {
      return {}
    }

    const saved = window.localStorage.getItem('primarySyncDates')
    if (saved) {
      try {
        return JSON.parse(saved)
      } catch (e) {
        console.error('Ошибка загрузки дат первичной синхронизации:', e)
      }
    }

    return {}
  })

  // Сохранение в localStorage при изменении
  React.useEffect(() => {
    localStorage.setItem('primarySyncDates', JSON.stringify(primarySyncDates))
  }, [primarySyncDates])

  // Профиль
  const [email, setEmail] = React.useState("")
  const [nickname, setNickname] = React.useState("")
  const [password, setPassword] = React.useState("")
  const [confirmPassword, setConfirmPassword] = React.useState("")
  const [telegramId, setTelegramId] = React.useState("")
  const [taxAccounting, setTaxAccounting] = React.useState<string>("none")
  const [isSavingProfile, setIsSavingProfile] = React.useState(false)
  const [kpiThresholdsDraft, setKpiThresholdsDraft] = React.useState<KPIThresholdsUpdate | null>(null)
  const [isSavingKpiThresholds, setIsSavingKpiThresholds] = React.useState(false)

  // Telegram привязка
  const [isTelegramDialogOpen, setIsTelegramDialogOpen] = React.useState(false)
  const [bindingCode, setBindingCode] = React.useState("")
  const [botUsername, setBotUsername] = React.useState("")
  const [codeCopied, setCodeCopied] = React.useState(false)
  const [isCheckingBinding, setIsCheckingBinding] = React.useState(false)
  const [isUnbindingTelegram, setIsUnbindingTelegram] = React.useState(false)
  const [notificationSettings, setNotificationSettings] = React.useState<NotificationSettingsResponse | null>(null)
  const [notificationHistory, setNotificationHistory] = React.useState<NotificationLogResponse[]>([])
  const [notificationSummary, setNotificationSummary] = React.useState<NotificationUnreadSummaryResponse | null>(null)
  const [notificationCheckResult, setNotificationCheckResult] = React.useState<NotificationCheckResponse | null>(null)
  const [isLoadingNotifications, setIsLoadingNotifications] = React.useState(true)
  const [isSavingNotifications, setIsSavingNotifications] = React.useState(false)
  const [isSendingNotificationTest, setIsSendingNotificationTest] = React.useState(false)
  const [isRunningNotificationCheck, setIsRunningNotificationCheck] = React.useState(false)
  const [isUpdatingNotificationInbox, setIsUpdatingNotificationInbox] = React.useState(false)
  const [activeTab, setActiveTab] = React.useState<SettingsTabValue>(() => {
    if (typeof window === 'undefined') {
      return 'profile'
    }

    return getSettingsTabFromHash(window.location.hash) ?? 'profile'
  })
  const [pendingNotificationHash, setPendingNotificationHash] = React.useState<string | null>(() => {
    if (typeof window === 'undefined') {
      return null
    }

    return window.location.hash || null
  })
  const isTelegramConnected = notificationSettings?.channel.telegram_connected ?? Boolean(user?.telegram_id)
  const telegramTarget = notificationSettings?.channel.telegram_target ?? user?.telegram_id ?? null
  const isNotificationRequestInFlightRef = React.useRef(false)
  const notificationRetryTimeoutRef = React.useRef<number | null>(null)
  const hasLoadedKpiThresholdsRef = React.useRef(false)
  const hasLoadedWbAccountsRef = React.useRef(false)
  const hasLoadedCostPricesRef = React.useRef(false)
  const syncPollingIntervalsRef = React.useRef<Record<number, number>>({})

  const pollSyncTask = React.useCallback((accountId: number, taskId: number) => {
    if (syncPollingIntervalsRef.current[taskId]) return

    const pollInterval = window.setInterval(async () => {
      try {
        const task = await api.wb.getSyncTask(taskId)
        setSyncTasks(prev => ({ ...prev, [accountId]: task }))

        if (task.status === 'completed') {
          window.clearInterval(pollInterval)
          delete syncPollingIntervalsRef.current[taskId]

          try {
            const accounts = await api.wb.getAccounts()
            setWbAccounts(accounts)
          } catch (error) {
            console.error('Ошибка при обновлении списка аккаунтов:', error)
          }

          toast({
            title: t('common.success'),
            description: `Загружено ${task.records_imported.toLocaleString()} записей истории продаж`,
          })
          setPrimarySyncDates(prev => ({
            ...prev,
            [accountId]: new Date().toISOString()
          }))
        } else if (task.status === 'failed') {
          window.clearInterval(pollInterval)
          delete syncPollingIntervalsRef.current[taskId]
          toast({
            title: t('common.error'),
            description: task.error_message || 'Не удалось загрузить историю',
            variant: "destructive",
          })
        }
      } catch (error) {
        console.error('Ошибка при проверке статуса задачи:', error)
      }
    }, 3000)

    syncPollingIntervalsRef.current[taskId] = pollInterval
  }, [t, toast])

  React.useEffect(() => {
    return () => {
      Object.values(syncPollingIntervalsRef.current).forEach((intervalId) => {
        window.clearInterval(intervalId)
      })
      syncPollingIntervalsRef.current = {}
    }
  }, [])

  const syncTabWithHash = React.useCallback(() => {
    if (typeof window === 'undefined') {
      return
    }

    const hash = window.location.hash
    const nextTab = getSettingsTabFromHash(hash)

    if (nextTab) {
      setActiveTab(nextTab)
    }

    setPendingNotificationHash(hash || null)
  }, [])

  React.useEffect(() => {
    syncTabWithHash()
    window.addEventListener('hashchange', syncTabWithHash)

    return () => {
      window.removeEventListener('hashchange', syncTabWithHash)
    }
  }, [syncTabWithHash])

  React.useEffect(() => {
    if (typeof window === 'undefined' || !pendingNotificationHash) {
      return
    }

    const requiredTab = getSettingsTabFromHash(pendingNotificationHash)
    if (requiredTab && activeTab !== requiredTab) {
      return
    }

    const target = document.querySelector(pendingNotificationHash)
    if (!(target instanceof HTMLElement)) {
      return
    }

    window.requestAnimationFrame(() => {
      target.scrollIntoView({ behavior: 'smooth', block: 'start' })
    })
    setPendingNotificationHash(null)
  }, [activeTab, pendingNotificationHash])

  // Проверка аутентификации и загрузка пользователя
  React.useEffect(() => {
    const loadData = async () => {
      const isAuth = await checkAuth()
      if (!isAuth) {
        router.push("/")
        return
      }

      try {
        const userData = await api.auth.getMe()
        setUser(userData)
        setEmail(userData.email)
        setNickname(userData.nickname || "")
        setTelegramId(userData.telegram_id || "")
        setTaxAccounting(userData.tax_accounting || "none")

        // Если Telegram уже привязан, закрываем диалог если он открыт
        if (userData.telegram_id) {
          setIsTelegramDialogOpen(false)
          setIsCheckingBinding(false)
        }
      } catch {
        router.push("/")
      }
    }
    loadData()
  }, [router])

  React.useEffect(() => {
    const loadKpiThresholds = async () => {
      if (!user || activeTab !== 'profile' || hasLoadedKpiThresholdsRef.current) return

      hasLoadedKpiThresholdsRef.current = true

      try {
        const result = await api.settings.getKPIThresholds()
        setKpiThresholdsDraft({
          margin_warn: result.margin_warn,
          margin_critical: result.margin_critical,
          drr_warn: result.drr_warn,
          drr_critical: result.drr_critical,
          returns_warn: result.returns_warn,
          returns_critical: result.returns_critical,
          logistics_warn: result.logistics_warn,
          logistics_critical: result.logistics_critical,
        })
      } catch (error: any) {
        toast({
          title: t('common.error'),
          description: error.message || 'Не удалось загрузить пороги KPI',
          variant: 'destructive',
        })
        hasLoadedKpiThresholdsRef.current = false
      }
    }

    void loadKpiThresholds()
  }, [activeTab, user, t, toast])

  const loadNotifications = React.useCallback(async (options?: { force?: boolean; showErrorToast?: boolean }) => {
    if (!options?.force) {
      const lockUntil = getNotificationRequestLockUntil()
      if (lockUntil > Date.now()) {
        if (notificationRetryTimeoutRef.current === null) {
          notificationRetryTimeoutRef.current = window.setTimeout(() => {
            notificationRetryTimeoutRef.current = null
            void loadNotifications()
          }, Math.min(lockUntil - Date.now(), 300))
        }
        setIsLoadingNotifications(false)
        return
      }
    }

    if (!options?.force && Date.now() < getNotificationBackoffUntil()) {
      setIsLoadingNotifications(false)
      return
    }

    if (isNotificationRequestInFlightRef.current) {
      return
    }

    isNotificationRequestInFlightRef.current = true
    setIsLoadingNotifications(true)

    try {
      const [settingsResult, summaryResult, historyResult] = await Promise.allSettled([
        api.notifications.getSettings(),
        api.notifications.getUnreadSummary(),
        api.notifications.getHistory(8),
      ])

      const hadFailure = [settingsResult, summaryResult, historyResult].some((result) => result.status === 'rejected')

      setNotificationBackoffUntil(hadFailure ? Date.now() + NOTIFICATION_BACKOFF_MS : 0)
      setNotificationSettings(settingsResult.status === 'fulfilled' ? settingsResult.value : null)
      setNotificationSummary(summaryResult.status === 'fulfilled' ? summaryResult.value : null)
      setNotificationHistory(historyResult.status === 'fulfilled' ? historyResult.value : [])

      if (hadFailure && options?.showErrorToast) {
        const firstError = [settingsResult, summaryResult, historyResult].find((result) => result.status === 'rejected')
        const error = firstError?.status === 'rejected' ? firstError.reason : null
        toast({
          title: t('common.error'),
          description: error.message || t('notifications.loadError'),
          variant: 'destructive',
        })
      }
    } finally {
      isNotificationRequestInFlightRef.current = false
      setIsLoadingNotifications(false)
    }
  }, [t, toast])

  React.useEffect(() => {
    if (!user || activeTab !== 'notifications') return

    void loadNotifications()

    return () => {
      if (notificationRetryTimeoutRef.current !== null) {
        window.clearTimeout(notificationRetryTimeoutRef.current)
        notificationRetryTimeoutRef.current = null
      }
    }
  }, [activeTab, loadNotifications, user])

  // Загрузка аккаунтов WB
  React.useEffect(() => {
    if (!user || activeTab !== 'wildberries') return

    let isCancelled = false

    const loadAccounts = async (options?: { showLoading?: boolean }) => {
      if (options?.showLoading) {
        setIsLoadingAccounts(true)
      }

      try {
        const accounts = await api.wb.getAccounts()
        if (isCancelled) return
        setWbAccounts(accounts)
        hasLoadedWbAccountsRef.current = true

        // Загружаем задачи синхронизации
        try {
          const tasks = await api.wb.getSyncTasks()
          if (isCancelled) return
          const tasksMap: Record<number, SyncTask> = {}
          tasks.forEach(task => {
            if (task.status === 'running' || task.status === 'pending') {
              tasksMap[task.wb_account_id] = task
              pollSyncTask(task.wb_account_id, task.id)
            }
          })
          setSyncTasks(tasksMap)
        } catch (syncError) {
          console.error("Ошибка загрузки задач синхронизации:", syncError)
        }
      } catch (error: any) {
        console.error("Ошибка загрузки аккаунтов:", error)
        // Если ошибка авторизации, перенаправляем на страницу входа
        if (error.message?.includes('401') || error.message?.includes('Не удалось подтвердить')) {
          router.push("/")
        }
      } finally {
        if (!isCancelled) {
          setIsLoadingAccounts(false)
        }
      }
    }
    loadAccounts({ showLoading: !hasLoadedWbAccountsRef.current })

    // Периодическое обновление списка аккаунтов для отображения актуальной даты синхронизации
    // Обновляем каждые 30 секунд, чтобы видеть изменения после инкрементной синхронизации
    const intervalId = setInterval(() => {
      if (document.hidden) return
      loadAccounts()
    }, 30000)

    // Обновление при фокусе на страницу (если прошло более 10 секунд)
    const handleFocus = () => {
      loadAccounts()
    }
    window.addEventListener('focus', handleFocus)

    return () => {
      isCancelled = true
      clearInterval(intervalId)
      window.removeEventListener('focus', handleFocus)
    }
  }, [activeTab, pollSyncTask, router, user])

  // Загрузка информации о последней загрузке себестоимости
  React.useEffect(() => {
    const loadLastUploadDate = async () => {
      if (!user || activeTab !== 'wildberries' || hasLoadedCostPricesRef.current) return

      hasLoadedCostPricesRef.current = true

      try {
        const data = await api.costPrices.getLastUploadDate()
        if (data.has_data && data.last_upload) {
          setLastCostPriceUpload(new Date(data.last_upload))
        }
        // Загружаем имя файла из localStorage
        const savedFileName = localStorage.getItem('lastCostPriceFileName')
        if (savedFileName) {
          setLastCostPriceFileName(savedFileName)
        }
      } catch (error: any) {
        console.error("Ошибка загрузки даты последней загрузки себестоимости:", error)
        hasLoadedCostPricesRef.current = false
      }
    }
    loadLastUploadDate()
  }, [activeTab, user])

  const handleSaveProfile = async () => {
    if (password && password !== confirmPassword) {
      toast({
        title: t('common.error'),
        description: "Пароли не совпадают",
        variant: "destructive",
      })
      return
    }

    if (password && password.length < 6) {
      toast({
        title: t('common.error'),
        description: "Пароль должен содержать минимум 6 символов",
        variant: "destructive",
      })
      return
    }

    setIsSavingProfile(true)
    try {
      const updateData: { nickname?: string; password?: string; telegram_id?: string | null; tax_accounting?: string | null } = {}
      // Email нельзя изменить после регистрации
      if (nickname !== (user?.nickname || "")) {
        updateData.nickname = nickname
      }
      if (telegramId !== (user?.telegram_id || "")) {
        updateData.telegram_id = telegramId || null
      }
      if (taxAccounting !== (user?.tax_accounting || "none")) {
        updateData.tax_accounting = taxAccounting === "none" ? null : taxAccounting
      }
      if (password) {
        updateData.password = password
      }

      // Если есть изменения в профиле, сохраняем их
      if (Object.keys(updateData).length > 0) {
        const updatedUser = await api.auth.updateProfile(updateData)
        setUser(updatedUser)
        // Обновляем локальные состояния из обновленных данных пользователя
        setEmail(updatedUser.email)
        setNickname(updatedUser.nickname || "")
        setTelegramId(updatedUser.telegram_id || "")
        setTaxAccounting(updatedUser.tax_accounting || "none")
        setPassword("")
        setConfirmPassword("")
        toast({
          title: t('common.success'),
          description: t('settings.saved'),
        })
      } else {
        // Если нет изменений в профиле, но язык мог быть изменен (уже сохранен в localStorage)
        // Просто показываем успешное сообщение
        toast({
          title: t('common.success'),
          description: t('settings.settingsSaved'),
        })
      }
    } catch (error: any) {
      toast({
        title: t('common.error'),
        description: error.message || "Не удалось обновить профиль",
        variant: "destructive",
      })
    } finally {
      setIsSavingProfile(false)
    }
  }

  const handleConnectWB = async () => {
    if (!wbApiKey.trim()) {
      toast({
        title: t('common.error'),
        description: t('settings.enterToken'),
        variant: "destructive",
      })
      return
    }

    setIsLoading(true)
    try {
      const result = await api.wb.createAccount(wbApiKey)
      setWbApiKey("")
      const accounts = await api.wb.getAccounts()
      const newAccount = accounts.find(a => a.id === result.account.id)

      if (newAccount) {
        setSyncTasks(prev => ({
          ...prev,
          [newAccount.id]: { id: result.sync_task_id, wb_account_id: newAccount.id, status: 'pending', progress: 0, message: 'Подготовка...', date_from: null, date_to: null, records_imported: 0, total_records: 0, error_message: null }
        }))
        pollSyncTask(newAccount.id, result.sync_task_id)
      }

      setWbAccounts(accounts)
      toast({
        title: t('common.success'),
        description: "Аккаунт Wildberries подключен. Начинается загрузка истории...",
      })
    } catch (error: any) {
      toast({
        title: t('common.error'),
        description: error.message || "Не удалось подключить аккаунт",
        variant: "destructive",
      })
    } finally {
      setIsLoading(false)
    }
  }

  const handleUploadCSV = async () => {
    if (!csvFile) {
      toast({
        title: t('common.error'),
        description: "Выберите файл для загрузки",
        variant: "destructive",
      })
      return
    }

    setIsLoading(true)
    try {
      await api.costPrices.uploadCSV(csvFile)

      // После загрузки CSV пересчитываем себестоимость для существующих продаж
      try {
        const result = await api.costPrices.recalculateSales()
        toast({
          title: t('common.success'),
          description: `Файл загружен. Обновлено продаж: ${result.updated_sales}`,
        })
      } catch (recalcError: any) {
        // Если пересчет не удался, все равно показываем успех загрузки
        toast({
          title: t('common.success'),
          description: "Файл загружен и обработан",
        })
        console.warn("Ошибка пересчета продаж:", recalcError)
      }

      // Обновляем дату последней загрузки и имя файла
      setLastCostPriceUpload(new Date())
      setLastCostPriceFileName(csvFile.name)
      localStorage.setItem('lastCostPriceFileName', csvFile.name)
      setCsvFile(null)
      const fileInput = document.getElementById("csv-upload") as HTMLInputElement
      if (fileInput) fileInput.value = ""
    } catch (error: any) {
      toast({
        title: t('common.error'),
        description: error.message || "Не удалось загрузить файл",
        variant: "destructive",
      })
    } finally {
      setIsLoading(false)
    }
  }

  const handleGenerateBindingCode = async () => {
    try {
      const result = await api.telegram.generateBindingCode()
      setBindingCode(result.code)
      setBotUsername(result.bot_username)
      setIsTelegramDialogOpen(true)
      setCodeCopied(false)

      // Начинаем проверку статуса привязки
      startCheckingBinding(result.code)
    } catch (error: any) {
      toast({
        title: t('common.error'),
        description: error.message || "Не удалось сгенерировать код",
        variant: "destructive",
      })
    }
  }

  const handleUnbindTelegram = async () => {
    setIsUnbindingTelegram(true)

    try {
      await api.auth.updateProfile({ telegram_id: null })
      const userData = await api.auth.getMe()
      setUser(userData)
      setTelegramId("")
      setNotificationSettings((current) => current ? {
        ...current,
        channel: {
          ...current.channel,
          telegram_connected: false,
          telegram_target: null,
        },
      } : current)
      void loadNotifications({ force: true })
      toast({
        title: t('common.success'),
        description: "Telegram отвязан",
      })
    } catch (error: any) {
      toast({
        title: t('common.error'),
        description: error.message || "Не удалось отвязать Telegram",
        variant: "destructive",
      })
    } finally {
      setIsUnbindingTelegram(false)
    }
  }

  const startCheckingBinding = (code: string) => {
    setIsCheckingBinding(true)
    let checkCount = 0
    const maxChecks = 150 // 5 минут = 150 проверок по 2 секунды

    const checkInterval = setInterval(async () => {
      checkCount++
      try {
        // Проверяем, привязан ли уже Telegram
        const userData = await api.auth.getMe()
        if (userData.telegram_id) {
          setTelegramId(userData.telegram_id)
          setUser(userData)
          setNotificationSettings((current) => current ? {
            ...current,
            channel: {
              ...current.channel,
              telegram_connected: true,
              telegram_target: userData.telegram_id,
            },
          } : current)
          setIsTelegramDialogOpen(false)
          clearInterval(checkInterval)
          setIsCheckingBinding(false)
          void loadNotifications({ force: true })
          toast({
            title: t('common.success'),
            description: "Telegram успешно привязан!",
          })
          return
        }

        // Проверяем статус кода
        const status = await api.telegram.checkBindingCode(code)
        if (!status.valid) {
          clearInterval(checkInterval)
          setIsCheckingBinding(false)
          // Не показываем ошибку, если код просто истек - пользователь может сгенерировать новый
          return
        }

        // Если достигли максимума проверок
        if (checkCount >= maxChecks) {
          clearInterval(checkInterval)
          setIsCheckingBinding(false)
          toast({
            title: t('common.error'),
            description: "Время ожидания истекло. Пожалуйста, попробуйте снова.",
            variant: "destructive",
          })
        }
      } catch (error) {
        // Игнорируем ошибки при проверке, но продолжаем проверять
        console.error("Ошибка проверки привязки:", error)
      }
    }, 2000) // Проверяем каждые 2 секунды
  }

  const handleCopyCode = () => {
    navigator.clipboard.writeText(bindingCode)
    setCodeCopied(true)
    setTimeout(() => setCodeCopied(false), 2000)
  }

  const updateNotificationRule = React.useCallback((ruleCode: string, patch: Partial<NotificationRuleConfig>) => {
    setNotificationSettings((current) => {
      if (!current) return current

      return {
        ...current,
        rules: current.rules.map((rule) => (rule.rule_code === ruleCode ? { ...rule, ...patch } : rule)),
      }
    })
  }, [])

  const handleSaveNotifications = async () => {
    if (!notificationSettings) return

    setIsSavingNotifications(true)
    try {
      const updated = await api.notifications.updateSettings(buildNotificationPayload(notificationSettings))
      setNotificationSettings(updated)
      await loadNotifications({ force: true })
      toast({
        title: t('common.success'),
        description: t('notifications.saved'),
      })
    } catch (error: any) {
      toast({
        title: t('common.error'),
        description: error.message || t('notifications.loadError'),
        variant: 'destructive',
      })
    } finally {
      setIsSavingNotifications(false)
    }
  }

  const handleSendNotificationTest = async () => {
    setIsSendingNotificationTest(true)
    try {
      const result = await api.notifications.sendTest()
      await loadNotifications({ force: true })
      toast({
        title: t('common.success'),
        description: result.message || t('notifications.testSent'),
      })
    } catch (error: any) {
      toast({
        title: t('common.error'),
        description: error.message || t('notifications.loadError'),
        variant: 'destructive',
      })
    } finally {
      setIsSendingNotificationTest(false)
    }
  }

  const handleRunNotificationCheck = async () => {
    setIsRunningNotificationCheck(true)
    try {
      const result = await api.notifications.check()
      setNotificationCheckResult(result)
      await loadNotifications({ force: true })
      toast({
        title: t('common.success'),
        description: t('notifications.checkComplete').replace('{count}', String(result.alerts_sent)),
      })
    } catch (error: any) {
      toast({
        title: t('common.error'),
        description: error.message || t('notifications.loadError'),
        variant: 'destructive',
      })
    } finally {
      setIsRunningNotificationCheck(false)
    }
  }

  const handleBulkNotificationAction = async (action: 'mark' | 'clear') => {
    if (action === 'clear' && !confirm('Вы уверены, что хотите очистить историю уведомлений из пользовательского inbox? Аудит и дедупликация в backend сохранятся.')) {
      return
    }

    setIsUpdatingNotificationInbox(true)
    try {
      const result = action === 'mark'
        ? await api.notifications.markAllRead()
        : await api.notifications.clearHistory()

      setNotificationSummary(result.unread_summary)
      if (action === 'clear') {
        setNotificationHistory([])
      }
      await loadNotifications({ force: true })
      toast({
        title: t('common.success'),
        description: action === 'mark' ? t('notifications.markedReadToast') : t('notifications.clearedToast'),
      })
    } catch (error: any) {
      toast({
        title: t('common.error'),
        description: error.message || t('notifications.loadError'),
        variant: 'destructive',
      })
    } finally {
      setIsUpdatingNotificationInbox(false)
    }
  }

  const handleDeleteAccount = async (accountId: number) => {
    if (!confirm("Вы уверены, что хотите отключить этот аккаунт? После отключения вы сможете подключить новый токен с доступом к финансовым отчетам.")) return

    setDeletingAccountId(accountId)
    
    // Оптимистичное обновление UI - удаляем аккаунт из списка сразу
    const previousAccounts = [...wbAccounts]
    setWbAccounts(wbAccounts.filter(account => account.id !== accountId))

    try {
      // Проверяем подключение перед удалением
      try {
        await fetch(`${process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8000'}/health`, {
          method: 'GET',
          headers: { 'Content-Type': 'application/json' },
        });
      } catch {
        throw new Error(
          'Бэкенд недоступен. Убедитесь, что сервер запущен на http://localhost:8000. ' +
          'Запустите бэкенд командой: cd backend && python run.py'
        );
      }

      await api.wb.deleteAccount(accountId)
      // Обновляем список с сервера для уверенности
      const accounts = await api.wb.getAccounts()
      setWbAccounts(accounts)
      toast({
        title: t('common.success'),
        description: "Аккаунт успешно отключен. Теперь вы можете подключить новый токен.",
      })
    } catch (error: any) {
      // В случае ошибки возвращаем предыдущий список
      setWbAccounts(previousAccounts)
      console.error("Ошибка при удалении аккаунта:", error)
      
      // Более детальное сообщение об ошибке
      let errorMessage = error.message || "Не удалось отключить аккаунт. Проверьте подключение к серверу.";
      
      // Если это ошибка сети, добавляем инструкции
      if (error.message?.includes('Failed to fetch') || error.message?.includes('подключиться к серверу')) {
        errorMessage = error.message + '\n\nУбедитесь, что бэкенд запущен: cd backend && python run.py';
      }
      
      toast({
        title: t('common.error'),
        description: errorMessage,
        variant: "destructive",
        duration: 10000, // Показываем дольше для важных ошибок
      })
    } finally {
      setDeletingAccountId(null)
    }
  }

  const handleKpiThresholdChange = (field: keyof KPIThresholdsUpdate, value: string) => {
    const nextValue = Number(value)
    setKpiThresholdsDraft((current) => {
      if (!current) return current
      return {
        ...current,
        [field]: Number.isFinite(nextValue) ? nextValue : 0,
      }
    })
  }

  const handleResetKpiThresholds = () => {
    setKpiThresholdsDraft({
      margin_warn: 20,
      margin_critical: 10,
      drr_warn: 30,
      drr_critical: 40,
      returns_warn: 8,
      returns_critical: 12,
      logistics_warn: 20,
      logistics_critical: 28,
    })
  }

  const handleSaveKpiThresholds = async () => {
    if (!kpiThresholdsDraft) return

    setIsSavingKpiThresholds(true)
    try {
      const updated = await api.settings.updateKPIThresholds(kpiThresholdsDraft)
      setKpiThresholdsDraft({
        margin_warn: updated.margin_warn,
        margin_critical: updated.margin_critical,
        drr_warn: updated.drr_warn,
        drr_critical: updated.drr_critical,
        returns_warn: updated.returns_warn,
        returns_critical: updated.returns_critical,
        logistics_warn: updated.logistics_warn,
        logistics_critical: updated.logistics_critical,
      })

      toast({
        title: t('common.success'),
        description: 'Пороги KPI сохранены',
      })
    } catch (error: any) {
      toast({
        title: t('common.error'),
        description: error.message || 'Не удалось сохранить пороги KPI',
        variant: 'destructive',
      })
    } finally {
      setIsSavingKpiThresholds(false)
    }
  }

  const prioritizedNotificationHistory = React.useMemo(
    () => prioritizeNotificationHistory(notificationHistory),
    [notificationHistory]
  )

  const notificationGroups = React.useMemo(() => {
    const empty = {
      health: [] as NotificationRuleConfig[],
      marketing: [] as NotificationRuleConfig[],
      catalog: [] as NotificationRuleConfig[],
    }

    if (!notificationSettings) {
      return empty
    }

    return notificationSettings.rules.reduce((groups, rule) => {
      const group = NOTIFICATION_RULE_GROUPS[rule.rule_code] || 'health'
      groups[group].push(rule)
      return groups
    }, empty)
  }, [notificationSettings])

  return (
    <div className="space-y-8">
      <div>
        <h1 className="text-3xl font-bold tracking-tight">{t('settings.title')}</h1>
        <p className="text-muted-foreground">
          {t('settings.description')}
        </p>
      </div>

      <Tabs value={activeTab} onValueChange={(value) => setActiveTab(value as SettingsTabValue)} className="w-full">
        <TabsList className="grid w-full grid-cols-1 gap-2 sm:grid-cols-3">
          <TabsTrigger value="profile">Профиль</TabsTrigger>
          <TabsTrigger value="wildberries">Wildberries</TabsTrigger>
          <TabsTrigger value="notifications">Уведомления</TabsTrigger>
        </TabsList>

        {/* Вкладка Профиль */}
        <TabsContent value="profile" className="space-y-4">
          {activeTab === 'profile' ? (
            <>
          <Card>
            <CardHeader>
              <CardTitle>{t('settings.profile')}</CardTitle>
              <CardDescription>
                {t('settings.profileDescription')}
              </CardDescription>
            </CardHeader>
            <CardContent>
              <div className="space-y-4">
                <div className="space-y-2">
                  <Label htmlFor="email">{t('settings.email')}</Label>
                  <Input
                    id="email"
                    type="email"
                    value={email}
                    onChange={(e) => setEmail(e.target.value)}
                    disabled={true}
                    title="Email нельзя изменить после регистрации"
                  />
                </div>
                <div className="space-y-2">
                  <Label htmlFor="nickname">{t('settings.nickname')}</Label>
                  <Input
                    id="nickname"
                    type="text"
                    placeholder={t('settings.nickname')}
                    value={nickname}
                    onChange={(e) => setNickname(e.target.value)}
                    disabled={isSavingProfile}
                  />
                </div>
                <div className="space-y-2">
                  <Label htmlFor="password">{t('settings.newPassword')}</Label>
                  <Input
                    id="password"
                    type="password"
                    placeholder={t('settings.newPassword')}
                    value={password}
                    onChange={(e) => setPassword(e.target.value)}
                    disabled={isSavingProfile}
                  />
                </div>
                {password && (
                  <div className="space-y-2">
                    <Label htmlFor="confirmPassword">{t('settings.confirmPassword')}</Label>
                    <Input
                      id="confirmPassword"
                      type="password"
                      placeholder={t('settings.confirmPassword')}
                      value={confirmPassword}
                      onChange={(e) => setConfirmPassword(e.target.value)}
                      disabled={isSavingProfile}
                    />
                  </div>
                )}
                <div className="space-y-2">
                  <Label htmlFor="tax-accounting">Налоговый учет</Label>
                  <Select value={taxAccounting} onValueChange={setTaxAccounting} disabled={isSavingProfile}>
                    <SelectTrigger id="tax-accounting">
                      <SelectValue />
                    </SelectTrigger>
                    <SelectContent>
                      <SelectItem value="none">Не учитывать</SelectItem>
                      <SelectItem value="simplified_6_no_vat">Упрощенный 6% без НДС</SelectItem>
                      <SelectItem value="simplified_6_vat_22">Упрощенный 6% с НДС 22%</SelectItem>
                      <SelectItem value="general_vat_22">Общий режим, НДС 22%</SelectItem>
                    </SelectContent>
                  </Select>
                </div>
                <div className="space-y-2">
                  <Label htmlFor="language">{t('common.language')}</Label>
                  <Select value={language} onValueChange={(value: 'ru' | 'en') => setLanguage(value)}>
                    <SelectTrigger id="language">
                      <SelectValue />
                    </SelectTrigger>
                    <SelectContent>
                      <SelectItem value="ru">{t('common.russian')}</SelectItem>
                      <SelectItem value="en">{t('common.english')}</SelectItem>
                    </SelectContent>
                  </Select>
                </div>
              </div>
            </CardContent>
            <CardFooter className="border-t px-6 py-4">
              <Button onClick={handleSaveProfile} disabled={isSavingProfile}>
                {isSavingProfile ? t('common.loading') : t('settings.save')}
              </Button>
            </CardFooter>
          </Card>

          <Card>
            <CardHeader>
              <CardTitle>Пороги KPI</CardTitle>
              <CardDescription>Пороги для статусов карточек: ok, warn, critical.</CardDescription>
            </CardHeader>
            <CardContent>
              {!kpiThresholdsDraft ? (
                <div className="flex items-center gap-2 text-sm text-muted-foreground">
                  <Loader2 className="h-4 w-4 animate-spin" />
                  Загрузка порогов...
                </div>
              ) : (
                <div className="grid gap-4 sm:grid-cols-2">
                  <div className="space-y-2">
                    <Label htmlFor="margin-warn">Margin warn (%)</Label>
                    <Input id="margin-warn" type="number" min={0} max={100} step="0.1" value={kpiThresholdsDraft.margin_warn} onChange={(e) => handleKpiThresholdChange('margin_warn', e.target.value)} disabled={isSavingKpiThresholds} />
                  </div>
                  <div className="space-y-2">
                    <Label htmlFor="margin-critical">Margin critical (%)</Label>
                    <Input id="margin-critical" type="number" min={0} max={100} step="0.1" value={kpiThresholdsDraft.margin_critical} onChange={(e) => handleKpiThresholdChange('margin_critical', e.target.value)} disabled={isSavingKpiThresholds} />
                  </div>
                  <div className="space-y-2">
                    <Label htmlFor="drr-warn">DRR warn (%)</Label>
                    <Input id="drr-warn" type="number" min={0} max={100} step="0.1" value={kpiThresholdsDraft.drr_warn} onChange={(e) => handleKpiThresholdChange('drr_warn', e.target.value)} disabled={isSavingKpiThresholds} />
                  </div>
                  <div className="space-y-2">
                    <Label htmlFor="drr-critical">DRR critical (%)</Label>
                    <Input id="drr-critical" type="number" min={0} max={100} step="0.1" value={kpiThresholdsDraft.drr_critical} onChange={(e) => handleKpiThresholdChange('drr_critical', e.target.value)} disabled={isSavingKpiThresholds} />
                  </div>
                  <div className="space-y-2">
                    <Label htmlFor="returns-warn">Returns warn (%)</Label>
                    <Input id="returns-warn" type="number" min={0} max={100} step="0.1" value={kpiThresholdsDraft.returns_warn} onChange={(e) => handleKpiThresholdChange('returns_warn', e.target.value)} disabled={isSavingKpiThresholds} />
                  </div>
                  <div className="space-y-2">
                    <Label htmlFor="returns-critical">Returns critical (%)</Label>
                    <Input id="returns-critical" type="number" min={0} max={100} step="0.1" value={kpiThresholdsDraft.returns_critical} onChange={(e) => handleKpiThresholdChange('returns_critical', e.target.value)} disabled={isSavingKpiThresholds} />
                  </div>
                  <div className="space-y-2">
                    <Label htmlFor="logistics-warn">Logistics warn (%)</Label>
                    <Input id="logistics-warn" type="number" min={0} max={100} step="0.1" value={kpiThresholdsDraft.logistics_warn} onChange={(e) => handleKpiThresholdChange('logistics_warn', e.target.value)} disabled={isSavingKpiThresholds} />
                  </div>
                  <div className="space-y-2">
                    <Label htmlFor="logistics-critical">Logistics critical (%)</Label>
                    <Input id="logistics-critical" type="number" min={0} max={100} step="0.1" value={kpiThresholdsDraft.logistics_critical} onChange={(e) => handleKpiThresholdChange('logistics_critical', e.target.value)} disabled={isSavingKpiThresholds} />
                  </div>
                </div>
              )}
            </CardContent>
            <CardFooter className="border-t px-6 py-4 gap-2">
              <Button variant="outline" onClick={handleResetKpiThresholds} disabled={!kpiThresholdsDraft || isSavingKpiThresholds}>
                Сбросить к дефолтам
              </Button>
              <Button onClick={handleSaveKpiThresholds} disabled={!kpiThresholdsDraft || isSavingKpiThresholds}>
                {isSavingKpiThresholds ? t('common.loading') : 'Сохранить пороги KPI'}
              </Button>
            </CardFooter>
          </Card>

            </>
          ) : null}
        </TabsContent>

        <TabsContent value="notifications" className="space-y-4">
          {activeTab === 'notifications' ? (
            <Card id="notification-control-center" className="scroll-mt-24">
            <CardHeader>
              <CardTitle className="flex items-center gap-2">
                <BellRing className="h-5 w-5 text-primary" />
                {t('notifications.controlCenterTitle')}
              </CardTitle>
              <CardDescription>{t('notifications.controlCenterDescription')}</CardDescription>
            </CardHeader>
            <CardContent className="space-y-6">
              <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-4">
                <div className="rounded-2xl border p-4">
                  <div className="flex items-center justify-between gap-3">
                    <div>
                      <p className="text-sm font-medium">{t('notifications.channelStatus')}</p>
                      <p className="mt-1 text-xs text-muted-foreground">{t('notifications.channelDescription')}</p>
                    </div>
                    <Switch
                      checked={notificationSettings?.is_active ?? isTelegramConnected}
                      onCheckedChange={(checked) => setNotificationSettings((current) => current ? { ...current, is_active: checked } : current)}
                      disabled={isLoadingNotifications || !notificationSettings}
                    />
                  </div>
                  <div className="mt-4 rounded-xl border px-3 py-3">
                    <div className="flex flex-col items-start gap-3">
                      <Button
                        type="button"
                        variant="outline"
                        size="sm"
                        onClick={isTelegramConnected ? handleUnbindTelegram : handleGenerateBindingCode}
                        disabled={isCheckingBinding || isLoadingNotifications || isUnbindingTelegram}
                        className="shrink-0"
                      >
                        {!isTelegramConnected && <MessageSquare className="mr-2 h-4 w-4" />}
                        {isTelegramConnected
                          ? isUnbindingTelegram
                            ? t('settings.unbindingTelegram')
                            : t('settings.unbindTelegram')
                          : isCheckingBinding
                            ? t('settings.bindingTelegram')
                            : t('settings.bindTelegram')}
                      </Button>
                      <div className="min-w-0">
                        <p className="text-sm font-semibold">
                          {isTelegramConnected
                            ? t('notifications.channelConnected')
                            : t('notifications.channelDisconnected')}
                        </p>
                        <p className="mt-1 text-xs text-muted-foreground">
                          {telegramTarget
                            ? `${t('notifications.channelTarget')}: ${telegramTarget}`
                            : t('notifications.channelHint')}
                        </p>
                      </div>
                    </div>
                  </div>
                </div>

                <div className="rounded-2xl border p-4">
                  <Label htmlFor="notifications-preset">{t('notifications.preset')}</Label>
                  <Select
                    value={notificationSettings?.preset ?? 'working_day'}
                    onValueChange={(value) => {
                      setNotificationSettings((current) => current ? applyNotificationPreset(current, value) : current)
                    }}
                    disabled={!notificationSettings || isLoadingNotifications}
                  >
                    <SelectTrigger id="notifications-preset" className="mt-3">
                      <SelectValue />
                    </SelectTrigger>
                    <SelectContent>
                      <SelectItem value="always_on">{t('notifications.presetAlwaysOn')}</SelectItem>
                      <SelectItem value="working_day">{t('notifications.presetWorkingDay')}</SelectItem>
                      <SelectItem value="critical_only">{t('notifications.presetCriticalOnly')}</SelectItem>
                      <SelectItem value="digest_only">{t('notifications.presetDigestOnly')}</SelectItem>
                    </SelectContent>
                  </Select>
                  <p className="mt-3 text-xs text-muted-foreground">{t(`notifications.presetHint.${notificationSettings?.preset ?? 'working_day'}`)}</p>
                </div>

                <div className="rounded-2xl border p-4">
                  <div className="flex items-center justify-between gap-3">
                    <div>
                      <p className="text-sm font-medium">{t('notifications.quietHours')}</p>
                      <p className="mt-1 text-xs text-muted-foreground">{t('notifications.quietHoursDescription')}</p>
                    </div>
                    <Switch
                      checked={notificationSettings?.quiet_hours.enabled ?? true}
                      onCheckedChange={(checked) => setNotificationSettings((current) => current ? { ...current, quiet_hours: { ...current.quiet_hours, enabled: checked } } : current)}
                      disabled={!notificationSettings || isLoadingNotifications}
                    />
                  </div>
                  <div className="mt-4 grid grid-cols-2 gap-3">
                    <div>
                      <Label htmlFor="quiet-start">{t('notifications.quietHoursStart')}</Label>
                      <Input
                        id="quiet-start"
                        type="time"
                        className="mt-2"
                        value={notificationSettings?.quiet_hours.start ?? '22:00'}
                        onChange={(event) => setNotificationSettings((current) => current ? { ...current, quiet_hours: { ...current.quiet_hours, start: event.target.value } } : current)}
                        disabled={!notificationSettings || isLoadingNotifications}
                      />
                    </div>
                    <div>
                      <Label htmlFor="quiet-end">{t('notifications.quietHoursEnd')}</Label>
                      <Input
                        id="quiet-end"
                        type="time"
                        className="mt-2"
                        value={notificationSettings?.quiet_hours.end ?? '09:00'}
                        onChange={(event) => setNotificationSettings((current) => current ? { ...current, quiet_hours: { ...current.quiet_hours, end: event.target.value } } : current)}
                        disabled={!notificationSettings || isLoadingNotifications}
                      />
                    </div>
                  </div>
                </div>

                <div className="rounded-2xl border p-4">
                  <div className="flex items-center justify-between gap-3">
                    <div>
                      <p className="text-sm font-medium">{t('notifications.digestTime')}</p>
                      <p className="mt-1 text-xs text-muted-foreground">{t('notifications.digestDescription')}</p>
                    </div>
                    <Switch
                      checked={notificationSettings?.digest.enabled ?? true}
                      onCheckedChange={(checked) => setNotificationSettings((current) => current ? { ...current, digest: { ...current.digest, enabled: checked } } : current)}
                      disabled={!notificationSettings || isLoadingNotifications}
                    />
                  </div>
                  <div className="mt-4">
                    <Label htmlFor="digest-time">{t('notifications.digestSendAt')}</Label>
                    <Input
                      id="digest-time"
                      type="time"
                      className="mt-2"
                      value={notificationSettings?.digest.time ?? '09:00'}
                      onChange={(event) => setNotificationSettings((current) => current ? { ...current, digest: { ...current.digest, time: event.target.value } } : current)}
                      disabled={!notificationSettings || isLoadingNotifications}
                    />
                  </div>
                  <div className="mt-4 flex items-center justify-between rounded-xl border px-3 py-3">
                    <div>
                      <p className="text-sm font-medium">{t('notifications.criticalOverride')}</p>
                      <p className="text-xs text-muted-foreground">{t('notifications.criticalOverrideDescription')}</p>
                    </div>
                    <Switch
                      checked={notificationSettings?.critical_override ?? true}
                      onCheckedChange={(checked) => setNotificationSettings((current) => current ? { ...current, critical_override: checked } : current)}
                      disabled={!notificationSettings || isLoadingNotifications}
                    />
                  </div>
                </div>
              </div>

              <div className="grid gap-4 lg:grid-cols-[1.5fr_0.9fr]">
                <div className="rounded-2xl border p-4">
                  <div className="flex items-start justify-between gap-3">
                    <div>
                      <h3 className="text-sm font-semibold">{t('notifications.rulesTitle')}</h3>
                      <p className="mt-1 text-xs text-muted-foreground">{t('notifications.rulesDescription')}</p>
                    </div>
                    <Badge variant="outline">{notificationSettings?.rules.filter((rule) => rule.is_enabled).length ?? 0}</Badge>
                  </div>

                  <Accordion type="multiple" defaultValue={["health", "marketing", "catalog"]} className="mt-4">
                    {([
                      ['health', t('notifications.group.health')],
                      ['marketing', t('notifications.group.marketing')],
                      ['catalog', t('notifications.group.catalog')],
                    ] as const).map(([groupKey, label]) => {
                      const rules = notificationGroups[groupKey]

                      return (
                        <AccordionItem key={groupKey} value={groupKey}>
                          <AccordionTrigger>{label}</AccordionTrigger>
                          <AccordionContent className="space-y-3">
                            {rules.map((rule) => (
                              <div key={rule.rule_code} className="rounded-xl border p-4">
                                <div className="flex flex-col gap-4 lg:flex-row lg:items-start lg:justify-between">
                                  <div className="min-w-0 flex-1">
                                    <div className="flex flex-wrap items-center gap-2">
                                      <p className="text-sm font-semibold">{rule.title}</p>
                                      <Badge variant={rule.severity === 'critical' ? 'destructive' : 'secondary'}>
                                        {t(`notifications.${rule.severity}`)}
                                      </Badge>
                                    </div>
                                    <p className="mt-2 text-sm text-muted-foreground">{rule.description}</p>
                                    <div className="mt-3 flex flex-wrap gap-2 text-xs text-muted-foreground">
                                      <span>{t('notifications.lookback').replace('{count}', String(rule.lookback_days))}</span>
                                      <span>{t('notifications.cooldown').replace('{count}', String(rule.cooldown_hours))}</span>
                                      <span>{t('notifications.sampleGuard').replace('{count}', String(rule.sample_guard))}</span>
                                      {rule.threshold !== null ? <span>{t('notifications.threshold').replace('{value}', String(rule.threshold))}</span> : null}
                                    </div>
                                  </div>
                                  <div className="flex flex-col gap-3 sm:min-w-56">
                                    <div className="flex items-center justify-between rounded-lg border px-3 py-2">
                                      <Label htmlFor={`rule-${rule.rule_code}`} className="text-sm">{t('notifications.ruleEnabled')}</Label>
                                      <Switch
                                        id={`rule-${rule.rule_code}`}
                                        checked={rule.is_enabled}
                                        onCheckedChange={(checked) => updateNotificationRule(rule.rule_code, { is_enabled: checked })}
                                      />
                                    </div>
                                    <div>
                                      <Label>{t('notifications.deliveryTitle')}</Label>
                                      <Select
                                        value={rule.delivery_mode}
                                        onValueChange={(value: NotificationDeliveryMode) => updateNotificationRule(rule.rule_code, { delivery_mode: value })}
                                      >
                                        <SelectTrigger className="mt-2">
                                          <SelectValue />
                                        </SelectTrigger>
                                        <SelectContent>
                                          <SelectItem value="instant">{t('notifications.delivery.instant')}</SelectItem>
                                          <SelectItem value="business_hours">{t('notifications.delivery.business_hours')}</SelectItem>
                                          <SelectItem value="digest">{t('notifications.delivery.digest')}</SelectItem>
                                        </SelectContent>
                                      </Select>
                                    </div>
                                  </div>
                                </div>
                              </div>
                            ))}
                          </AccordionContent>
                        </AccordionItem>
                      )
                    })}
                  </Accordion>
                </div>

                <div className="space-y-4">
                  <div className="rounded-2xl border p-4">
                    <h3 className="text-sm font-semibold">{t('notifications.summaryTitle')}</h3>
                    <div className="mt-4 grid grid-cols-3 gap-3">
                      <div className="rounded-xl border p-3 text-center">
                        <p className="text-xs uppercase tracking-wide text-muted-foreground">{t('notifications.unread')}</p>
                        <p className="mt-2 text-2xl font-semibold">{notificationSummary?.unread_total ?? 0}</p>
                      </div>
                      <div className="rounded-xl border border-red-200 bg-red-50/70 p-3 text-center dark:border-red-900/40 dark:bg-red-950/20">
                        <p className="text-xs uppercase tracking-wide text-red-700 dark:text-red-200">{t('notifications.critical')}</p>
                        <p className="mt-2 text-2xl font-semibold text-red-900 dark:text-red-100">{notificationSummary?.unread_critical ?? 0}</p>
                      </div>
                      <div className="rounded-xl border border-amber-200 bg-amber-50/70 p-3 text-center dark:border-amber-900/40 dark:bg-amber-950/20">
                        <p className="text-xs uppercase tracking-wide text-amber-700 dark:text-amber-200">{t('notifications.warning')}</p>
                        <p className="mt-2 text-2xl font-semibold text-amber-900 dark:text-amber-100">{notificationSummary?.unread_warning ?? 0}</p>
                      </div>
                    </div>
                    <Separator className="my-4" />
                    <div className="space-y-2 text-sm text-muted-foreground">
                      <p>{t('notifications.lastCheck').replace('{value}', notificationSettings?.last_check_at ? formatNotificationDate(notificationSettings.last_check_at, language) : t('notifications.never'))}</p>
                      <p>{t('notifications.lastTest').replace('{value}', notificationSettings?.last_test_at ? formatNotificationDate(notificationSettings.last_test_at, language) : t('notifications.never'))}</p>
                      <p>{t('notifications.lastDigest').replace('{value}', notificationSettings?.last_digest_at ? formatNotificationDate(notificationSettings.last_digest_at, language) : t('notifications.never'))}</p>
                    </div>
                    <Separator className="my-4" />
                    <div className="space-y-2 text-sm text-muted-foreground">
                      <p className="font-medium text-foreground">{t('notifications.policySummaryTitle')}</p>
                      {buildNotificationPolicySummary(notificationSettings, t).map((line) => (
                        <p key={line}>{line}</p>
                      ))}
                    </div>
                  </div>

                  <div className="rounded-2xl border p-4">
                    <h3 className="text-sm font-semibold">{t('notifications.actionsTitle')}</h3>
                    <div className="mt-4 grid gap-2">
                      <Button onClick={handleSaveNotifications} disabled={!notificationSettings || isSavingNotifications}>
                        {isSavingNotifications ? t('common.loading') : t('notifications.saveSettings')}
                      </Button>
                      <Button variant="secondary" onClick={handleSendNotificationTest} disabled={isSendingNotificationTest}>
                        <TestTube2 className="mr-2 h-4 w-4" />
                        {isSendingNotificationTest ? t('common.loading') : t('notifications.sendTest')}
                      </Button>
                      <Button variant="outline" onClick={handleRunNotificationCheck} disabled={isRunningNotificationCheck}>
                        <Zap className="mr-2 h-4 w-4" />
                        {isRunningNotificationCheck ? t('common.loading') : t('notifications.runCheck')}
                      </Button>
                      <Button variant="outline" onClick={() => handleBulkNotificationAction('mark')} disabled={isUpdatingNotificationInbox || !notificationSummary?.unread_total}>
                        {t('notifications.markAllRead')}
                      </Button>
                      <Button variant="outline" onClick={() => handleBulkNotificationAction('clear')} disabled={isUpdatingNotificationInbox || notificationHistory.length === 0}>
                        {t('notifications.clearHistory')}
                      </Button>
                    </div>
                    {notificationCheckResult ? (
                      <div className="mt-4 rounded-xl border bg-muted/40 p-3 text-sm text-muted-foreground">
                        <p className="font-medium text-foreground">{t('notifications.latestCheckResults')}</p>
                        <p className="mt-1">{t('notifications.checkComplete').replace('{count}', String(notificationCheckResult.alerts_sent))}</p>
                        {notificationCheckResult.results[0] ? (
                          <p className="mt-2 text-xs">{notificationCheckResult.results[0].summary}</p>
                        ) : null}
                      </div>
                    ) : null}
                  </div>
                </div>
              </div>

              <div id="notification-history" className="scroll-mt-24 rounded-2xl border p-4">
                <div className="flex flex-col gap-2 sm:flex-row sm:items-center sm:justify-between">
                  <div>
                    <h3 className="text-sm font-semibold">{t('notifications.recentEventsTitle')}</h3>
                    <p className="mt-1 text-xs text-muted-foreground">{t('notifications.recentEventsDescription')}</p>
                  </div>
                  <Badge variant="outline">{notificationHistory.length}</Badge>
                </div>
                <ScrollArea className="mt-4 h-72 pr-4">
                  <div className="space-y-3">
                    {isLoadingNotifications ? (
                      Array.from({ length: 4 }).map((_, index) => (
                        <div key={index} className="rounded-xl border p-4">
                          <div className="h-4 w-1/3 animate-pulse rounded bg-muted" />
                          <div className="mt-3 h-3 w-full animate-pulse rounded bg-muted" />
                        </div>
                      ))
                    ) : prioritizedNotificationHistory.length === 0 ? (
                      <div className="rounded-xl border border-dashed px-4 py-10 text-center text-sm text-muted-foreground">
                        <ShieldAlert className="mx-auto mb-3 h-6 w-6" />
                        {t('notifications.noRecentEvents')}
                      </div>
                    ) : (
                      prioritizedNotificationHistory.map((item) => {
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
                                <Badge variant="outline">{t(`notifications.state.${lifecycleKey}`)}</Badge>
                                <Badge variant="outline">{t(`notifications.delivery.${item.delivery_mode}`)}</Badge>
                              </div>
                            </div>
                            <div className="mt-3 flex flex-wrap items-center justify-between gap-2 text-xs text-muted-foreground">
                              <span>{item.scope_label || item.scope_key || item.rule_code}</span>
                              <span>{formatNotificationDate(item.triggered_at, language)}</span>
                            </div>
                          </div>
                        )
                      })
                    )}
                  </div>
                </ScrollArea>
              </div>
            </CardContent>
          </Card>
          ) : null}
        </TabsContent>

        {/* Вкладка Wildberries */}
        <TabsContent value="wildberries" className="!mt-4 space-y-4">
          {activeTab === 'wildberries' ? (
            <>
          <Card>
            <CardHeader>
              <CardTitle>{t('settings.wbApi')}</CardTitle>
              <CardDescription>
                {t('settings.wbApiDescription')}
              </CardDescription>
            </CardHeader>
            <CardContent>
              <div className="space-y-4">
                {!isLoadingAccounts && wbAccounts.length === 0 && (
                  <div className="space-y-2">
                    <Label htmlFor="wb-api-token">{t('settings.apiToken')}</Label>
                    <Input
                      id="wb-api-token"
                      type="password"
                      placeholder={t('settings.enterToken')}
                      value={wbApiKey}
                      onChange={(e) => setWbApiKey(e.target.value)}
                      disabled={isLoading}
                    />
                    <div className="rounded-md border bg-muted/40 p-3 text-sm text-muted-foreground">
                      <p className="font-medium text-foreground">Для точного расчёта прибыли нужен токен WB только для чтения с категориями:</p>
                      <div className="mt-2 flex flex-wrap gap-2">
                        {["Финансы", "Статистика", "Продвижение"].map((permission) => (
                          <Badge key={permission} variant="secondary" className="gap-1">
                            <CheckCircle2 className="h-3 w-3" />
                            {permission}
                          </Badge>
                        ))}
                      </div>
                    </div>
                  </div>
                )}
                {isLoadingAccounts ? (
                  <div className="text-sm text-muted-foreground">Загрузка аккаунтов...</div>
                ) : wbAccounts.length > 0 ? (
                  <div className="space-y-2">
                    <Label>{t('settings.connectedAccounts')}</Label>
                    <p className="text-xs text-muted-foreground mb-2">
                      Чтобы подключить новый токен с доступом к финансовым отчетам, сначала отключите текущий аккаунт
                    </p>
                    <div className="space-y-2">
                      {wbAccounts.map((account) => {
                        const syncTask = syncTasks[account.id]
                        const isSyncing = syncTask && (syncTask.status === 'pending' || syncTask.status === 'running')
                        const isSynced = account.last_sync_at && !isSyncing

                        return (
                          <div
                            key={account.id}
                            className="flex flex-col gap-2 p-3 border rounded-lg"
                          >
                            <div className="flex items-start justify-between">
                              <div className="flex-1">
                                <div className="flex items-center gap-2">
                                  <p className="font-medium">
                                    Аккаунт
                                    {account.seller_id && ` (${account.seller_id})`}
                                  </p>
                                  {isSyncing && (
                                    <Badge variant="default" className="animate-pulse">
                                      <Loader2 className="h-3 w-3 mr-1 animate-spin" />
                                      Синхронизация
                                    </Badge>
                                  )}
                                  {isSynced && (
                                    <TooltipProvider>
                                      <Tooltip>
                                        <TooltipTrigger asChild>
                                          <Badge variant="secondary" className="bg-green-100 text-green-800 dark:bg-green-900 dark:text-green-100">
                                            <CheckCircle2 className="h-3 w-3 mr-1" />
                                            Синхронизировано
                                          </Badge>
                                        </TooltipTrigger>
                                        <TooltipContent>
                                          <p>
                                            Последняя синхронизация: {new Date(account.last_sync_at!).toLocaleString("ru-RU", {
                                              day: "2-digit",
                                              month: "2-digit",
                                              year: "numeric",
                                              hour: "2-digit",
                                              minute: "2-digit",
                                              timeZone: "Europe/Moscow"
                                            })}
                                          </p>
                                        </TooltipContent>
                                      </Tooltip>
                                    </TooltipProvider>
                                  )}
                                  {syncTask?.status === 'failed' && (
                                    <Badge variant="destructive">
                                      <XCircle className="h-3 w-3 mr-1" />
                                      Ошибка
                                    </Badge>
                                  )}
                                </div>
                                <p className="text-sm text-muted-foreground">
                                  {t('settings.connected')}: {new Date(account.created_at).toLocaleString("ru-RU", {
                                    day: "2-digit",
                                    month: "2-digit",
                                    year: "numeric",
                                    hour: "2-digit",
                                    minute: "2-digit"
                                  })}
                                  {primarySyncDates[account.id] && !isSyncing && (
                                    <> • Первичная синхронизация: {new Date(primarySyncDates[account.id]).toLocaleString("ru-RU")}</>
                                  )}
                                </p>
                              </div>
                              <Button
                                variant="destructive"
                                size="sm"
                                onClick={() => handleDeleteAccount(account.id)}
                                disabled={deletingAccountId === account.id || deletingAccountId !== null}
                                className="ml-4"
                              >
                                {deletingAccountId === account.id ? t('common.loading') : t('settings.disconnect')}
                              </Button>
                            </div>
                            {isSyncing && syncTask && (
                              <div className="space-y-2 pt-1">
                                <div className="flex items-center justify-between text-xs">
                                  <span className="text-muted-foreground">
                                    {syncTask.message || 'Загрузка данных...'}
                                  </span>
                                  <span className="font-medium">{syncTask.progress}%</span>
                                </div>
                                <Progress value={syncTask.progress} className="h-2" />
                                {syncTask.records_imported > 0 && (
                                  <p className="text-xs text-muted-foreground">
                                    Загружено {syncTask.records_imported.toLocaleString()} записей
                                  </p>
                                )}
                                {syncTask.date_from && syncTask.date_to && (
                                  <p className="text-xs text-muted-foreground">
                                    Период: {new Date(syncTask.date_from).toLocaleDateString('ru-RU')} - {new Date(syncTask.date_to).toLocaleDateString('ru-RU')}
                                  </p>
                                )}
                              </div>
                            )}
                            {syncTask?.status === 'failed' && syncTask.error_message && (
                              <p className="text-xs text-destructive">
                                {syncTask.error_message}
                              </p>
                            )}
                          </div>
                        )
                      })}
                    </div>
                  </div>
                ) : (
                  <div className="text-sm text-muted-foreground">
                    Нет подключенных аккаунтов. Введите токен API выше, чтобы подключить аккаунт.
                  </div>
                )}
              </div>
            </CardContent>
            {!isLoadingAccounts && wbAccounts.length === 0 && (
              <CardFooter className="border-t px-6 py-4">
                <Button onClick={handleConnectWB} disabled={isLoading || !wbApiKey.trim()}>
                  {isLoading ? t('settings.connecting') : t('settings.connect')}
                </Button>
              </CardFooter>
            )}
          </Card>

          <Card>
            <CardHeader>
              <CardTitle>{t('settings.costPrice')}</CardTitle>
              <CardDescription>
                {t('settings.costPriceDescription')}
              </CardDescription>
            </CardHeader>
            <CardContent>
              <div className="grid w-full max-w-lg items-center gap-4">
                <div className="grid w-full items-center gap-2">
                  <div className="flex items-center gap-3">
                    <Input
                      id="csv-upload"
                      type="file"
                      accept=".csv"
                      className="cursor-pointer"
                      onChange={(e) => setCsvFile(e.target.files?.[0] || null)}
                      disabled={isLoading}
                    />
                  </div>
                  {csvFile && (
                    <p className="text-sm text-green-600">
                      {t('settings.fileSelected')}: {csvFile.name}
                    </p>
                  )}
                </div>
                {lastCostPriceUpload && (
                  <div className="flex items-center justify-between p-3 border rounded-lg">
                    <div>
                      {lastCostPriceFileName ? (
                        <p className="text-sm">
                          <span className="font-medium">Файл </span>
                          <span className="text-green-600 font-medium">{lastCostPriceFileName}</span>
                        </p>
                      ) : (
                        <p className="font-medium">Себестоимость</p>
                      )}
                      <p className="text-sm text-muted-foreground">
                        Загружено: {lastCostPriceUpload.toLocaleDateString("ru-RU")}, {lastCostPriceUpload.toLocaleTimeString("ru-RU", { hour: '2-digit', minute: '2-digit' })}
                      </p>
                    </div>
                  </div>
                )}
              </div>
            </CardContent>
            <CardFooter className="border-t px-6 py-4">
              <Button onClick={handleUploadCSV} disabled={isLoading || !csvFile}>
                <Upload className="mr-2 h-4 w-4" />
                {isLoading ? t('settings.uploading') : t('settings.uploadFile')}
              </Button>
            </CardFooter>
          </Card>
            </>
          ) : null}
        </TabsContent>

      </Tabs>

      {/* Диалог привязки Telegram */}
      <Dialog open={isTelegramDialogOpen} onOpenChange={setIsTelegramDialogOpen}>
        <DialogContent className="sm:max-w-md">
          <DialogHeader>
            <DialogTitle>Привязка Telegram</DialogTitle>
            <DialogDescription>
              Следуйте инструкциям ниже, чтобы привязать ваш Telegram аккаунт
            </DialogDescription>
          </DialogHeader>
          <div className="space-y-4 py-4">
            <div className="space-y-2">
              <Label>Ваш код привязки:</Label>
              <div className="flex items-center gap-2">
                <div className="flex-1 px-4 py-3 bg-muted rounded-lg text-center">
                  <span className="text-2xl font-mono font-bold tracking-wider">{bindingCode}</span>
                </div>
                <Button
                  variant="outline"
                  size="icon"
                  onClick={handleCopyCode}
                  aria-label={t('notifications.copyBindingCode')}
                >
                  {codeCopied ? (
                    <Check className="h-4 w-4 text-green-600" />
                  ) : (
                    <Copy className="h-4 w-4" />
                  )}
                </Button>
              </div>
              {codeCopied && (
                <p className="text-xs text-green-600">Код скопирован!</p>
              )}
            </div>

            <div className="space-y-2">
              <Label>Инструкция:</Label>
              <ol className="list-decimal list-inside space-y-2 text-sm text-muted-foreground">
                <li>Откройте Telegram</li>
                <li>
                  Найдите бота{" "}
                  <a
                    href={`https://t.me/${botUsername}`}
                    target="_blank"
                    rel="noopener noreferrer"
                    className="text-primary hover:underline inline-flex items-center gap-1"
                  >
                    @{botUsername}
                    <ExternalLink className="h-3 w-3" />
                  </a>
                </li>
                <li>Отправьте боту код: <strong className="font-mono">{bindingCode}</strong></li>
                <li>Дождитесь подтверждения привязки</li>
              </ol>
            </div>

            {isCheckingBinding && (
              <div className="flex items-center gap-2 text-sm text-muted-foreground">
                <div className="h-4 w-4 border-2 border-primary border-t-transparent rounded-full animate-spin" />
                <span>Ожидание привязки...</span>
              </div>
            )}
          </div>
          <DialogFooter>
            <Button variant="outline" onClick={() => setIsTelegramDialogOpen(false)}>
              Закрыть
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>
    </div>
  )
}
