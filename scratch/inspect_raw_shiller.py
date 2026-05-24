import xlrd
import pandas as pd
from pathlib import Path

raw_path = Path("N:/AI Agent/App/keep_buying/data/ie_data.xls")
book = xlrd.open_workbook(raw_path)
sheet = book.sheet_by_name("Data")

print(f"Total rows: {sheet.nrows}")
# Let's print the last 25 rows
for r in range(sheet.nrows - 25, sheet.nrows):
    row_vals = sheet.row_values(r)
    print(r, row_vals[:3], row_vals[12:14]) # Date, Price, Dividend, CAPE
