"""Local W02 discovery commands. Live mode requires explicit provider policy opt-in."""
import argparse
import json
import os
from contextlib import closing
from .core import connect
from . import discovery as d, live

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command",choices=["demo","status","enable-live","disable-live","sync-live","tick-live","recheck-live"])
    parser.add_argument("--query",default="")
    parser.add_argument("--pages",type=int,default=1)
    parser.add_argument("--guid")
    parser.add_argument("--accept-terms",action="store_true",help="Accept https://himalayas.app/terms clause 113 and applicable terms for local personal use")
    args=parser.parse_args()
    with closing(connect(os.getenv("CAREER_DB","career.local.sqlite3"))) as db:
        try:
            if args.command=="demo":
                print(json.dumps(d.sync_search(db,d.demo_transport,args.query,args.pages)))
            elif args.command=="enable-live":
                live.enable(db,accepted=args.accept_terms)
                print("Local live policy enabled for 30 days. No request made.")
            elif args.command=="disable-live":
                live.disable(db)
                print("Live policy disabled; imported payloads removed.")
            elif args.command=="sync-live":
                print(json.dumps(live.sync(db,args.query,args.pages)))
            elif args.command=="tick-live":
                print(json.dumps(live.scheduled_tick(db,args.query)))
            elif args.command=="recheck-live":
                if not args.guid: parser.error("--guid required")
                print(live.recheck(db,args.guid))
            else:
                print(json.dumps({"fixture_health":d.health(db),"fixture_count":len(d.list_jobs(db)),"live_health":d.health(db,"live")}))
        except (d.DiscoveryError,ValueError) as exc:
            parser.exit(1,str(exc)+"\n")
if __name__=="__main__": main()
