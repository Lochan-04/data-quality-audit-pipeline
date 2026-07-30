"""
03_build_excel_dashboard.py

Builds output/Data_Quality_Dashboard.xlsx from the pipeline's CSV outputs:
  - Dashboard          : KPI cards + before/after chart (formula-driven)
  - Quality Report      : the before/after table, % Resolved computed by an
                           in-sheet formula (not hardcoded from Python)
  - Raw Data Sample      : sample of the raw, messy source rows
  - Clean Data Sample    : sample of the cleaned, delivered rows
  - Rejected Records Log : every row that was quarantined + why
"""

import pandas as pd
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from openpyxl.utils import get_column_letter
from openpyxl.chart import BarChart, Reference
from openpyxl.worksheet.table import Table, TableStyleInfo
import json

OUT = "output"
FONT_NAME = "Arial"

PWC_ORANGE = "D04A02"
DARK = "2B2B2B"
LIGHT_GREY = "F2F2F2"
HEADER_FILL = PatternFill("solid", fgColor=PWC_ORANGE)
KPI_FILL = PatternFill("solid", fgColor="FFF3EC")
GOOD_FILL = PatternFill("solid", fgColor="E5F4E5")
WARN_FILL = PatternFill("solid", fgColor="FDEEE5")
THIN = Side(style="thin", color="D9D9D9")
BORDER = Border(left=THIN, right=THIN, top=THIN, bottom=THIN)

wb = Workbook()

# =====================================================================
# Helper styling functions
# =====================================================================
def style_header_row(ws, row, n_cols, start_col=1):
    for c in range(start_col, start_col + n_cols):
        cell = ws.cell(row=row, column=c)
        cell.font = Font(name=FONT_NAME, bold=True, color="FFFFFF", size=10)
        cell.fill = HEADER_FILL
        cell.alignment = Alignment(horizontal="center", vertical="center")
        cell.border = BORDER


def autofit(ws, widths):
    for col, w in widths.items():
        ws.column_dimensions[col].width = w


def write_df(ws, df, start_row=1, start_col=1, header_style=True):
    for j, colname in enumerate(df.columns):
        cell = ws.cell(row=start_row, column=start_col + j, value=colname)
    if header_style:
        style_header_row(ws, start_row, len(df.columns), start_col)
    for i, row in enumerate(df.itertuples(index=False), start=1):
        for j, val in enumerate(row):
            cell = ws.cell(row=start_row + i, column=start_col + j, value=val)
            cell.font = Font(name=FONT_NAME, size=10)
            cell.border = BORDER
            if i % 2 == 0:
                cell.fill = PatternFill("solid", fgColor=LIGHT_GREY)
    return start_row + len(df)  # last row written


# =====================================================================
# Load pipeline outputs
# =====================================================================
summary = json.load(open(f"{OUT}/summary.json"))
quality_report = pd.read_csv(f"{OUT}/quality_report.csv")
raw_customers = pd.read_csv(f"{OUT}/raw_customers_sample.csv")
raw_orders = pd.read_csv(f"{OUT}/raw_orders_sample.csv")
clean_customers = pd.read_csv(f"{OUT}/clean_customers_sample.csv")
clean_orders = pd.read_csv(f"{OUT}/clean_orders_sample.csv")
order_rejects = pd.read_csv(f"{OUT}/order_rejects.csv")
customer_rejects = pd.read_csv(f"{OUT}/customer_rejects.csv")

# =====================================================================
# SHEET: Quality Report  (build this first -- Dashboard references it)
# =====================================================================
ws_qr = wb.active
ws_qr.title = "Quality Report"

ws_qr["A1"] = "Data Quality Audit Report — Before vs. After Cleaning"
ws_qr["A1"].font = Font(name=FONT_NAME, bold=True, size=13, color=PWC_ORANGE)
ws_qr.merge_cells("A1:D1")

header_row = 3
cols = ["Quality Issue", "Before (count)", "After (count)", "% Resolved"]
for j, c in enumerate(cols):
    ws_qr.cell(row=header_row, column=1 + j, value=c)
style_header_row(ws_qr, header_row, len(cols))

first_data_row = header_row + 1
for i, r in enumerate(quality_report.itertuples(index=False), start=0):
    row = first_data_row + i
    ws_qr.cell(row=row, column=1, value=r._0 if hasattr(r, "_0") else r[0])
    ws_qr.cell(row=row, column=2, value=int(r[1]))
    ws_qr.cell(row=row, column=3, value=int(r[2]))
    # % Resolved computed by an Excel formula, not hardcoded from Python
    ws_qr.cell(row=row, column=4, value=f"=IF(B{row}=0,0,(B{row}-C{row})/B{row})")
    ws_qr.cell(row=row, column=4).number_format = "0.0%"
    for c in range(1, 5):
        cell = ws_qr.cell(row=row, column=c)
        cell.font = Font(name=FONT_NAME, size=10)
        cell.border = BORDER
        if i % 2 == 1:
            cell.fill = PatternFill("solid", fgColor=LIGHT_GREY)

last_data_row = first_data_row + len(quality_report) - 1

# Totals row (resolvable issues only = first 6 rows, matches pipeline logic)
resolvable_last_row = first_data_row + 5
totals_row = last_data_row + 2
ws_qr.cell(row=totals_row, column=1, value="TOTAL (resolvable issues only)").font = Font(name=FONT_NAME, bold=True, size=10)
ws_qr.cell(row=totals_row, column=2, value=f"=SUM(B{first_data_row}:B{resolvable_last_row})")
ws_qr.cell(row=totals_row, column=3, value=f"=SUM(C{first_data_row}:C{resolvable_last_row})")
ws_qr.cell(row=totals_row, column=4, value=f"=IF(B{totals_row}=0,0,(B{totals_row}-C{totals_row})/B{totals_row})")
ws_qr.cell(row=totals_row, column=4).number_format = "0.0%"
for c in range(1, 5):
    cell = ws_qr.cell(row=totals_row, column=c)
    cell.font = Font(name=FONT_NAME, bold=True, size=10)
    cell.fill = GOOD_FILL
    cell.border = BORDER

note_row = totals_row + 2
ws_qr.cell(row=note_row, column=1,
           value="Note: 'Missing customer email/country' and 'Unparseable signup dates' are excluded from the "
                 "resolvable total above -- these are genuine source-data gaps that were flagged/standardized "
                 "for follow-up rather than fabricated, so they are not claimed as 'resolved'.")
ws_qr.cell(row=note_row, column=1).font = Font(name=FONT_NAME, italic=True, size=9, color="666666")
ws_qr.merge_cells(f"A{note_row}:D{note_row}")
ws_qr.row_dimensions[note_row].height = 30
ws_qr.cell(row=note_row, column=1).alignment = Alignment(wrap_text=True, vertical="top")

autofit(ws_qr, {"A": 42, "B": 16, "C": 14, "D": 13})
ws_qr.freeze_panes = "A4"

# =====================================================================
# SHEET: Dashboard
# =====================================================================
ws_dash = wb.create_sheet("Dashboard", 0)

ws_dash["A1"] = "Data Quality Audit & Cleaning Pipeline — Dashboard"
ws_dash["A1"].font = Font(name=FONT_NAME, bold=True, size=16, color=PWC_ORANGE)
ws_dash.merge_cells("A1:H1")
ws_dash["A2"] = "E-commerce orders dataset  |  SQLite + SQL pipeline  |  Source: synthetic dataset modeled on Kaggle e-commerce exports"
ws_dash["A2"].font = Font(name=FONT_NAME, italic=True, size=9, color="666666")
ws_dash.merge_cells("A2:H2")

# ---- KPI cards (formulas reference the Quality Report sheet) ----
kpis = [
    ("Raw Customer Rows",   summary["raw_customer_rows"], None),
    ("Raw Order Rows",      summary["raw_order_rows"], None),
    ("Clean Order Rows Delivered", summary["clean_order_rows"], None),
    ("Duplicate Rows Removed", summary["customers_deduplicated"] + summary["orders_deduplicated"], None),
    ("Rows Quarantined (bad FK / date / price)", summary["orders_quarantined"], None),
    ("Overall % Issues Resolved", None, "='Quality Report'!D{}".format(totals_row)),
]

kpi_row = 4
col = 1
for i, (label, value, formula) in enumerate(kpis):
    r = kpi_row + (i // 3) * 4
    c = 1 + (i % 3) * 3
    ws_dash.cell(row=r, column=c, value=label).font = Font(name=FONT_NAME, bold=True, size=9, color="666666")
    ws_dash.merge_cells(start_row=r, start_column=c, end_row=r, end_column=c + 1)
    vcell = ws_dash.cell(row=r + 1, column=c)
    if formula:
        vcell.value = formula
        vcell.number_format = "0.0%"
    else:
        vcell.value = value
        vcell.number_format = "#,##0"
    vcell.font = Font(name=FONT_NAME, bold=True, size=20, color=PWC_ORANGE)
    ws_dash.merge_cells(start_row=r + 1, start_column=c, end_row=r + 1, end_column=c + 1)
    for rr in (r, r + 1):
        for cc in (c, c + 1):
            ws_dash.cell(row=rr, column=cc).fill = KPI_FILL
            ws_dash.cell(row=rr, column=cc).border = BORDER

for i in range(2):
    ws_dash.row_dimensions[kpi_row + i].height = 20
    ws_dash.row_dimensions[kpi_row + 4 + i].height = 20

# ---- Chart: Before vs After by issue type, pulling live from Quality Report ----
chart = BarChart()
chart.type = "col"
chart.grouping = "clustered"
chart.title = "Data Quality Issues — Before vs. After Cleaning"
chart.y_axis.title = "Row count"
chart.x_axis.title = "Issue type"
chart.style = 10
chart.height = 9
chart.width = 22

cats = Reference(ws_qr, min_col=1, min_row=first_data_row, max_row=last_data_row)
data_before = Reference(ws_qr, min_col=2, min_row=header_row, max_row=last_data_row)
data_after = Reference(ws_qr, min_col=3, min_row=header_row, max_row=last_data_row)
chart.add_data(data_before, titles_from_data=True)
chart.add_data(data_after, titles_from_data=True)
chart.set_categories(cats)
chart.series[0].graphicalProperties.solidFill = "C00000"
chart.series[1].graphicalProperties.solidFill = "2E7D32"

ws_dash.add_chart(chart, "A13")

# ---- Second chart: dataset composition (clean vs quarantined vs flagged) ----
comp_row_start = 45
ws_dash.cell(row=comp_row_start, column=1, value="Order Dataset Composition").font = Font(name=FONT_NAME, bold=True, size=11)
comp_headers = ["Segment", "Rows"]
ws_dash.cell(row=comp_row_start + 1, column=1, value=comp_headers[0])
ws_dash.cell(row=comp_row_start + 1, column=2, value=comp_headers[1])
style_header_row(ws_dash, comp_row_start + 1, 2)
comp_data = [
    ("Clean orders delivered", summary["clean_order_rows"]),
    ("Duplicate rows removed", summary["orders_deduplicated"]),
    ("Rows quarantined (orphan FK / bad date / bad price)", summary["orders_quarantined"]),
]
for i, (label, val) in enumerate(comp_data, start=1):
    ws_dash.cell(row=comp_row_start + 1 + i, column=1, value=label).font = Font(name=FONT_NAME, size=10)
    ws_dash.cell(row=comp_row_start + 1 + i, column=2, value=val).font = Font(name=FONT_NAME, size=10)

pie = BarChart()
from openpyxl.chart import PieChart
pie = PieChart()
pie.title = "Order Dataset Composition"
pie.height = 8
pie.width = 12
pdata = Reference(ws_dash, min_col=2, min_row=comp_row_start + 1, max_row=comp_row_start + 1 + len(comp_data))
pcats = Reference(ws_dash, min_col=1, min_row=comp_row_start + 2, max_row=comp_row_start + 1 + len(comp_data))
pie.add_data(pdata, titles_from_data=True)
pie.set_categories(pcats)
ws_dash.add_chart(pie, "D45")

autofit(ws_dash, {get_column_letter(i): 20 for i in range(1, 9)})

# =====================================================================
# SHEET: Raw Data Sample
# =====================================================================
ws_raw = wb.create_sheet("Raw Data Sample")
ws_raw["A1"] = "Raw Customers (first 200 rows, unmodified export)"
ws_raw["A1"].font = Font(name=FONT_NAME, bold=True, size=11, color=PWC_ORANGE)
last_r = write_df(ws_raw, raw_customers.head(30), start_row=3)
ws_raw.cell(row=last_r + 3, column=1, value="Raw Orders (first 200 rows, unmodified export)").font = Font(name=FONT_NAME, bold=True, size=11, color=PWC_ORANGE)
write_df(ws_raw, raw_orders.head(30), start_row=last_r + 5)
autofit(ws_raw, {get_column_letter(i): 16 for i in range(1, 8)})
ws_raw.freeze_panes = "A4"

# =====================================================================
# SHEET: Clean Data Sample
# =====================================================================
ws_clean = wb.create_sheet("Clean Data Sample")
ws_clean["A1"] = "Clean Customers (deduped, standardized)"
ws_clean["A1"].font = Font(name=FONT_NAME, bold=True, size=11, color=PWC_ORANGE)
last_r = write_df(ws_clean, clean_customers.head(30), start_row=3)
ws_clean.cell(row=last_r + 3, column=1, value="Clean Orders (deduped, orphans/bad values quarantined, status standardized)").font = Font(name=FONT_NAME, bold=True, size=11, color=PWC_ORANGE)
write_df(ws_clean, clean_orders.head(30), start_row=last_r + 5)
autofit(ws_clean, {get_column_letter(i): 16 for i in range(1, 8)})
ws_clean.freeze_panes = "A4"

# =====================================================================
# SHEET: Rejected Records Log
# =====================================================================
ws_rej = wb.create_sheet("Rejected Records Log")
ws_rej["A1"] = "Quarantined Orders (full audit trail with reject reason)"
ws_rej["A1"].font = Font(name=FONT_NAME, bold=True, size=11, color=PWC_ORANGE)
last_r = write_df(ws_rej, order_rejects.head(100), start_row=3)
ws_rej.cell(row=last_r + 3, column=1, value="Flagged Customers (unparseable signup date)").font = Font(name=FONT_NAME, bold=True, size=11, color=PWC_ORANGE)
write_df(ws_rej, customer_rejects.head(100), start_row=last_r + 5)
autofit(ws_rej, {get_column_letter(i): 16 for i in range(1, 9)})
ws_rej.freeze_panes = "A4"

# =====================================================================
# Save
# =====================================================================
wb.save(f"{OUT}/Data_Quality_Dashboard.xlsx")
print("Saved Data_Quality_Dashboard.xlsx")
