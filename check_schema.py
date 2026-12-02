
import duckdb

DB_PATH = "data/yellow_taxi_2025.duckdb"

con = duckdb.connect(DB_PATH, read_only=True)

tables = con.execute("""
    SHOW TABLES
""").fetchall()

print("\nDATABASE TABLES")
for (table,) in tables:
    print(f"\n--- {table} ---")
    print(con.execute(
        f'DESCRIBE SELECT * FROM "{table}"'
    ).fetchdf().to_string(index=False))

con.close()
