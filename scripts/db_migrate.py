"""Explicit operator schema preparation; does not create hosted infrastructure."""
import os
import psycopg
from psycopg.conninfo import conninfo_to_dict
from app.schema_migrations import apply

def main():
    if os.getenv("CAREER_ENABLE_SCHEMA_MIGRATION")!="yes":
        raise SystemExit("Migration disabled. Complete backup/recovery and approve the isolated target first.")
    dsn=os.environ["CAREER_MIGRATION_DSN"]
    p=conninfo_to_dict(dsn)
    if p.get("sslmode")!="verify-full" or not p.get("host") or not p.get("dbname") or p.get("hostaddr") or p.get("service") or p.get("user") in ("career_app","career_auth","career_discovery"):
        raise SystemExit("Verified TLS and separate schema-owner credentials required.")
    if input("Type APPLY SCHEMA TO APPROVED TARGET: ")!="APPLY SCHEMA TO APPROVED TARGET":
        raise SystemExit("Cancelled")
    with psycopg.connect(dsn,autocommit=True,connect_timeout=5) as conn:
        if not conn.execute("SELECT ssl FROM pg_stat_ssl WHERE pid=pg_backend_pid()").fetchone()[0]:
            raise SystemExit("Encrypted database connection required")
        versions=apply(conn)
    print("Applied migration versions:",versions or "none; schema already current")

if __name__=="__main__": main()
