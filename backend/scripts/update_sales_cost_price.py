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

def update_sales_costs():
    db = SessionLocal()
    try:
        # Get all cost prices
        cost_prices = db.query(CostPrice).all()
        print(f"Found {len(cost_prices)} CostPrice rules.")

        count_updated = 0

        for cp in cost_prices:
            print(f"Processing SKU: {cp.sku} (Cost: {cp.cost_price})")
            
            # Find SalesData records with this SKU and different cost price (or 0)
            # We specifically look for 0 or None to be safe, but user implied it should be this cost.
            # Let's update ALL records for this SKU to ensure consistency as per "User Global" memory interpretation of implied request context
            # actually better to just update 0/None to avoid overwriting history if they had different costs.
            # BUT user said "it has same cost as old record", which implies it was missing on new ones.
            
            # Let's count how many have 0
            sales_to_update = db.query(SalesData).filter(
                SalesData.sku == cp.sku,
                (SalesData.cost_price == 0) | (SalesData.cost_price == None)
            ).all()

            if sales_to_update:
                print(f"  Found {len(sales_to_update)} records with 0/None cost. Updating to {cp.cost_price}...")
                for sale in sales_to_update:
                    sale.cost_price = cp.cost_price
                    # We should also update profit?
                    # Profit = (price * qty) - (cost * qty) - expenses
                    # Re-calculating profit is complex because we need to sum expenses again if they are not stored as a total.
                    # In SalesData, 'profit' is a stored field.
                    # We can try to re-calc profit if we have all components.
                    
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
                    
                    cost = cp.cost_price * qty
                    new_profit = (price * qty) - cost - expenses
                    sale.profit = new_profit
                
                count_updated += len(sales_to_update)
                db.commit()
            else:
                print("  No records with 0 cost found.")

        print(f"✅ Total records updated: {count_updated}")

    except Exception as e:
        print(f"Error: {e}")
        db.rollback()
    finally:
        db.close()

if __name__ == "__main__":
    update_sales_costs()
