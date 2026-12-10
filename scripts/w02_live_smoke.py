"""One authorized anonymous API request, no persistence of real listings or secrets."""
# Initial attempt stopped before transport due to namespace bug; this is the first network attempt.
import sqlite3
from app import discovery as d, live
db=sqlite3.connect(":memory:")
live.enable(db,accepted=True)
result=live.sync(db,pages=1)
print("Live provider schema validated; received count:",result["received"])
print("Catalog count:",len(live.jobs(db)))
if result["received"]==0:
    raise SystemExit("Response was empty; listing schema not verified")
live.disable(db)
db.close()
