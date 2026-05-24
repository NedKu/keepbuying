from pathlib import Path
import pandas as pd

data_dir = Path("data")
checks = [
    ("US S&P 500", "sp500_returns.parquet"),
    ("Taiwan 0050", "tw0050_data.parquet"),
    ("Shiller CAPE", "shiller_data.parquet"),
    ("FF Factors",   "ff_factors.parquet"),
]

for name, fname in checks:
    path = data_dir / fname
    if path.exists():
        df = pd.read_parquet(path, engine="fastparquet")
        first = df.index[0].strftime("%Y-%m")
        last  = df.index[-1].strftime("%Y-%m-%d")
        print(f"{name}: {len(df)} rows  |  {first}  =>  {last}")
    else:
        print(f"{name}: cache NOT found (will download on first run)")
