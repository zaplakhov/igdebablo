# Production rollout WB Finance API

## Что входит в обновление

После деплоя backend применит Alembic миграции до `head`.

Критичные миграции для WB Finance учёта:

- `2b7c9f0d4a11_add_wb_finance_ledger_fields.py` — новые поля `wb_rrd_id`, `source_api`, `classification_*`, `is_pnl_included`.
- `3c8a1d2e9f04_classify_legacy_wb_money_rows.py` — классификация старых денежных `other` строк.
- `4d9b2c7a1e55_drop_legacy_unique_srid_index.py` — удаление старого unique-индекса по `srid`; уникальность теперь по `(wb_account_id, wb_rrd_id)`.

## Coolify deploy

Если Coolify запускает `docker-compose.yml`, backend уже выполняет:

```bash
alembic upgrade head
```

Если Coolify запускает `backend/Dockerfile` как отдельный сервис, Dockerfile теперь стартует через:

```bash
scripts/start_production.sh
```

Этот скрипт сначала применяет миграции, потом запускает FastAPI.

## Проверка после деплоя

В терминале Coolify backend-контейнера:

```bash
alembic current
alembic heads
```

Оба вывода должны показывать:

```text
4d9b2c7a1e55 (head)
```

Проверка индекса:

```bash
python - <<'PY'
from app.database import SessionLocal
from sqlalchemy import text

with SessionLocal() as db:
    rows = db.execute(text("""
        SELECT indexname
        FROM pg_indexes
        WHERE tablename = 'sales_data'
          AND indexname = 'idx_sales_account_srid_unique'
    """)).fetchall()
    print("legacy_srid_unique_index_exists=", bool(rows))
PY
```

Ожидаемо:

```text
legacy_srid_unique_index_exists= False
```

## Ручная замена WB токена

Не передавайте токен аргументом командной строки и не коммитьте его в репозиторий.

В backend-контейнере:

```bash
read -s WB_API_TOKEN
export WB_API_TOKEN
python - <<'PY'
import os
from app.database import SessionLocal
from app.models.user import User
from app.models.wb_account import WBAccount
from app.utils.encryption import encrypt_token
from app.utils.token_validator import validate_token_format

EMAIL = "andrey-nch@yandex.ru"
token = os.environ["WB_API_TOKEN"].strip()
validate_token_format(token)

with SessionLocal() as db:
    user = db.query(User).filter(User.email == EMAIL).first()
    if not user:
        raise SystemExit(f"User not found: {EMAIL}")

    account = (
        db.query(WBAccount)
        .filter(WBAccount.user_id == user.id, WBAccount.is_active == True)
        .order_by(WBAccount.id.desc())
        .first()
    )
    if not account:
        raise SystemExit(f"Active WB account not found: {EMAIL}")

    account.api_key = encrypt_token(token)
    db.commit()
    print({"updated_account_id": account.id})
PY
unset WB_API_TOKEN
```

После замены токена запустите штатную синхронизацию или дождитесь очередной Celery-синхронизации.
