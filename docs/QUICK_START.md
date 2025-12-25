# Быстрый старт

> **Важно:** Для подробной инструкции по запуску и проверке всех сервисов см. [SETUP.md](SETUP.md)

## Запуск за 3 шага

### 1. Запуск бэкенда (Docker)

```bash
docker-compose up -d
```

### 2. Проверка бэкенда

```bash
curl http://localhost:8000/health
# Должен вернуть: {"status":"healthy"}
```

### 3. Запуск фронтенда

```bash
npm install
npm run dev
```

## Проверка

- ✅ Backend API: http://localhost:8000/docs
- ✅ Frontend: http://localhost:9002
- ✅ Health Check: http://localhost:8000/health

## Первый вход

1. Откройте http://localhost:9002
2. Нажмите "Register" для создания аккаунта
3. Войдите с созданными учетными данными
4. Перейдите в **Settings** и подключите аккаунт Wildberries

## Подробная инструкция

См. [SETUP.md](SETUP.md) для:
- Детальных инструкций по запуску
- Проверки работоспособности всех сервисов
- Решения проблем
- Локального запуска без Docker
