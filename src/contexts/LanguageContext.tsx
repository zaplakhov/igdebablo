"use client"

import { createContext, useContext, useState, useEffect } from "react"

type Language = "ru" | "en"

interface LanguageContextType {
  language: Language
  setLanguage: (lang: Language) => void
  t: (key: string) => string
  mounted: boolean
}

const translations: Record<Language, Record<string, string>> = {
  ru: {
    // Navigation
    "nav.dashboard": "Дашборд",
    "nav.unitEconomics": "Unit Economics",
    "nav.settings": "Настройки",
    "nav.adminPanel": "Панель администратора",

    // Dashboard
    "dashboard.title": "Дашборд",
    "dashboard.sales": "Продажи",
    "dashboard.orders": "Заказы",
    "dashboard.revenue": "Выручка",
    "dashboard.cost": "Себестоимость",
    "expenses": "Расходы",

    // Unit Economics
    "unitEconomics.title": "Unit Economics",
    "unitEconomics.productLevel": "Уровень товара",
    "unitEconomics.periodSelector": "Период",
    "unitEconomics.allTime": "Все время",
    "unitEconomics.thisMonth": "Этот месяц",
    "unitEconomics.last30Days": "За 30 дней",
    "unitEconomics.customPeriod": "Выбрать период",

    // Settings
    "settings.title": "Настройки",
    "settings.description": "Управление аккаунтом и интеграциями",
    "settings.profile": "Профиль",
    "settings.profileDescription": "Управление данными вашего профиля",
    "settings.email": "Email",
    "settings.nickname": "Никнейм",
    "settings.telegramId": "Telegram ID",
    "settings.telegramIdDescription": "Нажмите кнопку \"Привязать Telegram\" для автоматической привязки аккаунта. Вы получите код, который нужно отправить боту @igdebablo_bot в Telegram.",
    "settings.telegramConnected": "Telegram привязан",
    "settings.telegramNotConnected": "Telegram не привязан",
    "settings.unbindTelegram": "Отвязать Telegram",
    "settings.bindingTelegram": "Ожидание привязки...",
    "settings.bindTelegram": "Привязать Telegram",
    "settings.password": "Пароль",
    "settings.newPassword": "Новый пароль",
    "settings.confirmPassword": "Подтвердить пароль",
    "settings.save": "Сохранить",
    "settings.saved": "Профиль успешно обновлен",
    "settings.settingsSaved": "Настройки сохранены",
    "settings.wbApi": "Wildberries API",
    "settings.wbApiDescription": "Подключите аккаунт продавца Wildberries для получения данных о продажах",
    "settings.apiToken": "API Токен",
    "settings.enterToken": "Введите API токен Wildberries",
    "settings.connect": "Подключить аккаунт",
    "settings.connecting": "Подключение...",
    "settings.connectedAccounts": "Подключенные аккаунты",
    "settings.disconnect": "Отключить",
    "settings.connected": "Подключен",
    "settings.sync": "Синхронизация",
    "settings.costPrice": "Себестоимость товаров",
    "settings.costPriceDescription": "Загрузите CSV файл с себестоимостью для каждого из ваших товаров",
    "settings.uploadCsv": "Загрузить CSV файл",
    "settings.csvFormat": "Файл должен быть в формате CSV с колонками: SKU, CostPrice",
    "settings.fileSelected": "Выбран файл",
    "settings.uploading": "Загрузка...",
    "settings.uploadFile": "Загрузить файл",

    // Common
    "common.success": "Успешно",
    "common.error": "Ошибка",
    "common.save": "Сохранить",
    "common.cancel": "Отмена",
    "common.delete": "Удалить",
    "common.edit": "Редактировать",
    "common.loading": "Загрузка...",
    "common.logout": "Выход",
    "common.user": "Пользователь",
    "common.admin": "Администратор",
    "common.language": "Язык",
    "common.russian": "Русский",
    "common.english": "Английский",
    "common.comingSoon": "Скоро",

    // Aggregation
    "aggregation.day": "День",
    "aggregation.week": "Неделя",
    "aggregation.month": "Месяц",

    // Admin Panel
    "admin.title": "Панель администратора",
    "admin.description": "Управление продавцами и аналитика данных",

    // Admin Page
    "admin.users": "Пользователи",
    "admin.usersDescription": "Список всех зарегистрированных продавцов",
    "admin.id": "ID",
    "admin.email": "Email",
    "admin.status": "Статус",
    "admin.admin": "Админ",
    "admin.actions": "Действия",
    "admin.loading": "Загрузка...",
    "admin.noUsers": "Нет пользователей",
    "admin.active": "активен",
    "admin.blocked": "заблокирован",
    "admin.block": "Заблокировать",
    "admin.unblock": "Разблокировать",
    "admin.accessDenied": "Доступ запрещен",
    "admin.accessDeniedDescription": "Только администраторы могут просматривать эту страницу",
    "admin.loadError": "Ошибка загрузки",
    "admin.loadErrorDescription": "Не удалось загрузить пользователей",
    "admin.blockSuccess": "Пользователь заблокирован",
    "admin.unblockSuccess": "Пользователь разблокирован",
    "admin.blockError": "Не удалось заблокировать пользователя",
    "admin.unblockError": "Не удалось разблокировать пользователя",
    "admin.createUser": "Создать пользователя",
    "admin.createUserDescription": "Заполните форму для создания нового пользователя",
    "admin.userCreated": "Пользователь успешно создан",
    "admin.userCreateError": "Не удалось создать пользователя",
    "admin.password": "Пароль",
    "admin.passwordMinLength": "Пароль должен содержать минимум 6 символов",
    "admin.passwordCopied": "Пароль скопирован!",
    "admin.regeneratePassword": "Сгенерировать новый",

    // Admin Analysis Page
    "adminAnalysis.title": "Анализ данных WB",
    "adminAnalysis.description": "Инструмент для анализа и ресинхронизации данных",
    "adminAnalysis.parameters": "Параметры анализа",
    "adminAnalysis.startDate": "Дата начала",
    "adminAnalysis.endDate": "Дата окончания",
    "adminAnalysis.runAnalysis": "Запустить анализ",
    "adminAnalysis.resync": "Пересинхронизировать",
    "adminAnalysis.export": "Экспорт",
    "adminAnalysis.summary": "Общая статистика",
    "adminAnalysis.totalRecords": "Всего записей",
    "adminAnalysis.uniqueBySrid": "Уникальных по Srid",
    "adminAnalysis.uniqueProducts": "Уникальных товаров",
    "adminAnalysis.totalAmount": "Общая сумма",
    "adminAnalysis.operationTypes": "Распределение по типам операций",
    "adminAnalysis.resyncConfirm": "Вы уверены, что хотите удалить и заново загрузить данные за период {from} - {to}?",
    "adminAnalysis.deletedRecords": "Удалено {count} записей",
    "adminAnalysis.syncStarted": "Запущена синхронизация",
  },

  en: {
    // Navigation
    "nav.dashboard": "Dashboard",
    "nav.unitEconomics": "Unit Economics",
    "nav.settings": "Settings",
    "nav.adminPanel": "Admin Panel",

    // Dashboard
    "dashboard.title": "Dashboard",
    "dashboard.sales": "Sales",
    "dashboard.orders": "Orders",
    "dashboard.revenue": "Revenue",
    "dashboard.cost": "Cost",
    "expenses": "Expenses",

    // Unit Economics
    "unitEconomics.title": "Unit Economics",
    "unitEconomics.productLevel": "Product Level",
    "unitEconomics.periodSelector": "Period Selector",
    "unitEconomics.allTime": "All Time",
    "unitEconomics.thisMonth": "This Month",
    "unitEconomics.last30Days": "Last 30 Days",
    "unitEconomics.customPeriod": "Custom Period",

    // Settings
    "settings.title": "Settings",
    "settings.description": "Manage your account and integrations",
    "settings.profile": "Profile",
    "settings.profileDescription": "Manage your profile data",
    "settings.email": "Email",
    "settings.nickname": "Nickname",
    "settings.telegramId": "Telegram ID",
    "settings.telegramIdDescription": "Click \"Bind Telegram\" button for automatic account binding. You will receive a code that needs to be sent to @igdebablo_bot bot in Telegram.",
    "settings.telegramConnected": "Telegram connected",
    "settings.telegramNotConnected": "Telegram not connected",
    "settings.unbindTelegram": "Unbind Telegram",
    "settings.bindingTelegram": "Waiting for binding...",
    "settings.bindTelegram": "Bind Telegram",
    "settings.password": "Password",
    "settings.newPassword": "New Password",
    "settings.confirmPassword": "Confirm Password",
    "settings.save": "Save",
    "settings.saved": "Profile updated successfully",
    "settings.settingsSaved": "Settings saved",
    "settings.wbApi": "Wildberries API",
    "settings.wbApiDescription": "Connect your Wildberries seller account to fetch sales data",
    "settings.apiToken": "API Token",
    "settings.enterToken": "Enter your Wildberries API token",
    "settings.connect": "Connect Account",
    "settings.connecting": "Connecting...",
    "settings.connectedAccounts": "Connected Accounts",
    "settings.disconnect": "Disconnect",
    "settings.connected": "Connected",
    "settings.sync": "Sync",
    "settings.costPrice": "Cost Price Data",
    "settings.costPriceDescription": "Upload a CSV file with cost price for each of your products",
    "settings.uploadCsv": "Upload CSV file",
    "settings.csvFormat": "File must be in CSV format with columns: SKU, CostPrice",
    "settings.fileSelected": "File selected",
    "settings.uploading": "Uploading...",
    "settings.uploadFile": "Upload File",

    // Common
    "common.success": "Success",
    "common.error": "Error",
    "common.save": "Save",
    "common.cancel": "Cancel",
    "common.delete": "Delete",
    "common.edit": "Edit",
    "common.loading": "Loading...",
    "common.logout": "Logout",
    "common.user": "User",
    "common.admin": "Admin",
    "common.language": "Language",
    "common.russian": "Russian",
    "common.english": "English",
    "common.comingSoon": "Soon",

    // Aggregation
    "aggregation.day": "Day",
    "aggregation.week": "Week",
    "aggregation.month": "Month",

    // Admin Panel
    "admin.title": "Admin Panel",
    "admin.description": "Manage seller accounts",
    "admin.addUser": "Add User",
    "admin.users": "Users",
    "admin.usersDescription": "A list of all registered sellers",
    "admin.id": "ID",
    "admin.email": "Email",
    "admin.status": "Status",
    "admin.admin": "Admin",
    "admin.actions": "Actions",
    "admin.loading": "Loading...",
    "admin.noUsers": "No users",
    "admin.active": "active",
    "admin.blocked": "blocked",
    "admin.block": "Block",
    "admin.unblock": "Unblock",
    "admin.accessDenied": "Access Denied",
    "admin.accessDeniedDescription": "Only administrators can view this page",
    "admin.loadError": "Load Error",
    "admin.loadErrorDescription": "Failed to load users",
    "admin.blockSuccess": "User blocked",
    "admin.unblockSuccess": "User unblocked",
    "admin.blockError": "Failed to block user",
    "admin.unblockError": "Failed to unblock user",
    "admin.createUser": "Create User",
    "admin.createUserDescription": "Fill in form to create a new user",
    "admin.userCreated": "User created successfully",
    "admin.userCreateError": "Failed to create user",
    "admin.password": "Password",
    "admin.passwordMinLength": "Password must be at least 6 characters",
    "admin.passwordCopied": "Password copied!",
    "admin.regeneratePassword": "Generate new",

    // Admin Analysis Page
    "adminAnalysis.title": "WB Data Analysis",
    "adminAnalysis.description": "Tool for analyzing and resyncing data",
    "adminAnalysis.parameters": "Analysis parameters",
    "adminAnalysis.startDate": "Start Date",
    "adminAnalysis.endDate": "End Date",
    "adminAnalysis.runAnalysis": "Run Analysis",
    "adminAnalysis.resync": "Resync Data",
    "adminAnalysis.export": "Export",
    "adminAnalysis.summary": "Summary",
    "adminAnalysis.totalRecords": "Total Records",
    "adminAnalysis.uniqueBySrid": "Unique by Srid",
    "adminAnalysis.uniqueProducts": "Unique Products",
    "adminAnalysis.totalAmount": "Total Amount",
    "adminAnalysis.operationTypes": "Operation Types",
    "adminAnalysis.resyncConfirm": "Are you sure you want to delete and resync data for period {from} - {to}?",
    "adminAnalysis.deletedRecords": "Deleted {count} records",
    "adminAnalysis.syncStarted": "Sync started",
  },
}

const LanguageContext = createContext<LanguageContextType | undefined>(undefined)

export function LanguageProvider({ children }: { children: React.ReactNode }) {
  const [language, setLanguage] = useState<Language>('ru')
  const [mounted, setMounted] = useState(false)

  useEffect(() => {
    setMounted(true)
    if (typeof window === 'undefined') return

    const saved = localStorage.getItem('language') as Language
    if (saved && (saved === 'ru' || saved === 'en')) {
      setLanguage(saved)
    }
  }, [])

  const handleSetLanguage = (lang: Language) => {
    setLanguage(lang)
    if (typeof window !== 'undefined') {
      localStorage.setItem('language', lang)
    }
  }

  const t = (key: string): string => {
    return translations[language][key] || key
  }

  return (
    <LanguageContext.Provider value={{ language, setLanguage: handleSetLanguage, t, mounted }}>
      {children}
    </LanguageContext.Provider>
  )
}

export function useLanguage() {
  const context = useContext(LanguageContext)
  if (context === undefined) {
    throw new Error('useLanguage must be used within a LanguageProvider')
  }
  return context
}
