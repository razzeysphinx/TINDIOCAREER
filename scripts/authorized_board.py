"""Explicit operator command for private employer-approved ATS board snapshots."""
import argparse,os
from uuid import UUID
from contextlib import closing
import psycopg
from app.configured_web import _validate_dsn
from app import authorized_boards as boards

def main():
    p=argparse.ArgumentParser()
    p.add_argument("action",choices=("enable","disable","tick"))
    p.add_argument("source",choices=("greenhouse","lever","ashby"))
    p.add_argument("--board"); p.add_argument("--company"); p.add_argument("--permission")
    p.add_argument("--accept-collection-and-retention",action="store_true")
    args=p.parse_args()
    if os.getenv("CAREER_ENABLE_AUTHORIZED_ATS")!="yes": raise SystemExit("Authorized ATS integration disabled")
    owner=UUID(os.environ["CAREER_INTEGRATION_OWNER"]); dsn=os.environ["CAREER_APP_DSN"]
    _validate_dsn(dsn,"career_app")
    with closing(psycopg.connect(dsn,autocommit=True,connect_timeout=5)) as conn:
        if args.action=="tick": print(boards.tick(conn,owner,args.source,configured=True))
        else:
            if not all((args.board,args.company,args.permission)): p.error("Board, employer, permission reference required")
            if args.action=="enable" and not args.accept_collection_and_retention: p.error("Document actual employer and provider permission first")
            if input("Type UPDATE APPROVED BOARD: ")!="UPDATE APPROVED BOARD": raise SystemExit("Cancelled")
            boards.configure(conn,owner,args.source,args.board,args.company,args.permission,accepted=args.accept_collection_and_retention,enabled=args.action=="enable",configured=True)
            print("Policy updated. No network request made.")
if __name__=="__main__": main()
