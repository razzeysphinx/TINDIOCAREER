"""Operator-invoked, read-only configuration and synthetic parser acceptance."""
import argparse,os
from contextlib import closing
from pathlib import Path
from datetime import datetime,timezone
import psycopg
from psycopg.conninfo import conninfo_to_dict
from app.configured_web import _validate_dsn
from app.google_oidc import GoogleConfig
from app.schema_migrations import files

def main():
    p=argparse.ArgumentParser();p.add_argument("--test-parser",action="store_true");args=p.parse_args()
    GoogleConfig(os.environ["CAREER_STAGING_ORIGIN"],os.environ["CAREER_GOOGLE_CLIENT_ID"],os.environ["CAREER_GOOGLE_CLIENT_SECRET"])
    dsns={"career_app":os.environ["CAREER_APP_DSN"],"career_auth":os.environ["CAREER_AUTH_DSN"],
      "career_discovery":os.environ["CAREER_DISCOVERY_DSN"],"career_provisioner":os.environ["CAREER_PROVISIONING_DSN"]}
    target=None; expected=[(x[0],) for x in files()]
    for role,dsn in dsns.items():
        _validate_dsn(dsn,role)
        p=conninfo_to_dict(dsn); current=tuple(p.get(k) for k in ("host","port","dbname"))
        if target is not None and target!=current: raise SystemExit("Roles must use the same authoritative target")
        target=current
        with closing(psycopg.connect(dsn,autocommit=True,connect_timeout=5)) as conn:
            if conn.execute("SELECT version FROM career.schema_version ORDER BY version").fetchall()!=expected:
                raise SystemExit("Schema versions differ from release")
        print(role+": restricted role, verified TLS and schema versions")
    if args.test_parser:
        from app.strict_parser import parse_strict,SIGNATURES
        now=datetime.now(timezone.utc).timestamp()
        files_=list(SIGNATURES.glob("daily.c[lv]d"))
        if not files_ or not 0<=now-max(p.stat().st_mtime for p in files_)<=48*3600:
            raise SystemExit("Daily malware signature file age is missing or exceeds 48 hours")
        if "Synthetic" not in parse_strict("synthetic.txt",b"Synthetic parser acceptance"):
            raise SystemExit("Configured parser verification failed")
        print("Synthetic clean document scan and namespace parser succeeded; independently test malware rejection.")
    else: print("Actual configured scanner/namespace test not run")
    print("Preflight only. No deployment, provider API, login exchange, data import or notification delivery executed.")
if __name__=="__main__": main()
