import sys
import os
from sqlalchemy import text
from decimal import Decimal

# Add parent directory to path to import app
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.database import SessionLocal
from app.models.cost_price import CostPrice
from app.models.sales_data import SalesData

def check_sku(sku_name):
    db = SessionLocal()
    try:
        print(f"Checking for SKU: '{sku_name}'")
        
        # 1. Check CostPrice
        cost_price = db.query(CostPrice).filter(CostPrice.sku == sku_name).first()
        if cost_price:
            print(f"✅ Found in CostPrice table: cost_price = {cost_price.cost_price}")
        else:
            print(f"❌ Not found in CostPrice table (Global setting for this SKU)")

        # 2. Check SalesData
        sales_query = db.query(SalesData).filter(SalesData.sku == sku_name)
        sales_count = sales_query.count()
        print(f"Found {sales_count} records in SalesData for this SKU")
        
        if sales_count > 0:
            # Check cost_price in SalesData
            sales_with_cost = sales_query.filter(SalesData.cost_price > 0).count()
            print(f"Records with cost_price > 0: {sales_with_cost}")

            # Check other expenses
            sales_with_commission = sales_query.filter(SalesData.commission > 0).count()
            sales_with_logistics = sales_query.filter(SalesData.logistics > 0).count()
            print(f"Records with commission > 0: {sales_with_commission}")
            print(f"Records with logistics > 0: {sales_with_logistics}")
            
            # Show a sample
            sample = sales_query.order_by(SalesData.sale_dt.desc()).first()
            if sample:
                print(f"\nSample record ID {sample.id} (Latest):")
                print(f"  Date: {sample.sale_dt}")
                print(f"  Price: {sample.price}")
                print(f"  Quantity: {sample.quantity}")
                print(f"  Cost Price: {sample.cost_price}")
                print(f"  Commission: {sample.commission}")
                print(f"  Logistics: {sample.logistics}")
                print(f"  Storage Fee: {sample.storage_fee}")
                print(f"  Advertising: {sample.advertising}")
                print(f"  Penalty: {sample.penalty}")

    except Exception as e:
        print(f"Error: {e}")
    finally:
        db.close()

if __name__ == "__main__":
    check_sku("к303 без крышки")
