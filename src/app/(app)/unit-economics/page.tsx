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
  total_revenue: number;
  total_expenses: number;
  items_count: number;
};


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
  const [refreshTrigger, setRefreshTrigger] = React.useState(0);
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
      setRefreshTrigger(prev => prev + 1)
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

        // Определяем уровень группировки для таблицы
        // Если SKU не выбрано, но выбрана категория - группируем по SKU чтобы показать список товаров в категории
        // Если категория не выбрана - группируем по категориям для верхнего уровня
        const groupBy = selectedCategory !== 'all' || selectedSku !== 'all' ? 'sku' : 'category';

        const economics = await api.wb.getUnitEconomics({
          dateFrom: dateFrom,
          dateTo: dateTo,
          accountId: accountId,
          groupBy: groupBy,
          category: selectedCategory !== 'all' ? selectedCategory : undefined,
          sku: selectedSku !== 'all' ? selectedSku : undefined
        })

        // Преобразуем ответ API в формат UnitEconomicsData для совместимости
        // В реальности лучше обновить типы, но пока адаптируем
        const adapted: UnitEconomicsData[] = economics
          .filter((item: any) => {
            // Фильтруем "unknown" категории
            const cat = item.category || '';
            return cat !== 'unknown' && cat !== '';
          })
          .map((item: any) => {
            const itemsCount = Number(item.items_count) || 1;
            const totalExpenses = Number(item.total_expenses) || 0;
            const totalRevenue = Number(item.total_revenue) || 0;
            const totalCost = Number(item.total_cost) || 0;
            const totalProfit = Number(item.total_profit) || 0;
            const avgRoi = Number(item.avg_roi) || 0;

            return {
              id: Math.random(),
              productName: item.sku || item.category || "Без названия",
              category: item.category || "Без категории",
              sku: item.sku || "",
              price: totalRevenue / itemsCount,
              costPrice: totalCost / itemsCount,
              commission: totalExpenses / itemsCount,
              logistics: 0,
              profit: totalProfit,
              roi: avgRoi,
              total_revenue: totalRevenue,
              total_expenses: totalExpenses,
              items_count: itemsCount
            };
          });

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
  }, [date, selectedAccount, selectedCategory, selectedSku, refreshTrigger, toast]);

  const { filteredData, activeSelectionLabel } = React.useMemo(() => {
    // В новой логике данные от API уже отфильтрованы и агрегированы
    let label = "Все категории";
    if (selectedSku !== 'all') {
      label = `Товар: ${selectedSku}`;
    } else if (selectedCategory !== 'all') {
      label = `Категория: ${selectedCategory}`;
    }

    return { filteredData: allData, activeSelectionLabel: label };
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
    if (selectedCategory === 'all') return [];
    return allData.filter(item => item.sku);
  }, [allData, selectedCategory]);

  // Список категорий для фильтра
  const [availableCategories, setAvailableCategories] = React.useState<string[]>([]);
  React.useEffect(() => {
    const loadCategories = async () => {
      if (!date?.from || !date?.to) return;
      try {
        const cats = await api.wb.getUnitEconomics({
          dateFrom: format(date.from!, "yyyy-MM-dd"),
          dateTo: format(date.to!, "yyyy-MM-dd"),
          accountId: selectedAccount !== "all" ? parseInt(selectedAccount) : undefined,
          groupBy: 'category'
        });
        setAvailableCategories(
          cats
            .map((c: any) => c.category)
            .filter((cat: string) => cat && cat !== 'unknown')
        );
      } catch (e) { }
    }
    loadCategories();
  }, [date, selectedAccount, refreshTrigger]);

  const handleReset = () => {
    setSelectedCategory('all');
    setSelectedSku('all');
  };

  const handleCategoryChange = React.useCallback((value: string) => {
    setSelectedCategory(value);
    setSelectedSku('all');
  }, []);

  const summary = React.useMemo(() => {
    return filteredData.reduce((acc, item: any) => {
      acc.sales += (item.total_revenue || 0);
      acc.cost += (item.costPrice * (item.items_count || 1));
      acc.netProfit += (item.profit || 0);
      acc.expenses += (item.total_expenses || 0);
      return acc;
    }, { sales: 0, cost: 0, netProfit: 0, expenses: 0, grossProfit: 0 });
  }, [filteredData]);

  const summaryCards = React.useMemo(() => {
    const isLoss = summary.netProfit < 0;
    return [
      { title: "Выручка", value: summary.sales, icon: TrendingUp, color: "text-blue-500", bgColor: "bg-blue-500/10" },
      { title: "Себестоимость", value: summary.cost, icon: ShoppingCart, color: "text-orange-500", bgColor: "bg-orange-500/10" },
      { title: "Расходы (комиссия+лог)", value: summary.expenses, icon: ArrowDown, color: "text-red-500", bgColor: "bg-red-500/10" },
      {
        title: "Чистая прибыль",
        value: summary.netProfit,
        icon: Wallet,
        color: isLoss ? "text-red-500" : "text-green-500",
        bgColor: isLoss ? "bg-red-500/10" : "bg-green-500/10"
      },
      {
        title: "ROI",
        value: summary.cost > 0 ? (summary.netProfit / summary.cost) * 100 : 0,
        icon: DollarSign,
        color: isLoss ? "text-red-500" : "text-indigo-500",
        bgColor: isLoss ? "bg-red-500/10" : "bg-indigo-500/10",
        suffix: "%"
      },
    ];
  }, [summary]);

  return (
    <div className="space-y-8">
      <div className="flex flex-col gap-2 md:flex-row md:items-center md:justify-between">
        <div>
          <h1 className="text-3xl font-bold tracking-tight">{t('nav.unitEconomics')}</h1>
          <p className="text-muted-foreground">
            Детальный анализ прибыльности по категориям и товарам.
          </p>
        </div>
        <Button
          onClick={handleSync}
          variant="outline"
          disabled={isSyncing || !date?.from || !date?.to}
          className="w-full md:w-auto"
        >
          {isSyncing ? "Синхронизация..." : "Обновить данные"}
        </Button>
      </div>

      <Card className="p-4 bg-muted/30 border-none shadow-none">
        <div className="flex flex-wrap items-center gap-6">
          <div className="flex flex-col gap-1.5">
            <span className="text-xs font-medium text-muted-foreground uppercase tracking-wider">Период</span>
            <Popover open={isCalendarOpen} onOpenChange={setIsCalendarOpen}>
              <PopoverTrigger asChild>
                <Button
                  id="date"
                  variant={"outline"}
                  className={cn(
                    "w-[240px] justify-start text-left font-normal bg-background",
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
              <PopoverContent className="w-auto p-0" align="start">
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

          <div className="flex flex-col gap-1.5">
            <span className="text-xs font-medium text-muted-foreground uppercase tracking-wider">Магазин</span>
            <Select
              value={selectedAccount}
              onValueChange={setSelectedAccount}
              disabled={wbAccounts.length === 0}
            >
              <SelectTrigger className="w-[200px] bg-background">
                <SelectValue placeholder={wbAccounts.length === 0 ? "Нет магазинов" : "Все магазины"} />
              </SelectTrigger>
              <SelectContent>
                <SelectItem value="all">Все магазины</SelectItem>
                {wbAccounts.map((account, index) => (
                  <SelectItem key={account.id} value={account.id.toString()}>
                    {account.seller_id || `Магазин #${index + 1}`}
                  </SelectItem>
                ))}
              </SelectContent>
            </Select>
          </div>

          <div className="flex flex-col gap-1.5">
            <span className="text-xs font-medium text-muted-foreground uppercase tracking-wider">Категория</span>
            <Select onValueChange={handleCategoryChange} value={selectedCategory}>
              <SelectTrigger className="w-[200px] bg-background">
                <SelectValue placeholder="Все категории" />
              </SelectTrigger>
              <SelectContent>
                <SelectItem value="all">Все категории</SelectItem>
                {availableCategories.map(cat => (
                  <SelectItem key={cat} value={cat}>{cat}</SelectItem>
                ))}
              </SelectContent>
            </Select>
          </div>

          <div className="flex flex-col gap-1.5">
            <span className="text-xs font-medium text-muted-foreground uppercase tracking-wider">SKU / Артикул</span>
            <div className="flex items-center gap-2">
              <Select onValueChange={setSelectedSku} value={selectedSku} disabled={selectedCategory === 'all'}>
                <SelectTrigger className="w-[200px] bg-background">
                  <SelectValue placeholder={selectedCategory === 'all' ? "Выберите категорию" : "Все SKU"} />
                </SelectTrigger>
                <SelectContent>
                  <SelectItem value="all">Все SKU</SelectItem>
                  {availableSkus.map((item, index) => (
                    <SelectItem key={`${item.sku}-${index}`} value={item.sku}>{item.sku}</SelectItem>
                  ))}
                </SelectContent>
              </Select>
              {(selectedCategory !== 'all' || selectedSku !== 'all') && (
                <Button
                  variant="ghost"
                  size="sm"
                  onClick={handleReset}
                  className="text-xs text-muted-foreground hover:text-primary"
                >
                  Сбросить
                </Button>
              )}
            </div>
          </div>
        </div>
      </Card>

      <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-5">
        {summaryCards.map(card => (
          <Card key={card.title} className="relative overflow-hidden border-none shadow-sm">
            <div className={cn("absolute top-0 left-0 w-1 h-full", card.color.replace('text-', 'bg-'))} />
            <CardHeader className="flex flex-row items-center justify-between pb-2 space-y-0">
              <CardTitle className="text-sm font-medium text-muted-foreground">{card.title}</CardTitle>
              <card.icon className={cn("h-4 w-4", card.color)} />
            </CardHeader>
            <CardContent>
              <div className="text-2xl font-bold">
                {card.suffix === '%'
                  ? `${card.value.toFixed(1)}%`
                  : card.value.toLocaleString("ru-RU", { style: 'currency', currency: 'RUB', minimumFractionDigits: 0, maximumFractionDigits: 0 })}
              </div>
              <p className="text-xs text-muted-foreground mt-1">
                {card.title === "Выручка" ? "За выбранный период" : `${((card.value / (summary.sales || 1)) * 100).toFixed(1)}% от выручки`}
              </p>
            </CardContent>
          </Card>
        ))}
      </div>

      <Card className="border-none shadow-sm">
        <CardHeader className="flex flex-row items-center justify-between">
          <div>
            <CardTitle>
              {selectedCategory === 'all' ? "Результаты по категориям" : `Товары в категории: ${selectedCategory}`}
            </CardTitle>
            <CardDescription>
              {selectedCategory === 'all'
                ? "Сравнение эффективности разных товарных групп"
                : "Анализ прибыльности конкретных артикулов"}
            </CardDescription>
          </div>
        </CardHeader>
        <CardContent>
          <Table>
            <TableHeader>
              <TableRow className="bg-muted/50 hover:bg-muted/50">
                <TableHead className="w-[300px]">
                  {selectedCategory === 'all' ? "Категория" : "Продукт / SKU"}
                </TableHead>
                <TableHead className="text-right">Кол-во</TableHead>
                <TableHead className="text-right">Выручка</TableHead>
                <TableHead className="text-right">Расходы</TableHead>
                <TableHead className="text-right">Прибыль</TableHead>
                <TableHead className="text-right">Маржа</TableHead>
                <TableHead className="text-right">ROI (%)</TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              {isLoading ? (
                <TableRow>
                  <TableCell colSpan={7} className="text-center py-20">
                    <div className="flex flex-col items-center gap-2">
                      <div className="animate-spin rounded-full h-8 w-8 border-b-2 border-primary"></div>
                      <p className="text-muted-foreground">Загрузка данных...</p>
                    </div>
                  </TableCell>
                </TableRow>
              ) : paginatedData.length === 0 ? (
                <TableRow>
                  <TableCell colSpan={7} className="text-center py-20 text-muted-foreground">
                    Нет данных для отображения
                  </TableCell>
                </TableRow>
              ) : (
                paginatedData.map((item: any) => {
                  const profit = item.profit;
                  const isNegative = profit < 0;
                  const margin = (item.total_revenue > 0) ? (profit / item.total_revenue) * 100 : 0;

                  return (
                    <TableRow key={item.sku || item.category} className="cursor-pointer hover:bg-muted/30 transition-colors" onClick={() => {
                      if (selectedCategory === 'all') {
                        setSelectedCategory(item.category);
                      } else if (selectedSku === 'all') {
                        setSelectedSku(item.sku);
                      }
                    }}>
                      <TableCell className="font-medium">
                        <div className="flex flex-col">
                          <span>{item.sku || item.category}</span>
                          {item.sku && <span className="text-xs text-muted-foreground font-normal">{item.category}</span>}
                        </div>
                      </TableCell>
                      <TableCell className="text-right">{item.items_count}</TableCell>
                      <TableCell className="text-right font-medium">
                        {(item.total_revenue).toLocaleString("ru-RU")}₽
                      </TableCell>
                      <TableCell className="text-right text-muted-foreground text-xs">
                        {((item as any).total_expenses || 0).toLocaleString("ru-RU")}₽
                      </TableCell>
                      <TableCell className={cn("text-right font-bold", isNegative ? "text-red-500" : "text-green-600")}>
                        {profit.toLocaleString("ru-RU")}₽
                      </TableCell>
                      <TableCell className={cn("text-right text-xs", isNegative ? "text-red-400" : "text-emerald-500")}>
                        {margin.toFixed(1)}%
                      </TableCell>
                      <TableCell className="text-right">
                        <div className={cn(
                          "inline-flex items-center px-2 py-1 rounded-md text-xs font-semibold",
                          isNegative ? "bg-red-100 text-red-700" : "bg-green-100 text-green-700"
                        )}>
                          {item.roi.toFixed(1)}%
                        </div>
                      </TableCell>
                    </TableRow>
                  )
                })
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
