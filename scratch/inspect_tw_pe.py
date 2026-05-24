import pandas as pd
df = pd.read_parquet("data/tw_pe_data.parquet", engine="fastparquet")
print("Columns:", df.columns)
print("Length:", len(df))
print("Head:")
print(df.head())
print("Tail:")
print(df.tail(15))
