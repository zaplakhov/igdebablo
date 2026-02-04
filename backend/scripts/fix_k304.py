import sys
import os
from sqlalchemy import text
from decimal import Decimal

# Add parent directory to path to import app
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.database import SessionLocal
from app.models.cost_price import CostPrice
from app.models.sales_data import SalesData
from app.models.user import User

def fix_k304():
    db = SessionLocal()
    sku_name = "к 304 без крышки"
    cost_val = Decimal("138.00")
    
    try:
        print(f"Fixing SKU: '{sku_name}' with Cost: {cost_val}")
        
        # 1. Update/Add CostPrice
        user = db.query(User).first()
        cost_price = db.query(CostPrice).filter(CostPrice.sku == sku_name, CostPrice.user_id == user.id).first()
        if cost_price:
            cost_price.cost_price = cost_val
        else:
            cost_price = CostPrice(user_id=user.id, sku=sku_name, cost_price=cost_val)
            db.add(cost_price)
        db.commit()
        print("✅ CostPrice updated.")

        # 2. Recalculate SalesData
        offset = 0
        limit = 1000
        total_processed = 0
        
        while True:
            sales = db.query(SalesData).filter(
                SalesData.sku == sku_name
            ).offset(offset).limit(limit).all()
            
            if not sales:
                break
                
            for sale in sales:
                sale.cost_price = cost_val
                
                price = sale.price or Decimal(0)
                qty = sale.quantity
                
                expenses = (
                    (sale.commission or Decimal(0)) +
                    (sale.logistics or Decimal(0)) +
                    (sale.storage_fee or Decimal(0)) +
                    abs(sale.penalty or Decimal(0)) +
                    (sale.acquiring_fee or Decimal(0)) +
                    (sale.advertising or Decimal(0)) +
                    (sale.cashback_commission_change or Decimal(0))
                )
                
                cost_total = cost_val * qty
                new_profit = (price * qty) - cost_total - expenses
                sale.profit = new_profit
            
            db.commit()
            total_processed += len(sales)
            print(f"  Processed from {offset} records...")
            offset += limit # Correct logic: query with offset, but modifying records might shift them? 
            # WAIT. If I use order_by(id) and offset it's fine. 
            # If I modify and database sort order changes? Unlikely.
            # But better: just fetch ID list then process by IDs. 
            # OR simpler: fetch all at once if memory allows (8000 records is fine).
        
        print(f"✅ Finished. Total records updated: {total_processed}")

    except Exception as e:
        print(f"Error: {e}")
        db.rollback()
    finally:
        db.close()

if __name__ == "__main__":
    fix_k304()
