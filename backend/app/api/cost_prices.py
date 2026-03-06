"""
API роуты для управления себестоимостью
"""
from fastapi import APIRouter, Depends, HTTPException, status, UploadFile, File
from sqlalchemy.orm import Session
from typing import List
import csv
import io
import re
from decimal import Decimal

from app.database import get_db
from app.models.user import User
from app.models.cost_price import CostPrice
from app.schemas.cost_price import CostPriceCreate, CostPriceBulkCreate, CostPriceResponse
from app.api.dependencies import get_current_active_user
from app.services.cost_price_service import CostPriceService

router = APIRouter()


@router.post("/", response_model=CostPriceResponse, status_code=status.HTTP_201_CREATED)
async def create_cost_price(
    cost_price_data: CostPriceCreate,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db)
):
    """Создание или обновление себестоимости товара"""
    return CostPriceService.create_or_update_cost_price(
        db,
        current_user.id,
        cost_price_data.sku,
        Decimal(str(cost_price_data.cost_price))
    )


@router.post("/bulk", response_model=List[CostPriceResponse], status_code=status.HTTP_201_CREATED)
async def bulk_create_cost_prices(
    cost_prices: CostPriceBulkCreate,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db)
):
    """Массовое создание/обновление себестоимости"""
    results = []

    for item in cost_prices.items:
        cost_price_obj = CostPriceService.create_or_update_cost_price(
            db,
            current_user.id,
            item.sku,
            Decimal(str(item.cost_price))
        )
        results.append(cost_price_obj)

    return results


@router.post("/upload-csv", status_code=status.HTTP_201_CREATED)
async def upload_cost_prices_csv(
    file: UploadFile = File(...),
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db)
):
    """Загрузка себестоимости из CSV файла"""
    try:
        if not file.filename or not file.filename.endswith('.csv'):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Файл должен быть в формате CSV"
            )

        content = await file.read()
        
        # Валидация размера файла (максимум 10MB)
        MAX_FILE_SIZE = 10 * 1024 * 1024  # 10MB
        if len(content) > MAX_FILE_SIZE:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Размер файла превышает максимально допустимый ({MAX_FILE_SIZE / 1024 / 1024:.0f}MB)"
            )
        # Пробуем разные кодировки
        try:
            csv_data = io.StringIO(content.decode('utf-8'))
        except UnicodeDecodeError:
            try:
                csv_data = io.StringIO(content.decode('utf-8-sig'))  # UTF-8 с BOM
            except UnicodeDecodeError:
                try:
                    csv_data = io.StringIO(content.decode('cp1251'))  # Windows-1251
                except UnicodeDecodeError:
                    csv_data = io.StringIO(content.decode('latin-1'))  # Fallback
        
        # Валидация количества строк (максимум 10000 строк)
        MAX_ROWS = 10000
        csv_data.seek(0)  # Возвращаемся в начало для чтения
        reader = csv.DictReader(csv_data)
        rows = list(reader)
        if len(rows) > MAX_ROWS:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Количество строк в файле превышает максимально допустимое ({MAX_ROWS}). Файл содержит {len(rows)} строк."
            )
        
        # Пересоздаем reader из списка строк
        csv_data.seek(0)
        reader = csv.DictReader(csv_data)

        results = []
        errors = []

        for row_num, row in enumerate(rows, start=2):  # Начинаем с 2, т.к. первая строка - заголовок
            try:
                sku = row.get('SKU') or row.get('sku')
                cost_price_str = row.get('CostPrice') or row.get('cost_price') or row.get('costPrice')

                if not sku or not cost_price_str:
                    errors.append(f"Строка {row_num}: отсутствуют обязательные поля (SKU, CostPrice)")
                    continue

                # Очистка строки цены от символов валюты и пробелов
                cost_price_clean = cost_price_str.strip()
                # Удаляем "р.", "р", "руб", "руб." и другие варианты
                cost_price_clean = re.sub(r'^[ррРР]\.?\s*', '', cost_price_clean)
                cost_price_clean = re.sub(r'\s*руб\.?\s*$', '', cost_price_clean, flags=re.IGNORECASE)
                # Заменяем запятую на точку для десятичных чисел
                cost_price_clean = cost_price_clean.replace(',', '.')
                # Удаляем все пробелы (для формата "1 639")
                cost_price_clean = cost_price_clean.replace(' ', '')
                
                cost_price = float(cost_price_clean)

                # Используем сервис для создания или обновления себестоимости
                cost_price_obj = CostPriceService.create_or_update_cost_price(
                    db, current_user.id, sku, Decimal(str(cost_price))
                )
                results.append(cost_price_obj)

            except ValueError:
                errors.append(f"Строка {row_num}: неверный формат цены")
            except Exception as e:
                errors.append(f"Строка {row_num}: {str(e)}")

        db.commit()
        for item in results:
            db.refresh(item)

        # Обновляем существующие продажи с новой себестоимостью
        # Это нужно для случаев, когда себестоимость загружена после синхронизации продаж
        for item in results:
            CostPriceService._update_sales_data_with_cost_price(
                db, current_user.id, item.sku, Decimal(str(item.cost_price))
            )

        db.commit()

        if errors:
            # Возвращаем словарь с ошибками - это не соответствует response_model, но это нормально
            # FastAPI будет использовать этот ответ как есть
            return {
                "message": "Загрузка завершена с ошибками",
                "errors": errors,
                "items": [{"id": item.id, "sku": item.sku, "cost_price": item.cost_price, "updated_at": item.updated_at.isoformat() if hasattr(item.updated_at, 'isoformat') else str(item.updated_at)} for item in results]
            }

        # Возвращаем список объектов в правильном формате
        return [{"id": item.id, "sku": item.sku, "cost_price": item.cost_price, "updated_at": item.updated_at.isoformat() if hasattr(item.updated_at, 'isoformat') else str(item.updated_at)} for item in results]
    except HTTPException:
        # Пробрасываем HTTPException как есть (они будут обработаны обработчиком исключений)
        raise
    except Exception as e:
        # Логируем неожиданную ошибку и пробрасываем её дальше
        import logging
        logger = logging.getLogger(__name__)
        logger.error(f"Ошибка при загрузке CSV: {e}", exc_info=True)
        # Преобразуем любую ошибку в HTTPException, чтобы обработчики исключений могли добавить CORS заголовки
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Ошибка при обработке файла: {str(e)}"
        )


@router.get("/", response_model=List[CostPriceResponse])
async def get_cost_prices(
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db)
):
    """Получение списка себестоимости"""
    return CostPriceService.get_all_cost_prices(db, current_user.id)


@router.get("/last-upload-date", response_model=dict)
async def get_last_upload_date(
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db)
):
    """Получение даты последней загрузки себестоимости"""
    return CostPriceService.get_last_upload_date(db, current_user.id)


@router.post("/recalculate-sales", status_code=status.HTTP_200_OK)
async def recalculate_sales_with_cost_prices(
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db)
):
    """
    Пересчет себестоимости для всех существующих продаж
    Используется для обновления продаж, которые были синхронизированы до загрузки себестоимости
    """
    return CostPriceService.recalculate_all_sales(db, current_user.id)


@router.get("/{sku}", response_model=CostPriceResponse)
async def get_cost_price(
    sku: str,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db)
):
    """Получение себестоимости по SKU"""
    cost_price = CostPriceService.get_cost_price(db, current_user.id, sku)

    if not cost_price:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Себестоимость не найдена"
        )

    return cost_price


@router.delete("/{sku}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_cost_price(
    sku: str,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db)
):
    """Удаление себестоимости"""
    deleted = CostPriceService.delete_cost_price(db, current_user.id, sku)

    if not deleted:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Себестоимость не найдена"
        )

    return None

