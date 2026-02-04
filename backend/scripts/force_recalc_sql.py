import sys
import os
from sqlalchemy import text
from decimal import Decimal

# Add parent directory to path to import app
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.database import SessionLocal

def force_recalc_sql():
    db = SessionLocal()
    sku_name = "к 304 без крышки"
    try:
        print(f"Forcing SQL recalculation for SKU: '{sku_name}'")
        
        # Postgres SQL update to guarantee consistency
        query = text("""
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
        
        result = db.execute(query, {"sku": sku_name})
        db.commit()
        
        print(f"✅ Executed SQL update. Rows affected: {result.rowcount}")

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
    force_recalc_sql()
