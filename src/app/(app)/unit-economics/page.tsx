"use client"

import * as React from "react"
import { format } from "date-fns"
import { ru } from "date-fns/locale"
import { Calendar as CalendarIcon } from "lucide-react"
import { DateRange } from "react-day-picker"

import { Button } from "@/components/ui/button"
import { Calendar } from "@/components/ui/calendar"
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card"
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
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table"
import { cn } from "@/lib/utils"
import { ArrowDown, DollarSign, ShoppingCart, TrendingUp, Wallet } from "lucide-react"
import { api, SalesData, UnitEconomics, WBAccount } from "@/lib/api"
import { useToast } from "@/hooks/use-toast"
import { useRouter } from "next/navigation"
import { checkAuth } from "@/lib/auth"
import { useLanguage } from "@/contexts/LanguageContext"

type Summary = {
  sales: number,
  cost: number,
  grossProfit: number,
  expenses: number,
  netProfit: number
}

type UnitEconomicsData = {
  id: number;
  productName: string;
  category: string;
  sku: string;
  price: number;
  costPrice: number;
  commission: number;
  logistics: number;
  profit: number;
  roi: number;
};

const calculateSummary = (data: UnitEconomicsData[]): Summary => {
  return data.reduce((acc, item) => {
    const expenses = item.commission + item.logistics;
    acc.sales += item.price;
    acc.cost += item.costPrice;
    acc.grossProfit += (item.price - item.costPrice);
    acc.expenses += expenses;
    acc.netProfit += item.profit;
    return acc;
  }, { sales: 0, cost: 0, grossProfit: 0, expenses: 0, netProfit: 0 });
};

// Адаптер для преобразования SalesData в UnitEconomicsData
function adaptSalesDataToUnitEconomics(sales: SalesData[]): UnitEconomicsData[] {
  return sales.map((sale, index) => ({
    id: sale.id,
    productName: sale.sku || sale.nm_id,
    category: sale.category || "Без категории",
    sku: sale.sku || sale.nm_id,
    price: Number(sale.price),
    costPrice: Number(sale.cost_price || 0),
    commission: Number(sale.commission),
    logistics: Number(sale.logistics),
    profit: Number(sale.profit || 0),
    roi: Number(sale.roi || 0),
  }))
}

export default function UnitEconomicsPage() {
  const router = useRouter()
  const { toast } = useToast()
  const { t } = useLanguage()
  const [date, setDate] = React.useState<DateRange | undefined>(undefined)
  const [isCalendarOpen, setIsCalendarOpen] = React.useState(false)
  const [isSelectingRange, setIsSelectingRange] = React.useState(false)

  const [allData, setAllData] = React.useState<UnitEconomicsData[]>([]);
  const [selectedCategory, setSelectedCategory] = React.useState('all');
  const [selectedSku, setSelectedSku] = React.useState('all');
  const [selectedAccount, setSelectedAccount] = React.useState<string>('all');
  const [isLoading, setIsLoading] = React.useState(true);
  const [wbAccounts, setWbAccounts] = React.useState<WBAccount[]>([]);
  const [isSyncing, setIsSyncing] = React.useState(false);
  const [currentPage, setCurrentPage] = React.useState(1);
  const itemsPerPage = 50;

  // Инициализация дат только на клиенте для избежания hydration mismatch
  React.useEffect(() => {
    setDate({
      from: new Date(new Date().setDate(new Date().getDate() - 30)),
      to: new Date(),
    })
  }, []);

  // Обработчик выбора дат в календаре
  const handleDateSelect = React.useCallback((range: DateRange | undefined) => {
    setDate(range)

    // Логика: первый клик устанавливает from (и сбрасывает to),
    // второй клик устанавливает to и закрывает календарь
    if (range?.from && !range?.to) {
      // Первый клик - начало выбора диапазона
      setIsSelectingRange(true)
    } else if (range?.from && range?.to && isSelectingRange) {
      // Второй клик - конец диапазона, закрываем календарь
      setIsSelectingRange(false)
      setTimeout(() => setIsCalendarOpen(false), 300)
    } else if (range?.from && range?.to && !isSelectingRange) {
      // Первый клик при уже выбранном диапазоне - начинаем новый выбор
      // Сбрасываем to, оставляем только from
      setDate({ from: range.to, to: undefined })
      setIsSelectingRange(true)
    }
  }, [isSelectingRange])

  // Загрузка аккаунтов WB
  React.useEffect(() => {
    const loadAccounts = async () => {
      try {
        const accounts = await api.wb.getAccounts()
        setWbAccounts(accounts)
      } catch (error) {
        // Игнорируем ошибки при загрузке аккаунтов
      }
    }
    loadAccounts()
  }, [])

  // Функция синхронизации данных
  const handleSync = React.useCallback(async () => {
    if (!date?.from || !date?.to || wbAccounts.length === 0) {
      toast({
        title: "Ошибка",
        description: "Выберите период и подключите аккаунт Wildberries в настройках",
        variant: "destructive",
      })
      return
    }

    setIsSyncing(true)
    try {
      const dateFrom = format(date.from!, "yyyy-MM-dd")
      const dateTo = format(date.to!, "yyyy-MM-dd")
      const accountId = wbAccounts[0]?.id

      const result = await api.wb.sync(dateFrom, dateTo, accountId)

      toast({
        title: "Синхронизация завершена",
        description: `Синхронизировано записей: ${result.count}`,
      })

      // Перезагружаем данные после синхронизации
      const sales = await api.wb.getSales({
        date_from: dateFrom,
        date_to: dateTo,
      })
      const adapted = adaptSalesDataToUnitEconomics(sales)
      setAllData(adapted)
    } catch (error: any) {
      toast({
        title: "Ошибка синхронизации",
        description: error.message || "Не удалось синхронизировать данные",
        variant: "destructive",
      })
    } finally {
      setIsSyncing(false)
    }
  }, [date, wbAccounts, toast])

  // Проверка аутентификации
  React.useEffect(() => {
    checkAuth().then((isAuth) => {
      if (!isAuth) {
        router.push("/")
      }
    })
  }, [router])

  // Загрузка данных
  React.useEffect(() => {
    if (!date?.from || !date?.to) return

    const loadData = async () => {
      setIsLoading(true)
      try {
        const dateFrom = format(date.from!, "yyyy-MM-dd")
        const dateTo = format(date.to!, "yyyy-MM-dd")
        const accountId = selectedAccount !== "all" ? parseInt(selectedAccount) : undefined
        const sales = await api.wb.getSales({
          date_from: dateFrom,
          date_to: dateTo,
          wb_account_id: accountId,
        })
        const adapted = adaptSalesDataToUnitEconomics(sales)
        setAllData(adapted)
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
  }, [date, selectedAccount, toast]);

  const { filteredData, activeSelectionLabel } = React.useMemo(() => {
    let data = allData;
    let label = "Все категории";

    if (selectedSku !== 'all') {
      data = data.filter(item => item.sku === selectedSku);
      label = data[0]?.productName || "Выбранная позиция";
    } else if (selectedCategory !== 'all') {
      data = data.filter(item => item.category === selectedCategory);
      label = selectedCategory;
    }

    return { filteredData: data, activeSelectionLabel: label };
  }, [allData, selectedCategory, selectedSku]);

  // Сброс страницы при изменении фильтров
  React.useEffect(() => {
    setCurrentPage(1);
  }, [selectedCategory, selectedSku]);

  // Пагинация данных
  const paginatedData = React.useMemo(() => {
    const startIndex = (currentPage - 1) * itemsPerPage;
    const endIndex = startIndex + itemsPerPage;
    return filteredData.slice(startIndex, endIndex);
  }, [filteredData, currentPage, itemsPerPage]);

  const totalPages = Math.ceil(filteredData.length / itemsPerPage);

  const availableSkus = React.useMemo(() => {
    let data = selectedCategory === 'all' ? allData : allData.filter(item => item.category === selectedCategory);
    // Убираем дубликаты по sku, оставляя только уникальные значения
    const uniqueSkus = new Map<string, UnitEconomicsData>();
    data.forEach(item => {
      if (item.sku && item.sku.trim() !== "" && !uniqueSkus.has(item.sku)) {
        uniqueSkus.set(item.sku, item);
      }
    });
    return Array.from(uniqueSkus.values());
  }, [allData, selectedCategory])

  const handleCategoryChange = React.useCallback((value: string) => {
    setSelectedCategory(value);
    setSelectedSku('all');
  }, []);

  const categories = React.useMemo(() => {
    return [...new Set(allData.map(item => item.category).filter(cat => cat && cat.trim() !== ""))];
  }, [allData]);

  const summary = React.useMemo(() => {
    return calculateSummary(filteredData);
  }, [filteredData]);

  const summaryCards = React.useMemo(() => {
    return [
      { title: "Продажи", value: summary.sales, icon: TrendingUp, color: "text-blue-500", bgColor: "bg-blue-500/10" },
      { title: "Себестоимость", value: summary.cost, icon: ShoppingCart, color: "text-orange-500", bgColor: "bg-orange-500/10" },
      { title: "Валовая прибыль", value: summary.grossProfit, icon: DollarSign, color: "text-indigo-500", bgColor: "bg-indigo-500/10" },
      { title: "Расходы", value: summary.expenses, icon: ArrowDown, color: "text-red-500", bgColor: "bg-red-500/10" },
      { title: "Чистая прибыль", value: summary.netProfit, icon: Wallet, color: "text-green-500", bgColor: "bg-green-500/10" },
    ];
  }, [summary]);

  return (
    <div className="space-y-8">
      <div>
        <h1 className="text-3xl font-bold tracking-tight">{t('nav.unitEconomics')}</h1>
        <p className="text-muted-foreground">
          Анализ прибыльности ваших товаров.
        </p>
      </div>

      {isLoading && (
        <div className="flex items-center justify-center p-8">
          <p className="text-muted-foreground">Загрузка данных...</p>
        </div>
      )}

      {!isLoading && allData.length === 0 && (
        <Card>
          <CardContent className="flex flex-col items-center justify-center p-8 gap-4">
            <p className="text-muted-foreground text-center">
              Нет данных за выбранный период.
            </p>
            {wbAccounts.length === 0 ? (
              <div className="flex flex-col items-center gap-2">
                <p className="text-sm text-muted-foreground">
                  Подключите аккаунт Wildberries в настройках, чтобы начать работу.
                </p>
                <Button onClick={() => router.push('/settings')} variant="default">
                  Перейти в настройки
                </Button>
              </div>
            ) : (
              <div className="flex flex-col items-center gap-2">
                <p className="text-sm text-muted-foreground">
                  Синхронизируйте данные для загрузки информации о продажах.
                </p>
                <Button
                  onClick={handleSync}
                  variant="default"
                  disabled={isSyncing || !date?.from || !date?.to}
                >
                  {isSyncing ? "Синхронизация..." : "Синхронизировать данные"}
                </Button>
              </div>
            )}
          </CardContent>
        </Card>
      )}

      <div className="flex flex-wrap items-center gap-4">
        <div className="flex items-center gap-2">
          <span className="text-sm text-muted-foreground">Период</span>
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
                numberOfMonths={2}
                locale={ru}
              />
            </PopoverContent>
          </Popover>
        </div>
        <div className="flex items-center gap-2">
          <span className="text-sm text-muted-foreground">Маркетплейс</span>
          <Select defaultValue="wb">
            <SelectTrigger className="w-[180px]">
              <SelectValue />
            </SelectTrigger>
            <SelectContent>
              <SelectItem value="wb">Wildberries</SelectItem>
              <SelectItem value="ozon">Ozon</SelectItem>
            </SelectContent>
          </Select>
        </div>
        <div className="flex items-center gap-2">
          <span className="text-sm text-muted-foreground">Магазин</span>
          <Select
            value={selectedAccount}
            onValueChange={setSelectedAccount}
            disabled={wbAccounts.length === 0}
          >
            <SelectTrigger className="w-[200px]">
              <SelectValue placeholder={wbAccounts.length === 0 ? "Нет подключённых магазинов" : "Все магазины"} />
            </SelectTrigger>
            <SelectContent>
              <SelectItem value="all">Все магазины</SelectItem>
              {wbAccounts.map((account, index) => (
                <SelectItem key={account.id} value={account.id.toString()}>
                  Аккаунт #{index + 1}{account.seller_id ? ` (${account.seller_id})` : ''}
                </SelectItem>
              ))}
            </SelectContent>
          </Select>
        </div>
        <div className="flex items-center gap-2">
          <span className="text-sm text-muted-foreground">Категория</span>
          <Select onValueChange={handleCategoryChange} value={selectedCategory}>
            <SelectTrigger className="w-[200px]">
              <SelectValue placeholder="Все категории" />
            </SelectTrigger>
            <SelectContent>
              <SelectItem value="all">Все категории</SelectItem>
              {categories.map(cat => (
                <SelectItem key={cat} value={cat}>{cat}</SelectItem>
              ))}
            </SelectContent>
          </Select>
        </div>
        <div className="flex items-center gap-2">
          <span className="text-sm text-muted-foreground">Позиция</span>
          <Select onValueChange={setSelectedSku} value={selectedSku}>
            <SelectTrigger className="w-[200px]">
              <SelectValue placeholder="Все позиции" />
            </SelectTrigger>
            <SelectContent>
              <SelectItem value="all">Все позиции</SelectItem>
              {availableSkus.map((item, index) => (
                <SelectItem key={`${item.sku}-${index}`} value={item.sku}>{item.productName} ({item.sku})</SelectItem>
              ))}
            </SelectContent>
          </Select>
        </div>
      </div>

      <Card>
        <CardHeader>
          <CardTitle>Финансовый итог по: <span className="text-primary">{activeSelectionLabel}</span></CardTitle>
          <CardDescription>Обзор ключевых показателей по выбранной группе товаров.</CardDescription>
        </CardHeader>
        <CardContent className="grid gap-4 md:grid-cols-2 lg:grid-cols-5">
          {summaryCards.map(card => (
            <Card key={card.title} className="flex flex-col justify-between min-w-0">
              <CardHeader className="flex flex-row items-center justify-between pb-2 min-w-0">
                <CardTitle className="text-sm font-medium truncate">{card.title}</CardTitle>
                <div className={cn("p-1.5 rounded-md flex-shrink-0", card.bgColor)}>
                  <card.icon className={cn("h-4 w-4", card.color)} />
                </div>
              </CardHeader>
              <CardContent className="min-w-0">
                <div className="text-sm sm:text-base md:text-lg lg:text-xl xl:text-2xl font-bold break-words overflow-hidden leading-tight">
                  {card.value.toLocaleString("ru-RU", { style: 'currency', currency: 'RUB', minimumFractionDigits: 0, maximumFractionDigits: 0 })}
                </div>
                <p className="text-xs text-muted-foreground break-words">
                  {((card.value / summary.sales) * 100 || 0).toFixed(1)}% от продаж
                </p>
              </CardContent>
            </Card>
          ))}
        </CardContent>
      </Card>


      <Card>
        <CardHeader>
          <CardTitle>Детализация</CardTitle>
          <CardDescription>
            Подробная информация по каждой позиции в выбранной группе.
          </CardDescription>
        </CardHeader>
        <CardContent>
          <Table>
            <TableHeader>
              <TableRow>
                <TableHead>Продукт</TableHead>
                <TableHead>Категория</TableHead>
                <TableHead className="text-right">Цена</TableHead>
                <TableHead className="text-right">Себестоимость</TableHead>
                <TableHead className="text-right">Комиссия</TableHead>
                <TableHead className="text-right">Логистика</TableHead>
                <TableHead className="text-right">Прибыль</TableHead>
                <TableHead className="text-right">ROI (%)</TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              {paginatedData.length === 0 ? (
                <TableRow>
                  <TableCell colSpan={8} className="text-center text-muted-foreground py-8">
                    Нет данных для отображения
                  </TableCell>
                </TableRow>
              ) : (
                paginatedData.map((item) => (
                  <TableRow key={item.id} className={cn(selectedSku === item.sku && "bg-secondary")}>
                    <TableCell className="font-medium">{item.productName} ({item.sku})</TableCell>
                    <TableCell>{item.category}</TableCell>
                    <TableCell className="text-right">{item.price.toLocaleString("ru-RU")}₽</TableCell>
                    <TableCell className="text-right">{item.costPrice.toLocaleString("ru-RU")}₽</TableCell>
                    <TableCell className="text-right">{item.commission.toLocaleString("ru-RU")}₽</TableCell>
                    <TableCell className="text-right">{item.logistics.toLocaleString("ru-RU")}₽</TableCell>
                    <TableCell className="font-semibold text-green-600 text-right">{item.profit.toLocaleString("ru-RU")}₽</TableCell>
                    <TableCell className="font-semibold text-blue-600 text-right">{item.roi}%</TableCell>
                  </TableRow>
                ))
              )}
            </TableBody>
          </Table>
          {totalPages > 1 && (
            <div className="flex items-center justify-between mt-4">
              <div className="text-sm text-muted-foreground">
                Показано {((currentPage - 1) * itemsPerPage) + 1}-{Math.min(currentPage * itemsPerPage, filteredData.length)} из {filteredData.length}
              </div>
              <div className="flex items-center gap-2">
                <Button
                  variant="outline"
                  size="sm"
                  onClick={() => setCurrentPage(prev => Math.max(1, prev - 1))}
                  disabled={currentPage === 1}
                >
                  Назад
                </Button>
                <span className="text-sm text-muted-foreground">
                  Страница {currentPage} из {totalPages}
                </span>
                <Button
                  variant="outline"
                  size="sm"
                  onClick={() => setCurrentPage(prev => Math.min(totalPages, prev + 1))}
                  disabled={currentPage === totalPages}
                >
                  Вперед
                </Button>
              </div>
            </div>
          )}
        </CardContent>
      </Card>
    </div>
  )
}
