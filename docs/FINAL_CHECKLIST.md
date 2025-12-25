# Чеклист готовности к развертыванию

## ✅ Подготовка

- [x] Docker и Docker Compose установлены
- [x] Файл `.env` создан и настроен
- [x] WB API токен получен (если тестируете)

## ✅ Запуск

- [ ] Запущены все сервисы: `docker-compose up -d`
- [ ] Все контейнеры в статусе "Up": `docker-compose ps`
- [ ] Нет ошибок в логах: `docker-compose logs`

## ✅ Проверка Backend

- [ ] API доступен: http://localhost:8000
- [ ] Health check работает: http://localhost:8000/health
- [ ] Swagger UI открывается: http://localhost:8000/docs
- [ ] Миграции применены: `docker-compose exec backend alembic current`

## ✅ Тестирование с WB токеном

- [ ] Пользователь зарегистрирован
- [ ] Получен JWT токен
- [ ] WB аккаунт подключен
- [ ] Синхронизация данных прошла успешно
- [ ] Данные о продажах получены
- [ ] Unit economics рассчитаны

## ✅ База данных

- [ ] PostgreSQL запущен
- [ ] Таблицы созданы: `docker-compose exec postgres psql -U postgres -d igdebablo -c "\dt"`
- [ ] Миграции применены
- [ ] Данные сохраняются

## ✅ Готовность к production

- [ ] Сильные пароли установлены
- [ ] JWT_SECRET изменен на случайный
- [ ] CORS настроен правильно
- [ ] Логирование работает
- [ ] Резервное копирование настроено (опционально)

## 🚀 Следующие шаги

1. Протестируйте все endpoints через Swagger UI
2. Загрузите себестоимость товаров
3. Синхронизируйте данные за нужный период
4. Проверьте расчеты unit economics
5. Настройте уведомления (если используете Telegram)

## 📚 Документация

- [SETUP.md](SETUP.md) - инструкция по запуску и проверке
- [QUICK_START.md](QUICK_START.md) - быстрый старт
- [DOCKER.md](DOCKER.md) - работа с Docker
- [TESTING_WB.md](TESTING_WB.md) - тестирование с WB
- [deployment.md](deployment.md) - развертывание на VPS

