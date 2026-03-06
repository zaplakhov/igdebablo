"""
Сервис для работы с Wildberries (backward compatibility wrapper)

Этот файл обеспечивает обратную совместимость с существующим кодом,
перенаправляя вызовы в специализированные сервисы.

В новых проектах рекомендуется использовать специализированные сервисы напрямую:
- app.services.wb_accounts_service - управление аккаунтами
- app.services.wb_sync_service - синхронизация данных
- app.services.wb_query_service - запросы данных
- app.services.wb_kpis_service - расчет KPI
- app.services.wb_analytics_service - аналитика
"""
from sqlalchemy.orm import Session
from datetime import date
from typing import Optional, List, Dict
from decimal import Decimal

from app.services.wb_accounts_service import WBAccountsService
from app.services.wb_sync_service import WBSyncService
from app.services.wb_query_service import WBQueryService
from app.services.wb_kpis_service import WBKPIsService
from app.services.wb_analytics_service import WBAnalyticsService


class WBService:
    """Сервис для работы с данными Wildberries (backward compatibility wrapper)"""

    # ========== Account Management ==========
    # Перенаправление в WBAccountsService

    @staticmethod
    async def create_account(
        db: Session, user_id: int, api_key: str, seller_id: Optional[str] = None
    ):
        """
        Создание аккаунта Wildberries

        Перенаправляется в WBAccountsService.create_account
        """
        return await WBAccountsService.create_account(db, user_id, api_key, seller_id)

    @staticmethod
    async def create_account_v2(
        db: Session, user_id: int, api_key: str, seller_id: Optional[str] = None
    ):
        """
        Создание аккаунта Wildberries с улучшенной валидацией (v2)

        Перенаправляется в WBAccountsService.create_account_v2
        """
        return await WBAccountsService.create_account_v2(db, user_id, api_key, seller_id)

    @staticmethod
    def delete_account(db: Session, user_id: int, account_id: int) -> None:
        """
        Удаляет аккаунт WB и связанные данные

        Перенаправляется в WBAccountsService.delete_account
        """
        return WBAccountsService.delete_account(db, user_id, account_id)

    # ========== Data Synchronization ==========
    # Перенаправление в WBSyncService

    @staticmethod
    async def sync_sales_data(
        db: Session,
        wb_account_id: int,
        date_from: date,
        date_to: date,
    ) -> int:
        """
        Синхронизация данных о продажах из WB API

        Перенаправляется в WBSyncService.sync_sales_data
        """
        return await WBSyncService.sync_sales_data(db, wb_account_id, date_from, date_to)

    @staticmethod
    async def sync_orders_data(
        db: Session,
        wb_account_id: int,
        date_from: date,
        date_to: date,
    ) -> int:
        """
        Синхронизация данных о заказах из WB API

        Перенаправляется в WBSyncService.sync_orders_data
        """
        return await WBSyncService.sync_orders_data(db, wb_account_id, date_from, date_to)

    # ========== Data Queries ==========
    # Перенаправление в WBQueryService

    @staticmethod
    def get_sales_data(
        db: Session,
        user_id: int,
        date_from: Optional[date] = None,
        date_to: Optional[date] = None,
        category: Optional[str] = None,
        sku: Optional[str] = None,
        wb_account_id: Optional[int] = None,
        delivery_type: Optional[str] = None,
    ) -> List:
        """
        Получение данных о продажах с фильтрами

        Перенаправляется в WBQueryService.get_sales_data
        """
        return WBQueryService.get_sales_data(
            db, user_id, date_from, date_to, category, sku, wb_account_id, delivery_type
        )

    @staticmethod
    def get_unit_economics(
        db: Session,
        user_id: int,
        date_from: Optional[date] = None,
        date_to: Optional[date] = None,
        group_by: str = "sku",
        category: Optional[str] = None,
        sku: Optional[str] = None,
    ) -> List[Dict]:
        """
        Получение unit economics данных

        Перенаправляется в WBQueryService.get_unit_economics
        """
        return WBQueryService.get_unit_economics(
            db, user_id, date_from, date_to, group_by, category, sku
        )

    # ========== KPIs ==========
    # Перенаправление в WBKPIsService

    @staticmethod
    def get_dashboard_kpis_v2(
        db: Session,
        user_id: int,
        date_from: date,
        date_to: date,
        wb_account_id: Optional[int] = None,
        delivery_type: Optional[str] = None,
    ) -> Dict:
        """
        Получение KPI для дашборда с использованием MetricsService (v2)

        Перенаправляется в WBKPIsService.get_dashboard_kpis_v2
        """
        return WBKPIsService.get_dashboard_kpis_v2(
            db, user_id, date_from, date_to, wb_account_id, delivery_type
        )

    @staticmethod
    def get_dashboard_kpis(
        db: Session,
        user_id: int,
        date_from: date,
        date_to: date,
        wb_account_id: Optional[int] = None,
        delivery_type: Optional[str] = None,
    ) -> Dict:
        """
        Получение KPI для дашборда с кэшированием

        Перенаправляется в WBKPIsService.get_dashboard_kpis
        """
        return WBKPIsService.get_dashboard_kpis(
            db, user_id, date_from, date_to, wb_account_id, delivery_type
        )

    # ========== Analytics ==========
    # Перенаправление в WBAnalyticsService

    @staticmethod
    def analyze_sales_data(
        db: Session,
        user_id: Optional[int] = None,
        date_from: Optional[date] = None,
        date_to: Optional[date] = None,
        wb_account_id: Optional[int] = None,
    ):
        """
        Детальный анализ данных о продажах для отладки

        Перенаправляется в WBAnalyticsService.analyze_sales_data
        """
        return WBAnalyticsService.analyze_sales_data(
            db, user_id, date_from, date_to, wb_account_id
        )
