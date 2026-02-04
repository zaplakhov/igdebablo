import sys
import os
from sqlalchemy import text
from decimal import Decimal

# Add parent directory to path to import app
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.database import SessionLocal
from app.models.cost_price import CostPrice
from app.models.user import User

def add_cost_price(sku_name, price_val):
    db = SessionLocal()
    try:
        print(f"Adding CostPrice for SKU: '{sku_name}' with value {price_val}")
        
        # Get user (assuming first user or admin for now, commonly ID 1)
        user = db.query(User).first()
        if not user:
            print("No users found!")
            return

        print(f"For User ID: {user.id} ({user.email})")

        # Check if exists
        cost_price = db.query(CostPrice).filter(CostPrice.sku == sku_name, CostPrice.user_id == user.id).first()
        
        if cost_price:
            print(f"Updating existing record. Old: {cost_price.cost_price}")
            cost_price.cost_price = price_val
        else:
            print("Creating new record.")
            cost_price = CostPrice(
                user_id=user.id,
                sku=sku_name,
                cost_price=price_val
            )
            db.add(cost_price)
        
        db.commit()
        print("✅ Successfully saved.")

    except Exception as e:
        print(f"Error: {e}")
        db.rollback()
    finally:
        db.close()

if __name__ == "__main__":
    add_cost_price("к303 без крышки", 125.00)
