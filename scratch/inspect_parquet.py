import pandas as pd
from pathlib import Path

data_dir = Path("data")
for name in ["sp500_returns.parquet", "tw0050_data.parquet", "tw_pe_data.parquet"]:
    p = data_dir / name
    if p.exists():
        df = pd.read_parquet(p, engine="fastparquet")
        print(f"=== {name} (last 3 rows) ===")
        print(df.tail(3))
        print("Columns:", df.columns)
        print()
