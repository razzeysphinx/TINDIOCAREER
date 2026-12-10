"""Explicit trusted-operator provisioning of one pre-verified Google subject.

No automatic sign-up, lookup by email, or credentials in source files.
"""
import argparse,os,re
from uuid import uuid4,UUID
import psycopg
from psycopg.conninfo import conninfo_to_dict
from app.google_oidc import ISSUER

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--subject",required=True)
    p.add_argument("--owner",type=UUID)
    args=p.parse_args()
    if os.getenv("CAREER_ENABLE_ACCOUNT_PROVISIONING")!="yes": raise SystemExit("Provisioning disabled")
    if not re.fullmatch("[0-9]{1,255}",args.subject): raise SystemExit("Verify Google subject through a trusted operator process first")
    dsn=os.environ["CAREER_MIGRATION_DSN"]; params=conninfo_to_dict(dsn)
    if params.get("sslmode")!="verify-full" or params.get("user") in ("career_app","career_auth","career_discovery") or not params.get("host") or params.get("hostaddr") or params.get("service"):
        raise SystemExit("Separate verified TLS provisioning credentials required")
    if input("Type PROVISION VERIFIED SUBJECT: ")!="PROVISION VERIFIED SUBJECT": raise SystemExit("Cancelled")
    with psycopg.connect(dsn,autocommit=True,connect_timeout=5) as conn:
        if not conn.execute("SELECT ssl FROM pg_stat_ssl WHERE pid=pg_backend_pid()").fetchone()[0]: raise SystemExit("Encrypted database transport required")
        with conn.transaction():
            owner=args.owner or uuid4()
            conn.execute("INSERT INTO career.accounts(id) VALUES(%s) ON CONFLICT DO NOTHING",(owner,))
            conn.execute("INSERT INTO career.auth_identities(issuer,subject,user_id) VALUES(%s,%s,%s)",(ISSUER,args.subject,owner))
    print("Provisioned account UUID:",owner)
if __name__=="__main__": main()
