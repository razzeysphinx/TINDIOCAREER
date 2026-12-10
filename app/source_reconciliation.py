"""Transfer only quota and suspension metadata from verified local recovery.

No provider payloads, no policy activation, no quota reset. Repeated identical
snapshot imports are idempotent. Distinct snapshots are conservatively additive
for the same UTC day, never a way to increase remaining request budget.
"""
import sqlite3,hashlib
from pathlib import Path
from contextlib import closing
from datetime import datetime,timezone,timedelta
from uuid import UUID,uuid4

def read_recovered(path,expected_sha):
    path=Path(path).resolve(strict=True)
    if path.stat().st_size>64*1024*1024 or Path(str(path)+"-wal").exists() or Path(str(path)+"-shm").exists():
        raise ValueError("Use a closed, standalone verified recovery file")
    digest=hashlib.sha256(path.read_bytes()).hexdigest()
    if digest!=expected_sha: raise ValueError("Recovery hash mismatch")
    with closing(sqlite3.connect(path.as_uri()+"?mode=ro",uri=True,timeout=5)) as db:
        db.execute("PRAGMA query_only=ON")
        db.execute("PRAGMA trusted_schema=OFF")
        if db.execute("SELECT 1 FROM live_policy WHERE enabled!=0").fetchone():
            raise ValueError("Recovered policy must be disabled")
        if any(db.execute("SELECT 1 FROM "+t+" LIMIT 1").fetchone() for t in ("discovery_jobs","discovery_cache")):
            raise ValueError("Recovered provider cache must be empty")
        row=db.execute("""SELECT utc_day,requests,suspended,next_allowed,last_request,lease_until,lease_id
            FROM discovery_state WHERE source='himalayas' AND mode='live'""").fetchone()
    if hashlib.sha256(path.read_bytes()).hexdigest()!=digest: raise ValueError("Recovery changed during read")
    if row is None: row=(-1,0,0,0,0,0,None)
    day,requests,suspended,next_allowed,last_request,lease_until,lease_id=row
    if any(type(v) is not int for v in row[:6]) or day< -1 or not 0<=requests<=12 or suspended not in (0,1) or min(next_allowed,last_request)<0 or lease_until!=0 or lease_id is not None:
        raise ValueError("Invalid or active source state")
    return digest,row

def reconcile(conn,owner,path,expected_sha,*,now=None):
    if not conn.autocommit or conn.info.user!="career_discovery": raise ValueError("Restricted discovery connection required")
    owner=UUID(str(owner))
    digest,row=read_recovered(path,expected_sha)
    now=now or datetime.now(timezone.utc)
    today=now.astimezone(timezone.utc).date()
    legacy_day,legacy_count,legacy_suspended,next_allowed,last_request,_,_=row
    epochday=int(now.timestamp())//86400
    if legacy_day>epochday or last_request>int(now.timestamp())+60: raise ValueError("Legacy source clock inconsistent")
    with conn.transaction():
        state=conn.execute("""SELECT owner_id,enabled,suspended,budget_day,requests,next_allowed,reconciled_hash
          FROM career.live_source WHERE source='himalayas' FOR UPDATE""").fetchone()
        if not state or state[1] or state[0] not in (None,owner): raise ValueError("Disable and reconcile the correct owner first")
        if state[3]>today: raise ValueError("Target source clock inconsistent")
        if state[6]==digest: return "already reconciled"
        combined=min(12,(state[4] if state[3]==today else 0)+(legacy_count if legacy_day==epochday else 0))
        cooldown=max(state[5],datetime.fromtimestamp(max(next_allowed,last_request+5),timezone.utc))
        conn.execute("DELETE FROM career.live_candidates")
        conn.execute("""UPDATE career.live_source SET owner_id=%s,enabled=false,suspended=%s,budget_day=%s,
          requests=%s,next_allowed=%s,generation=%s,reservation=NULL,reconciled_hash=%s,health='reconciled disabled'
          WHERE source='himalayas'""",(owner,bool(state[2] or legacy_suspended),today,combined,cooldown,uuid4(),digest))
    return "reconciled disabled"
