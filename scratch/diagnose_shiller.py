import pandas as pd
from pathlib import Path
import requests
import xlrd
import openpyxl

DATA_DIR = Path("N:/AI Agent/App/keep_buying/data")
print("Cache parquet files:")
for p in DATA_DIR.glob("*.parquet"):
    df = pd.read_parquet(p)
    print(f"  {p.name}: min_date={df.index.min()}, max_date={df.index.max()}, len={len(df)}")

raw_path = DATA_DIR / "ie_data.xls"
if raw_path.exists():
    print(f"\nRaw ie_data.xls size: {raw_path.stat().st_size} bytes")
    # Let's inspect the sheets
    try:
        wb = openpyxl.load_workbook(raw_path, read_only=True)
        print("Sheets in xlsx format:", wb.sheetnames)
    except Exception as e:
        print("Failed to load as xlsx:", e)
        try:
            book = xlrd.open_workbook(raw_path)
            print("Sheets in xls format:", book.sheet_names())
        except Exception as e2:
            print("Failed to load as xls:", e2)
