"""Explicit encrypted owner recovery. No live deployment or restore over data."""
import argparse,getpass,os
from uuid import UUID
from pathlib import Path
from contextlib import closing
import psycopg
from app import postgres_backup as backup
from app.configured_web import _validate_dsn

def main():
    p=argparse.ArgumentParser()
    p.add_argument("action",choices=("backup","inspect","restore"))
    p.add_argument("file",type=Path); p.add_argument("--owner",required=True,type=UUID)
    args=p.parse_args()
    password=getpass.getpass("Private backup passphrase: ")
    if args.action=="inspect":
        rows=backup.inspect(args.file,password,args.owner)
        print("Authenticated backup counts:",{k:len(v) for k,v in rows.items()}); return
    if os.getenv("CAREER_ENABLE_PG_BACKUP")!="yes":
        raise SystemExit("Operator backup/restore gate disabled")
    dsn=os.environ["CAREER_APP_DSN"]
    _validate_dsn(dsn,"career_app")
    if args.action=="restore":
        if any(os.getenv(k)=="yes" for k in ("CAREER_ENABLE_CONFIGURED_SOURCE","CAREER_ENABLE_OPENAI","CAREER_ENABLE_NOTIFICATIONS","CAREER_ENABLE_CONFIGURED_STAGING")):
            raise SystemExit("Stop web/worker and disable integrations before isolated recovery")
        if input("Type RESTORE TO ISOLATED EMPTY OWNER: ")!="RESTORE TO ISOLATED EMPTY OWNER": raise SystemExit("Cancelled")
    elif password!=getpass.getpass("Confirm passphrase: "): raise SystemExit("Passphrases differ")
    with closing(psycopg.connect(dsn,autocommit=True,connect_timeout=5)) as conn:
        result=backup.create(conn,args.owner,args.file,password) if args.action=="backup" else backup.restore(conn,args.file,password,args.owner)
    print("Reconciled counts:",{k:v["count"] for k,v in result.items()})
    print("Identity mapping, provider state, and cluster PITR are separate. Reconcile source quota/suspension before enabling.")
if __name__=="__main__": main()
