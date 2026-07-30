"""
02_run_pipeline.py

Runs the full Data Quality Audit & Cleaning Pipeline:
  1. Load raw CSVs into a SQLite database (staging tables, all TEXT).
  2. Run profiling queries -> capture "before" quality metrics.
  3. Run cleaning/validation SQL -> dedupe, standardize, quarantine bad rows.
  4. Run the same profiling logic on the cleaned tables -> "after" metrics.
  5. Write a quality_report.json/csv summarizing before -> after improvement.

Usage:
    python scripts/02_run_pipeline.py
"""

import sqlite3
import pandas as pd
import json
import os

DB_PATH = "output/data_quality.db"
SQL_DIR = "sql"
OUTPUT_DIR = "output"

os.makedirs(OUTPUT_DIR, exist_ok=True)
if os.path.exists(DB_PATH):
    os.remove(DB_PATH)

conn = sqlite3.connect(DB_PATH)
cur = conn.cursor()


def run_script(path):
    with open(path, "r", encoding="utf-8") as f:
        script = f.read()
    cur.executescript(script)
    conn.commit()


def scalar(query):
    return cur.execute(query).fetchone()[0]


# ---------------------------------------------------------------------------
# STEP 1: staging tables + load raw CSVs
# ---------------------------------------------------------------------------
run_script(f"{SQL_DIR}/01_create_staging_tables.sql")

customers_df = pd.read_csv("data/raw_customers.csv", dtype=str, keep_default_na=False)
orders_df = pd.read_csv("data/raw_orders.csv", dtype=str, keep_default_na=False)
customers_df.to_sql("raw_customers", conn, if_exists="append", index=False)
orders_df.to_sql("raw_orders", conn, if_exists="append", index=False)
conn.commit()

print(f"Loaded raw_customers: {len(customers_df)} rows")
print(f"Loaded raw_orders:    {len(orders_df)} rows")

# ---------------------------------------------------------------------------
# STEP 2: BEFORE metrics (profile raw data)
# ---------------------------------------------------------------------------
before = {}
before["total_customers"] = scalar("SELECT COUNT(*) FROM raw_customers")
before["total_orders"] = scalar("SELECT COUNT(*) FROM raw_orders")

before["duplicate_customer_rows"] = scalar("""
    SELECT COALESCE(SUM(c - 1), 0) FROM (
        SELECT COUNT(*) AS c FROM raw_customers GROUP BY customer_id HAVING COUNT(*) > 1
    )
""")
before["duplicate_order_rows"] = scalar("""
    SELECT COALESCE(SUM(c - 1), 0) FROM (
        SELECT COUNT(*) AS c FROM raw_orders GROUP BY order_id HAVING COUNT(*) > 1
    )
""")
before["missing_email"] = scalar("SELECT SUM(CASE WHEN TRIM(email)='' THEN 1 ELSE 0 END) FROM raw_customers")
before["missing_country"] = scalar("SELECT SUM(CASE WHEN TRIM(country)='' THEN 1 ELSE 0 END) FROM raw_customers")
before["missing_signup_date"] = scalar("SELECT SUM(CASE WHEN TRIM(signup_date)='' THEN 1 ELSE 0 END) FROM raw_customers")
before["invalid_signup_dates"] = scalar("""
    SELECT COUNT(*) FROM raw_customers
    WHERE signup_date IS NOT NULL AND TRIM(signup_date) != ''
      AND (signup_date NOT GLOB '[0-9][0-9][0-9][0-9]-[0-9][0-9]-[0-9][0-9]' OR date(signup_date) IS NULL)
""")
before["orphan_orders"] = scalar("""
    SELECT COUNT(*) FROM raw_orders o
    LEFT JOIN raw_customers c ON o.customer_id = c.customer_id
    WHERE c.customer_id IS NULL
""")
before["invalid_order_dates"] = scalar("""
    SELECT COUNT(*) FROM raw_orders
    WHERE order_date NOT GLOB '[0-9][0-9][0-9][0-9]-[0-9][0-9]-[0-9][0-9]' OR date(order_date) IS NULL
""")
before["negative_quantity"] = scalar("SELECT SUM(CASE WHEN CAST(quantity AS INTEGER) < 0 THEN 1 ELSE 0 END) FROM raw_orders")
before["non_positive_price"] = scalar("SELECT SUM(CASE WHEN CAST(price AS REAL) <= 0 THEN 1 ELSE 0 END) FROM raw_orders")
before["price_outliers"] = scalar("SELECT SUM(CASE WHEN CAST(price AS REAL) > 10000 THEN 1 ELSE 0 END) FROM raw_orders")
before["inconsistent_status"] = scalar("""
    SELECT COUNT(*) FROM raw_orders
    WHERE status NOT IN ('Shipped','Delivered','Cancelled','Processing','Returned')
""")

# ---------------------------------------------------------------------------
# STEP 3: clean + validate
# ---------------------------------------------------------------------------
run_script(f"{SQL_DIR}/03_clean_and_validate.sql")

after = {}
after["total_customers"] = scalar("SELECT COUNT(*) FROM clean_customers")
after["total_orders"] = scalar("SELECT COUNT(*) FROM clean_orders")

after["duplicate_customer_rows"] = scalar("""
    SELECT COALESCE(SUM(c - 1), 0) FROM (
        SELECT COUNT(*) AS c FROM clean_customers GROUP BY customer_id HAVING COUNT(*) > 1
    )
""")
after["duplicate_order_rows"] = scalar("""
    SELECT COALESCE(SUM(c - 1), 0) FROM (
        SELECT COUNT(*) AS c FROM clean_orders GROUP BY order_id HAVING COUNT(*) > 1
    )
""")
after["missing_email"] = scalar("SELECT SUM(CASE WHEN email IS NULL THEN 1 ELSE 0 END) FROM clean_customers")
after["missing_country"] = scalar("SELECT SUM(CASE WHEN country = 'Unknown' THEN 1 ELSE 0 END) FROM clean_customers")
after["missing_signup_date"] = scalar("SELECT SUM(CASE WHEN signup_date IS NULL THEN 1 ELSE 0 END) FROM clean_customers")

after["orphan_orders_remaining"] = scalar("""
    SELECT COUNT(*) FROM clean_orders o
    LEFT JOIN clean_customers c ON o.customer_id = c.customer_id
    WHERE c.customer_id IS NULL
""")
after["invalid_order_dates_remaining"] = scalar("""
    SELECT COUNT(*) FROM clean_orders
    WHERE order_date NOT GLOB '[0-9][0-9][0-9][0-9]-[0-9][0-9]-[0-9][0-9]' OR date(order_date) IS NULL
""")
after["negative_price_qty_remaining"] = scalar("""
    SELECT COUNT(*) FROM clean_orders WHERE quantity < 0 OR price <= 0 OR price > 10000
""")
after["inconsistent_status_remaining"] = scalar("SELECT COUNT(*) FROM clean_orders WHERE status='Unknown'")

after["orphan_orders_quarantined"] = scalar("SELECT COUNT(*) FROM order_rejects WHERE reject_reason='orphan_customer_id'")
after["invalid_dates_quarantined"] = scalar("SELECT COUNT(*) FROM order_rejects WHERE reject_reason='invalid_order_date'")
after["bad_price_qty_quarantined"] = scalar("SELECT COUNT(*) FROM order_rejects WHERE reject_reason='invalid_quantity_or_price'")
after["orders_quarantined_total"] = scalar("SELECT COUNT(*) FROM order_rejects")
after["customers_flagged_total"] = scalar("SELECT COUNT(*) FROM customer_rejects")

def pct(old, new_remaining):
    if not old:
        return 0.0
    fixed = old - new_remaining
    return round(100 * fixed / old, 1)

before_bad_price_qty = before["negative_quantity"] + before["non_positive_price"] + before["price_outliers"]

report_rows = [
    ("Duplicate customer rows",              before["duplicate_customer_rows"], after["duplicate_customer_rows"], pct(before["duplicate_customer_rows"], after["duplicate_customer_rows"])),
    ("Duplicate order rows",                 before["duplicate_order_rows"],    after["duplicate_order_rows"],    pct(before["duplicate_order_rows"], after["duplicate_order_rows"])),
    ("Orphan orders (invalid customer FK)",  before["orphan_orders"],           after["orphan_orders_remaining"], pct(before["orphan_orders"], after["orphan_orders_remaining"])),
    ("Invalid order dates",                  before["invalid_order_dates"],     after["invalid_order_dates_remaining"], pct(before["invalid_order_dates"], after["invalid_order_dates_remaining"])),
    ("Negative qty / invalid price rows",    before_bad_price_qty,              after["negative_price_qty_remaining"],  pct(before_bad_price_qty, after["negative_price_qty_remaining"])),
    ("Inconsistent order status values",     before["inconsistent_status"],     after["inconsistent_status_remaining"], pct(before["inconsistent_status"], after["inconsistent_status_remaining"])),
    ("Missing customer country",             before["missing_country"],         after["missing_country"], 0.0),
    ("Missing customer emails",              before["missing_email"],           after["missing_email"], 0.0),
    ("Unparseable signup dates",             before["invalid_signup_dates"],    after["missing_signup_date"], 0.0),
]

quality_report_df = pd.DataFrame(report_rows, columns=["Quality Issue", "Before (count)", "After (count)", "% Resolved"])

resolvable_rows = report_rows[:6]
total_issues_before = sum(r[1] for r in resolvable_rows)
total_issues_after = sum(r[2] for r in resolvable_rows)
overall_pct_resolved = round(100 * (total_issues_before - total_issues_after) / total_issues_before, 1)

summary = {
    "raw_customer_rows": before["total_customers"],
    "raw_order_rows": before["total_orders"],
    "clean_customer_rows": after["total_customers"],
    "clean_order_rows": after["total_orders"],
    "customers_deduplicated": before["duplicate_customer_rows"],
    "orders_deduplicated": before["duplicate_order_rows"],
    "orders_quarantined": after["orders_quarantined_total"],
    "customers_flagged_for_review": after["customers_flagged_total"],
    "total_issues_before": total_issues_before,
    "total_issues_after": total_issues_after,
    "overall_pct_resolved": overall_pct_resolved,
    "genuine_data_gaps_flagged": before["missing_email"] + before["missing_country"] + before["invalid_signup_dates"],
}

print("\n=== SUMMARY ===")
for k, v in summary.items():
    print(f"{k}: {v}")

print("\n=== QUALITY REPORT ===")
print(quality_report_df.to_string(index=False))

# ---------------------------------------------------------------------------
# STEP 6: export everything needed for the Excel dashboard
# ---------------------------------------------------------------------------
quality_report_df.to_csv(f"{OUTPUT_DIR}/quality_report.csv", index=False)
with open(f"{OUTPUT_DIR}/summary.json", "w") as f:
    json.dump(summary, f, indent=2)

pd.read_sql("SELECT * FROM clean_customers LIMIT 200", conn).to_csv(f"{OUTPUT_DIR}/clean_customers_sample.csv", index=False)
pd.read_sql("SELECT * FROM clean_orders LIMIT 200", conn).to_csv(f"{OUTPUT_DIR}/clean_orders_sample.csv", index=False)
pd.read_sql("SELECT * FROM order_rejects", conn).to_csv(f"{OUTPUT_DIR}/order_rejects.csv", index=False)
pd.read_sql("SELECT * FROM customer_rejects", conn).to_csv(f"{OUTPUT_DIR}/customer_rejects.csv", index=False)
pd.read_sql("SELECT * FROM raw_customers LIMIT 200", conn).to_csv(f"{OUTPUT_DIR}/raw_customers_sample.csv", index=False)
pd.read_sql("SELECT * FROM raw_orders LIMIT 200", conn).to_csv(f"{OUTPUT_DIR}/raw_orders_sample.csv", index=False)

conn.close()
print(f"\nAll outputs written to {OUTPUT_DIR}/")
