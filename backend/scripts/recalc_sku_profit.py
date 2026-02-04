import sys
import os
from sqlalchemy import text
from decimal import Decimal

# Add parent directory to path to import app
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.database import SessionLocal
from app.models.cost_price import CostPrice
from app.models.sales_data import SalesData

def recalc_sku_profit(sku_name, correct_cost):
    db = SessionLocal()
    try:
        print(f"Recalculating profit for SKU: '{sku_name}' using Cost: {correct_cost}")
        
        # Get all records for this SKU
        # We process in batches to avoid memory issues if there are many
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
                # Update cost just in case
                sale.cost_price = correct_cost
                
                price = sale.price or Decimal(0)
                qty = sale.quantity
                
                # Sum expenses
                expenses = (
                    (sale.commission or Decimal(0)) +
                    (sale.logistics or Decimal(0)) +
                    (sale.storage_fee or Decimal(0)) +
                    abs(sale.penalty or Decimal(0)) +
                    (sale.acquiring_fee or Decimal(0)) +
                    (sale.advertising or Decimal(0)) +
                    (sale.cashback_commission_change or Decimal(0))
                )
                
                # Calculate profit
                # Profit = Revenue - Cost - Expenses
                # Cost is total cost for the quantity (cost_price * qty)
                # Note: if it's a return (qty < 0), logic handles it:
                # Revenue negative, Cost negative (recovered), Expenses usually specific to return
                cost_total = correct_cost * qty
                new_profit = (price * qty) - cost_total - expenses
                
                sale.profit = new_profit
            
            db.commit()
            total_processed += len(sales)
            print(f"  Processed {total_processed} records...")
            offset += limit

        print(f"✅ Finished. Total records updated: {total_processed}")

    except Exception as e:
        print(f"Error: {e}")
        db.rollback()
    finally:
        db.close()

if __name__ == "__main__":
    # Cost for "к303 без крышки" is 125.00
    recalc_sku_profit("к303 без крышки", Decimal("125.00"))
