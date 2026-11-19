"""One-off check that the ETL environment can reach the Supabase Postgres
instance before any real cleaning/loading logic gets built on top of it."""

import os
import sys

import psycopg2
from dotenv import load_dotenv

load_dotenv()

database_url = os.environ.get("DATABASE_URL")
if not database_url:
    sys.exit("DATABASE_URL not set — copy etl/.env.example to etl/.env and fill it in.")

try:
    conn = psycopg2.connect(database_url)
    cur = conn.cursor()
    cur.execute(
        "select table_name from information_schema.tables "
        "where table_schema = 'public' order by table_name;"
    )
    tables = [row[0] for row in cur.fetchall()]
    cur.close()
    conn.close()
except Exception as exc:
    sys.exit(f"Connection failed: {exc}")

print("Connected successfully. Tables found in public schema:")
for table in tables:
    print(f"  - {table}")
