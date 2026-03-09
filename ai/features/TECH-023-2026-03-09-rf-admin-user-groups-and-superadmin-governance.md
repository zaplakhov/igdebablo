# Feature: TECH-023 RF: Группы пользователей в /admin и право изменения только у главного администратора

**Status:** DONE | **Priority:** P1 | **Date:** 2026-03-09

## Goal
- Дать главному администратору возможность менять группу пользователя из `/admin`, чтобы система больше не опиралась только на бинарный `is_admin` и поддерживала группы `admin`, `moderator`, `subscription`, `free`.

## Context
- Policy source для ID: backlog pattern (`ai/backlog.md`) + TECH-only профиль с subtype marker в Title/slug.
- Пользователь явно просит добавить в `/admin` управление группой пользователя и ограничить это действие главным администратором.
- Текущее состояние проекта использует только `User.is_admin` и не хранит отдельную группу или уровень полномочий (`backend/app/models/user.py`).
- `/admin` уже стал control center в `TECH-022`, но эта спецификация сознательно оставляла вне scope изменение модели ролей beyond `is_admin`.
- Во frontend таблица пользователей и действия собраны в `src/components/admin/admin-users-workspace.tsx`; сейчас там нет колонки группы, селектора роли или server-side mutation для изменения группы.
- В backend admin API (`backend/app/api/users.py`, `backend/app/services/admin_service.py`) поддерживает CRUD, блокировку и смену пароля, но не умеет менять группу пользователя и не различает главного администратора, администратора и модератора.
- В проекте уже есть отдельная подсистема подписок (`backend/app/models/subscription.py`, `backend/app/services/subscription_service.py`) с тарифами `free/basic/pro`, поэтому группа `subscription` должна быть согласована с этой моделью и не ломать существующие проверки доступа.

## Non-Goals
- Полный RBAC-конструктор с произвольными permission matrices и настройкой прав по кнопкам.
- Переработка всей коммерческой логики подписок, платежей и биллинга beyond минимального согласования группы `subscription` с текущей моделью тарифов.
- Массовое изменение групп, bulk operations и аудит-лог всех административных действий в V1.
- Замена всего текущего auth payload или полное удаление `is_admin` без переходного compatibility-layer.

## Scope

**In scope:**
- [x] Ввести явную серверную модель группы пользователя вместо опоры только на `is_admin`.
- [x] Ввести отдельный guard для главного администратора, который один может изменять группу других пользователей.
- [x] Добавить в `/admin` отображение текущей группы пользователя и action для ее смены.
- [x] Зафиксировать минимальную матрицу групп: `admin`, `moderator`, `subscription`, `free`.
- [x] Согласовать группы `free/subscription` с текущей моделью подписки так, чтобы смена группы имела прикладной эффект и не создавала silent drift.
- [x] Сохранить обратную совместимость текущих admin-checks на переходный период через вычисляемые/совместимые поля API.
- [x] Добавить миграцию существующих пользователей и защиту от потери последнего главного администратора.

**Out of scope:**
- [ ] Делегирование права изменения групп обычным администраторам или модераторам.
- [ ] Тонкая настройка прав модератора на уровне отдельных сущностей beyond согласованного V1 capability set.
- [ ] UI для управления точным paid plan (`basic` vs `pro`) в админской таблице пользователей.
- [ ] Автоматический журнал аудита, уведомления о смене группы и e-mail workflows.

## Research
- Internal scan:
  - `src/components/admin/admin-users-workspace.tsx` показывает только `is_active`, `is_admin` и CRUD actions; для групп нет ни UI, ни API-клиента.
  - `src/app/(app)/admin/page.tsx` пускает в `/admin` только по `me.is_admin`, что отражает текущую двухсостоянийную модель доступа.
  - `backend/app/models/user.py` хранит `is_admin`, `is_active`, `onboarding_completed`, но не хранит группу пользователя и не различает superadmin.
  - `backend/app/api/dependencies.py` использует один guard `get_current_admin_user`, привязанный к `is_admin`.
  - `backend/app/api/users.py` и `backend/app/services/admin_service.py` не содержат endpoint/service-метода для изменения группы пользователя.
  - `backend/app/models/subscription.py` и `backend/app/services/subscription_service.py` уже различают `free/basic/pro`, значит группа `subscription` не должна жить полностью отдельно от billing-access состояния.
  - `TECH-022` уже сделал `/admin` operational control center, но прямо исключил изменение модели ролей из scope; текущий запрос является осознанным follow-up расширением.
- Key takeaways:
  - Нужна новая доменная ось доступа: текущего `is_admin` недостаточно и для UI, и для backend guard-логики.
  - Для безопасности право изменения группы должно быть отделено от обычного admin access, иначе любой администратор сможет перераздавать полномочия.
  - Самый безопасный путь внедрения V1: добавить явные поля `user_group` + `is_superadmin`/эквивалентный guard, а `is_admin` оставить как compatibility-поле, вычисляемое из новых групп на переходный период.
  - Группу `subscription` нельзя оставить purely cosmetic: она должна быть связана с текущим subscription access, иначе `/admin` будет вводить в заблуждение.

## Problem Statement
- Сейчас админ-панель умеет создавать, блокировать, удалять пользователей и менять пароль, но не умеет назначать им группы и управлять уровнем доступа.
- Любое повышение или отзыв прав требует прямых изменений в базе/скриптах, потому что доменная модель знает только `is_admin`.
- Из-за отсутствия группы `moderator` и явного главного администратора невозможно безопасно делегировать операционную работу без риска выдать полный контроль всем администраторам.
- Группы `subscription` и `free` также не представлены в админском UX как единый управляемый статус, хотя бизнес-логика подписок уже существует отдельно.

## Current State
- Пользовательская модель использует бинарный флаг `is_admin`; все staff-полномочия сводятся к нему.
- Доступ к `/admin` и backend admin routes завязан на `is_admin`.
- Admin workspace показывает только активность, admin-бейдж и onboarding state, без понятия группы пользователя.
- Subscription access хранится отдельно и не интегрирован в admin user-management как единый coarse-grained group label.

## Proposed Approach
- Ввести новый канонический атрибут `user_group` со значениями `admin`, `moderator`, `subscription`, `free`.
- Ввести отдельный признак главного администратора (`is_superadmin` или эквивалентный server-side guard), который не является обычной редактируемой группой и используется только для authorization на change-group action.
- Оставить `is_admin` в API как compatibility-поле на переходный период, вычисляя его из новых полномочий staff-level access, чтобы не ломать существующие страницы до полной миграции call sites.
- Добавить новый admin-only endpoint для смены группы пользователя; endpoint должен:
  - принимать только одно значение из канонического enum;
  - разрешаться только главному администратору;
  - запрещать self-demotion/suicide-операции, которые могут лишить систему последнего superadmin;
  - синхронизировать coarse-grained group `free/subscription` с текущей subscription-моделью без слома существующего access-check.
- В `/admin` расширить users workspace:
  - добавить колонку/бейдж группы;
  - добавить action `Change group` с селектором допустимых групп;
  - показывать action только для current user, у которого есть capability главного администратора;
  - сделать явные disabled/error states для запрещенных изменений.
- Для migration path:
  - все существующие `is_admin=true` переводятся в `user_group=admin`;
  - один bootstrap-аккаунт получает признак главного администратора;
  - `is_admin=false` пользователи получают `subscription` или `free` по согласованному правилу на основе текущей active subscription.

## User Flow
- Главный администратор открывает `/admin`, видит у каждого пользователя текущую группу и action для изменения группы.
- Он открывает диалог смены группы, выбирает одну из четырех групп и подтверждает изменение.
- UI показывает новую группу сразу после успешного ответа API и обновляет summary/filters без перезагрузки страницы.
- Обычный администратор или модератор могут видеть группу пользователя, но не получают action для ее изменения.
- Если попытка затрагивает защищенный сценарий (например, последний superadmin или self-demotion), backend возвращает понятную ошибку, а UI показывает destructive toast без silent failure.

## UX Notes
- Группа должна быть видна и в desktop-table, и в mobile-card layout, чтобы статус доступа не терялся на маленьком экране.
- Цветовая и текстовая семантика групп должна быть устойчивой: `admin` и `moderator` как staff-группы, `subscription` и `free` как access/commercial-группы.
- Диалог смены группы должен явно объяснять, что действие доступно только главному администратору.
- Если текущий оператор не может менять группы, UI не должен показывать нерабочие control elements.

## Alternatives Considered
- Оставить `is_admin` и добавить только кнопку "выдать/отозвать admin".
  - Не выбрано: не покрывает требуемые группы `moderator/subscription/free` и не решает запрос пользователя по смене группы.
- Сделать `superadmin` одной из редактируемых групп в общем селекторе.
  - Не выбрано: слишком легко случайно потерять единственного главного администратора; системный guard лучше держать отдельным capability.
- Хранить `subscription/free` только как вычисляемое значение из billing-таблицы без возможности админского изменения.
  - Не выбрано: противоречит запросу на ручное изменение группы из `/admin` и не дает управляемого coarse-grained access state.
- Полностью удалить `is_admin` и сразу переписать все call sites на новый enum.
  - Не выбрано: для V1 это повышает риск регрессий; лучше оставить compatibility-layer и затем убрать legacy поле отдельной задачей.

## Risks and Mitigations
- Риск: расхождение между `user_group` и реальной подпиской сломает доступы.
  - Митигация: явно описать правило синхронизации `free/subscription` с subscription service и покрыть его контрактными тестами.
- Риск: можно случайно лишить проект последнего главного администратора.
  - Митигация: backend guard должен запрещать self-demotion и понижение последнего superadmin.
- Риск: существующие страницы и guards завязаны на `is_admin`, поэтому прямой отказ от поля вызовет регрессии.
  - Митигация: сохранить `is_admin` как вычисляемый compatibility-флаг до отдельного cleanup wave.
- Риск: смысл группы `moderator` останется неясным.
  - Митигация: зафиксировать минимальный capability set в коде и UI-copy V1, даже если он ограничен просмотром admin control center и безопасными операциями.

## Allowed Files
1. `src/app/(app)/admin/page.tsx` — адаптировать page data flow под новые group actions и обновление списка.
2. `src/components/admin/admin-users-workspace.tsx` — показать группу пользователя и диалог смены группы.
3. `src/lib/api.ts` — добавить typed client для change-group endpoint и новые user fields.
4. `src/types/api-contract.ts` — расширить frontend user contract полями группы и capability.
5. `src/contexts/LanguageContext.tsx` — добавить RU/EN тексты для групп, диалога и ошибок.
6. `backend/app/models/user.py` — добавить каноническое поле группы и признак главного администратора.
7. `backend/alembic/versions/<new_revision>_add_user_group_and_superadmin.py` — миграция схемы и bootstrap существующих пользователей.
8. `backend/app/schemas/auth.py` — расширить auth response новыми полями при сохранении compatibility.
9. `backend/app/schemas/user.py` — расширить user/admin schemas для group management.
10. `backend/app/api/dependencies.py` — выделить новые guards для staff access и superadmin-only mutation.
11. `backend/app/api/users.py` — добавить endpoint смены группы пользователя.
12. `backend/app/services/auth_service.py` — задать корректные значения группы при регистрации.
13. `backend/app/services/admin_service.py` — реализовать логику смены группы и защитные ограничения.
14. `backend/app/services/subscription_service.py` — синхронизировать coarse-grained group `free/subscription` с существующей subscription-моделью.
15. `backend/app/services/admin_dashboard_service.py` — скорректировать staff/admin counters под новую модель групп.
16. `backend/tests/integration/test_admin_user_groups.py` — интеграционные сценарии смены группы и guard-ограничений.
17. `backend/app/api/tests/test_user_group_contract.py` — контрактные тесты enum/group endpoint и authorization.

Autopilot bookkeeping (allowed):
- `ai/backlog.md`
- `ai/features/TECH-023-2026-03-09-rf-admin-user-groups-and-superadmin-governance.md`
- `ai/diary/autopilot-progress.md` (optional)

## Detailed Implementation Plan
1. Зафиксировать новую доменную модель доступа в `backend/app/models/user.py` и миграции: добавить `user_group`, `is_superadmin`, выполнить backfill существующих пользователей и сохранить безопасное начальное состояние. Задействованные файлы: `backend/app/models/user.py`, `backend/alembic/versions/<new_revision>_add_user_group_and_superadmin.py`.
2. Расширить backend schemas и auth payload новыми полями, сохранив compatibility-поле `is_admin` для текущих call sites. Задействованные файлы: `backend/app/schemas/auth.py`, `backend/app/schemas/user.py`.
3. Реализовать guards уровня staff и superadmin в `backend/app/api/dependencies.py`, чтобы чтение admin workspace и изменение групп имели разные пороги доступа. Задействованный файл: `backend/app/api/dependencies.py`.
4. Добавить в `backend/app/services/admin_service.py` и `backend/app/api/users.py` endpoint/метод смены группы пользователя с валидацией enum, запретом self-demotion и защитой последнего superadmin. Задействованные файлы: `backend/app/services/admin_service.py`, `backend/app/api/users.py`.
5. Согласовать группы `free/subscription` с subscription subsystem: при смене группы корректно поддерживать coarse-grained access state, не ломая текущие проверки доступа и active subscription behavior. Задействованный файл: `backend/app/services/subscription_service.py`.
6. Обновить frontend user contract и API client, затем встроить в `src/components/admin/admin-users-workspace.tsx` отображение группы, диалог `Change group` и refresh state после mutation. Задействованные файлы: `src/lib/api.ts`, `src/types/api-contract.ts`, `src/components/admin/admin-users-workspace.tsx`, `src/app/(app)/admin/page.tsx`.
7. Добавить тексты интерфейса и ошибок для всех групп и guard-сообщений. Задействованный файл: `src/contexts/LanguageContext.tsx`.
8. Синхронизировать admin dashboard counters с новой моделью staff/admin групп и зафиксировать поведение тестами. Задействованные файлы: `backend/app/services/admin_dashboard_service.py`, `backend/tests/integration/test_admin_user_groups.py`, `backend/app/api/tests/test_user_group_contract.py`.

## Acceptance Criteria
- [x] В `/admin` у каждого пользователя видна его группа: `admin`, `moderator`, `subscription` или `free`.
- [x] Главный администратор может изменить группу пользователя из `/admin` без ручного вмешательства в базу или скрипты.
- [x] Обычный администратор и модератор не могут вызвать успешную смену группы ни через UI, ни через API.
- [x] Backend защищает систему от self-demotion и от потери последнего главного администратора.
- [x] Legacy-поведение, завязанное на `is_admin`, не ломается в рамках V1 благодаря compatibility-layer.
- [x] Группа `subscription` и `free` имеет согласованное прикладное поведение относительно существующей subscription-модели и не создает silent drift.

## Verification
- [x] `npm run typecheck`
- [x] `npm run lint`
- [x] `pytest backend/tests/integration/test_admin_user_groups.py backend/app/api/tests/test_user_group_contract.py`

## Execution Notes
- V1 может оставить точные paid tiers `basic/pro` вне admin UI, но при этом должен явно задокументировать, как coarse-grained группа `subscription` синхронизируется с текущим plan/status.
- Если проекту нужен детерминированный bootstrap главного администратора, допускается migration rule: использовать явно заданный bootstrap email; при отсутствии — безопасный fallback, описанный в migration note.
- После внедрения имеет смысл отдельной follow-up задачей убрать legacy `is_admin` из call sites и заменить его на более точные capability checks.

## Autopilot Log
- Реализация выполнена вручную в текущем repo worktree, потому что `/pa-autopilot TECH-023` был заблокирован на `phase_0_subagent_dispatch_guard` из-за отсутствующего/невалидного `workdir` для сабагентов.
- Добавлены `user_group` и `is_superadmin`, новый superadmin-only endpoint смены группы, compatibility-layer для `is_admin`, синхронизация `free/subscription` с subscription subsystem и UI-управление группами в `/admin`.
- Добавлены и пройдены backend тесты на contract/integration; `npm run lint` после правки `eslint.config.mjs` проходит без захвата `.worktrees`.

## Drift Log

**Checked:** 2026-03-09 00:00 UTC  
**Result:** no_drift

### Changes Detected

    | File | Change Type | Action Taken |
    |------|-------------|--------------|
    | — | — | — |

### References Updated

- —
