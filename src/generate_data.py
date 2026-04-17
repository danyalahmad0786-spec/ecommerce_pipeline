
import pandas as pd
import numpy as np
import random
import os
from datetime import datetime, timedelta

# ── Reproducibility ───────────────────────────────────────────────────────────
random.seed(42)
np.random.seed(42)

# ── Output directory ──────────────────────────────────────────────────────────
RAW_DIR = os.path.join(os.path.dirname(__file__), "..", "data", "raw")
os.makedirs(RAW_DIR, exist_ok=True)

# ── Helper: random date within a range ───────────────────────────────────────
def random_date(start: datetime, end: datetime) -> str:
    delta = end - start
    random_days = random.randint(0, delta.days)
    return (start + timedelta(days=random_days)).strftime("%Y-%m-%d")


# ══════════════════════════════════════════════════════════════════════════════
# 1. CUSTOMERS  (500 rows)
# ══════════════════════════════════════════════════════════════════════════════
CITIES   = ["Mumbai", "Delhi", "Bangalore", "Chennai", "Hyderabad",
            "Pune", "Kolkata", "Ahmedabad", "Jaipur", "Surat"]
SEGMENTS = ["Regular", "Premium", "VIP"]

first_names = ["Aarav", "Vivaan", "Aditya", "Vihaan", "Priya", "Ananya",
               "Rahul", "Sneha", "Rohan", "Pooja", "Arjun", "Neha",
               "Karan", "Divya", "Raj", "Meera", "Siddharth", "Riya"]
last_names  = ["Sharma", "Patel", "Singh", "Kumar", "Verma", "Gupta",
               "Shah", "Mehta", "Nair", "Reddy", "Joshi", "Yadav"]

customers = []
for i in range(1, 501):
    fname = random.choice(first_names)
    lname = random.choice(last_names)
    customers.append({
        "customer_id":   f"CUST{i:04d}",
        "name":          f"{fname} {lname}",
        "email":         f"{fname.lower()}.{lname.lower()}{i}@email.com",
        "phone":         f"+91-{random.randint(7000000000, 9999999999)}",
        "city":          random.choice(CITIES),
        "state":         "India",
        "segment":       random.choices(SEGMENTS, weights=[60, 30, 10])[0],
        "signup_date":   random_date(datetime(2020, 1, 1), datetime(2023, 1, 1)),
        # Intentionally inject ~3 % nulls for cleaning demo
        "age":           random.randint(18, 65) if random.random() > 0.03 else None,
    })

customers_df = pd.DataFrame(customers)
customers_df.to_csv(os.path.join(RAW_DIR, "customers.csv"), index=False)
print(f"✅ customers.csv  — {len(customers_df)} rows")


# ══════════════════════════════════════════════════════════════════════════════
# 2. PRODUCTS  (100 rows)
# ══════════════════════════════════════════════════════════════════════════════
CATEGORIES = {
    "Electronics":  ["Smartphone", "Laptop", "Headphones", "Smart Watch", "Tablet",
                     "Bluetooth Speaker", "Power Bank", "Webcam"],
    "Clothing":     ["T-Shirt", "Jeans", "Kurta", "Saree", "Jacket", "Sneakers",
                     "Sandals", "Formal Shirt"],
    "Home & Kitchen": ["Air Fryer", "Pressure Cooker", "Bed Sheet Set",
                       "Pillow Covers", "Water Bottle", "Lunch Box"],
    "Books":        ["Data Engineering", "Python Cookbook", "SQL Mastery",
                     "Fiction Novel", "Self-Help Guide"],
    "Sports":       ["Yoga Mat", "Dumbbells", "Cricket Bat", "Badminton Racket",
                     "Cycling Gloves"],
}

PRICE_RANGE = {
    "Electronics":    (999,  79999),
    "Clothing":       (299,   4999),
    "Home & Kitchen": (199,   6999),
    "Books":          ( 99,    999),
    "Sports":         (199,   4999),
}

products = []
pid = 1
for category, items in CATEGORIES.items():
    for item in items:
        lo, hi = PRICE_RANGE[category]
        cost_price = round(random.uniform(lo * 0.5, hi * 0.7), 2)
        sell_price = round(cost_price * random.uniform(1.2, 2.0), 2)
        products.append({
            "product_id":   f"PROD{pid:04d}",
            "product_name": item,
            "category":     category,
            "sub_category": item,
            "cost_price":   cost_price,
            "sell_price":   sell_price,
            "stock":        random.randint(10, 500),
            # ~2 % null brand for cleaning demo
            "brand":        random.choice(["BrandA","BrandB","BrandC","BrandD","BrandE"])
                            if random.random() > 0.02 else None,
        })
        pid += 1

# Pad to 100 products if fewer generated
while len(products) < 100:
    p = random.choice(products).copy()
    p["product_id"] = f"PROD{pid:04d}"
    pid += 1
    products.append(p)

products_df = pd.DataFrame(products[:100])
products_df.to_csv(os.path.join(RAW_DIR, "products.csv"), index=False)
print(f"✅ products.csv   — {len(products_df)} rows")


# ══════════════════════════════════════════════════════════════════════════════
# 3. ORDERS  (5 000 rows)
# ══════════════════════════════════════════════════════════════════════════════
STATUSES  = ["Delivered", "Shipped", "Processing", "Cancelled", "Returned"]
PAYMENTS  = ["Credit Card", "Debit Card", "UPI", "Net Banking", "Cash on Delivery"]
CHANNELS  = ["Website", "Mobile App", "Third-Party"]

cust_ids = customers_df["customer_id"].tolist()
prod_ids = products_df["product_id"].tolist()

orders = []
for i in range(1, 5001):
    pid_chosen = random.choice(prod_ids)
    product    = products_df[products_df["product_id"] == pid_chosen].iloc[0]
    qty        = random.randint(1, 5)
    unit_price = round(float(product["sell_price"]) * random.uniform(0.85, 1.05), 2)
    discount   = round(random.uniform(0, 0.30), 2)        # 0–30 % discount
    subtotal   = round(unit_price * qty * (1 - discount), 2)
    tax        = round(subtotal * 0.18, 2)                  # 18 % GST
    total      = round(subtotal + tax, 2)

    orders.append({
        "order_id":       f"ORD{i:05d}",
        "customer_id":    random.choice(cust_ids),
        "product_id":     pid_chosen,
        "order_date":     random_date(datetime(2022, 1, 1), datetime(2024, 6, 30)),
        "quantity":       qty,
        "unit_price":     unit_price,
        "discount":       discount,
        "subtotal":       subtotal,
        "tax":            tax,
        "total_amount":   total,
        "status":         random.choices(STATUSES, weights=[60,15,10,10,5])[0],
        "payment_method": random.choice(PAYMENTS),
        "channel":        random.choice(CHANNELS),
        # ~4 % null shipping_city for cleaning demo
        "shipping_city":  random.choice(CITIES) if random.random() > 0.04 else None,
    })

orders_df = pd.DataFrame(orders)
orders_df.to_csv(os.path.join(RAW_DIR, "orders.csv"), index=False)
print(f"✅ orders.csv     — {len(orders_df)} rows")
print("\n🎉 All raw data generated in  data/raw/")