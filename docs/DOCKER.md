# Docker

## Важное замечание

Текущий `docker-compose.yml` ориентирован в первую очередь на containerized/deployment-сценарий и внутреннюю сеть сервисов. Для повседневной локальной разработки основной поддерживаемый путь — `make start` и локальные скрипты.

## Что описано в compose

- `postgres`
- `redis`
- `backend`
- `celery_worker`
- `celery_beat`
- `frontend`

## Запуск compose-стека

```bash
docker-compose up -d
docker-compose ps
docker-compose logs -f
```

## Переменные окружения

Используется корневой `.env`.

Примеры ключевых переменных:

- `POSTGRES_USER`
- `POSTGRES_PASSWORD`
- `POSTGRES_DB`
- `JWT_SECRET`
- `CORS_ORIGINS`
- `NEXT_PUBLIC_API_URL`
- `ENCRYPTION_KEY`

## Что важно знать про текущую версию

- в `docker-compose.yml` сервисы не публикуют локальные порты наружу как dev-окружение по умолчанию
- compose подходит для изолированного стека и deployment-пайплайна
- если вам нужен обычный локальный доступ к `http://localhost:8000` и `http://localhost:9002`, используйте `make start`

## Полезные команды

```bash
docker-compose up -d
docker-compose down
docker-compose logs -f backend
docker-compose logs -f celery_worker
docker-compose exec backend alembic upgrade head
docker-compose exec backend bash
```

## Когда использовать Docker

Используйте Docker, если нужно:

- проверить контейнерный сценарий
- прогнать compose-стек перед deployment
- отладить поведение сервисов внутри контейнерной сети

## Когда не использовать Docker

Не используйте как основной путь локальной разработки, если вам нужно быстро менять frontend/backend и видеть сервисы на стандартных локальных URL. Для этого уже настроены:

```bash
make start
make status
```

## Связанные документы

- `DOCKER_QUICK_START.md`
- `deployment.md`
- `SETUP.md`
