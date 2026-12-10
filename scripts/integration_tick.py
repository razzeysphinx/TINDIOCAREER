"""One explicit scheduler invocation. No automatic installation or paid sending."""
import os,json
from contextlib import closing
from app.core import connect
from app.notification_delivery import tick

if __name__=="__main__":
    with closing(connect(os.getenv("CAREER_DB","career.local.sqlite3"))) as db:
        print(json.dumps(tick(db)))
