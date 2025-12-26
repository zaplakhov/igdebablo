"use client"

import { useState, useEffect } from "react"
import { Card, CardContent, CardHeader, CardTitle, CardDescription } from "@/components/ui/card"
import { Button } from "@/components/ui/button"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
import { Badge } from "@/components/ui/badge"
import { api } from "@/lib/api"
import { checkAuth } from "@/lib/auth"
import { useToast } from "@/hooks/use-toast"
import { useLanguage } from "@/contexts/LanguageContext"
import { useRouter } from "next/navigation"
import { RefreshCw, Download, AlertCircle } from "lucide-react"

type User = {
  id: number
  email: string
  is_admin: boolean
}

type AnalysisData = {
  summary: {
    total_records: number;
    unique_by_srid: number;
    date_range: { min: string; max: string };
    unique_nm_ids: number;
    total_amount: number;
  };
  operation_types_distribution: Record<string, any>;
  payment_reason_distribution: Record<string, any>;
  quantity_distribution: Record<string, any>;
  price_quantity_combinations: Record<string, any>;
  expenses_distribution: Record<string, any>;
  delivery_type_distribution: Record<string, any>;
  duplication_analysis: Record<string, any>;
  financial_fields_analysis: Record<string, any>;
  date_distribution: Record<string, any>;
  examples_by_category: Record<string, any[]>;
}

export default function AdminAnalysisPage() {
  const router = useRouter()
  const { toast } = useToast()
  const { t } = useLanguage()

  const [currentUser, setCurrentUser] = useState<User | null>(null)
  const [isLoading, setIsLoading] = useState(true)
  const [isAnalyzing, setIsAnalyzing] = useState(false)
  const [isResyncing, setIsResyncing] = useState(false)

  const [dateFrom, setDateFrom] = useState("")
  const [dateTo, setDateTo] = useState("")
  const [selectedUserId, setSelectedUserId] = useState<number | null>(null)
  const [selectedAccountId, setSelectedAccountId] = useState<number | null>(null)

  const [analysisData, setAnalysisData] = useState<AnalysisData | null>(null)

  useEffect(() => {
    const check = async () => {
      const isAuth = await checkAuth()
      if (!isAuth) {
        router.push("/")
        return
      }

      try {
        const user = await api.auth.getMe()
        setCurrentUser(user)
        if (!user.is_admin) {
          toast({
            title: "Доступ запрещен",
            description: "Только администраторы имеют доступ к анализу данных",
            variant: "destructive",
          })
          router.push("/dashboard")
          return
        }
      } catch {
        router.push("/")
      }
    }
    check()
  }, [router, toast])

  const handleAnalyze = async () => {
    if (!dateFrom || !dateTo) {
      toast({
        title: "Ошибка",
        description: "Укажите период для анализа",
        variant: "destructive",
      })
      return
    }

    setIsAnalyzing(true)
    try {
      const params: any = {
        dateFrom,
        dateTo,
      }
      if (selectedUserId) params.userId = selectedUserId
      if (selectedAccountId) params.wbAccountId = selectedAccountId

      const data = await api.wb.analyzeSales(params)
      setAnalysisData(data)

      toast({
        title: "Успешно",
        description: "Анализ завершен",
      })
    } catch (error: any) {
      toast({
        title: "Ошибка",
        description: error.message || "Не удалось выполнить анализ",
        variant: "destructive",
      })
    } finally {
      setIsAnalyzing(false)
    }
  }

  const handleResync = async () => {
    if (!dateFrom || !dateTo) {
      toast({
        title: "Ошибка",
        description: "Укажите период для пересинхронизации",
        variant: "destructive",
      })
      return
    }

    if (!confirm(`Вы уверены, что хотите удалить и заново загрузить данные за период ${dateFrom} - ${dateTo}?`)) {
      return
    }

    setIsResyncing(true)
    try {
      const params = {
        dateFrom,
        dateTo,
        ...(selectedAccountId && { wbAccountId: selectedAccountId }),
        ...(selectedUserId && { userId: selectedUserId }),
      }

      const result = await api.wb.resyncPeriod(params)

      toast({
        title: "Успешно",
        description: `Удалено ${result.deleted_count} записей. Запущена синхронизация.`,
      })
    } catch (error: any) {
      toast({
        title: "Ошибка",
        description: error.message || "Не удалось выполнить пересинхронизацию",
        variant: "destructive",
      })
    } finally {
      setIsResyncing(false)
    }
  }

  const handleExport = () => {
    if (!analysisData) return

    const dataStr = JSON.stringify(analysisData, null, 2)
    const blob = new Blob([dataStr], { type: 'application/json' })
    const url = URL.createObjectURL(blob)
    const a = document.createElement('a')
    a.href = url
    a.download = `wb-analysis-${dateFrom}-${dateTo}.json`
    a.click()
  }

  if (isLoading) {
    return <div className="flex items-center justify-center min-h-screen">Загрузка...</div>
  }

  return (
    <div className="space-y-8">
      <div>
        <h1 className="text-3xl font-bold">Анализ данных Wildberries</h1>
        <p className="text-muted-foreground">Инструмент для анализа и пересинхронизации данных</p>
      </div>

      <Card>
        <CardHeader>
          <CardTitle>Параметры анализа</CardTitle>
        </CardHeader>
        <CardContent className="space-y-4">
          <div className="grid grid-cols-2 gap-4">
            <div className="space-y-2">
              <Label htmlFor="date-from">Дата начала</Label>
              <Input
                id="date-from"
                type="date"
                value={dateFrom}
                onChange={(e) => setDateFrom(e.target.value)}
              />
            </div>
            <div className="space-y-2">
              <Label htmlFor="date-to">Дата окончания</Label>
              <Input
                id="date-to"
                type="date"
                value={dateTo}
                onChange={(e) => setDateTo(e.target.value)}
              />
            </div>
          </div>

          <div className="flex gap-2">
            <Button onClick={handleAnalyze} disabled={isAnalyzing}>
              <RefreshCw className={`mr-2 h-4 w-4 ${isAnalyzing ? 'animate-spin' : ''}`} />
              {isAnalyzing ? 'Анализ...' : 'Запустить анализ'}
            </Button>
            <Button onClick={handleResync} variant="outline" disabled={isResyncing}>
              {isResyncing ? 'Пересинхронизация...' : 'Пересинхронизировать'}
            </Button>
            <Button onClick={handleExport} variant="ghost" disabled={!analysisData}>
              <Download className="mr-2 h-4 w-4" />
              Экспорт
            </Button>
          </div>
        </CardContent>
      </Card>

      {analysisData && (
        <div className="space-y-4">
          <Card>
            <CardHeader>
              <CardTitle>Общая статистика</CardTitle>
            </CardHeader>
            <CardContent>
              <div className="grid grid-cols-4 gap-4">
                <div>
                  <p className="text-sm text-muted-foreground">Всего записей</p>
                  <p className="text-2xl font-bold">{analysisData.summary.total_records}</p>
                </div>
                <div>
                  <p className="text-sm text-muted-foreground">Уникальных по Srid</p>
                  <p className="text-2xl font-bold">{analysisData.summary.unique_by_srid}</p>
                </div>
                <div>
                  <p className="text-sm text-muted-foreground">Уникальных товаров</p>
                  <p className="text-2xl font-bold">{analysisData.summary.unique_nm_ids}</p>
                </div>
                <div>
                  <p className="text-sm text-muted-foreground">Общая сумма</p>
                  <p className="text-2xl font-bold">{analysisData.summary.total_amount.toFixed(2)} ₽</p>
                </div>
              </div>
            </CardContent>
          </Card>

          <Card>
            <CardHeader>
              <CardTitle>Распределение по типам операций</CardTitle>
            </CardHeader>
            <CardContent>
              <div className="space-y-2">
                {Object.entries(analysisData.operation_types_distribution).map(([type, data]) => (
                  <div key={type} className="flex justify-between items-center p-2 border rounded">
                    <Badge>{type}</Badge>
                    <span>{data.count} записей</span>
                  </div>
                ))}
              </div>
            </CardContent>
          </Card>
        </div>
      )}
    </div>
  )
}
