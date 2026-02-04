import sys
import os
from sqlalchemy import text
from decimal import Decimal

# Add parent directory to path to import app
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.database import SessionLocal
from app.models.cost_price import CostPrice
from app.models.sales_data import SalesData

def check_k304():
    db = SessionLocal()
    sku_name = "к 304 без крышки"
    try:
        print(f"Checking for SKU: '{sku_name}'")
        
        # 1. Check CostPrice
        cost_price = db.query(CostPrice).filter(CostPrice.sku == sku_name).first()
        if cost_price:
            print(f"✅ Found in CostPrice table: cost_price = {cost_price.cost_price}")
        else:
            print(f"❌ Not found in CostPrice table")

        # 2. Check SalesData stats
        sales_query = db.query(SalesData).filter(SalesData.sku == sku_name)
        count = sales_query.count()
        print(f"Total records: {count}")
        
        # Check sums
        # We'll fetch all and sum in python to be precise with logic
        sales = sales_query.all()
        
        total_rev = Decimal(0)
        total_exp = Decimal(0)
        total_profit_db = Decimal(0)
        total_cost_calc = Decimal(0)
        
        cost_val = cost_price.cost_price if cost_price else Decimal(0)
        
        for sale in sales:
            price = sale.price or Decimal(0)
            qty = sale.quantity
            
            total_rev += price * qty
            
            expenses = (
                (sale.commission or Decimal(0)) +
                (sale.logistics or Decimal(0)) +
                (sale.storage_fee or Decimal(0)) +
                abs(sale.penalty or Decimal(0)) +
                (sale.acquiring_fee or Decimal(0)) +
                (sale.advertising or Decimal(0)) +
                (sale.cashback_commission_change or Decimal(0))
            )
            total_exp += expenses
            
            total_profit_db += (sale.profit or Decimal(0))
            total_cost_calc += cost_val * qty

        print(f"--- Stats from DB ---")
        print(f"Total Revenue: {total_rev}")
        print(f"Total Expenses: {total_exp}")
        print(f"Total Profit (stored): {total_profit_db}")
        print(f"Implied Cost (if profit correct): {total_rev - total_exp - total_profit_db}")
        
        print(f"--- Recalculation Check ---")
        recalc_profit = total_rev - total_cost_calc - total_exp
        print(f"Recalculated Profit (Rev - Cost({cost_val}) - Exp): {recalc_profit}")
        print(f"Difference (Stored - Recalc): {total_profit_db - recalc_profit}")

    except Exception as e:
        print(f"Error: {e}")
    finally:
        db.close()

if __name__ == "__main__":
    check_k304()
