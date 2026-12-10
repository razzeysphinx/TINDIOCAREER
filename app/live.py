"""Opt-in local live Himalayas integration; no external AI or automatic applications."""
import hashlib
import os
import time
from contextlib import closing
from . import discovery as d

MODE="live"
INTERVAL=12*3600

def enable(db, *, accepted, now=time.time):
    if not accepted: raise d.PolicyDenied("Explicit acceptance of provider terms required")
    d.setup(db)
    t=int(now())
    with d._transaction(db):
        d._update(db,MODE,lease_until=0,lease_id=None)
        # Re-accepting never clears access suspension or resets quotas.
        db.execute("""INSERT INTO live_policy VALUES(?,?,?,?,?,?,?) ON CONFLICT(source)
            DO UPDATE SET revision=excluded.revision,scope=excluded.scope,accepted_at=excluded.accepted_at,
            expires=excluded.expires,enabled=1,evidence=excluded.evidence""",
            (d.SOURCE,d.POLICY_REVISION,"local-personal",t,t+30*86400,1,d.POLICY_URL))

def disable(db):
    d.setup(db)
    with d._transaction(db):
        db.execute("UPDATE live_policy SET enabled=0 WHERE source=?",(d.SOURCE,))
        d._update(db,MODE,lease_until=0,lease_id=None)
        db.execute("DELETE FROM discovery_jobs WHERE source=? AND mode='live'",(d.SOURCE,))
        db.execute("DELETE FROM discovery_cache WHERE source=? AND mode='live'",(d.SOURCE,))

def transport(path,params):
    # API key optional for quick test; keep it server-side. Do not transmit CVs.
    return d.http_candidate(path,params,api_key=os.getenv("HIMALAYAS_API_KEY"))

def sync(db, query="", pages=1, *, request=transport, now=time.time, sleep=time.sleep):
    return d.sync_search(db,request,query,pages,mode=MODE,now=now,sleep=sleep)

def scheduled_tick(db, query="", *, request=transport, now=time.time, sleep=time.sleep):
    """Single durable schedule tick, invoked by OS scheduler; never starts a daemon."""
    d.require_policy(d.SOURCE,MODE,db,now)
    # Persist run start, even failure, to prevent repeated polling after a restart.
    row=db.execute("SELECT max(started) FROM discovery_runs WHERE source=? AND mode=?",(d.SOURCE,MODE)).fetchone()
    if row[0] is not None and int(now())-row[0]<INTERVAL:
        return {"outcome":"not due"}
    return sync(db,query,1,request=request,now=now,sleep=sleep)

def jobs(db,*, now=time.time, compatible_only=False):
    return d.list_jobs(db,now=now,compatible_only=compatible_only,mode=MODE,detail_only=os.getenv("CAREER_MODE")=="protected-local")

def recheck(db,guid,*,request=transport,now=time.time,sleep=time.sleep):
    return d.recheck(db,request,guid,mode=MODE,now=now,sleep=sleep)

def setup_tracker(db):
    d.setup(db)
    db.execute("""CREATE TABLE IF NOT EXISTS discovery_tracker (
       id INTEGER PRIMARY KEY, reference TEXT UNIQUE NOT NULL, label TEXT NOT NULL,
       status TEXT NOT NULL DEFAULT 'Saved', notes TEXT NOT NULL DEFAULT '',
       created INTEGER NOT NULL)""")
    db.commit()

def ref(guid):
    return hashlib.sha256(guid.encode()).hexdigest()

def save(db,guid,label,*,now=time.time):
    # Store only user's own label and opaque hash, never provider title/description/link.
    d.detail_path(guid)
    label=label.strip()
    if not label or len(label)>200: raise ValueError("Enter your own short tracking label")
    if not any(j["guid"]==guid for j in jobs(db,now=now)): raise d.PolicyDenied("Job not currently available in live catalog")
    setup_tracker(db)
    with d._transaction(db):
        db.execute("INSERT OR IGNORE INTO discovery_tracker(reference,label,created) VALUES(?,?,?)",(ref(guid),label,int(now())))

def tracking(db):
    setup_tracker(db)
    return db.execute("SELECT * FROM discovery_tracker ORDER BY id DESC").fetchall()

def set_status(db,id,status,notes):
    from .core import STATUSES
    if status not in STATUSES or len(notes)>4000: raise ValueError("Invalid status or notes")
    setup_tracker(db)
    with d._transaction(db):
        db.execute("UPDATE discovery_tracker SET status=?,notes=? WHERE id=?",(status,notes,id))
