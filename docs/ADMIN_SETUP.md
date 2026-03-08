# Создание администратора

В проекте нет предсозданного администратора. Его нужно создать вручную.

## Рекомендуемый способ

```bash
cd backend

if [ -d .venv ]; then
  source .venv/bin/activate
else
  source venv/bin/activate
fi

python scripts/create_admin_simple.py
```

## Интерактивный режим

```bash
cd backend

if [ -d .venv ]; then
  source .venv/bin/activate
else
  source venv/bin/activate
fi

python scripts/create_admin.py
```

## Через Docker

```bash
docker-compose up -d
docker-compose exec backend python scripts/create_admin_simple.py
```

или:

```bash
./backend/scripts/create_admin_docker.sh
```

## Проверка

После создания администратора:

1. войдите в приложение
2. откройте `/admin`
3. убедитесь, что доступны административные действия

## Безопасность

- не оставляйте дефолтные пароли
- используйте отдельные админ-аккаунты
- меняйте пароль после первичного создания
