import xlrd
from pathlib import Path

raw_path = Path("N:/AI Agent/App/keep_buying/scratch/ie_data_new.xls")
book = xlrd.open_workbook(raw_path)
sheet = book.sheet_by_name("Data")

print("Header (row 7):", sheet.row_values(7))
print("Col count:", sheet.ncols)
for r in range(sheet.nrows - 6, sheet.nrows):
    row_vals = sheet.row_values(r)
    if len(row_vals) > 12:
        print(f"Row {r}: Date={row_vals[0]}, Price={row_vals[1]}, CAPE={row_vals[12]}, TRCAPE={row_vals[13] if len(row_vals) > 13 else 'N/A'}")
    else:
        print(f"Row {r}: Date={row_vals[0]}, row too short: {len(row_vals)}")
