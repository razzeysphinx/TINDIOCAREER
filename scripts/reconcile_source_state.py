"""Explicit source quota reconciliation from authenticated recovery."""
import argparse,os
from uuid import UUID
from contextlib import closing
import psycopg
from app.configured_web import _validate_dsn
from app.source_reconciliation import reconcile

def main():
    p=argparse.ArgumentParser();p.add_argument("recovered");p.add_argument("--owner",required=True,type=UUID);p.add_argument("--verified-sha256",required=True);args=p.parse_args()
    if os.getenv("CAREER_ENABLE_DATA_MIGRATION")!="yes" or os.getenv("CAREER_ENABLE_CONFIGURED_SOURCE")=="yes":
        raise SystemExit("Migration approval and disabled source required")
    if input("Type RECONCILE DISABLED SOURCE: ")!="RECONCILE DISABLED SOURCE": raise SystemExit("Cancelled")
    dsn=os.environ["CAREER_DISCOVERY_DSN"];_validate_dsn(dsn,"career_discovery")
    with closing(psycopg.connect(dsn,autocommit=True,connect_timeout=5)) as conn:
        print(reconcile(conn,args.owner,args.recovered,args.verified_sha256))
if __name__=="__main__": main()
