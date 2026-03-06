# Управление API контрактами (OpenAPI Diff)

## 📋 Обзор

Управление API контрактами — это процесс контроля изменений в API через автоматическую проверку breaking changes. Это критически важно для:

- **Стабильности интеграций** — клиенты и фронтенд получают гарантии обратной совместимости
- **Документации как кода** — OpenAPI спецификация является SSOT (Single Source of Truth)
- **CI/CD защиты** — автоматическое обнаружение разрушающих изменений до слияния
- **Видимости изменений** — changelog показывает все изменения в API

OpenAPI Diff использует спецификацию OpenAPI 3.0/3.1 для сравнения двух версий API и обнаружения:
- Breaking changes — изменения, которые могут сломать существующих клиентов
- Non-breaking changes — безопасные изменения, добавляющие новый функционал

---

## 🔍 OpenAPI Diff в CI

### Как это работает

CI workflow `.github/workflows/ci-quality-gates.yml` автоматически запускает проверку OpenAPI diff в job `openapi-diff` при каждом pull request и push в main.

### Используемые GitHub Actions

- **Breaking changes:** `oasdiff/oasdiff-action/breaking@main` — проверка на разрушающие изменения
- **Changelog:** `oasdiff/oasdiff-action/changelog@main` — генерация списка изменений

### Логика работы CI job

```yaml
# 1. Проверка наличия спецификации
- name: Check if OpenAPI spec exists
  # Проверяет backend/openapi.json
  # Если файл не существует — job пропускается gracefully

# 2. Получение base branch
- name: Fetch base branch for comparison
  # Получает base branch для сравнения

# 3. Извлечение базовой спецификации
- name: Extract base OpenAPI spec
  # Получает openapi.json из base branch
  # Если в base branch нет спецификации — использует текущую

# 4. Проверка breaking changes
- name: Check for breaking changes
  # Запускает oasdiff breaking action
  # Продолжает даже при ошибке (continue-on-error: true)

# 5. Генерация changelog
- name: Generate changelog for review
  # Генерирует changelog только если нет breaking changes

# 6. Добавление результатов в GitHub Summary
- name: Add results to GitHub summary
  # Добавляет отчет в GitHub Actions Summary

# 7. Падение при breaking changes
- name: Fail on breaking changes
  # Падает с exit 1 только при обнаружении breaking changes
```

### Graceful Handling

Job `openapi-diff` пропускается если:
- Файл `backend/openapi.json` не существует
- Job завершается с exit 0 (не блокирует PR)

### Fail Policy

Job падает (fail) если:
- Обнаружены breaking changes в API
- Job завершается с exit 1 (блокирует слияние)

### Интерпретация результатов

**Успех (✅):**
```
## OpenAPI Diff Report

### Breaking Changes
✅ No breaking changes detected

### API Changelog
<pre>
Endpoints added:
  - POST /api/v1/operations
Endpoints modified:
  - GET /api/v1/users/{id} (added description)
</pre>
```

**Ошибка (❌):**
```
## OpenAPI Diff Report

### Breaking Changes
❌ Breaking changes detected
Check the error annotations above for details
```

---

## 💻 Локальная разработка

### Установка oasdiff

> **Важно:** oasdiff — это Go/CLI инструмент, а не Python-пакет. НЕ используйте `pip install oasdiff` — это приведет к ошибке `No matching distribution found for oasdiff`.

```bash
# macOS (через Homebrew)
brew install oasdiff

# Linux (скачивание бинарника с GitHub releases)
curl -L https://github.com/oasdiff/oasdiff/releases/latest/download/oasdiff-linux-amd64 -o oasdiff
chmod +x oasdiff
sudo mv oasdiff /usr/local/bin/

# macOS (через curl с GitHub releases)
curl -L https://github.com/oasdiff/oasdiff/releases/latest/download/oasdiff-darwin-amd64 -o oasdiff
chmod +x oasdiff
sudo mv oasdiff /usr/local/bin/
```

### Запуск diff локально

#### Сравнение двух файлов

```bash
# Проверка breaking changes
oasdiff breaking base-openapi.json new-openapi.json

# Проверка всех изменений
oasdiff diff base-openapi.json new-openapi.json

# Генерация changelog
oasdiff changelog base-openapi.json new-openapi.json
```

#### Сравнение с текущей версией проекта

```bash
# Получить openapi.json из main branch
git show main:backend/openapi.json > /tmp/openapi.main.json

# Сравнить с локальной версией
oasdiff breaking /tmp/openapi.main.json backend/openapi.json
```

#### Полная проверка ( breaking + changelog )

```bash
# Скрипт для локальной проверки
#!/bin/bash

BASE_FILE="/tmp/openapi.base.json"
NEW_FILE="backend/openapi.json"

# Получить base спецификацию
git show origin/main:backend/openapi.json > $BASE_FILE 2>/dev/null || {
    echo "❌ Не удалось получить openapi.json из main branch"
    exit 1
}

# Проверка breaking changes
echo "🔍 Проверка breaking changes..."
oasdiff breaking $BASE_FILE $NEW_FILE

if [ $? -ne 0 ]; then
    echo "❌ Обнаружены breaking changes!"
    exit 1
fi

echo "✅ Breaking changes не обнаружены"

# Генерация changelog
echo ""
echo "📋 Changelog изменений:"
oasdiff changelog $BASE_FILE $NEW_FILE
```

### Интеграция с pre-commit hooks

```bash
# Создать .git/hooks/pre-commit
cat > .git/hooks/pre-commit << 'EOF'
#!/bin/bash
# Проверка OpenAPI diff при коммите

if [ -f "backend/openapi.json" ]; then
    # Получить последнюю версию из git
    git show HEAD:backend/openapi.json > /tmp/openapi.last.json 2>/dev/null || true

    # Если есть предыдущая версия, сравнить
    if [ -f "/tmp/openapi.last.json" ]; then
        echo "🔍 Проверка OpenAPI diff..."

        oasdiff breaking /tmp/openapi.last.json backend/openapi.json
        if [ $? -ne 0 ]; then
            echo "❌ Обнаружены breaking changes в API!"
            echo "Запустите 'npm run api:diff' для детального анализа"
            exit 1
        fi

        echo "✅ OpenAPI diff прошел успешно"
    fi
fi

exit 0
EOF

chmod +x .git/hooks/pre-commit
```

---

## ✅ Best Practices

### 1. Обновление OpenAPI спецификации

**Правило:** Любое изменение в API должно быть отражено в `backend/openapi.json`

```bash
# После изменения API endpoints
# 1. Обновить FastAPI роуты
# 2. Регенерировать OpenAPI spec
# 3. Проверить diff

cd backend
python -c "
from app.main import app
import json

spec = app.openapi()
with open('openapi.json', 'w') as f:
    json.dump(spec, f, indent=2, ensure_ascii=False)
"

# 4. Проверить изменения
cd ..
oasdiff breaking $(git show HEAD:backend/openapi.json) backend/openapi.json
```

### 2. Обработка breaking changes

**Неправильно:**
```yaml
# ❌ Удаление endpoint без deprecation
paths:
  /api/v1/legacy:
    delete: {}  # Удаление без предупреждения
```

**Правильно:**
```yaml
# ✅ Шаг 1: Добавить deprecation
paths:
  /api/v1/legacy:
    get:
      deprecated: true
      description: "Deprecated. Use /api/v2/legacy instead"

# ✅ Шаг 2: Добавить новый endpoint
paths:
  /api/v2/legacy:
    get:
      description: "New improved endpoint"

# ✅ Шаг 3: Подождать релиза клиентов
# ✅ Шаг 4: Удалить legacy endpoint в следующем major version
```

### 3. Версионирование API

```python
# ✅ Используйте path versioning
from fastapi import APIRouter

router_v1 = APIRouter(prefix="/api/v1")
router_v2 = APIRouter(prefix="/api/v2")

@router_v1.get("/operations")
async def get_operations_v1():
    # Legacy version
    pass

@router_v2.get("/operations")
async def get_operations_v2():
    # New version with breaking changes
    pass
```

### 4. Документация изменений

```yaml
# ✅ Добавляйте описание изменений в description
paths:
  /api/v1/operations:
    get:
      summary: "Получить список операций"
      description: |
        Возвращает список финансовых операций.
        Изменения v1.1:
        - Добавлено поле `operation_type`
        - Обязательный параметр `date_from`
      parameters:
        - name: date_from
          in: query
          required: true
          schema:
            type: string
            format: date
```

### 5. Тестирование breaking changes

```bash
# Перед слиянием проверяйте diff
git checkout -b feature/new-endpoint
# ... вносятся изменения ...

# Проверка breaking changes
oasdiff breaking origin/main backend/openapi.json

# Если есть breaking changes:
# 1. Добавьте deprecation
# 2. Создайте новый endpoint
# 3. Обновите changelog
# 4. Создайте issue для удаления legacy
```

### 6. CI/CD защита

```yaml
# ✅ GitHub Actions уже настроен для защиты
# Job openapi-diff будет падать на breaking changes

# Дополнительная защита в .github/workflows/ci-quality-gates.yml:
# - check-spec проверяет наличие openapi.json
# - breaking action проверяет breaking changes
# - changelog action генерирует отчет
# - fail step блокирует слияние
```

---

## 🔧 Troubleshooting

### Проблема: "No OpenAPI spec found at backend/openapi.json"

**Причина:** Файл `backend/openapi.json` не существует

**Решения:**

1. **Сгенерировать спецификацию из FastAPI:**
```bash
cd backend
python -c "
from app.main import app
import json

spec = app.openapi()
with open('openapi.json', 'w') as f:
    json.dump(spec, f, indent=2, ensure_ascii=False)
"
```

2. **Проверить структуру проекта:**
```bash
ls backend/
# Убедитесь, что файл находится в правильной директории
```

3. **Добавить файл в git:**
```bash
git add backend/openapi.json
git commit -m "docs: add OpenAPI specification"
```

---

### Проблема: "Breaking changes detected"

**Причина:** Обнаружены изменения, которые могут сломать существующих клиентов

**Решения:**

1. **Просмотреть детали изменений:**
```bash
oasdiff diff base-openapi.json new-openapi.json
```

2. **Проверить список breaking changes:**
```yaml
# Типичные breaking changes:
# - Удаление endpoint
# - Изменение URL path
# - Удаление обязательного параметра
# - Изменение типа обязательного поля
# - Изменение формата данных (string → int)
```

3. **Исправить по одному из сценариев:**

**Сценарий А: Добавить deprecation**
```yaml
paths:
  /api/v1/old-endpoint:
    get:
      deprecated: true  # Добавить флаг deprecation
```

**Сценарий Б: Создать новый endpoint**
```yaml
paths:
  /api/v2/new-endpoint:
    get:
      # Новый endpoint без breaking changes
```

**Сценарий В: Откатить изменения**
```bash
git checkout HEAD -- backend/openapi.json
```

---

### Проблема: "No base spec found, using current as base"

**Причина:** В base branch нет файла `backend/openapi.json`

**Решения:**

1. **Добавить спецификацию в main branch:**
```bash
git checkout main
cd backend
python -c "
from app.main import app
import json

spec = app.openapi()
with open('openapi.json', 'w') as f:
    json.dump(spec, f, indent=2, ensure_ascii=False)
"
git add backend/openapi.json
git commit -m "docs: add initial OpenAPI spec"
git push origin main
```

2. **Вернуться к feature branch и создать PR:**
```bash
git checkout feature-branch
git pull origin main
```

---

### Проблема: oasdiff command not found

**Причина:** oasdiff не установлен

**Решения:**

1. **macOS (через Homebrew):**
```bash
brew install oasdiff
```

2. **Linux/macOS (через GitHub releases):**
```bash
# Linux
curl -L https://github.com/oasdiff/oasdiff/releases/latest/download/oasdiff-linux-amd64 -o oasdiff
chmod +x oasdiff
sudo mv oasdiff /usr/local/bin/

# macOS
curl -L https://github.com/oasdiff/oasdiff/releases/latest/download/oasdiff-darwin-amd64 -o oasdiff
chmod +x oasdiff
sudo mv oasdiff /usr/local/bin/
```

3. **Проверить установку:**
```bash
oasdiff --version
```

---

### Проблема: CI job passes but should fail

**Причина:** Breaking changes не обнаружены из-за `continue-on-error: true`

**Решения:**

1. **Проверить лог CI:**
```yaml
# В .github/workflows/ci-quality-gates.yml
# Job openapi-diff использует continue-on-error: true
# Но отдельный шаг "Fail on breaking changes" падает при ошибке
```

2. **Убедиться, что fail step работает:**
```yaml
- name: Fail on breaking changes
  if: steps.check-spec.outputs.spec_exists == 'true' && steps.breaking.outcome == 'failure'
  run: |
    echo "::error::OpenAPI breaking changes detected. See the 'Check for breaking changes' step for details."
    exit 1
```

3. **Проверить annotations в GitHub UI:**
```
Откройте PR → Checks → OpenAPI Diff
Проверьте annotations для деталей breaking changes
```

---

### Проблема: False positive breaking changes

**Причина:** oasdiff может ошибочно классифицировать изменения как breaking

**Решения:**

1. **Проверить реальные изменения:**
```bash
oasdiff diff base-openapi.json new-openapi.json
```

2. **Проверить, является ли изменение реально breaking:**
```yaml
# ✅ НЕ breaking:
# - Добавление нового optional параметра
# - Добавление нового optional поля в response
# - Добавление нового endpoint
# - Добавление enum значения

# ❌ Breaking:
# - Удаление параметра
# - Смена типа данных
# - Смена обязательности параметра
```

3. **Если это false positive — игнорировать:**
```bash
# В GitHub Actions можно создать annotation с объяснением
# Но лучше исправить реальную проблему
```

---

### Проблема: OpenAPI spec is outdated

**Причина:** Спецификация не соответствует актуальному API

**Решения:**

1. **Перегенерировать спецификацию:**
```bash
cd backend
python -c "
from app.main import app
import json

spec = app.openapi()
with open('openapi.json', 'w') as f:
    json.dump(spec, f, indent=2, ensure_ascii=False)
"
```

2. **Проверить соответствие:**
```bash
# Сравнить с runtime spec
python -c "
from app.main import app
import json

runtime_spec = app.openapi()
with open('openapi.json', 'r') as f:
    file_spec = json.load(f)

if runtime_spec != file_spec:
    print('❌ Спецификация устарела!')
    exit(1)
else:
    print('✅ Спецификация актуальна')
"
```

3. **Добавить в CI проверку соответствия:**
```bash
# Добавить в .github/workflows/ci-quality-gates.yml
- name: Check OpenAPI spec freshness
  run: |
    cd backend
    python -c "
    from app.main import app
    import json

    runtime_spec = app.openapi()
    with open('openapi.json', 'r') as f:
        file_spec = json.load(f)

    if runtime_spec != file_spec:
        print('❌ OpenAPI spec is outdated. Run: python -c \"from app.main import app; import json; json.dump(app.openapi(), open(\"openapi.json\", \"w\"), indent=2, ensure_ascii=False)\"')
        exit(1)
    "
```

---

## 📚 Дополнительные ресурсы

- **Oasdiff Documentation:** https://github.com/oasdiff/oasdiff
- **OpenAPI Specification:** https://swagger.io/specification/
- **API Break Policy:** [API_BREAKING_CHANGES_POLICY.md](API_BREAKING_CHANGES_POLICY.md)
- **API Contract Policy:** [API_CONTRACT_POLICY.md](API_CONTRACT_POLICY.md)
