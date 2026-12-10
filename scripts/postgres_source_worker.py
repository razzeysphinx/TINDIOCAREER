"""One explicitly invoked, credential-gated personal source operation.

No scheduling installation, no deployment, no automatic terms acceptance.
"""
import argparse,os
import psycopg
from psycopg.conninfo import conninfo_to_dict
from app.configured_web import _validate_dsn
from app import postgres_live

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("action",choices=("enable","disable","tick"))
    parser.add_argument("--owner")
    parser.add_argument("--accept-terms",action="store_true")
    args=parser.parse_args()
    if os.getenv("CAREER_ENABLE_CONFIGURED_SOURCE")!="yes":
        raise SystemExit("Configured source disabled.")
    dsn=os.environ["CAREER_DISCOVERY_DSN"]
    app_dsn=os.environ["CAREER_APP_DSN"]
    _validate_dsn(dsn,"career_discovery"); _validate_dsn(app_dsn,"career_app")
    a,b=conninfo_to_dict(dsn),conninfo_to_dict(app_dsn)
    if any(a.get(k)!=b.get(k) for k in ("host","port","dbname")):
        raise SystemExit("Source and application must use one authoritative PostgreSQL database.")
    with psycopg.connect(dsn,autocommit=True,connect_timeout=5) as conn:
        if args.action=="tick":
            print(postgres_live.tick(conn,configured=True))
        else:
            if not args.owner: parser.error("--owner required")
            if args.action=="enable" and not args.accept_terms: parser.error("Review https://himalayas.app/terms before explicit acceptance")
            postgres_live.configure(conn,args.owner,mode="local-personal",accepted=args.accept_terms,
               enabled=args.action=="enable",configured=True)
            print("Source policy updated; no provider request made.")

if __name__=="__main__": main()
