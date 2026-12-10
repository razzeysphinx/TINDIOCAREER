"""Explicit one-tick personal notification worker. No scheduler installation."""
import json,os
from uuid import UUID
import psycopg
from app.configured_web import _validate_dsn
from app.postgres_integrations import notification_tick

def main():
    if os.getenv("CAREER_ENABLE_NOTIFICATIONS")!="yes": raise SystemExit("Notification delivery disabled")
    owner=UUID(os.environ["CAREER_INTEGRATION_OWNER"])
    dsn=os.environ["CAREER_APP_DSN"]
    _validate_dsn(dsn,"career_app")
    with psycopg.connect(dsn,autocommit=True,connect_timeout=5) as conn:
        print(json.dumps(notification_tick(conn,owner)))

if __name__=="__main__": main()
