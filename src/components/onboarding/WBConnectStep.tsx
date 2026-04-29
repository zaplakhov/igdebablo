"use client"

import * as React from "react"
import { Store, Loader2, CheckCircle2, ExternalLink, Info, Calendar, Shield } from "lucide-react"
import { api, WBAccount, SyncTask } from "@/lib/api"
import { useToast } from "@/hooks/use-toast"
import { Button } from "@/components/ui/button"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
import { Progress } from "@/components/ui/progress"
import { Badge } from "@/components/ui/badge"
import {
    Collapsible,
    CollapsibleContent,
    CollapsibleTrigger,
} from "@/components/ui/collapsible"

interface WBConnectStepProps {
    onConnected: (account: WBAccount) => void
}

export function WBConnectStep({ onConnected }: WBConnectStepProps) {
    const { toast } = useToast()
    const [wbApiKey, setWbApiKey] = React.useState("")
    const [isLoading, setIsLoading] = React.useState(false)
    const [syncTask, setSyncTask] = React.useState<SyncTask | null>(null)
    const [syncComplete, setSyncComplete] = React.useState(false)
    const [connectedAccount, setConnectedAccount] = React.useState<WBAccount | null>(null)
    const [showPermissions, setShowPermissions] = React.useState(false)

    // Дата начала загрузки статистики (по умолчанию 3 месяца назад)
    const defaultDateFrom = React.useMemo(() => {
        const date = new Date()
        date.setMonth(date.getMonth() - 3)
        return date.toISOString().split('T')[0]
    }, [])
    const [dateFrom, setDateFrom] = React.useState(defaultDateFrom)

    const [syncError, setSyncError] = React.useState<string | null>(null)

    const formatRetryLabel = React.useCallback((retryInSeconds?: number | null) => {
        if (!retryInSeconds || retryInSeconds <= 0) {
            return null
        }

        if (retryInSeconds < 60) {
            return `${retryInSeconds} сек.`
        }

        const minutes = Math.floor(retryInSeconds / 60)
        const seconds = retryInSeconds % 60
        return seconds > 0 ? `${minutes} мин. ${seconds} сек.` : `${minutes} мин.`
    }, [])

    const getBottomStatusMessage = React.useCallback((task: SyncTask) => {
        const rawMessage = task.message || ""
        const rawStatusReason = task.status_reason || ""

        const isWbDelay = Boolean(task.retry_in_seconds)
            || rawMessage.startsWith("WB_COOLDOWN:")
            || /ограничил запросы|cooldown|429|Too Many Requests/i.test(rawMessage)
            || /ограничил запросы|cooldown|429|Too Many Requests/i.test(rawStatusReason)

        if (isWbDelay) {
            return "Задержка загрузки: WB API временно не отвечает. Повторим автоматически"
        }

        return "Идет загрузка данных"
    }, [])

    const pollSyncTask = React.useCallback((taskId: number) => {
        const pollInterval = setInterval(async () => {
            try {
                const task = await api.wb.getSyncTask(taskId)
                setSyncTask(task)

                if (task.status === 'completed') {
                    clearInterval(pollInterval)
                    setSyncComplete(true)
                    toast({
                        title: "Синхронизация завершена",
                        description: `Загружено ${task.records_imported.toLocaleString()} записей`,
                    })
                    if (connectedAccount) {
                        onConnected(connectedAccount)
                    }
                } else if (task.status === 'failed') {
                    clearInterval(pollInterval)
                    setSyncError(task.error_message || 'Не удалось загрузить данные')
                    setSyncTask(null) // Даем возможность попробовать снова
                    toast({
                        title: "Ошибка синхронизации",
                        description: task.error_message || 'Не удалось загрузить данные',
                        variant: "destructive",
                    })
                }
            } catch (error) {
                console.error('Ошибка при проверке статуса:', error)
            }
        }, 3000)

        return () => clearInterval(pollInterval)
    }, [connectedAccount, onConnected, toast])

    const handleConnect = async () => {
        if (!wbApiKey.trim()) {
            toast({
                title: "Ошибка",
                description: "Введите API токен Wildberries",
                variant: "destructive",
            })
            return
        }

        setIsLoading(true)
        setSyncError(null)
        try {
            // Передаём дату начала загрузки
            const result = await api.wb.createAccount(wbApiKey, dateFrom)
            setWbApiKey("")
            setConnectedAccount(result.account)

            // Начинаем отслеживать синхронизацию
            setSyncTask({
                id: result.sync_task_id,
                wb_account_id: result.account.id,
                status: 'pending',
                progress: 0,
                message: 'Подготовка...',
                date_from: dateFrom,
                date_to: null,
                records_imported: 0,
                total_records: 0,
                error_message: null,
            })
            pollSyncTask(result.sync_task_id)

            toast({
                title: "Аккаунт подключен!",
                description: `Начинается загрузка истории продаж с ${new Date(dateFrom).toLocaleDateString('ru-RU')}...`,
            })
        } catch (error: any) {
            toast({
                title: "Ошибка",
                description: error.message || "Не удалось подключить аккаунт",
                variant: "destructive",
            })
            setSyncError(error.message || "Не удалось подключить аккаунт")
        } finally {
            setIsLoading(false)
        }
    }

    // Если синхронизация в процессе
    if (syncTask && !syncComplete) {
        return (
            <div className="space-y-6">
                <div className="text-center">
                    <div className="inline-flex items-center justify-center w-16 h-16 rounded-full bg-primary/10 mb-4">
                        <Loader2 className="h-8 w-8 text-primary animate-spin" />
                    </div>
                    <h3 className="text-lg font-semibold">Синхронизация данных</h3>
                    <p className="text-muted-foreground mt-1">
                        Загружаем историю продаж с Wildberries...
                    </p>
                </div>

                <div className="space-y-2">
                    <p className="text-sm text-center">Загрузка данных.. {syncTask.progress}%</p>
                    <Progress value={syncTask.progress} className="h-2" />

                    {(getBottomStatusMessage(syncTask) || syncTask.retry_in_seconds) && (
                        <p className="text-xs text-muted-foreground text-center">
                            {getBottomStatusMessage(syncTask) || 'Wildberries временно ограничил запросы.'}
                            {syncTask.retry_in_seconds ? ` Следующая попытка через ${formatRetryLabel(syncTask.retry_in_seconds)}.` : ''}
                        </p>
                    )}
                    {syncTask.records_imported > 0 && (
                        <p className="text-xs text-muted-foreground text-center">
                            Загружено: {syncTask.records_imported.toLocaleString()} записей
                        </p>
                    )}
                </div>
            </div>
        )
    }

    // Если синхронизация завершена
    if (syncComplete && connectedAccount) {
        return (
            <div className="space-y-6">
                <div className="text-center">
                    <div className="inline-flex items-center justify-center w-16 h-16 rounded-full bg-green-100 dark:bg-green-900/30 mb-4">
                        <CheckCircle2 className="h-8 w-8 text-green-600 dark:text-green-400" />
                    </div>
                    <h3 className="text-lg font-semibold">Аккаунт подключен!</h3>
                    <p className="text-muted-foreground mt-1">
                        Данные успешно синхронизированы
                    </p>
                </div>

                <div className="bg-green-50 dark:bg-green-900/20 border border-green-200 dark:border-green-800 rounded-lg p-4">
                    <div className="flex items-center gap-3">
                        <Store className="h-5 w-5 text-green-600 dark:text-green-400" />
                        <div className="flex-1">
                            <p className="font-medium">
                                Wildberries
                                {connectedAccount.seller_id && ` (${connectedAccount.seller_id})`}
                            </p>
                            <p className="text-sm text-muted-foreground">
                                {syncTask?.records_imported.toLocaleString()} записей загружено
                            </p>
                        </div>
                        <Badge variant="secondary" className="bg-green-100 text-green-800 dark:bg-green-900 dark:text-green-100">
                            <CheckCircle2 className="h-3 w-3 mr-1" />
                            Подключено
                        </Badge>
                    </div>
                </div>
            </div>
        )
    }

    // Форма подключения
    return (
        <div className="space-y-6">
            <div className="text-center">
                <div className="inline-flex items-center justify-center w-16 h-16 rounded-full bg-primary/10 mb-4">
                    <Store className="h-8 w-8 text-primary" />
                </div>
                <h3 className="text-lg font-semibold">Подключите Wildberries</h3>
                <p className="text-muted-foreground mt-1">
                    Для начала работы введите API токен вашего магазина
                </p>
            </div>

            {syncError && (
                <div className="bg-destructive/10 border border-destructive/20 text-destructive rounded-lg p-3 text-sm flex items-start gap-2">
                    <Info className="h-4 w-4 mt-0.5 flex-shrink-0" />
                    <div className="flex-1">
                        <p className="font-semibold">Ошибка синхронизации</p>
                        <p>{syncError}</p>
                    </div>
                </div>
            )}

            <div className="space-y-4">
                {/* API токен */}
                <div className="space-y-2">
                    <Label htmlFor="wb-api-token">API токен Wildberries</Label>
                    <Input
                        id="wb-api-token"
                        type="password"
                        placeholder="Введите API токен..."
                        value={wbApiKey}
                        onChange={(e) => setWbApiKey(e.target.value)}
                        disabled={isLoading}
                    />
                </div>

                {/* Дата начала загрузки */}
                <div className="space-y-2">
                    <Label htmlFor="date-from" className="flex items-center gap-2">
                        <Calendar className="h-4 w-4" />
                        Загружать данные начиная с
                    </Label>
                    <Input
                        id="date-from"
                        type="date"
                        value={dateFrom}
                        onChange={(e) => setDateFrom(e.target.value)}
                        disabled={isLoading}
                        max={new Date().toISOString().split('T')[0]}
                    />
                    <p className="text-xs text-muted-foreground">
                        Выберите дату, начиная с которой нужно загрузить статистику продаж и расходов
                    </p>
                </div>

                {/* Информация о правах доступа */}
                <Collapsible open={showPermissions} onOpenChange={setShowPermissions}>
                    <CollapsibleTrigger asChild>
                        <Button variant="ghost" size="sm" className="w-full justify-start text-muted-foreground hover:text-foreground">
                            <Shield className="h-4 w-4 mr-2" />
                            Какие права нужны для API токена?
                            <Info className="h-3 w-3 ml-auto" />
                        </Button>
                    </CollapsibleTrigger>
                    <CollapsibleContent className="mt-2">
                        <div className="bg-muted/50 rounded-lg p-4 space-y-3 text-sm">
                            <p className="font-medium">При создании токена в личном кабинете WB включите:</p>
                            <ul className="space-y-2">
                                <li className="flex items-start gap-2">
                                    <CheckCircle2 className="h-4 w-4 text-green-600 mt-0.5 flex-shrink-0" />
                                    <div>
                                        <span className="font-medium">Статистика</span>
                                        <span className="text-muted-foreground"> — данные о продажах, заказах, остатках</span>
                                    </div>
                                </li>
                                <li className="flex items-start gap-2">
                                    <CheckCircle2 className="h-4 w-4 text-green-600 mt-0.5 flex-shrink-0" />
                                    <div>
                                        <span className="font-medium">Аналитика</span>
                                        <span className="text-muted-foreground"> — финансовые отчёты, комиссии, логистика</span>
                                    </div>
                                </li>
                                <li className="flex items-start gap-2">
                                    <CheckCircle2 className="h-4 w-4 text-green-600 mt-0.5 flex-shrink-0" />
                                    <div>
                                        <span className="font-medium">Продвижение</span>
                                        <span className="text-muted-foreground"> — статистика рекламных кампаний</span>
                                    </div>
                                </li>
                            </ul>
                            <div className="pt-2 border-t">
                                <p className="text-xs text-muted-foreground">
                                    Рекомендуем создать токен <span className="font-medium">только для чтения</span> -
                                    для аналитики не нужны права на редактирование.
                                </p>
                            </div>
                        </div>
                    </CollapsibleContent>
                </Collapsible>

                <Button
                    onClick={handleConnect}
                    disabled={isLoading || !wbApiKey.trim()}
                    className="w-full"
                >
                    {isLoading ? (
                        <>
                            <Loader2 className="mr-2 h-4 w-4 animate-spin" />
                            Подключение...
                        </>
                    ) : (
                        "Подключить аккаунт"
                    )}
                </Button>

                <div className="text-center">
                    <a
                        href="https://seller.wildberries.ru/supplier-settings/access-to-api"
                        target="_blank"
                        rel="noopener noreferrer"
                        className="text-sm text-primary hover:underline inline-flex items-center gap-1"
                    >
                        Перейти в настройки API →
                        <ExternalLink className="h-3 w-3" />
                    </a>
                </div>
            </div>
        </div>
    )
}
