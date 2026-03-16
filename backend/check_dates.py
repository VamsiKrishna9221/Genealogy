import duckdb
conn = duckdb.connect()
r = conn.execute(
    "SELECT MIN(MANUFACTURING_DATE), MAX(MANUFACTURING_DATE) FROM read_parquet('Data/Batch_Detail.parquet')").fetchone()
print(f'Min date: {r[0]}, Max date: {r[1]}')
