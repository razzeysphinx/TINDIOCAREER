"""Explicit offline-approved migration command. Dry-run is default, no live sync."""
import argparse,hashlib,json,os
from pathlib import Path
from uuid import UUID
import psycopg
from app.configured_web import _validate_dsn
from app.migration_rehearsal import prepare_recovered,manifest,transfer_prepared

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("recovered")
    parser.add_argument("--owner",required=True)
    parser.add_argument("--apply",action="store_true")
    parser.add_argument("--verified-sha256")
    args=parser.parse_args()
    owner=UUID(args.owner); path=Path(args.recovered).resolve(strict=True)
    if path.stat().st_size>64*1024*1024: raise SystemExit("Recovered database too large")
    # Operator must stop old app/worker and verify isolated recovery. WAL inputs
    # are refused to avoid hashing a different snapshot than the one imported.
    if Path(str(path)+"-wal").exists() or Path(str(path)+"-shm").exists(): raise SystemExit("Use a closed standalone recovered SQLite copy")
    before=hashlib.sha256(path.read_bytes()).hexdigest()
    rows=prepare_recovered(path,owner)
    if hashlib.sha256(path.read_bytes()).hexdigest()!=before: raise SystemExit("Recovered input changed during read")
    print(json.dumps({"recovery_sha256":before,"counts":{k:v["count"] for k,v in manifest(rows).items()}}))
    if not args.apply: return
    if os.getenv("CAREER_ENABLE_DATA_MIGRATION")!="yes" or args.verified_sha256!=before:
        raise SystemExit("Explicit migration enablement and verified recovery hash required")
    if os.getenv("CAREER_ENABLE_CONFIGURED_SOURCE")=="yes" or os.getenv("CAREER_ENABLE_NOTIFICATIONS")=="yes" or os.getenv("CAREER_ENABLE_OPENAI")=="yes":
        raise SystemExit("Disable external integrations before importing")
    if input("Type IMPORT INTO EMPTY APPROVED OWNER: ")!="IMPORT INTO EMPTY APPROVED OWNER":
        raise SystemExit("Cancelled")
    dsn=os.environ["CAREER_APP_DSN"]
    _validate_dsn(dsn,"career_app")
    with psycopg.connect(dsn,autocommit=True,connect_timeout=5) as conn:
        transfer_prepared(conn,owner,rows)
    print("Atomic workspace transfer and reconciliation succeeded. Old database untouched. Keep all sources disabled until quota and suspension state reconciled.")

if __name__=="__main__": main()
