# Bug: TECH-016 BUG Страница регистрации по умолчанию открывается на английском

**Status:** DONE | **Priority:** P2 | **Date:** 2026-03-08

## Goal
- Сделать страницу `/register` русскоязычной по умолчанию и синхронизировать ее с существующей i18n-моделью приложения.

## Context
- Policy source для ID: backlog pattern (`ai/backlog.md`) + TECH-only профиль с subtype marker в Title/slug.
- Точный симптом воспроизведен локально на `http://127.0.0.1:9002/register`.
- Snapshot страницы показывает англоязычный UI на первом экране: `Create Account`, `Enter your details to create a new account`, `Password`, `Confirm Password`, `Register`, `Already have an account?`, `Sign In`.
- В проекте уже существует `LanguageProvider` с дефолтным состоянием `language = 'ru'` и хранением выбора в `localStorage`.
- Страница регистрации рендерит тексты напрямую и не использует `useLanguage()`/`t()`.

## Symptom
- Неавторизованный пользователь открывает `/register` и видит английский интерфейс вместо русского.
- Это расходится с ожиданием для продукта, где русский выбран как базовый язык интерфейса.

## Reproduction Steps
1. Открыть `http://127.0.0.1:9002/register` в локальном окружении.
2. Не менять язык приложения вручную.
3. Expected: заголовок, описание, поля и CTA регистрации отображаются на русском.
4. Actual: страница показывает `Create Account`, `Enter your details to create a new account`, `Register`, `Sign In`.

## Root Cause (5 Whys Result)
- Why 1: Почему страница регистрации на английском? → Потому что UI-строки на странице заданы hardcoded значениями на английском.
- Why 2: Почему они не переключаются на русский по умолчанию? → Потому что компонент не читает текущее значение языка из `LanguageContext`.
- Why 3: Почему контекст не влияет на `/register`? → Потому что `RegisterPage` не использует `useLanguage()` и не вызывает `t()` для текстов формы.
- Why 4: Почему это не компенсируется глобальным default `ru`? → Потому что default language влияет только на компоненты, которые реально читают переводы через общий i18n-слой.
- Why 5: Почему возник разрыв? → Потому что публичная auth-страница была сверстана отдельно от уже существующего паттерна локализации внутренних экранов.

Итоговая первопричина: страница `src/app/register/page.tsx` обходит существующий `LanguageProvider` и содержит hardcoded английские строки, поэтому дефолтный русский язык приложения не применяется.

## Non-Goals
- Полный рефакторинг всей i18n-системы приложения.
- Переход на route-based locale или внешнюю i18n-библиотеку.
- Массовая локализация других auth- или marketing-страниц вне `/register`.

## Fix Approach
- Перевести текстовый контент страницы регистрации на использование `useLanguage()` и ключей переводов.
- Добавить недостающие translation keys в `src/contexts/LanguageContext.tsx` для заголовка, описания, полей, CTA и ссылки входа.
- Сохранить текущее поведение для `localStorage`-переключения языка: русский остается базовым fallback, английский продолжает работать при явном выборе пользователя.

## Impact Tree Analysis

### Step 1: UP — кто использует
- `src/app/layout.tsx` подключает `LanguageProvider` глобально, значит `/register` уже находится внутри нужного provider tree.

### Step 2: DOWN — от чего зависит
- `src/app/register/page.tsx` зависит от `Button`, `Card`, `Input`, `Label`, `api.auth.register`, `useToast`.
- Для локализации страница должна зависеть от `src/contexts/LanguageContext.tsx`.

### Step 3: BY TERM — project grep
- `useLanguage` используется на внутренних страницах: dashboard, settings, admin, app layout.
- `src/app/register/page.tsx` не содержит `useLanguage` и содержит англоязычные literals.
- `src/contexts/LanguageContext.tsx` уже задает default `ru` и поддерживает `localStorage.getItem('language')`.

### Verification
- Все точки изменения включены в `## Allowed Files`.
- После фикса `/register` использует общий i18n-паттерн, а не отдельные hardcoded строки.

## Research
- Internal scan:
  - `src/app/register/page.tsx` — подтвержден набор hardcoded английских строк в UI формы регистрации.
  - `src/contexts/LanguageContext.tsx` — подтвержден дефолтный язык `ru`, наличие `t()` и сохранение языка в `localStorage`.
  - `src/app/layout.tsx` — подтверждено, что `LanguageProvider` уже оборачивает все приложение, включая `/register`.
  - Browser snapshot `http://127.0.0.1:9002/register` — подтвержден фактический англоязычный рендер страницы.
- External sources:
  - https://nextjs.org/docs/app/guides/internationalization — рекомендации Next.js по согласованной локализации в App Router.
  - https://react.dev/reference/react/useContext — базовый паттерн чтения контекста в клиентских компонентах.
  - Scout research (2026-03-08) — подтвердил типовой anti-pattern: auth-страницы с hardcoded текстом обходят context/localStorage-based i18n и не наследуют default locale.

## Allowed Files
1. `src/app/register/page.tsx` — перевести UI-строки страницы регистрации на `useLanguage()` и translation keys.
2. `src/contexts/LanguageContext.tsx` — добавить ключи переводов для страницы регистрации.

Autopilot bookkeeping (allowed):
- `ai/backlog.md`
- `ai/features/TECH-016-2026-03-08-bug-register-page-default-language-russian.md`
- `ai/diary/autopilot-progress.md` (optional)

## Detailed Implementation Plan

### Task 1: Подключить i18n к странице регистрации
**Type:** code
**Files:**
- modify: `src/app/register/page.tsx`
**Acceptance:**
- Заголовок, описание, подписи полей, кнопка и ссылка входа берутся через `t()`.
- При дефолтном состоянии приложения `/register` открывается на русском.

### Task 2: Добавить ключи переводов для auth registration flow
**Type:** code
**Files:**
- modify: `src/contexts/LanguageContext.tsx`
**Acceptance:**
- Для русской и английской локали есть полный набор ключей страницы регистрации.
- Переключение языка не ломает существующие страницы.

### Execution Order
1 → 2

## Definition of Done
- [x] `/register` по умолчанию показывает русский текст в локальном окружении.
- [x] При `localStorage.language = 'en'` страница продолжает корректно показывать английские строки.
- [x] На странице не осталось hardcoded английских строк для основного registration UI.
- [x] Backlog/spec синхронизированы и отражают выполненную реализацию.

## Autopilot Log
- 2026-03-08: Реализация выполнена напрямую в рабочем дереве без запуска `/pa-autopilot`.
- Обновлены `src/app/register/page.tsx` и `src/contexts/LanguageContext.tsx`, после чего успешно пройдены `npm run typecheck` и `npm run lint`.
