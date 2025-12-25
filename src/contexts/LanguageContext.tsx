'use client'

import React, { createContext, useContext, useState, useEffect } from 'react'

type Language = 'ru' | 'en'

interface LanguageContextType {
  language: Language
  setLanguage: (lang: Language) => void
  t: (key: string) => string
}

const LanguageContext = createContext<LanguageContextType | undefined>(undefined)

const translations: Record<Language, Record<string, string>> = {
  ru: {
    // Navigation
    'nav.dashboard': 'Дашборд',
    'nav.unitEconomics': 'И где бабло?',
    'nav.settings': 'Настройки',
    'nav.adminPanel': 'Панель администратора',
    
    // Admin Panel
    'admin.title': 'Панель администратора',
    'admin.description': 'Управление аккаунтами продавцов',
    'admin.addUser': 'Добавить пользователя',
    'admin.users': 'Пользователи',
    'admin.usersDescription': 'Список всех зарегистрированных продавцов',
    'admin.id': 'ID',
    'admin.email': 'Email',
    'admin.status': 'Статус',
    'admin.admin': 'Админ',
    'admin.actions': 'Действия',
    'admin.loading': 'Загрузка...',
    'admin.noUsers': 'Нет пользователей',
    'admin.active': 'активен',
    'admin.blocked': 'заблокирован',
    'admin.block': 'Заблокировать',
    'admin.unblock': 'Разблокировать',
    'admin.accessDenied': 'Доступ запрещен',
    'admin.accessDeniedDescription': 'Только администраторы могут просматривать эту страницу',
    'admin.loadError': 'Ошибка загрузки',
    'admin.loadErrorDescription': 'Не удалось загрузить пользователей',
    'admin.blockSuccess': 'Пользователь заблокирован',
    'admin.unblockSuccess': 'Пользователь разблокирован',
    'admin.blockError': 'Не удалось заблокировать пользователя',
    'admin.unblockError': 'Не удалось разблокировать пользователя',
    'admin.createUser': 'Создать пользователя',
    'admin.createUserDescription': 'Заполните форму для создания нового пользователя',
    'admin.userCreated': 'Пользователь успешно создан',
    'admin.userCreateError': 'Не удалось создать пользователя',
    'admin.password': 'Пароль',
    'admin.passwordMinLength': 'Пароль должен содержать минимум 6 символов',
    'admin.passwordCopied': 'Пароль скопирован!',
    'admin.regeneratePassword': 'Сгенерировать новый',
    
    // Settings
    'settings.title': 'Настройки',
    'settings.description': 'Управление аккаунтом и интеграциями',
    'settings.profile': 'Профиль',
    'settings.profileDescription': 'Управление данными вашего профиля',
    'settings.email': 'Email',
    'settings.nickname': 'Никнейм',
    'settings.telegramId': 'Telegram ID',
    'settings.telegramIdDescription': 'Нажмите кнопку "Привязать Telegram" для автоматической привязки аккаунта. Вы получите код, который нужно отправить боту @igdebablo_bot в Telegram.',
    'settings.telegramConnected': 'Telegram привязан',
    'settings.telegramNotConnected': 'Telegram не привязан',
    'settings.unbindTelegram': 'Отвязать Telegram',
    'settings.bindingTelegram': 'Ожидание привязки...',
    'settings.bindTelegram': 'Привязать Telegram',
    'settings.password': 'Пароль',
    'settings.newPassword': 'Новый пароль',
    'settings.confirmPassword': 'Подтвердите пароль',
    'settings.save': 'Сохранить',
    'settings.saved': 'Профиль успешно обновлен',
    'settings.settingsSaved': 'Настройки сохранены',
    'settings.wbApi': 'Wildberries API',
    'settings.wbApiDescription': 'Подключите аккаунт продавца Wildberries для получения данных о продажах',
    'settings.apiToken': 'API Токен',
    'settings.enterToken': 'Введите API токен Wildberries',
    'settings.connect': 'Подключить аккаунт',
    'settings.connecting': 'Подключение...',
    'settings.connectedAccounts': 'Подключенные аккаунты',
    'settings.disconnect': 'Отключить',
    'settings.connected': 'Подключен',
    'settings.sync': 'Синхронизация',
    'settings.costPrice': 'Себестоимость товаров',
    'settings.costPriceDescription': 'Загрузите CSV файл с себестоимостью для каждого из ваших товаров',
    'settings.uploadCsv': 'Загрузить CSV файл',
    'settings.csvFormat': 'Файл должен быть в формате CSV с колонками: SKU, CostPrice',
    'settings.fileSelected': 'Выбран файл',
    'settings.uploading': 'Загрузка...',
    'settings.uploadFile': 'Загрузить файл',
    
    // Common
    'common.success': 'Успешно',
    'common.error': 'Ошибка',
    'common.save': 'Сохранить',
    'common.cancel': 'Отмена',
    'common.delete': 'Удалить',
    'common.edit': 'Редактировать',
    'common.loading': 'Загрузка...',
    'common.logout': 'Выйти',
    'common.user': 'Пользователь',
    'common.admin': 'Администратор',
    'common.language': 'Язык',
    'common.russian': 'Русский',
    'common.english': 'English',
    'common.comingSoon': 'Скоро',
    
    // Aggregation
    'aggregation.day': 'День',
    'aggregation.week': 'Неделя',
    'aggregation.month': 'Месяц',
  },
  en: {
    // Navigation
    'nav.dashboard': 'Dashboard',
    'nav.unitEconomics': 'Unit Economics',
    'nav.settings': 'Settings',
    'nav.adminPanel': 'Admin Panel',
    
    // Admin Panel
    'admin.title': 'Admin Panel',
    'admin.description': 'Manage seller accounts',
    'admin.addUser': 'Add User',
    'admin.users': 'Users',
    'admin.usersDescription': 'A list of all registered sellers',
    'admin.id': 'ID',
    'admin.email': 'Email',
    'admin.status': 'Status',
    'admin.admin': 'Admin',
    'admin.actions': 'Actions',
    'admin.loading': 'Loading...',
    'admin.noUsers': 'No users',
    'admin.active': 'active',
    'admin.blocked': 'blocked',
    'admin.block': 'Block',
    'admin.unblock': 'Unblock',
    'admin.accessDenied': 'Access Denied',
    'admin.accessDeniedDescription': 'Only administrators can view this page',
    'admin.loadError': 'Load Error',
    'admin.loadErrorDescription': 'Failed to load users',
    'admin.blockSuccess': 'User blocked',
    'admin.unblockSuccess': 'User unblocked',
    'admin.blockError': 'Failed to block user',
    'admin.unblockError': 'Failed to unblock user',
    'admin.createUser': 'Create User',
    'admin.createUserDescription': 'Fill in the form to create a new user',
    'admin.userCreated': 'User created successfully',
    'admin.userCreateError': 'Failed to create user',
    'admin.password': 'Password',
    'admin.passwordMinLength': 'Password must be at least 6 characters',
    'admin.passwordCopied': 'Password copied!',
    'admin.regeneratePassword': 'Generate new',
    
    // Settings
    'settings.title': 'Settings',
    'settings.description': 'Manage your account and integrations',
    'settings.profile': 'Profile',
    'settings.profileDescription': 'Manage your profile data',
    'settings.email': 'Email',
    'settings.nickname': 'Nickname',
    'settings.telegramId': 'Telegram ID',
    'settings.telegramIdDescription': 'Click "Bind Telegram" button for automatic account binding. You will receive a code that needs to be sent to @igdebablo_bot bot in Telegram.',
    'settings.telegramConnected': 'Telegram connected',
    'settings.telegramNotConnected': 'Telegram not connected',
    'settings.unbindTelegram': 'Unbind Telegram',
    'settings.bindingTelegram': 'Waiting for binding...',
    'settings.bindTelegram': 'Bind Telegram',
    'settings.password': 'Password',
    'settings.newPassword': 'New Password',
    'settings.confirmPassword': 'Confirm Password',
    'settings.save': 'Save',
    'settings.saved': 'Profile updated successfully',
    'settings.settingsSaved': 'Settings saved',
    'settings.wbApi': 'Wildberries API',
    'settings.wbApiDescription': 'Connect your Wildberries seller account to fetch sales data',
    'settings.apiToken': 'API Token',
    'settings.enterToken': 'Enter your Wildberries API token',
    'settings.connect': 'Connect Account',
    'settings.connecting': 'Connecting...',
    'settings.connectedAccounts': 'Connected Accounts',
    'settings.disconnect': 'Disconnect',
    'settings.connected': 'Connected',
    'settings.sync': 'Sync',
    'settings.costPrice': 'Cost Price Data',
    'settings.costPriceDescription': 'Upload a CSV file with the cost price for each of your products',
    'settings.uploadCsv': 'Upload CSV file',
    'settings.csvFormat': 'File must be in CSV format with columns: SKU, CostPrice',
    'settings.fileSelected': 'File selected',
    'settings.uploading': 'Uploading...',
    'settings.uploadFile': 'Upload File',
    
    // Common
    'common.success': 'Success',
    'common.error': 'Error',
    'common.save': 'Save',
    'common.cancel': 'Cancel',
    'common.delete': 'Delete',
    'common.edit': 'Edit',
    'common.loading': 'Loading...',
    'common.logout': 'Logout',
    'common.user': 'User',
    'common.admin': 'Admin',
    'common.language': 'Language',
    'common.russian': 'Русский',
    'common.english': 'English',
    'common.comingSoon': 'Soon',
    
    // Aggregation
    'aggregation.day': 'Day',
    'aggregation.week': 'Week',
    'aggregation.month': 'Month',
  },
}

export function LanguageProvider({ children }: { children: React.ReactNode }) {
  const [language, setLanguageState] = useState<Language>('ru')

  useEffect(() => {
    // Проверяем, что мы на клиенте
    if (typeof window === 'undefined') return
    
    const saved = localStorage.getItem('language') as Language
    if (saved && (saved === 'ru' || saved === 'en')) {
      setLanguageState(saved)
    }
  }, [])

  const setLanguage = (lang: Language) => {
    setLanguageState(lang)
    if (typeof window !== 'undefined') {
      localStorage.setItem('language', lang)
    }
  }

  const t = (key: string): string => {
    return translations[language][key] || key
  }

  return (
    <LanguageContext.Provider value={{ language, setLanguage, t }}>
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

