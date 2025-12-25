"""
Сервис для проверки пороговых значений и отправки алертов
"""
from sqlalchemy.orm import Session
from typing import List, Dict, Optional
from app.models.sales_data import SalesData
from app.models.notification import Notification, NotificationLog
from app.models.user import User
from app.services.telegram_service import TelegramService
from datetime import datetime, timedelta, date
import json

telegram_service = TelegramService()


class AlertService:
    """Сервис для проверки пороговых значений"""

    @staticmethod
    async def check_thresholds(db: Session, user_id: int) -> List[Dict]:
        """
        Проверка пороговых значений для пользователя
        
        Args:
            db: Сессия БД
            user_id: ID пользователя
            
        Returns:
            Список отправленных алертов
        """
        # Получаем настройки уведомлений
        notification_settings = db.query(Notification).filter(
            Notification.user_id == user_id,
            Notification.is_active == True
        ).first()

        if not notification_settings or not notification_settings.telegram_chat_id:
            return []

        thresholds = notification_settings.thresholds_json or {}
        
        # Получаем последние данные о продажах (за последние 7 дней)
        date_from = date.today() - timedelta(days=7)
        
        sales_data = db.query(SalesData).filter(
            SalesData.user_id == user_id,
            SalesData.sale_dt >= date_from
        ).all()

        alerts_sent = []

        # Проверка на торговлю в убыток
        if thresholds.get("alert_on_loss", True):
            loss_items = [s for s in sales_data if s.profit is not None and s.profit < 0]
            for item in loss_items:
                alert_data = {
                    "sku": item.sku or item.nm_id,
                    "profit": float(item.profit),
                    "price": float(item.price),
                    "cost_price": float(item.cost_price) if item.cost_price else 0
                }
                
                # Проверяем, не отправляли ли уже этот алерт
                existing_alert = db.query(NotificationLog).filter(
                    NotificationLog.user_id == user_id,
                    NotificationLog.type == "loss",
                    NotificationLog.message.contains(alert_data["sku"]),
                    NotificationLog.sent_at >= datetime.utcnow() - timedelta(hours=24)
                ).first()

                if not existing_alert:
                    sent = await telegram_service.send_alert(
                        notification_settings.telegram_chat_id,
                        "loss",
                        alert_data
                    )
                    
                    if sent:
                        # Сохраняем в лог
                        log_entry = NotificationLog(
                            user_id=user_id,
                            type="loss",
                            message=f"Торговля в убыток: {alert_data['sku']}, прибыль: {alert_data['profit']}₽"
                        )
                        db.add(log_entry)
                        alerts_sent.append({"type": "loss", "data": alert_data})

        # Проверка на низкий ROI по SKU
        min_roi = thresholds.get("min_roi")
        if min_roi:
            low_roi_items = [
                s for s in sales_data
                if s.roi is not None and s.roi < min_roi and s.profit is not None and s.profit > 0
            ]
            
            # Группируем по SKU
            sku_groups = {}
            for item in low_roi_items:
                sku = item.sku or item.nm_id
                if sku not in sku_groups:
                    sku_groups[sku] = []
                sku_groups[sku].append(item)

            for sku, items in sku_groups.items():
                avg_roi = sum(i.roi for i in items if i.roi) / len(items)
                avg_profit = sum(i.profit for i in items if i.profit) / len(items)
                
                alert_data = {
                    "sku": sku,
                    "roi": float(avg_roi),
                    "threshold": float(min_roi),
                    "profit": float(avg_profit)
                }

                existing_alert = db.query(NotificationLog).filter(
                    NotificationLog.user_id == user_id,
                    NotificationLog.type == "low_roi",
                    NotificationLog.message.contains(sku),
                    NotificationLog.sent_at >= datetime.utcnow() - timedelta(hours=24)
                ).first()

                if not existing_alert:
                    sent = await telegram_service.send_alert(
                        notification_settings.telegram_chat_id,
                        "low_roi",
                        alert_data
                    )
                    
                    if sent:
                        log_entry = NotificationLog(
                            user_id=user_id,
                            type="low_roi",
                            message=f"Низкий ROI: {sku}, ROI: {avg_roi:.1f}%"
                        )
                        db.add(log_entry)
                        alerts_sent.append({"type": "low_roi", "data": alert_data})

        # Проверка на низкую маржу по категориям
        min_margin = thresholds.get("min_margin")
        if min_margin:
            from sqlalchemy import func
            category_stats = db.query(
                SalesData.category,
                func.avg(SalesData.margin).label("avg_margin"),
                func.avg(SalesData.roi).label("avg_roi")
            ).filter(
                SalesData.user_id == user_id,
                SalesData.sale_dt >= date_from,
                SalesData.category.isnot(None),
                SalesData.margin.isnot(None)
            ).group_by(SalesData.category).all()

            for category, avg_margin, avg_roi in category_stats:
                if avg_margin < min_margin:
                    alert_data = {
                        "category": category,
                        "margin": float(avg_margin),
                        "threshold": float(min_margin),
                        "avg_roi": float(avg_roi) if avg_roi else None
                    }

                    existing_alert = db.query(NotificationLog).filter(
                        NotificationLog.user_id == user_id,
                        NotificationLog.type == "low_margin",
                        NotificationLog.message.contains(category),
                        NotificationLog.sent_at >= datetime.utcnow() - timedelta(hours=24)
                    ).first()

                    if not existing_alert:
                        sent = await telegram_service.send_alert(
                            notification_settings.telegram_chat_id,
                            "low_margin",
                            alert_data
                        )
                        
                        if sent:
                            log_entry = NotificationLog(
                                user_id=user_id,
                                type="low_margin",
                                message=f"Низкая маржа: {category}, маржа: {avg_margin:.1f}%"
                            )
                            db.add(log_entry)
                            alerts_sent.append({"type": "low_margin", "data": alert_data})

        db.commit()
        return alerts_sent

