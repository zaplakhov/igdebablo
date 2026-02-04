import sys
import os
from sqlalchemy import text
from decimal import Decimal

# Add parent directory to path to import app
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.database import SessionLocal
from app.models.sales_data import SalesData

def check_k304_expenses_breakdown():
    db = SessionLocal()
    sku_name = "к 304 без крышки"
    try:
        print(f"--- Детализация расходов для '{sku_name}' ---")
        
        # Fetch all sales
        sales = db.query(SalesData).filter(SalesData.sku == sku_name).all()
        
        total_commission = Decimal(0)
        total_logistics = Decimal(0)
        total_storage = Decimal(0)
        total_penalty = Decimal(0)
        total_acquiring = Decimal(0)
        total_advertising = Decimal(0)
        total_cashback = Decimal(0)
        
        total_revenue = Decimal(0)
        total_cost_calc = Decimal(0)
        total_profit_db = Decimal(0)
        
        count = len(sales)
        qty_sum = 0
        
        for sale in sales:
            qty = sale.quantity
            qty_sum += qty
            total_revenue += (sale.price or Decimal(0)) * qty
            total_profit_db += (sale.profit or Decimal(0))
            if sale.cost_price:
                total_cost_calc += sale.cost_price * qty
            
            # Expenses
            total_commission += (sale.commission or Decimal(0))
            total_logistics += (sale.logistics or Decimal(0))
            total_storage += (sale.storage_fee or Decimal(0))
            total_penalty += abs(sale.penalty or Decimal(0))
            total_acquiring += (sale.acquiring_fee or Decimal(0))
            total_advertising += (sale.advertising or Decimal(0))
            total_cashback += (sale.cashback_commission_change or Decimal(0))

        total_expenses = (
            total_commission + total_logistics + total_storage + 
            total_penalty + total_acquiring + total_advertising + total_cashback
        )

        print(f"Всего записей: {count}")
        print(f"Количество товара (шт): {qty_sum}")
        print("-" * 30)
        print(f"ВЫРУЧКА (Revenue): {total_revenue:,.2f} ₽")
        print("-" * 30)
        print(f"РАСХОДЫ (Expenses): {total_expenses:,.2f} ₽")
        print(f"  • Комиссия WB:     {total_commission:,.2f} ₽")
        print(f"  • Логистика:       {total_logistics:,.2f} ₽")
        print(f"  • Хранение:        {total_storage:,.2f} ₽")
        print(f"  • Штрафы:          {total_penalty:,.2f} ₽")
        print(f"  • Эквайринг:       {total_acquiring:,.2f} ₽")
        print(f"  • Реклама:         {total_advertising:,.2f} ₽")
        print(f"  • СПП/Кэшбэк:      {total_cashback:,.2f} ₽")
        print("-" * 30)
        print(f"СЕБЕСТОИМОСТЬ (Cost): {total_cost_calc:,.2f} ₽ (по базе)")
        print("-" * 30)
        print(f"ПРИБЫЛЬ (Profit): {total_profit_db:,.2f} ₽ (хран. в БД)")
        
        recalc_profit = total_revenue - total_cost_calc - total_expenses
        print(f"ПРИБЫЛЬ (Расчетная): {recalc_profit:,.2f} ₽")
        
        if abs(total_profit_db - recalc_profit) > 1:
            print(f"⚠️ РАСХОЖДЕНИЕ В ПРИБЫЛИ: {total_profit_db - recalc_profit:,.2f} ₽")
        else:
            print("✅ Расчет сходится.")

    except Exception as e:
        print(f"Error: {e}")
    finally:
        db.close()

if __name__ == "__main__":
    check_k304_expenses_breakdown()
