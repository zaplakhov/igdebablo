import sys
import os
from sqlalchemy import text
from decimal import Decimal

# Add parent directory to path to import app
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.database import SessionLocal

def force_update_cost_and_recalc():
    db = SessionLocal()
    sku_name = "к 304 без крышки"
    cost_val = Decimal("125.00")
    
    try:
        print(f"Forcing SQL COST update and recalculation for SKU: '{sku_name}'")
        
        
        # 0. Update CostPrice table
        update_cp_query = text("""
            INSERT INTO cost_prices (sku, user_id, cost_price) 
            SELECT :sku, id, :cost FROM users WHERE email = 'admin@igdebablo.ru'
            ON CONFLICT (user_id, sku) DO UPDATE SET cost_price = :cost
        """)
        # Note: assuming admin user exists. If not, this might fail or do nothing. 
        # Safer to just update if exists or simple upsert logic if we knew user_id. 
        # Simplified: Update all existing cost_prices for this SKU
        update_cp_simple = text("UPDATE cost_prices SET cost_price = :cost WHERE sku = :sku")
        db.execute(update_cp_simple, {"cost": cost_val, "sku": sku_name})
        print(f"✅ Updated CostPrice table.")

        # 1. Force update Cost Price in SalesData
        update_cost_query = text("""
            UPDATE sales_data
            SET cost_price = :cost
            WHERE sku = :sku
        """)
        res1 = db.execute(update_cost_query, {"cost": cost_val, "sku": sku_name})
        print(f"✅ Updated cost_price. Rows affected: {res1.rowcount}")

        # 2. Recalculate Profit
        update_profit_query = text("""
            UPDATE sales_data
            SET profit = (price * quantity) - (cost_price * quantity) - (
                COALESCE(commission, 0) + 
                COALESCE(logistics, 0) + 
                COALESCE(storage_fee, 0) + 
                ABS(COALESCE(penalty, 0)) + 
                COALESCE(acquiring_fee, 0) + 
                COALESCE(advertising, 0) + 
                COALESCE(cashback_commission_change, 0)
            )
            WHERE sku = :sku
        """)
        
        res2 = db.execute(update_profit_query, {"sku": sku_name})
        db.commit()
        
        print(f"✅ Recalculated profit. Rows affected: {res2.rowcount}")

        # Check sample result
        check_query = text("""
            SELECT sale_dt, price, quantity, cost_price, profit 
            FROM sales_data 
            WHERE sku = :sku 
            ORDER BY sale_dt DESC 
            LIMIT 5
        """)
        samples = db.execute(check_query, {"sku": sku_name}).fetchall()
        print("\nLatest 5 records:")
        for s in samples:
            print(f"Date: {s[0]}, Price: {s[1]}, Qty: {s[2]}, Cost: {s[3]}, Profit: {s[4]}")

    except Exception as e:
        print(f"Error: {e}")
        db.rollback()
    finally:
        db.close()

if __name__ == "__main__":
    force_update_cost_and_recalc()
