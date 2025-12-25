# Руководство по развертыванию

## Локальное тестирование с Docker

### Быстрый старт

1. **Подготовка:**
```bash
cp .env.docker.example .env
# Отредактируйте .env файл
```

2. **Запуск:**
```bash
docker-compose up -d
```

3. **Проверка:**
```bash
# Проверка статуса
docker-compose ps

# Просмотр логов
docker-compose logs -f backend
```

4. **Доступ:**
- Backend: http://localhost:8000
- API Docs: http://localhost:8000/docs

### Тестирование с реальным WB токеном

См. подробную инструкцию: [TESTING_WB.md](TESTING_WB.md)

**Краткая версия:**

1. Получите токен в https://seller.wildberries.ru/
2. Откройте http://localhost:8000/docs
3. Зарегистрируйтесь и войдите
4. Подключите аккаунт WB через `POST /api/wb/accounts`
5. Синхронизируйте данные через `POST /api/wb/sync`

## Развертывание на VPS Ubuntu

### Предварительные требования

- Ubuntu 20.04+ или 22.04+
- Docker и Docker Compose установлены
- Домен (опционально, для SSL)

### Установка Docker

```bash
# Обновление системы
sudo apt update && sudo apt upgrade -y

# Установка Docker
curl -fsSL https://get.docker.com -o get-docker.sh
sudo sh get-docker.sh

# Установка Docker Compose
sudo apt install docker-compose-plugin -y

# Добавление пользователя в группу docker
sudo usermod -aG docker $USER
newgrp docker

# Проверка установки
docker --version
docker compose version
```

### Развертывание приложения

1. **Клонирование проекта:**
```bash
git clone <your-repo-url> igdebablo
cd igdebablo
```

2. **Настройка переменных окружения:**
```bash
cp .env.docker.example .env
nano .env
```

**Важно настроить:**
- `POSTGRES_PASSWORD` - надежный пароль
- `JWT_SECRET` - случайная строка (можно сгенерировать: `openssl rand -hex 32`)
- `CORS_ORIGINS` - ваш домен
- `TELEGRAM_BOT_TOKEN` - если используете Telegram

3. **Запуск:**
```bash
docker compose up -d
```

4. **Проверка:**
```bash
docker compose ps
docker compose logs -f
```

### Настройка Nginx (Reverse Proxy)

1. **Установка Nginx:**
```bash
sudo apt install nginx -y
```

2. **Создание конфигурации:**
```bash
sudo nano /etc/nginx/sites-available/igdebablo
```

3. **Конфигурация Nginx:**
```nginx
server {
    listen 80;
    server_name your-domain.com;

    # Backend API
    location /api {
        proxy_pass http://localhost:8000;
        proxy_http_version 1.1;
        proxy_set_header Upgrade $http_upgrade;
        proxy_set_header Connection 'upgrade';
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
        proxy_cache_bypass $http_upgrade;
    }

    # Frontend
    location / {
        proxy_pass http://localhost:9002;
        proxy_http_version 1.1;
        proxy_set_header Upgrade $http_upgrade;
        proxy_set_header Connection 'upgrade';
        proxy_set_header Host $host;
        proxy_cache_bypass $http_upgrade;
    }
}
```

4. **Активация:**
```bash
sudo ln -s /etc/nginx/sites-available/igdebablo /etc/nginx/sites-enabled/
sudo nginx -t
sudo systemctl reload nginx
```

### Настройка SSL (Let's Encrypt)

1. **Установка Certbot:**
```bash
sudo apt install certbot python3-certbot-nginx -y
```

2. **Получение сертификата:**
```bash
sudo certbot --nginx -d your-domain.com
```

3. **Автоматическое обновление:**
```bash
sudo certbot renew --dry-run
```

### Автозапуск при перезагрузке

Docker Compose автоматически запускает контейнеры при перезагрузке благодаря `restart: unless-stopped` в docker-compose.yml.

Для дополнительной надежности можно создать systemd service:

```bash
sudo nano /etc/systemd/system/igdebablo.service
```

```ini
[Unit]
Description=И где бабло? Application
Requires=docker.service
After=docker.service

[Service]
Type=oneshot
RemainAfterExit=yes
WorkingDirectory=/path/to/igdebablo
ExecStart=/usr/bin/docker compose up -d
ExecStop=/usr/bin/docker compose down
TimeoutStartSec=0

[Install]
WantedBy=multi-user.target
```

Активация:
```bash
sudo systemctl enable igdebablo
sudo systemctl start igdebablo
```

## Мониторинг и логирование

### Просмотр логов

```bash
# Все сервисы
docker compose logs -f

# Конкретный сервис
docker compose logs -f backend

# Последние 100 строк
docker compose logs --tail=100 backend
```

### Мониторинг ресурсов

```bash
# Использование ресурсов контейнерами
docker stats

# Использование диска
docker system df
```

### Резервное копирование БД

```bash
# Создание backup
docker compose exec postgres pg_dump -U postgres igdebablo > backup_$(date +%Y%m%d_%H%M%S).sql

# Восстановление
docker compose exec -T postgres psql -U postgres igdebablo < backup.sql
```

## Обновление приложения

```bash
# Остановка
docker compose down

# Обновление кода
git pull

# Пересборка и запуск
docker compose up -d --build

# Применение миграций (если есть)
docker compose exec backend alembic upgrade head
```

## Безопасность

### Рекомендации для production

1. **Используйте сильные пароли:**
   - PostgreSQL пароль
   - JWT секрет (минимум 32 символа)

2. **Настройте firewall:**
```bash
sudo ufw allow 22/tcp
sudo ufw allow 80/tcp
sudo ufw allow 443/tcp
sudo ufw enable
```

3. **Регулярные обновления:**
```bash
sudo apt update && sudo apt upgrade -y
docker compose pull
```

4. **Мониторинг логов:**
   - Настройте алерты на ошибки
   - Регулярно проверяйте логи

5. **Резервное копирование:**
   - Настройте автоматические бэкапы БД
   - Храните бэкапы в безопасном месте

## Troubleshooting

### Проблема: Контейнеры не запускаются

```bash
# Проверьте логи
docker compose logs

# Проверьте конфигурацию
docker compose config

# Пересоберите образы
docker compose build --no-cache
```

### Проблема: База данных не подключается

```bash
# Проверьте статус PostgreSQL
docker compose ps postgres

# Проверьте логи
docker compose logs postgres

# Проверьте переменные окружения
docker compose exec backend env | grep DATABASE
```

### Проблема: Порт занят

Измените порты в `docker-compose.yml` или остановите процесс, занимающий порт:

```bash
# Найти процесс на порту 8000
sudo lsof -i :8000

# Остановить процесс
sudo kill -9 <PID>
```

## Полезные команды

```bash
# Перезапуск сервиса
docker compose restart backend

# Остановка всех сервисов
docker compose down

# Остановка с удалением volumes
docker compose down -v

# Просмотр использования ресурсов
docker stats

# Очистка неиспользуемых ресурсов
docker system prune -a
```
