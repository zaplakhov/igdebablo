"""
Сервис для работы с идемпотентностью sync операций

Предоставляет методы для:
1. Генерации детерминированных idempotency key
2. Проверки существования операции по ключу
3. Сохранения и получения результатов выполнения
4. Управления сроками хранения записей
"""
from datetime import datetime, date, timedelta
from typing import Optional, Dict, Any
from sqlalchemy.orm import Session
from sqlalchemy import and_
import hashlib
import logging

from app.models.idempotency_record import IdempotencyRecord
from app.models.wb_account import WBAccount

logger = logging.getLogger(__name__)


class IdempotencyStore:
    """
    Хранилище идемпотентности для sync операций

    Использует детерминированные ключи для предотвращения дублирования
    при повторных запусках одних и тех же операций.
    """

    # Срок хранения записей (по умолчанию 30 дней)
    DEFAULT_TTL_DAYS = 30

    @staticmethod
    def generate_idempotency_key(
        task_type: str,
        wb_account_id: int,
        date_from: date,
        date_to: date
    ) -> str:
        """
        Генерация детерминированного idempotency key

        Формат: {task_type}:{wb_account_id}:{date_from}:{date_to}

        Args:
            task_type: Тип задачи (full_history, incremental, period)
            wb_account_id: ID аккаунта WB
            date_from: Дата начала периода
            date_to: Дата окончания периода

        Returns:
            Строка idempotency key
        """
        key_parts = [
            str(task_type),
            str(wb_account_id),
            date_from.isoformat(),
            date_to.isoformat()
        ]

        # Хешируем для создания более компактного ключа (опционально)
        # Можно использовать и просто join, но хеш более безопасен для длинных ключей
        key_string = ":".join(key_parts)

        # Используем SHA256 для детерминированного хеширования
        # Первые 64 символа хеша достаточно для уникальности
        key_hash = hashlib.sha256(key_string.encode()).hexdigest()[:64]

        # Возвращаем хеш в префиксе типа для удобства
        return f"{task_type}:{key_hash}"

    @staticmethod
    def get_or_create_record(
        db: Session,
        task_type: str,
        wb_account_id: int,
        date_from: date,
        date_to: date,
        ttl_days: int = None
    ) -> tuple[IdempotencyRecord, bool]:
        """
        Получение существующей записи или создание новой

        Args:
            db: Сессия БД
            task_type: Тип задачи
            wb_account_id: ID аккаунта WB
            date_from: Дата начала периода
            date_to: Дата окончания периода
            ttl_days: Срок хранения в днях (по умолчанию DEFAULT_TTL_DAYS)

        Returns:
            Кортеж (record, created)
            - record: Запись идемпотентности
            - created: True если создана новая запись, False если существовала
        """
        idempotency_key = IdempotencyStore.generate_idempotency_key(
            task_type, wb_account_id, date_from, date_to
        )

        # Ищем существующую запись
        existing = db.query(IdempotencyRecord).filter(
            IdempotencyRecord.idempotency_key == idempotency_key
        ).first()

        if existing:
            # Если запись уже завершена, возвращаем её
            if existing.status == "completed":
                logger.info(
                    f"Idempotency: операция уже выполнена "
                    f"(key={idempotency_key[:20]}...)"
                )
                return existing, False

            # Если запись в процессе или не удалась, также возвращаем её
            logger.info(
                f"Idempotency: операция уже в работе или не удалась "
                f"(key={idempotency_key[:20]}..., status={existing.status})"
            )
            return existing, False

        # Создаем новую запись
        ttl_days = ttl_days or IdempotencyStore.DEFAULT_TTL_DAYS
        expires_at = datetime.now() + timedelta(days=ttl_days)

        new_record = IdempotencyRecord(
            idempotency_key=idempotency_key,
            task_type=task_type,
            wb_account_id=wb_account_id,
            date_from=date_from,
            date_to=date_to,
            status="in_progress",
            started_at=datetime.now(),
            expires_at=expires_at,
        )

        db.add(new_record)
        db.commit()
        db.refresh(new_record)

        logger.info(
            f"Idempotency: создана новая запись "
            f"(key={idempotency_key[:20]}..., expires={expires_at})"
        )

        return new_record, True

    @staticmethod
    def update_record_status(
        db: Session,
        idempotency_key: str,
        status: str,
        result: Dict[str, Any] = None,
        records_processed: int = 0,
        records_imported: int = 0,
        error_message: str = None
    ) -> Optional[IdempotencyRecord]:
        """
        Обновление статуса и результата записи

        Args:
            db: Сессия БД
            idempotency_key: Ключ идемпотентности
            status: Новый статус (in_progress, completed, failed)
            result: Результат выполнения (JSON)
            records_processed: Количество обработанных записей
            records_imported: Количество импортированных записей
            error_message: Сообщение об ошибке

        Returns:
            Обновленная запись или None если не найдена
        """
        record = db.query(IdempotencyRecord).filter(
            IdempotencyRecord.idempotency_key == idempotency_key
        ).first()

        if not record:
            logger.warning(
                f"Idempotency: запись не найдена для обновления "
                f"(key={idempotency_key[:20]}...)"
            )
            return None

        record.status = status
        record.records_processed = records_processed
        record.records_imported = records_imported

        if result:
            record.result = result

        if error_message:
            record.error_message = error_message

        if status == "completed":
            record.completed_at = datetime.now()

        db.commit()
        db.refresh(record)

        logger.info(
            f"Idempotency: обновлен статус записи "
            f"(key={idempotency_key[:20]}..., status={status})"
        )

        return record

    @staticmethod
    def get_record(
        db: Session,
        idempotency_key: str
    ) -> Optional[IdempotencyRecord]:
        """
        Получение записи по ключу

        Args:
            db: Сессия БД
            idempotency_key: Ключ идемпотентности

        Returns:
            Запись идемпотентности или None
        """
        return db.query(IdempotencyRecord).filter(
            IdempotencyRecord.idempotency_key == idempotency_key
        ).first()

    @staticmethod
    def is_operation_in_progress(
        db: Session,
        task_type: str,
        wb_account_id: int,
        date_from: date,
        date_to: date
    ) -> bool:
        """
        Проверка, выполняется ли операция

        Args:
            db: Сессия БД
            task_type: Тип задачи
            wb_account_id: ID аккаунта WB
            date_from: Дата начала периода
            date_to: Дата окончания периода

        Returns:
            True если операция выполняется, False иначе
        """
        idempotency_key = IdempotencyStore.generate_idempotency_key(
            task_type, wb_account_id, date_from, date_to
        )

        record = db.query(IdempotencyRecord).filter(
            and_(
                IdempotencyRecord.idempotency_key == idempotency_key,
                IdempotencyRecord.status.in_(["pending", "in_progress"])
            )
        ).first()

        return record is not None

    @staticmethod
    def cleanup_expired_records(
        db: Session,
        days_old: int = 30
    ) -> int:
        """
        Очистка устаревших записей

        Args:
            db: Сессия БД
            days_old: Удалять записи старше N дней

        Returns:
            Количество удаленных записей
        """
        cutoff_date = datetime.now() - timedelta(days=days_old)

        deleted = db.query(IdempotencyRecord).filter(
            and_(
                IdempotencyRecord.expires_at < cutoff_date,
                IdempotencyRecord.status == "completed"
            )
        ).delete()

        db.commit()

        if deleted > 0:
            logger.info(f"Idempotency: удалено {deleted} устаревших записей")

        return deleted

    @staticmethod
    def check_duplicate_operation(
        db: Session,
        task_type: str,
        wb_account_id: int,
        date_from: date,
        date_to: date
    ) -> tuple[bool, Optional[IdempotencyRecord]]:
        """
        Проверка на дублирующую операцию

        Args:
            db: Сессия БД
            task_type: Тип задачи
            wb_account_id: ID аккаунта WB
            date_from: Дата начала периода
            date_to: Дата окончания периода

        Returns:
            Кортеж (is_duplicate, existing_record)
            - is_duplicate: True если операция уже выполнялась
            - existing_record: Существующая запись или None
        """
        idempotency_key = IdempotencyStore.generate_idempotency_key(
            task_type, wb_account_id, date_from, date_to
        )

        existing = db.query(IdempotencyRecord).filter(
            IdempotencyRecord.idempotency_key == idempotency_key
        ).first()

        if existing:
            # Если операция уже завершена успешно
            if existing.status == "completed":
                logger.info(
                    f"Idempotency: операция уже завершена "
                    f"(key={idempotency_key[:20]}...)"
                )
                return True, existing

            # Если операция выполняется
            if existing.status == "in_progress":
                logger.info(
                    f"Idempotency: операция уже выполняется "
                    f"(key={idempotency_key[:20]}...)"
                )
                return True, existing

            # Если операция не удалась, можно повторить
            if existing.status == "failed":
                logger.info(
                    f"Idempotency: операция не удалась, можно повторить "
                    f"(key={idempotency_key[:20]}...)"
                )
                return False, existing

        return False, None
