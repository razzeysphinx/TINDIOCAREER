"""Gated, bounded local PostgreSQL Himalayas adapter.

Not a production worker. Fixed disposable loopback role; no scheduled daemon.
Search responses enqueue candidates only; a successful detail check is required
before display. Real personal activation requires explicit operator acceptance.
No CVs, profile terms or user IDs are sent to the provider.
"""
from datetime import datetime,timezone,timedelta
from email.utils import parsedate_to_datetime
from uuid import UUID,uuid4
import hashlib
import os
from psycopg.types.json import Jsonb
from . import discovery as d,intelligence as ai
from .postgres_workspace import validate_profile,clean_text
from .postgres_discovery import _guard

SOURCE="himalayas"
TEST_REVISION="synthetic-rehearsal"
LIVE_REVISION=d.POLICY_REVISION
EPOCH=datetime(1970,1,1,tzinfo=timezone.utc)
CHECK_TTL=timedelta(minutes=15)

def utcnow(): return datetime.now(timezone.utc)
def ref(guid): return hashlib.sha256(guid.encode()).hexdigest()

def _source_guard(conn,configured):
    if not configured:
        _guard(conn)
    else:
        if os.getenv("CAREER_ENABLE_CONFIGURED_SOURCE")!="yes" or conn.info.user!="career_discovery" or not conn.autocommit:
            raise ValueError("Configured source worker disabled or incorrect role")
        if conn.info.get_parameters().get("sslmode")!="verify-full" or not conn.execute("SELECT ssl FROM pg_stat_ssl WHERE pid=pg_backend_pid()").fetchone()[0]:
            raise ValueError("Verified TLS required for configured source worker")

def configure(conn,owner,*,mode="rehearsal",accepted=False,enabled=True,clock=utcnow,configured=False):
    _source_guard(conn,configured)
    if configured and mode!="local-personal": raise ValueError("Configured source is personal only")
    if mode not in ("rehearsal","local-personal") or type(enabled) is not bool:
        raise ValueError("Invalid source mode")
    if enabled and not accepted: raise ValueError("Explicit source terms acceptance required")
    owner=UUID(str(owner))
    now=clock()
    with conn.transaction():
        conn.execute("SELECT source FROM career.live_source WHERE source=%s FOR UPDATE",(SOURCE,))
        conn.execute("DELETE FROM career.live_candidates")
        conn.execute("""UPDATE career.live_source SET owner_id=%s,mode=%s,enabled=%s,
          revision=%s,policy_expires=%s,generation=%s,reservation=NULL,health=%s WHERE source=%s""",
          (owner,mode,enabled,LIVE_REVISION if mode=="local-personal" else TEST_REVISION,
           now+timedelta(days=30 if configured else 1) if enabled else now,uuid4(),"enabled" if enabled else "disabled",SOURCE))
    # Revocation/re-acceptance never resets request counters, suspension or cooldown.

def _retry_delay(value,now):
    seconds=3600
    if isinstance(value,str):
        try:
            n=int(value) if value.isascii() and value.isdigit() and len(value)<=9 else int((parsedate_to_datetime(value)-now).total_seconds())
            seconds=max(seconds,n)
        except (ValueError,TypeError,OverflowError): pass
    return min(seconds,86400*365)

def _valid(row,now):
    return row[2] and row[0] is not None and row[4]>now and not row[6] and row[3]==(LIVE_REVISION if row[1]=="local-personal" else TEST_REVISION)

STATE="""SELECT owner_id,mode,enabled,revision,policy_expires,generation,suspended,
 budget_day,requests,next_allowed,next_search,reservation FROM career.live_source WHERE source=%s FOR UPDATE"""

def _request_actual(path,params,configured):
    if configured:
        from .source_transport import bounded
        return bounded(path,params)
    return d.http_candidate(path,params,api_key=os.getenv("HIMALAYAS_API_KEY"))

def tick(conn,*,clock=utcnow,transport=None,configured=False):
    """Exactly one request per explicit tick; no retries or automatic activation.

    The test transport is allowed only in rehearsal mode. Real transport is
    allowed only in explicitly enabled local-personal mode. Generic Philippines
    search only; never send a profile or private user-specific query.
    """
    _source_guard(conn,configured); now=clock(); day=now.astimezone(timezone.utc).date()
    with conn.transaction():
        s=conn.execute(STATE,(SOURCE,)).fetchone()
        conn.execute("DELETE FROM career.live_candidates WHERE expires<=%s",(now,))
        conn.execute("DELETE FROM career.live_confirmed WHERE checked<=%s OR expires<=%s",(now-CHECK_TTL,now))
        if not _valid(s,now):
            conn.execute("DELETE FROM career.live_candidates")
            return "denied"
        if configured and s[1]!="local-personal": return "denied"
        if s[1]=="rehearsal" and transport is None: return "rehearsal transport required"
        if s[1]=="local-personal" and transport is not None: raise ValueError("Injected transport forbidden in live mode")
        if s[9]>now: return "not due"
        if s[7]>day: return "clock moved backward"
        used=s[8] if s[7]==day else 0
        if used>=12: return "budget exhausted"
        if s[10]<=now:
            kind="search"; guid=None; path="/jobs/api/search"
            params={"country":"PH","sort":"recent","page":1}
        else:
            row=conn.execute("""SELECT guid FROM career.live_candidates WHERE expires>%s
               AND (checked IS NULL OR checked<=%s) ORDER BY checked NULLS FIRST,updated DESC,ref LIMIT 1""",(now,now-CHECK_TTL)).fetchone()
            if not row: return "not due"
            kind="detail"; guid=row[0]; path=d.detail_path(guid); params={}
        reservation=uuid4()
        conn.execute("""UPDATE career.live_source SET budget_day=%s,requests=%s,
          next_allowed=%s,reservation=%s,health='reserved' WHERE source=%s""",(day,used+1,now+timedelta(seconds=60 if configured else 5),reservation,SOURCE))
    retry=None; jobs=[]
    try:
        code,retry,payload=(transport(path,params,now=lambda:now.timestamp()) if transport is not None
            else _request_actual(path,params,configured))
        if code==200:
            if kind=="search": jobs=d.parse_page(payload)
            else:
                if not isinstance(payload,dict): raise d.BadPayload("Invalid detail")
                j=d.normalize(payload.get("job"))
                if j["guid"]!=guid: raise d.BadPayload("Unexpected detail identity")
                jobs=[j]
            for j in jobs:
                j["geo"]=d.ph_eligibility(j)
                if any("\x00" in str(v) for v in j.values()): raise d.BadPayload("Invalid text")
    except Exception:
        code=0; jobs=[]
    ended=clock()
    with conn.transaction():
        current=conn.execute(STATE,(SOURCE,)).fetchone()
        if current[5]!=s[5] or current[11]!=reservation or not _valid(current,ended):
            return "superseded"
        if code in (401,403):
            conn.execute("UPDATE career.live_source SET suspended=true,health='suspended',reservation=NULL WHERE source=%s",(SOURCE,))
            conn.execute("DELETE FROM career.live_candidates")
            return "suspended"
        if kind=="detail" and code in (404,410):
            conn.execute("DELETE FROM career.live_candidates WHERE ref=%s",(ref(guid),))
            conn.execute("UPDATE career.live_source SET health='closed',reservation=NULL WHERE source=%s",(SOURCE,))
            return "closed"
        if code!=200:
            if kind=="detail":
                conn.execute("DELETE FROM career.live_confirmed WHERE ref=%s",(ref(guid),))
            conn.execute("UPDATE career.live_source SET health='deferred',reservation=NULL,next_allowed=%s WHERE source=%s",
              (ended+timedelta(seconds=_retry_delay(retry,ended)),SOURCE))
            return "deferred"
        for j in jobs:
            key=ref(j["guid"]); expiry=datetime.fromtimestamp(j["expires"],timezone.utc)
            if expiry<=ended:
                conn.execute("DELETE FROM career.live_candidates WHERE ref=%s AND updated<=%s",(key,j["updated"]))
                continue
            if kind=="search":
                conn.execute("""INSERT INTO career.live_candidates(ref,guid,updated,expires) VALUES(%s,%s,%s,%s)
                  ON CONFLICT(ref) DO UPDATE SET guid=excluded.guid,updated=excluded.updated,expires=excluded.expires
                  WHERE career.live_candidates.updated<=excluded.updated""",(key,j["guid"],j["updated"],expiry))
                # A newer search update invalidates the prior detail confirmation.
                conn.execute("DELETE FROM career.live_confirmed WHERE ref=%s AND updated<%s",(key,j["updated"]))
            else:
                updated=conn.execute("""UPDATE career.live_candidates SET updated=%s,expires=%s,checked=%s
                  WHERE ref=%s AND updated<=%s RETURNING ref""",(j["updated"],expiry,ended,key,j["updated"])).fetchone()
                if updated:
                    conn.execute("""INSERT INTO career.live_confirmed(ref,payload,updated,expires,checked)
                     VALUES(%s,%s,%s,%s,%s) ON CONFLICT(ref) DO UPDATE SET payload=excluded.payload,
                     updated=excluded.updated,expires=excluded.expires,checked=excluded.checked
                     WHERE career.live_confirmed.updated<=excluded.updated""",(key,Jsonb(j),j["updated"],expiry,ended))
                else:
                    conn.execute("DELETE FROM career.live_confirmed WHERE ref=%s",(key,))
        if kind=="search":
            conn.execute("UPDATE career.live_source SET next_search=%s,health='search partial',reservation=NULL WHERE source=%s",(ended+timedelta(hours=12 if configured else 1),SOURCE))
            # Bound pending candidates; unseen candidates are not treated as closed.
            conn.execute("""DELETE FROM career.live_candidates WHERE ref IN
              (SELECT ref FROM career.live_candidates ORDER BY updated DESC,ref OFFSET 100)""")
            return "search partial"
        conn.execute("UPDATE career.live_source SET health='detail checked',reservation=NULL WHERE source=%s",(SOURCE,))
        return "detail checked"

def ranked(repo,*,q="",geo="any",employment="",minimum=None,currency="PHP",sort="match",ranker="rules"):
    if ranker not in ("rules","learned"): raise ValueError("Invalid ranking engine")
    from . import learned_match
    matcher=learned_match.match if ranker=="learned" else ai.match
    clean_text(q,100)
    if geo not in ("any","compatible","conflict","unknown") or sort not in ("match","newest"):
        raise ValueError("Invalid filter")
    from .postgres_workspace import money
    if minimum is not None: minimum,currency=money(minimum,currency)
    p=repo.read_profile()
    p=validate_profile(p) if p is not None else ai.profile_data()
    out=[]
    for key,j,checked,expires,mode in repo.conn.execute("SELECT ref,payload,checked,expires,mode FROM career.live_visible ORDER BY checked DESC,ref LIMIT 100"):
        if q and q.casefold() not in (j["title"]+" "+j["company"]+" "+" ".join(j["categories"] or [])).casefold(): continue
        if geo!="any" and j["geo"]!=geo: continue
        if employment and j["employment"]!=employment: continue
        if minimum is not None and (j["currency"]!=currency or j["period"]!="monthly" or j["salary_min"] is None or __import__("decimal").Decimal(str(j["salary_min"]))<minimum): continue
        out.append(dict(ref=key,title=j["title"],company=j["company"],geo=j["geo"],employment=j["employment"],
          match=matcher(p,ai.from_listing(j)),mode=mode,checked=checked,expires=expires,updated=j["updated"],
          salary_min=j["salary_min"],salary_max=j["salary_max"],currency=j["currency"],period=j["period"],
          source_url=j["guid"] if mode=="local-personal" else None,
          apply_url=j["apply_url"] if mode=="local-personal" else None))
    out.sort(key=lambda j:(bool(j["match"]["conflicts"]),j["match"]["score"] is None,-(j["match"]["score"] or 0),j["title"],j["ref"]) if sort=="match" else (-j["updated"],j["ref"]))
    return out


def save_verified(repo,key,label):
    """Persist only a user label and opaque reference, never provider fields."""
    import re
    if not isinstance(key,str) or not re.fullmatch("[a-f0-9]{64}",key):
        raise ValueError("Invalid listing reference")
    label=clean_text(label,200,True)
    row=repo.conn.execute("SELECT mode FROM career.live_visible WHERE ref=%s",(key,)).fetchone()
    if not row: raise LookupError("Listing no longer available")
    stored=key if row[0]=="local-personal" else ref("detail-rehearsal:"+key)
    repo.conn.execute("DELETE FROM career.removed_opportunities WHERE user_id=%s AND source='himalayas' AND reference=%s",(repo.user_id,stored))
    saved=repo.conn.execute("""INSERT INTO career.saved_opportunities(user_id,id,source,provider_ref,label)
       VALUES(%s,%s,'himalayas',%s,%s) ON CONFLICT(user_id,source,provider_ref)
       DO UPDATE SET provider_ref=excluded.provider_ref RETURNING id""",(repo.user_id,uuid4(),stored,label)).fetchone()[0]
    created=repo.conn.execute("""INSERT INTO career.applications(user_id,id,saved_id)
       VALUES(%s,%s,%s) ON CONFLICT(user_id,saved_id) DO NOTHING RETURNING id""",
       (repo.user_id,uuid4(),saved)).fetchone()
    if created:
        repo.conn.execute("INSERT INTO career.application_events(user_id,id,application_id,new_status) VALUES(%s,%s,%s,'Saved')",
          (repo.user_id,uuid4(),created[0]))
        return created[0]
    return repo.conn.execute("SELECT id FROM career.applications WHERE user_id=%s AND saved_id=%s",(repo.user_id,saved)).fetchone()[0]
