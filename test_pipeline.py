"""
test_pipeline.py — Prueba el pipeline completo: scraper → processor → DataFrame
"""
import sys, io
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")

from scraper import scrape_windguru
from processor import build_dataframe, apply_kite_rules, get_summary_stats

print("=== PASO 1: Scraping ===")
data = scrape_windguru()

if "error" in data:
    print(f"ERROR en scraper: {data['error']}")
    sys.exit(1)

print(f"  wind_knots  ({len(data['wind_knots'])} items): {data['wind_knots'][:5]}")
print(f"  gust_knots  ({len(data['gust_knots'])} items): {data['gust_knots'][:5]}")
print(f"  direction   ({len(data['direction'])} items): {data['direction'][:5]}")
print(f"  hours       ({len(data['hours'])} items): {data['hours'][:5]}")

print("\n=== PASO 2: build_dataframe ===")
try:
    df = build_dataframe(data)
    print(f"  DataFrame shape: {df.shape}")
    print(f"  Columnas: {list(df.columns)}")
    print(f"  Primeras 5 filas:")
    print(df.head(5).to_string())
    print(f"  Tipos:\n{df.dtypes}")
    print(f"  Nulos:\n{df.isnull().sum()}")
except Exception as e:
    import traceback
    print(f"ERROR en build_dataframe: {e}")
    traceback.print_exc()
    sys.exit(1)

print("\n=== PASO 3: apply_kite_rules ===")
try:
    df2 = apply_kite_rules(df, min_wind=15.0, max_gust=30.0)
    print(f"  Estados:")
    print(df2["Estado"].value_counts().to_string())
except Exception as e:
    import traceback
    print(f"ERROR en apply_kite_rules: {e}")
    traceback.print_exc()
    sys.exit(1)

print("\n=== PASO 4: get_summary_stats ===")
try:
    stats = get_summary_stats(df2)
    print(f"  Stats: {stats}")
except Exception as e:
    print(f"ERROR en get_summary_stats: {e}")

print("\n=== PIPELINE OK ===")
