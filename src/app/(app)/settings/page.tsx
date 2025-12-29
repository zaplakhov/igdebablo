"use client"

import { Button } from "@/components/ui/button"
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
import { Upload, MessageSquare, Lock, Copy, Check, ExternalLink, Loader2, CheckCircle2, XCircle } from "lucide-react"
import { Progress } from "@/components/ui/progress"
import * as React from "react"
import { api, WBAccount, User, WBAccountCreateResponse, SyncTask } from "@/lib/api"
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
import {
  Tooltip,
  TooltipContent,
  TooltipProvider,
  TooltipTrigger,
} from "@/components/ui/tooltip"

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
  const [pollingIntervals, setPollingIntervals] = React.useState<Record<number, NodeJS.Timeout>>({})
  const [primarySyncDates, setPrimarySyncDates] = React.useState<Record<number, string>>({})

  // Загрузка дат первичной синхронизации из localStorage
  React.useEffect(() => {
    const saved = localStorage.getItem('primarySyncDates')
    if (saved) {
      try {
        setPrimarySyncDates(JSON.parse(saved))
      } catch (e) {
        console.error('Ошибка загрузки дат первичной синхронизации:', e)
      }
    }
  }, [])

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

  // Telegram привязка
  const [isTelegramDialogOpen, setIsTelegramDialogOpen] = React.useState(false)
  const [bindingCode, setBindingCode] = React.useState("")
  const [botUsername, setBotUsername] = React.useState("")
  const [codeCopied, setCodeCopied] = React.useState(false)
  const [isCheckingBinding, setIsCheckingBinding] = React.useState(false)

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

  // Загрузка аккаунтов WB
  React.useEffect(() => {
    const loadAccounts = async () => {
      // Проверяем, что пользователь авторизован
      const isAuth = await checkAuth()
      if (!isAuth) {
        setIsLoadingAccounts(false)
        return
      }

      try {
        const accounts = await api.wb.getAccounts()
        setWbAccounts(accounts)

        // Загружаем задачи синхронизации
        try {
          const tasks = await api.wb.getSyncTasks()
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
        setIsLoadingAccounts(false)
      }
    }
    loadAccounts()

    // Периодическое обновление списка аккаунтов для отображения актуальной даты синхронизации
    // Обновляем каждые 30 секунд, чтобы видеть изменения после инкрементной синхронизации
    const intervalId = setInterval(() => {
      loadAccounts()
    }, 30000)

    // Обновление при фокусе на страницу (если прошло более 10 секунд)
    const handleFocus = () => {
      loadAccounts()
    }
    window.addEventListener('focus', handleFocus)

    return () => {
      clearInterval(intervalId)
      window.removeEventListener('focus', handleFocus)
    }
  }, [router])

  // Загрузка информации о последней загрузке себестоимости
  React.useEffect(() => {
    const loadLastUploadDate = async () => {
      const isAuth = await checkAuth()
      if (!isAuth) return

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
      }
    }
    loadLastUploadDate()
  }, [])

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

  const pollSyncTask = (accountId: number, taskId: number) => {
    if (pollingIntervals[taskId]) return

    const pollInterval = setInterval(async () => {
      try {
        const task = await api.wb.getSyncTask(taskId)
        setSyncTasks(prev => ({ ...prev, [accountId]: task }))

        if (task.status === 'completed') {
          clearInterval(pollInterval)
          setPollingIntervals(prev => {
            const newIntervals = { ...prev }
            delete newIntervals[taskId]
            return newIntervals
          })
          // Обновляем список аккаунтов, чтобы получить актуальное значение last_sync_at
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
          // Сохраняем дату первичной синхронизации
          setPrimarySyncDates(prev => ({
            ...prev,
            [accountId]: new Date().toISOString()
          }))
        } else if (task.status === 'failed') {
          clearInterval(pollInterval)
          setPollingIntervals(prev => {
            const newIntervals = { ...prev }
            delete newIntervals[taskId]
            return newIntervals
          })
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

    setPollingIntervals(prev => ({ ...prev, [taskId]: pollInterval }))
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
          setIsTelegramDialogOpen(false)
          clearInterval(checkInterval)
          setIsCheckingBinding(false)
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
      } catch (healthError) {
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

  return (
    <div className="space-y-8">
      <div>
        <h1 className="text-3xl font-bold tracking-tight">{t('settings.title')}</h1>
        <p className="text-muted-foreground">
          {t('settings.description')}
        </p>
      </div>

      <Tabs defaultValue="profile" className="w-full">
        <TabsList className="grid w-full grid-cols-4">
          <TabsTrigger value="profile">Профиль</TabsTrigger>
          <TabsTrigger value="wildberries">Wildberries</TabsTrigger>
          <TabsTrigger value="ozon" disabled>
            Ozon <Badge variant="secondary" className="ml-2">{t('common.comingSoon')}</Badge>
          </TabsTrigger>
          <TabsTrigger value="yandex" disabled>
            Яндекс Маркет <Badge variant="secondary" className="ml-2">{t('common.comingSoon')}</Badge>
          </TabsTrigger>
        </TabsList>

        {/* Вкладка Профиль */}
        <TabsContent value="profile" className="space-y-4">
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
                  <Label>{t('settings.telegramId')}</Label>
                  {telegramId ? (
                    <div className="space-y-2">
                      <div className="flex items-center gap-2 p-3 border rounded-lg bg-green-50 dark:bg-green-950/20 border-green-200 dark:border-green-800">
                        <MessageSquare className="h-4 w-4 text-green-600 dark:text-green-400" />
                        <div className="flex-1">
                          <span className="text-sm font-medium text-green-900 dark:text-green-100">
                            {t('settings.telegramConnected')}
                          </span>
                          <p className="text-xs text-green-700 dark:text-green-300 mt-0.5">
                            ID: {telegramId}
                          </p>
                        </div>
                      </div>
                      <Button
                        variant="outline"
                        size="sm"
                        onClick={async () => {
                          try {
                            await api.auth.updateProfile({ telegram_id: undefined })
                            const userData = await api.auth.getMe()
                            setUser(userData)
                            setTelegramId("")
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
                          }
                        }}
                        disabled={isSavingProfile}
                        className="w-full"
                      >
                        {t('settings.unbindTelegram')}
                      </Button>
                    </div>
                  ) : (
                    <div className="space-y-2">
                      <Button
                        type="button"
                        variant="outline"
                        onClick={handleGenerateBindingCode}
                        className="w-full"
                        disabled={isCheckingBinding}
                      >
                        <MessageSquare className="mr-2 h-4 w-4" />
                        {isCheckingBinding ? t('settings.bindingTelegram') : t('settings.bindTelegram')}
                      </Button>
                      <p className="text-xs text-muted-foreground">
                        {t('settings.telegramIdDescription')}
                      </p>
                    </div>
                  )}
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
        </TabsContent>

        {/* Вкладка Wildberries */}
        <TabsContent value="wildberries" className="!mt-4 space-y-4">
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
                      {wbAccounts.map((account, index) => {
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
        </TabsContent>

        {/* Вкладка Ozon */}
        <TabsContent value="ozon" className="space-y-4">
          <Card>
            <CardHeader>
              <CardTitle>Ozon</CardTitle>
              <CardDescription>
                Интеграция с маркетплейсом Ozon
              </CardDescription>
            </CardHeader>
            <CardContent>
              <div className="flex flex-col items-center justify-center py-8 text-center">
                <Lock className="h-12 w-12 text-muted-foreground mb-4" />
                <p className="text-muted-foreground">
                  Функционал находится в разработке и будет доступен в ближайшее время
                </p>
              </div>
            </CardContent>
          </Card>
        </TabsContent>

        {/* Вкладка Яндекс Маркет */}
        <TabsContent value="yandex" className="space-y-4">
          <Card>
            <CardHeader>
              <CardTitle>Яндекс Маркет</CardTitle>
              <CardDescription>
                Интеграция с маркетплейсом Яндекс Маркет
              </CardDescription>
            </CardHeader>
            <CardContent>
              <div className="flex flex-col items-center justify-center py-8 text-center">
                <Lock className="h-12 w-12 text-muted-foreground mb-4" />
                <p className="text-muted-foreground">
                  Функционал находится в разработке и будет доступен в ближайшее время
                </p>
              </div>
            </CardContent>
          </Card>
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
