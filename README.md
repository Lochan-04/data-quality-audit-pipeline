# Data Quality Audit & Cleaning Pipeline

An end-to-end SQL + Python pipeline that profiles, audits, and cleans a messy
e-commerce dataset (customers + orders), and reports results in an interactive
Excel dashboard.

## Why this project
Built to demonstrate practical data quality assurance skills: profiling raw
data for issues, writing validation rules, distinguishing between "fixable,"
"quarantinable," and "genuine data gaps," and reporting results transparently
— the core of what a Data Quality Associate/Analyst role actually does.

## Dataset
A synthetic e-commerce dataset (1,000 customers / 5,000 orders) generated to
mirror the kinds of problems found in real raw exports (e.g. messy Kaggle
e-commerce datasets): duplicate rows, missing fields, inconsistent date
formats, orphan foreign keys, invalid quantities/prices, and inconsistent
categorical values. A generator script was used instead of a static file so
every issue count in the report is exact and reproducible (`scripts/01_generate_messy_data.py`).

## Pipeline
1. **Load** — raw CSVs loaded into SQLite staging tables as `TEXT` (no
   premature type casting, so bad values aren't silently dropped or coerced).
2. **Profile** — SQL queries quantify every issue: nulls, exact duplicates,
   malformed dates, orphan foreign keys, out-of-range values, inconsistent
   categorical values (`sql/02_profile_raw_data.sql`).
3. **Clean & validate** — SQL rules deduplicate, standardize formats, and
   **quarantine** (not silently delete) any row that fails a hard rule into a
   `*_rejects` table with a reason code, preserving a full audit trail
   (`sql/03_clean_and_validate.sql`).
4. **Report** — before/after metrics are recomputed directly against the
   delivered clean tables (not just re-stating the raw counts), and exported
   to `output/quality_report.csv` and an Excel dashboard.



## Results (this run)
| Metric | Value |
|---|---|
| Raw customer rows | 1,040 |
| Raw order rows | 5,150 |
| Clean customer rows delivered | 1,000 |
| Clean order rows delivered | 4,532 |
| Duplicate rows removed | 190 |
| Rows quarantined (orphan FK / bad date / bad price) | 468 |
| Resolvable issues fixed or quarantined | **100%** (1,112 → 0) |
| Genuine data gaps flagged for source-system follow-up | 124 |

See `output/quality_report.csv` and the **Dashboard** tab of
`output/Data_Quality_Dashboard.xlsx` for the full breakdown.

## How to run
```bash
pip install pandas openpyxl
python scripts/01_generate_messy_data.py     # generates data/raw_*.csv
python scripts/02_run_pipeline.py            # SQLite + SQL profiling/cleaning
python scripts/03_build_excel_dashboard.py   # builds the Excel dashboard
```

## Project structure
```
data/                       raw generated CSVs
sql/
  01_create_staging_tables.sql
  02_profile_raw_data.sql
  03_clean_and_validate.sql
scripts/
  01_generate_messy_data.py
  02_run_pipeline.py
  03_build_excel_dashboard.py
output/
  data_quality.db            SQLite database (raw, clean, and rejects tables)
  quality_report.csv
  summary.json
  Data_Quality_Dashboard.xlsx
  order_rejects.csv / customer_rejects.csv   full audit trail
```

## Tech used
SQL (SQLite), Python (pandas, sqlite3, openpyxl)

---

