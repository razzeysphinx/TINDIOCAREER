"""Local W02 demonstration. No API key, no network, no real job data."""
import argparse
import json
import os
from contextlib import closing
from .core import connect
from .discovery import sync_search, demo_transport, list_jobs, health, DiscoveryError

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command",choices=["demo","status"])
    parser.add_argument("--query",default="")
    parser.add_argument("--pages",type=int,default=1)
    args=parser.parse_args()
    with closing(connect(os.getenv("CAREER_DB","career.local.sqlite3"))) as db:
        try:
            if args.command=="demo":
                print(json.dumps(sync_search(db,demo_transport,args.query,args.pages)))
            print(json.dumps({"mode":"synthetic fixture only","health":health(db),"catalog_count":len(list_jobs(db))}))
        except (DiscoveryError,ValueError) as exc:
            parser.exit(1,str(exc)+"\n")
if __name__=="__main__": main()
