import urllib.request
import xlrd
from pathlib import Path

url = "https://img1.wsimg.com/blobby/go/e5e77e0b-59d1-44d9-ab25-4763ac982e53/downloads/441f0d2c-37e4-4803-b4e2-8fe10407fbf6/ie_data.xls?ver=1778098504874"
out_path = Path("N:/AI Agent/App/keep_buying/scratch/ie_data_new.xls")

print("Downloading new Excel...")
urllib.request.urlretrieve(url, out_path)
print(f"Downloaded size: {out_path.stat().st_size} bytes")

book = xlrd.open_workbook(out_path)
sheet = book.sheet_by_name("Data")
print(f"Total rows in new file: {sheet.nrows}")

for r in range(sheet.nrows - 10, sheet.nrows):
    row_vals = sheet.row_values(r)
    print(r, row_vals[:5])
