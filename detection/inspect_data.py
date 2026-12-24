import glob
import pandas as pd

files = glob.glob("data/real/*.csv")
print("CSV files found:", files)
path = files[0]          # change the number if you have several files

head = pd.read_csv(path, nrows=5)
print("\nColumns and types:")
print(head.dtypes)
print("\nFirst rows:")
print(head.to_string())

rows = 0
for chunk in pd.read_csv(path, chunksize=500_000):
    rows += len(chunk)
print(f"\nTotal rows: {rows:,}")