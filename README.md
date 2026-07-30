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

## Key design decision worth mentioning in an interview
Not every issue is "fixed" the same way, and the report is honest about that:
- **Fixed in place** (duplicates, inconsistent status casing) → resolved to 0.
- **Quarantined** (orphan foreign keys, invalid dates, impossible
  quantities/prices) → removed from the delivered dataset and logged with a
  reason, rather than deleted silently or guessed at.
- **Genuine data gaps** (missing email, missing country, unparseable dates)
  → cannot be fabricated, so they're explicitly flagged/standardized and
  reported as remaining gaps rather than falsely claimed as "resolved."

This distinction is intentional — inflating a single "% fixed" number by
quietly filling in guesses is exactly the kind of shortcut a real data
quality process shouldn't take.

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

## Resume bullets (ready to use)

**Short version (1 line):**
> Built a SQL + Python data quality pipeline that profiled and cleaned a
> 6,000+ row e-commerce dataset, resolving 100% of fixable/quarantinable
> issues (duplicates, orphan keys, invalid dates/values) while transparently
> flagging genuine data gaps for source-system follow-up.

**Full version (2-3 bullets, project section):**
> **Data Quality Audit & Cleaning Pipeline** — SQL, Python, Excel
> - Designed and built a SQL-based profiling and cleaning pipeline (SQLite)
>   for a 6,000+ row e-commerce dataset, detecting duplicates, orphan foreign
>   keys, invalid dates, and out-of-range values across customer and order
>   tables.
> - Implemented a quarantine-based cleaning strategy that removed 190
>   duplicate rows and flagged 468 invalid records to an auditable rejects
>   log instead of silent deletion, resolving 100% of fixable data quality
>   issues while preserving traceability.
> - Delivered results via an interactive Excel dashboard (formula-driven KPIs
>   and before/after charts) summarizing data quality improvement for
>   non-technical stakeholders.
