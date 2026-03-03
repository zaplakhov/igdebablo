"""
API роуты для работы с Wildberries
"""
from fastapi import APIRouter, Depends, HTTPException, status, Query
from sqlalchemy.orm import Session
from datetime import date
from typing import Optional, List
import httpx
from tenacity import RetryError

from app.database import get_db
from app.models.user import User
from app.api.dependencies import get_current_active_user, get_current_admin_user
from app.schemas.wb import (
    WBAccountCreate,
    WBAccountResponse,
    WBAccountCreateResponse,
    SyncRequest,
    SalesDataResponse,
    UnitEconomicsResponse,
    DashboardKPIs,
    WBCommissionCreate,
    WBCommissionResponse,
    CommissionSyncResponse,
    SyncTaskResponse,
    SalesAnalysisResponse,
)
from app.services.wb_service import WBService
from app.services.commission_service import CommissionService
from app.models.wb_account import WBAccount
from app.models.wb_commission import WBCommission
from app.models.sync_task import SyncTask

router = APIRouter()


@router.post("/accounts", response_model=WBAccountCreateResponse, status_code=status.HTTP_201_CREATED)
async def create_wb_account_with_sync(
    account_data: WBAccountCreate,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
):
    """Создание аккаунта Wildberries с автоматической полной синхронизацией"""
    from app.tasks.wb_history_sync import sync_wb_full_history

    wb_account = await WBService.create_account(
        db, current_user.id, account_data.api_key, account_data.seller_id
    )

    sync_task = SyncTask(
        user_id=current_user.id,
        wb_account_id=wb_account.id,
        task_type="full_history",
        status="pending",
        date_from=account_data.date_from,  # Передаём дату начала из запроса
    )
    db.add(sync_task)
    db.commit()
    db.refresh(sync_task)

    # Пытаемся запустить задачу через Celery
    try:
        # Используем полное имя зарегистрированной задачи
        # Передаём date_from в задачу (если указан)
        date_from_str = account_data.date_from.isoformat() if account_data.date_from else None
        sync_wb_full_history.delay(sync_task.id, wb_account.id, date_from_str)
    except Exception as e:
        # Если Celery недоступен (например, Redis не запущен),
        # просто записываем сообщение, но не прерываем создание аккаунта
        import logging
        logger = logging.getLogger(__name__)
        logger.warning(f"Не удалось запустить задачу Celery (возможно Redis не запущен): {e}")

    return WBAccountCreateResponse(
        account=wb_account,
        sync_task_id=sync_task.id
    )


@router.get("/sync-tasks/{task_id}", response_model=SyncTaskResponse)
async def get_sync_task_status(
    task_id: int,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
):
    """Получение статуса задачи синхронизации"""
    task = db.query(SyncTask).filter(
        SyncTask.id == task_id,
        SyncTask.user_id == current_user.id
    ).first()

    if not task:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Задача не найдена"
        )

    return task


@router.get("/sync-tasks", response_model=List[SyncTaskResponse])
async def get_sync_tasks(
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
):
    """Получение всех задач синхронизации пользователя"""
    tasks = db.query(SyncTask).filter(
        SyncTask.user_id == current_user.id
    ).order_by(SyncTask.created_at.desc()).limit(10).all()

    return tasks


@router.get("/accounts", response_model=List[WBAccountResponse])
async def get_wb_accounts(
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
):
    """Получение списка подключенных аккаунтов WB"""
    accounts = db.query(WBAccount).filter(
        WBAccount.user_id == current_user.id
    ).all()
    return accounts


@router.delete("/accounts/{account_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_wb_account(
    account_id: int,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
):
    """Отключение аккаунта WB"""
    from app.models.sales_data import SalesData
    from app.models.sync_task import SyncTask

    try:
        account = db.query(WBAccount).filter(
            WBAccount.id == account_id,
            WBAccount.user_id == current_user.id
        ).first()

        if not account:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Аккаунт не найден"
            )

        # Сначала очищаем ссылку на первую задачу синхронизации в аккаунте
        # чтобы убрать циклическую зависимость внешних ключей
        account.first_sync_task_id = None
        db.commit()

        # Удаляем все связанные задачи синхронизации
        sync_tasks_count = db.query(SyncTask).filter(
            SyncTask.wb_account_id == account_id
        ).delete()
        
        # Удаляем все связанные данные о заказах
        from app.models.order_data import OrderData
        orders_count = db.query(OrderData).filter(
            OrderData.wb_account_id == account_id
        ).delete()

        # Удаляем все связанные данные о продажах
        sales_count = db.query(SalesData).filter(
            SalesData.wb_account_id == account_id
        ).delete()

        # Удаляем аккаунт
        db.delete(account)
        db.commit()

        return None
    except HTTPException:
        # Пробрасываем HTTP исключения как есть
        db.rollback()
        raise
    except Exception as e:
        # Откатываем транзакцию при ошибке
        db.rollback()
        # Логируем ошибку для отладки
        import logging
        logger = logging.getLogger(__name__)
        logger.error(f"Ошибка при удалении аккаунта WB {account_id}: {str(e)}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Ошибка при удалении аккаунта: {str(e)}"
        )


@router.post("/sync", status_code=status.HTTP_200_OK, deprecated=True)
async def sync_wb_data(
    sync_request: SyncRequest,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
):
    """
    Legacy endpoint - sunset: 2026-09-03

    Этот endpoint помечен как deprecated и будет удален 2026-09-03.
    Используйте /api/wb/sync/incremental для инкрементной синхронизации.

    Синхронизация данных из Wildberries API
    """
    print(f"[SYNC ENDPOINT] Request received from user_id={current_user.id}, date_from={sync_request.date_from}, date_to={sync_request.date_to}, account_id={sync_request.account_id}")
    # Если account_id не указан, берем первый активный аккаунт
    if not sync_request.account_id:
        account = db.query(WBAccount).filter(
            WBAccount.user_id == current_user.id,
            WBAccount.is_active == True
        ).first()
        if not account:
            print(f"[SYNC ENDPOINT] No active WB account for user_id={current_user.id}")
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Нет активных аккаунтов WB"
            )
        account_id = account.id
    else:
        account_id = sync_request.account_id
    
    try:
        # 1. Синхронизация продаж
        sales_count = await WBService.sync_sales_data(
            db, account_id, sync_request.date_from, sync_request.date_to
        )
        
        # 1.1 Синхронизация заказов
        orders_count = await WBService.sync_orders_data(
            db, account_id, sync_request.date_from, sync_request.date_to
        )
        return {"message": f"Синхронизировано продаж: {sales_count}, заказов: {orders_count}", "sales_count": sales_count, "orders_count": orders_count}
    except RetryError as e:
        # Ошибка после всех retry попыток
        original_error = str(e.__cause__) if e.__cause__ else str(e)
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"Ошибка подключения к Wildberries API после нескольких попыток: {original_error[:200]}"
        )
    except httpx.HTTPStatusError as e:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"Ошибка Wildberries API: {e.response.status_code} - {e.response.text[:200]}"
        )
    except httpx.RequestError as e:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"Ошибка подключения к Wildberries API: {str(e)}"
        )


@router.get("/sales", response_model=List[SalesDataResponse])
async def get_sales(
    date_from: Optional[date] = Query(None),
    date_to: Optional[date] = Query(None),
    category: Optional[str] = Query(None),
    sku: Optional[str] = Query(None),
    wb_account_id: Optional[int] = Query(None),
    delivery_type: Optional[str] = Query(None),
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
):
    """Получение данных о продажах с фильтрами"""
    sales = WBService.get_sales_data(
        db, current_user.id, date_from, date_to, category, sku, wb_account_id, delivery_type
    )
    return sales


@router.get("/unit-economics", response_model=List[UnitEconomicsResponse])
async def get_unit_economics(
    date_from: Optional[date] = Query(None),
    date_to: Optional[date] = Query(None),
    group_by: str = Query("sku", regex="^(sku|category)$"),
    category: Optional[str] = Query(None),
    sku: Optional[str] = Query(None),
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
):
    """Получение unit economics данных"""
    economics = WBService.get_unit_economics(
        db, current_user.id, date_from, date_to, group_by, category, sku
    )
    return economics


@router.get("/dashboard", response_model=DashboardKPIs)
async def get_dashboard_kpis(
    date_from: date = Query(...),
    date_to: date = Query(...),
    wb_account_id: Optional[int] = Query(None),
    delivery_type: Optional[str] = Query(None),
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
):
    """Получение KPI для дашборда"""
    kpis = WBService.get_dashboard_kpis(
        db, current_user.id, date_from, date_to, wb_account_id, delivery_type
    )
    return kpis


@router.get("/delivery-types-stats")
async def get_delivery_types_stats(
    date_from: Optional[date] = Query(None),
    date_to: Optional[date] = Query(None),
    wb_account_id: Optional[int] = Query(None),
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
):
    """Получение статистики по типам доставки (FBO/FBS)"""
    from sqlalchemy import func
    from app.models.sales_data import SalesData
    
    query = db.query(
        SalesData.delivery_type,
        func.count(SalesData.id).label('count'),
        func.sum(SalesData.price * SalesData.quantity).label('total_sales')
    ).filter(SalesData.user_id == current_user.id)
    
    if date_from:
        query = query.filter(SalesData.sale_dt >= date_from)
    if date_to:
        query = query.filter(SalesData.sale_dt <= date_to)
    if wb_account_id:
        query = query.filter(SalesData.wb_account_id == wb_account_id)
    
    results = query.group_by(SalesData.delivery_type).all()
    
    stats = {}
    for delivery_type, count, total_sales in results:
        stats[delivery_type or "NULL"] = {
            "count": count,
            "total_sales": float(total_sales or 0)
        }
    
    return stats


@router.get("/diagnostics")
async def wb_diagnostics(
    wb_account_id: Optional[int] = Query(None),
    date_from: Optional[date] = Query(None),
    date_to: Optional[date] = Query(None),
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
):
    """
    Диагностика подключения к WB API и проверка прав токена
    
    Показывает:
    - Какие данные приходят от API
    - Есть ли финансовые поля (commissionAmount, deliveryRub)
    - Пример первой записи
    - Статистику по сохраненным данным
    """
    from datetime import date, timedelta
    from app.services.wb_client import WildberriesClient
    from app.utils.encryption import decrypt_token
    from app.models.sales_data import SalesData
    
    # Получаем аккаунт
    if wb_account_id:
        account = db.query(WBAccount).filter(
            WBAccount.id == wb_account_id,
            WBAccount.user_id == current_user.id
        ).first()
    else:
        account = db.query(WBAccount).filter(
            WBAccount.user_id == current_user.id,
            WBAccount.is_active == True
        ).first()
    
    if not account:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Аккаунт WB не найден"
        )
    
    # Устанавливаем даты по умолчанию (последние 7 дней)
    if not date_from:
        date_from = date.today() - timedelta(days=7)
    if not date_to:
        date_to = date.today()
    
    result = {
        "account_id": account.id,
        "seller_id": account.seller_id,
        "test_period": {
            "from": date_from.isoformat(),
            "to": date_to.isoformat()
        },
        "api_test": {},
        "database_stats": {}
    }
    
    try:
        # Расшифровываем токен
        decrypted_api_key = decrypt_token(account.api_key)
        
        # Тестируем подключение к API
        async with WildberriesClient(decrypted_api_key) as client:
            # Пробуем получить данные
            sales = await client.get_sales(
                date_from.isoformat(), date_to.isoformat()
            )
            
            result["api_test"] = {
                "status": "success",
                "records_count": len(sales),
                "has_financial_data": False,
                "sample_record": None,
                "available_fields": []
            }
            
            if sales and len(sales) > 0:
                first_sale = sales[0]
                result["api_test"]["available_fields"] = list(first_sale.keys())
                result["api_test"]["sample_record"] = first_sale
                
                # Проверяем наличие финансовых полей
                has_commission = "commissionAmount" in first_sale or first_sale.get("commissionAmount", 0) != 0
                has_delivery = "deliveryRub" in first_sale or first_sale.get("deliveryRub", 0) != 0
                
                result["api_test"]["has_financial_data"] = has_commission or has_delivery
                result["api_test"]["financial_fields"] = {
                    "commissionAmount": has_commission,
                    "deliveryRub": has_delivery,
                    "commissionAmount_value": first_sale.get("commissionAmount", 0),
                    "deliveryRub_value": first_sale.get("deliveryRub", 0)
                }
                
                # Если нет финансовых данных, проверяем альтернативные поля
                if not has_commission and not has_delivery:
                    # Проверяем поля из reportDetailByPeriod
                    has_retail_amount = "retail_amount" in first_sale or "retailAmount" in first_sale
                    has_ppvz = "ppvz_for_pay" in first_sale or "ppvzForPay" in first_sale
                    result["api_test"]["alternative_fields"] = {
                        "retail_amount": has_retail_amount,
                        "ppvz_for_pay": has_ppvz,
                        "note": "Если эти поля есть, можно рассчитать расходы"
                    }
            else:
                result["api_test"]["status"] = "no_data"
                result["api_test"]["message"] = "Нет данных за указанный период"
    
    except Exception as e:
        result["api_test"] = {
            "status": "error",
            "error": str(e),
            "error_type": type(e).__name__
        }
    
    # Статистика по сохраненным данным
    sales_data = db.query(SalesData).filter(
        SalesData.user_id == current_user.id,
        SalesData.wb_account_id == account.id,
        SalesData.sale_dt >= date_from,
        SalesData.sale_dt <= date_to
    ).all()
    
    total_records = len(sales_data)
    records_with_expenses = sum(1 for s in sales_data if (s.commission or 0) > 0 or (s.logistics or 0) > 0)
    total_expenses = sum(float(s.commission or 0) + float(s.logistics or 0) for s in sales_data)
    
    result["database_stats"] = {
        "total_records": total_records,
        "records_with_expenses": records_with_expenses,
        "records_without_expenses": total_records - records_with_expenses,
        "total_expenses": total_expenses,
        "sample_record": None
    }
    
    if sales_data and len(sales_data) > 0:
        first_db_record = sales_data[0]
        result["database_stats"]["sample_record"] = {
            "id": first_db_record.id,
            "nm_id": first_db_record.nm_id,
            "sale_dt": first_db_record.sale_dt.isoformat(),
            "price": float(first_db_record.price),
            "quantity": first_db_record.quantity,
            "commission": float(first_db_record.commission or 0),
            "logistics": float(first_db_record.logistics or 0),
            "delivery_rub": float(first_db_record.delivery_rub or 0),
            "has_expenses": (first_db_record.commission or 0) > 0 or (first_db_record.logistics or 0) > 0
        }
    
    return result


# ==================== Справочник комиссий ====================

@router.get("/commissions", response_model=List[WBCommissionResponse])
async def get_commissions(
    active_only: bool = Query(True, description="Только активные комиссии"),
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
):
    """Получение списка комиссий из справочника"""
    commissions = CommissionService.get_all_commissions(db, active_only=active_only)
    return commissions


@router.get("/commissions/{category_name}", response_model=WBCommissionResponse)
async def get_commission_by_category(
    category_name: str,
    effective_date: Optional[date] = Query(None, description="Дата, на которую нужна комиссия"),
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
):
    """Получение комиссии по категории"""
    commission = CommissionService.get_commission_by_category(db, category_name, effective_date)
    if not commission:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Комиссия для категории '{category_name}' не найдена"
        )
    return commission


@router.post("/commissions", response_model=WBCommissionResponse, status_code=status.HTTP_201_CREATED)
async def create_commission(
    commission_data: WBCommissionCreate,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
):
    """Создание новой записи в справочнике комиссий"""
    # Проверяем, нет ли уже активной комиссии для этой категории
    existing = CommissionService.get_commission_by_category(db, commission_data.category_name)
    if existing:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Для категории '{commission_data.category_name}' уже есть активная комиссия"
        )
    
    new_commission = WBCommission(
        category_name=commission_data.category_name,
        category_id=commission_data.category_id,
        commission_rate=commission_data.commission_rate,
        min_commission=commission_data.min_commission,
        max_commission=commission_data.max_commission,
        is_active=commission_data.is_active,
        effective_from=commission_data.effective_from,
        effective_to=commission_data.effective_to,
        notes=commission_data.notes,
    )
    db.add(new_commission)
    db.commit()
    db.refresh(new_commission)
    return new_commission


@router.put("/commissions/{commission_id}", response_model=WBCommissionResponse)
async def update_commission(
    commission_id: int,
    commission_data: WBCommissionCreate,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
):
    """Обновление записи в справочнике комиссий"""
    commission = db.query(WBCommission).filter(WBCommission.id == commission_id).first()
    if not commission:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Комиссия не найдена"
        )
    
    commission.category_name = commission_data.category_name
    commission.category_id = commission_data.category_id
    commission.commission_rate = commission_data.commission_rate
    commission.min_commission = commission_data.min_commission
    commission.max_commission = commission_data.max_commission
    commission.is_active = commission_data.is_active
    commission.effective_from = commission_data.effective_from
    commission.effective_to = commission_data.effective_to
    commission.notes = commission_data.notes
    
    db.commit()
    db.refresh(commission)
    return commission


@router.delete("/commissions/{commission_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_commission(
    commission_id: int,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
):
    """Удаление записи из справочника комиссий"""
    commission = db.query(WBCommission).filter(WBCommission.id == commission_id).first()
    if not commission:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Комиссия не найдена"
        )
    
    db.delete(commission)
    db.commit()
    return None


@router.post("/commissions/sync", response_model=CommissionSyncResponse)
async def sync_commissions_from_sales(
    min_sales_count: int = Query(10, description="Минимальное количество продаж для категории"),
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
):
    """
    Синхронизация справочника комиссий из исторических данных продаж
    
    Анализирует все продажи пользователя и создает/обновляет справочник комиссий
    на основе средних значений комиссий по категориям.
    """
    updated_count = CommissionService.sync_commissions_from_sales(
        db, min_sales_count=min_sales_count
    )
    
    return CommissionSyncResponse(
        updated_count=updated_count,
        message=f"Синхронизировано {updated_count} записей в справочнике комиссий"
    )


@router.get("/analyze-sales", response_model=SalesAnalysisResponse)
async def analyze_sales(
    user_id: Optional[int] = Query(None, description="ID пользователя (только для админа)"),
    date_from: Optional[date] = Query(None),
    date_to: Optional[date] = Query(None),
    wb_account_id: Optional[int] = Query(None),
    current_user: User = Depends(get_current_admin_user),
    db: Session = Depends(get_db),
):
    """
    Детальный анализ данных о продажах для отладки

    Доступно только администраторам.
    Администратор может анализировать данные любого пользователя.
    """
    # Если админ указывает user_id, анализируем этого пользователя
    target_user_id = user_id if user_id and current_user.is_admin else current_user.id

    result = WBService.analyze_sales_data(
        db, target_user_id, date_from, date_to, wb_account_id
    )

    return result


@router.post("/resync-period")
async def resync_period(
    date_from: date = Query(..., description="Начало периода"),
    date_to: date = Query(..., description="Конец периода"),
    wb_account_id: Optional[int] = Query(None),
    user_id: Optional[int] = Query(None, description="ID пользователя (только для админа)"),
    current_user: User = Depends(get_current_admin_user),
    db: Session = Depends(get_db),
):
    """
    Пересинхронизация данных за указанный период

    Удаляет данные за период и загружает заново из WB API.
    Доступно только администраторам.
    """
    from app.tasks.wb_period_sync import sync_wb_period
    from app.models.sales_data import SalesData

    # Получаем пользователя
    target_user_id = user_id if user_id and current_user.is_admin else current_user.id

    # Получаем аккаунт
    if wb_account_id:
        account = db.query(WBAccount).filter(
            WBAccount.id == wb_account_id,
            WBAccount.user_id == target_user_id
        ).first()
    else:
        account = db.query(WBAccount).filter(
            WBAccount.user_id == target_user_id,
            WBAccount.is_active == True
        ).first()

    if not account:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Аккаунт WB не найден"
        )

    # Удаляем данные за период
    deleted_count = db.query(SalesData).filter(
        SalesData.wb_account_id == account.id,
        SalesData.sale_dt >= date_from,
        SalesData.sale_dt <= date_to
    ).delete()
    db.commit()

    # Создаем задачу синхронизации
    from app.models.sync_task import SyncTask

    sync_task = SyncTask(
        user_id=target_user_id,
        wb_account_id=account.id,
        task_type="period_sync",
        status="pending",
        date_from=date_from,
        date_to=date_to,
    )
    db.add(sync_task)
    db.commit()
    db.refresh(sync_task)

    # Запускаем синхронизацию
    sync_wb_period.delay(sync_task.id, account.id, date_from, date_to)

    return {
        "message": f"Удалено {deleted_count} записей. Запущена синхронизация за период {date_from} - {date_to}",
        "deleted_count": deleted_count,
        "sync_task_id": sync_task.id,
        "date_from": date_from.isoformat(),
        "date_to": date_to.isoformat()
    }


@router.post("/sync/incremental")
async def trigger_incremental_sync(
    wb_account_id: Optional[int] = Query(None, description="ID аккаунта WB (если не указан, обновляются все аккаунты)"),
    date_from: Optional[date] = Query(None, description="Дата начала периода (если не указана, используется последняя дата синхронизации)"),
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
):
    """
    Триггер инкрементного обновления данных

    Загружает только новые записи за период. Если date_from не указан,
    использует последнюю дату синхронизации + 1 день.
    """
    from app.tasks.wb_incremental_sync import sync_wb_incremental

    # Если wb_account_id не указан, обновляем все аккаунты пользователя
    accounts_to_sync = []
    if wb_account_id:
        account = db.query(WBAccount).filter(
            WBAccount.id == wb_account_id,
            WBAccount.user_id == current_user.id
        ).first()
        if not account:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Аккаунт WB не найден"
            )
        accounts_to_sync.append(account)
    else:
        # Получаем все аккаунты пользователя
        accounts_to_sync = db.query(WBAccount).filter(
            WBAccount.user_id == current_user.id
        ).all()

    # Создаем задачи синхронизации для каждого аккаунта
    tasks = []
    for account in accounts_to_sync:
        sync_task = SyncTask(
            user_id=current_user.id,
            wb_account_id=account.id,
            task_type="incremental",
            status="pending",
        )
        db.add(sync_task)
        db.commit()
        db.refresh(sync_task)

        # Запускаем задачу через Celery
        try:
            sync_wb_incremental.delay(sync_task.id, account.id, date_from)
            tasks.append({
                "wb_account_id": account.id,
                "task_id": sync_task.id
            })
        except Exception as e:
            import logging
            logger = logging.getLogger(__name__)
            logger.warning(f"Не удалось запустить задачу Celery (возможно Redis не запущен): {e}")

    return {
        "message": f"Запущена инкрементная синхронизация для {len(accounts_to_sync)} аккаунтов",
        "tasks": tasks,
        "date_from": date_from.isoformat() if date_from else "auto"
    }


@router.post("/sync/check-corrections")
async def trigger_corrections_check(
    wb_account_id: Optional[int] = Query(None, description="ID аккаунта WB (если не указан, проверяются все аккаунты)"),
    days_back: int = Query(7, ge=1, le=30, description="Количество дней для проверки"),
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
):
    """
    Проверка корректирующих операций за последние N дней

    WB может делать корректировки данных, которые приходят как новые операции.
    Этот endpoint проверяет наличие новых записей за указанный период.
    """
    from app.tasks.wb_incremental_sync import sync_wb_check_corrections

    # Если wb_account_id не указан, проверяем все аккаунты пользователя
    accounts_to_check = []
    if wb_account_id:
        account = db.query(WBAccount).filter(
            WBAccount.id == wb_account_id,
            WBAccount.user_id == current_user.id
        ).first()
        if not account:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Аккаунт WB не найден"
            )
        accounts_to_check.append(account)
    else:
        # Получаем все аккаунты пользователя
        accounts_to_check = db.query(WBAccount).filter(
            WBAccount.user_id == current_user.id
        ).all()

    # Запускаем проверку для каждого аккаунта
    tasks = []
    for account in accounts_to_check:
        try:
            sync_wb_check_corrections.delay(account.id, days_back)
            tasks.append({
                "wb_account_id": account.id,
                "days_back": days_back
            })
        except Exception as e:
            import logging
            logger = logging.getLogger(__name__)
            logger.warning(f"Не удалось запустить задачу Celery (возможно Redis не запущен): {e}")

    return {
        "message": f"Запущена проверка корректирующих операций для {len(accounts_to_check)} аккаунтов за последние {days_back} дней",
        "tasks": tasks
    }

