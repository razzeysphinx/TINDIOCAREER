"""Optional supervised one-owner worker. Default one tick; --loop explicit.

No automatic policy acceptance or credentials. Never log payloads or secrets.
"""
import argparse,os,time,json
from uuid import UUID
from contextlib import closing
import psycopg
from app.configured_web import _validate_dsn
from app import postgres_live,postgres_integrations

def tick():
    result={}
    if os.getenv("CAREER_ENABLE_CONFIGURED_SOURCE")=="yes":
        dsn=os.environ["CAREER_DISCOVERY_DSN"]
        _validate_dsn(dsn,"career_discovery")
        with closing(psycopg.connect(dsn,autocommit=True,connect_timeout=5)) as conn:
            result["source"]=postgres_live.tick(conn,configured=True)
    if os.getenv("CAREER_ENABLE_NOTIFICATIONS")=="yes":
        dsn=os.environ["CAREER_APP_DSN"]; owner=UUID(os.environ["CAREER_INTEGRATION_OWNER"])
        _validate_dsn(dsn,"career_app")
        with closing(psycopg.connect(dsn,autocommit=True,connect_timeout=5)) as conn:
            result["notifications"]=postgres_integrations.notification_tick(conn,owner)
    return result or {"outcome":"disabled"}

def main():
    p=argparse.ArgumentParser(); p.add_argument("--loop",action="store_true"); args=p.parse_args()
    if os.getenv("CAREER_ENABLE_PERSONAL_WORKER")!="yes": raise SystemExit("Worker disabled")
    if not any(os.getenv(k)=="yes" for k in ("CAREER_ENABLE_CONFIGURED_SOURCE","CAREER_ENABLE_NOTIFICATIONS")):
        raise SystemExit("No enabled integrations")
    while True:
        try: print(json.dumps(tick()),flush=True)
        except Exception: print('{"outcome":"worker operation failed"}',flush=True)
        if not args.loop: break
        time.sleep(60)
if __name__=="__main__": main()
