"""
01_generate_messy_data.py

Generates a synthetic but realistic "messy" e-commerce dataset —
simulating what a raw data export from a production system often
looks like: duplicates, nulls, inconsistent formatting, invalid dates,
orphan foreign keys, and outliers.

This stands in for a Kaggle e-commerce dataset. Using a generator
(instead of a real Kaggle CSV) means the exact issue counts are known
and reproducible, which makes the before/after report in the pipeline
100% verifiable rather than eyeballed.

Output:
    data/raw_customers.csv
    data/raw_orders.csv
"""

import csv
import random

random.seed(42)

# ---------------------------------------------------------------------------
# Reference data
# ---------------------------------------------------------------------------
FIRST_NAMES = ["Aarav", "Vivaan", "Aditya", "Ishaan", "Kabir", "Riya", "Ananya",
               "Diya", "Saanvi", "Myra", "Rohan", "Kunal", "Neha", "Priya",
               "Arjun", "Sanya", "Karan", "Meera", "Tanvi", "Yash"]
LAST_NAMES = ["Sharma", "Verma", "Gupta", "Iyer", "Nair", "Rao", "Khatri",
              "Mehta", "Joshi", "Kapoor", "Reddy", "Choudhary", "Patel", "Singh"]
COUNTRIES = ["India", "India", "India", "USA", "UK", "UAE", "Singapore", "Germany"]
PRODUCTS = ["Wireless Mouse", "Bluetooth Speaker", "Laptop Stand", "USB-C Hub",
            "Mechanical Keyboard", "Webcam HD", "Desk Lamp", "Phone Case",
            "Power Bank", "Noise Cancelling Headphones"]
STATUS_VALUES_CLEAN = ["Shipped", "Delivered", "Cancelled", "Processing", "Returned"]
# messy/inconsistent casing + typo variants that a real export would contain
STATUS_VALUES_MESSY = ["shipped", "SHIPPED", "Shiped", "delivered", "DELIVERED",
                        "cancelled", "Cancel", "processing", "Processsing",
                        "returned", "RETURNED", "Shipped", "Delivered"]

N_CUSTOMERS = 1000
N_ORDERS = 5000

# ---------------------------------------------------------------------------
# Build clean customer records first, then deliberately corrupt a slice
# ---------------------------------------------------------------------------
customers = []
for cid in range(1, N_CUSTOMERS + 1):
    fn = random.choice(FIRST_NAMES)
    ln = random.choice(LAST_NAMES)
    name = f"{fn} {ln}"
    email = f"{fn.lower()}.{ln.lower()}{cid}@example.com"
    country = random.choice(COUNTRIES)
    year = random.choice([2022, 2023, 2024, 2025])
    month = random.randint(1, 12)
    day = random.randint(1, 28)
    signup_date = f"{year:04d}-{month:02d}-{day:02d}"
    customers.append({
        "customer_id": cid,
        "name": name,
        "email": email,
        "country": country,
        "signup_date": signup_date,
    })

# --- Inject issues into customers -------------------------------------------------
# 1) Exact duplicate rows (same customer_id re-appended) -> ~4% of rows
n_dupe_customers = int(N_CUSTOMERS * 0.04)
dupes = random.sample(customers, n_dupe_customers)
customers.extend([dict(d) for d in dupes])

# 2) Missing emails -> ~5%
for row in random.sample(customers, int(len(customers) * 0.05)):
    row["email"] = ""

# 3) Missing country -> ~3%
for row in random.sample(customers, int(len(customers) * 0.03)):
    row["country"] = ""

# 4) Malformed / inconsistent signup_date formats -> ~6%
malformed_pool = random.sample(customers, int(len(customers) * 0.06))
for row in malformed_pool:
    choice = random.random()
    y, m, d = row["signup_date"].split("-")
    if choice < 0.4:
        row["signup_date"] = f"{d}/{m}/{y}"          # DD/MM/YYYY instead of ISO
    elif choice < 0.7:
        row["signup_date"] = f"{y}-13-{d}"            # invalid month
    else:
        row["signup_date"] = ""                        # blank date

random.shuffle(customers)

# ---------------------------------------------------------------------------
# Build orders, some referencing customer_ids that don't exist (orphans)
# ---------------------------------------------------------------------------
valid_customer_ids = list(range(1, N_CUSTOMERS + 1))
orders = []
for oid in range(1, N_ORDERS + 1):
    cid = random.choice(valid_customer_ids)
    product = random.choice(PRODUCTS)
    quantity = random.randint(1, 5)
    price = round(random.uniform(299, 4999), 2)
    year = random.choice([2024, 2025])
    month = random.randint(1, 12)
    day = random.randint(1, 28)
    order_date = f"{year:04d}-{month:02d}-{day:02d}"
    status = random.choice(STATUS_VALUES_CLEAN)
    orders.append({
        "order_id": oid,
        "customer_id": cid,
        "product": product,
        "quantity": quantity,
        "price": price,
        "order_date": order_date,
        "status": status,
    })

# --- Inject issues into orders ------------------------------------------------
# 1) Duplicate order_id rows -> ~3%
n_dupe_orders = int(N_ORDERS * 0.03)
dupes_o = random.sample(orders, n_dupe_orders)
orders.extend([dict(d) for d in dupes_o])

# 2) Orphan foreign keys: customer_id that doesn't exist in customers -> ~2.5%
for row in random.sample(orders, int(len(orders) * 0.025)):
    row["customer_id"] = random.randint(9001, 9999)  # guaranteed not a real customer

# 3) Invalid / malformed order_date -> ~5%
for row in random.sample(orders, int(len(orders) * 0.05)):
    choice = random.random()
    y, m, d = row["order_date"].split("-")
    if choice < 0.5:
        row["order_date"] = f"{d}-{m}-{y}"             # DD-MM-YYYY instead of ISO
    else:
        row["order_date"] = f"{y}-02-30"                # impossible calendar date

# 4) Outliers / bad values: negative quantity, zero/negative price, absurd price -> ~3%
for row in random.sample(orders, int(len(orders) * 0.02)):
    row["quantity"] = -abs(row["quantity"])
for row in random.sample(orders, int(len(orders) * 0.015)):
    row["price"] = 0
for row in random.sample(orders, int(len(orders) * 0.01)):
    row["price"] = round(random.uniform(50000, 99999), 2)   # implausible outlier

# 5) Inconsistent status casing/typos -> ~10%
for row in random.sample(orders, int(len(orders) * 0.10)):
    row["status"] = random.choice(STATUS_VALUES_MESSY)

random.shuffle(orders)

# ---------------------------------------------------------------------------
# Write CSVs
# ---------------------------------------------------------------------------
with open("data/raw_customers.csv", "w", newline="", encoding="utf-8") as f:
    writer = csv.DictWriter(f, fieldnames=["customer_id", "name", "email", "country", "signup_date"])
    writer.writeheader()
    writer.writerows(customers)

with open("data/raw_orders.csv", "w", newline="", encoding="utf-8") as f:
    writer = csv.DictWriter(f, fieldnames=["order_id", "customer_id", "product", "quantity", "price", "order_date", "status"])
    writer.writeheader()
    writer.writerows(orders)

print(f"raw_customers.csv -> {len(customers)} rows")
print(f"raw_orders.csv    -> {len(orders)} rows")
