"""Synthetic-only PostgreSQL discovery. No network calls or live activation path.

The fixture role cannot read account data. App can read only fresh visible
fixtures. All source mutations happen under one locked source row. This is a
bounded, single-page rehearsal, not a production scheduler or live adapter.
"""
import hashlib
from datetime import datetime,timezone,timedelta
from uuid import uuid4
from psycopg.types.json import Jsonb
from . import discovery as d,intelligence as ai
from .postgres_workspace import validate_profile,clean_text

SOURCE="himalayas"
REVISION="synthetic-only"
MIN_GAP=5
INTERVAL=12*3600

def _guard(conn):
    if (conn.info.host,conn.info.port,conn.info.dbname,conn.info.user)!=("127.0.0.1",5432,"career_test","career_discovery") or not conn.autocommit:
        raise ValueError("Fixture catalog requires disposable test connection")

def _ref(guid):
    return hashlib.sha256(guid.encode()).hexdigest()

def configure(conn,enabled,*,now=None):
    _guard(conn)
    if type(enabled) is not bool: raise ValueError("Invalid fixture setting")
    now=now or datetime.now(timezone.utc)
    with conn.transaction():
        conn.execute("SELECT source FROM career.fixture_source WHERE source=%s FOR UPDATE",(SOURCE,))
        conn.execute("UPDATE career.fixture_source SET enabled=%s,policy_expires=%s,health=%s WHERE source=%s",
            (enabled,now+timedelta(days=1) if enabled else now,"fixture enabled" if enabled else "disabled",SOURCE))
        if not enabled: conn.execute("DELETE FROM career.fixture_listings WHERE source=%s",(SOURCE,))
    # Never clear suspension, cooldown, or request budget by toggling policy.

def sync_fixture(conn,query="",*,now=None,transport=d.demo_transport):
    """One synthetic page, no retries. transport injection only for isolated tests."""
    _guard(conn)
    clean_text(query,100)
    now=now or datetime.now(timezone.utc)
    day=now.astimezone(timezone.utc).date()
    with conn.transaction():
        enabled,expiry,suspended,next_allowed,budget_day,requests=conn.execute(
            "SELECT enabled,policy_expires,suspended,next_allowed,budget_day,requests FROM career.fixture_source WHERE source=%s FOR UPDATE",(SOURCE,)).fetchone()
        conn.execute("DELETE FROM career.fixture_listings WHERE source=%s AND (expires<=%s OR checked<=%s)",(SOURCE,now,now-timedelta(hours=1)))
        if not enabled or expiry<=now or suspended:
            conn.execute("DELETE FROM career.fixture_listings WHERE source=%s",(SOURCE,))
            return "denied"
        if next_allowed>now: return "not due"
        if budget_day>day: return "clock moved backward"
        used=requests if day==budget_day else 0
        if used>=12: return "budget exhausted"
        conn.execute("UPDATE career.fixture_source SET requests=%s,budget_day=%s,next_allowed=%s,health='reserved' WHERE source=%s",
            (used+1,day,now+timedelta(seconds=MIN_GAP),SOURCE))
    # Persist reservation before calling the injected fixture, even if it fails.
    try:
        code,retry,payload=transport("/jobs/api/search",{"q":query,"country":"PH","page":1,"sort":"recent"},now=lambda:now.timestamp())
        jobs=d.parse_page(payload) if code==200 else []
        # Never persist arbitrary descriptions, even in the fixture.
        for j in jobs:
            j["geo"]=d.ph_eligibility(j)
            if any("\x00" in str(v) for v in j.values()): raise d.BadPayload("Invalid text")
    except Exception:
        code=0; jobs=[]
    with conn.transaction():
        state=conn.execute("SELECT enabled,policy_expires,suspended,next_allowed,budget_day,requests FROM career.fixture_source WHERE source=%s FOR UPDATE",(SOURCE,)).fetchone()
        if not state[0] or state[1]<=now or state[2] or state[3]!=now+timedelta(seconds=MIN_GAP) or state[4]!=day or state[5]!=used+1:
            return "superseded"
        if code in (401,403):
            conn.execute("UPDATE career.fixture_source SET suspended=true,health='suspended' WHERE source=%s",(SOURCE,))
            conn.execute("DELETE FROM career.fixture_listings WHERE source=%s",(SOURCE,))
            return "suspended"
        if code!=200:
            # Conservative one-hour minimum on error; honor numeric Retry-After.
            delay=3600
            if code==429 and isinstance(retry,str) and retry.isascii() and retry.isdigit() and len(retry)<=9: delay=max(delay,int(retry))
            conn.execute("UPDATE career.fixture_source SET health='deferred',next_allowed=%s WHERE source=%s",(now+timedelta(seconds=delay),SOURCE))
            return "deferred"
        for j in jobs:
            ref=_ref(j["guid"])
            if j["expires"]<=now.timestamp():
                conn.execute("DELETE FROM career.fixture_listings WHERE ref=%s AND updated<=%s",(ref,j["updated"]))
                continue
            conn.execute("""INSERT INTO career.fixture_listings(ref,source,payload,updated,expires,checked)
               VALUES(%s,%s,%s,%s,%s,%s)
               ON CONFLICT(ref) DO UPDATE SET payload=excluded.payload,updated=excluded.updated,
                   expires=excluded.expires,checked=excluded.checked
               WHERE career.fixture_listings.updated<=excluded.updated""",
                (ref,SOURCE,Jsonb(j),j["updated"],datetime.fromtimestamp(j["expires"],timezone.utc),now))
        # One page is deliberately incomplete. Never infer closure from absence.
        conn.execute("UPDATE career.fixture_source SET health='fixture partial',next_allowed=%s WHERE source=%s",
            (now+timedelta(seconds=INTERVAL),SOURCE))
    return "fixture partial"

def ranked(repo,q="",geo="any",employment="",minimum=None,currency="PHP",sort="match",ranker="rules"):
    if ranker not in ("rules","learned"): raise ValueError("Invalid ranking engine")
    from . import learned_match
    matcher=learned_match.match if ranker=="learned" else ai.match
    clean_text(q,100)
    if geo not in ("any","compatible","conflict","unknown") or sort not in ("match","newest"):
        raise ValueError("Invalid filter")
    if employment not in ("","Full Time","Part Time","Contractor","Temporary","Intern","Volunteer","Other"):
        raise ValueError("Invalid employment")
    if minimum is not None:
        from .postgres_workspace import money
        minimum,currency=money(minimum,currency)
    p=repo.read_profile()
    p=validate_profile(p) if p is not None else ai.profile_data()
    rows=[]
    for ref,j in repo.conn.execute("SELECT ref,payload FROM career.fixture_visible ORDER BY checked DESC,ref LIMIT 500"):
        if q and q.casefold() not in (j["title"]+" "+j["company"]+" "+" ".join(j["categories"] or [])).casefold(): continue
        if geo!="any" and j["geo"]!=geo: continue
        if employment and j["employment"]!=employment: continue
        if minimum is not None and (j["currency"]!=currency or j["period"]!="monthly" or j["salary_min"] is None or __import__("decimal").Decimal(str(j["salary_min"]))<minimum): continue
        rows.append((j,matcher(p,ai.from_listing(j)),ref))
    rows.sort(key=lambda x:(bool(x[1]["conflicts"]),x[1]["score"] is None,-(x[1]["score"] or 0),x[0]["title"],x[2]) if sort=="match" else (-x[0]["updated"],x[2]))
    # No external URL in fixture output; never present a synthetic Apply button.
    return [dict(ref=ref,title=j["title"],company=j["company"],geo=j["geo"],employment=j["employment"],salary_min=j["salary_min"],salary_max=j["salary_max"],currency=j["currency"],period=j["period"],match=m) for j,m,ref in rows]

def save_fixture(repo,ref,label):
    clean_text(label,200,True)
    if not repo.conn.execute("SELECT 1 FROM career.fixture_visible WHERE ref=%s",(ref,)).fetchone():
        raise LookupError("Fixture unavailable")
    # Only user-authored label and opaque provider ref survive expiry.
    repo.conn.execute("DELETE FROM career.removed_opportunities WHERE user_id=%s AND source='himalayas' AND reference=%s",(repo.user_id,ref))
    saved=repo.conn.execute("""INSERT INTO career.saved_opportunities(user_id,id,source,provider_ref,label)
      VALUES(%s,%s,'himalayas',%s,%s) ON CONFLICT(user_id,source,provider_ref)
      DO UPDATE SET provider_ref=excluded.provider_ref RETURNING id""",(repo.user_id,uuid4(),ref,label.strip())).fetchone()[0]
    row=repo.conn.execute("INSERT INTO career.applications(user_id,id,saved_id) VALUES(%s,%s,%s) ON CONFLICT(user_id,saved_id) DO NOTHING RETURNING id",
        (repo.user_id,uuid4(),saved)).fetchone()
    if row:
        repo.conn.execute("INSERT INTO career.application_events(user_id,id,application_id,new_status) VALUES(%s,%s,%s,'Saved')",(repo.user_id,uuid4(),row[0]))
        return row[0]
    return repo.conn.execute("SELECT id FROM career.applications WHERE user_id=%s AND saved_id=%s",(repo.user_id,saved)).fetchone()[0]
