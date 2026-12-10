"""W02 discovery engine with isolated fixture and approved local live modes."""
import hashlib
import json
import math
import re
import time
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from urllib.parse import urlsplit, urlencode
from urllib.request import Request, build_opener, HTTPRedirectHandler, ProxyHandler
from urllib.error import HTTPError, URLError

BASE = "https://himalayas.app"
SOURCE = "himalayas"
MAX_BODY = 2 * 1024 * 1024
MIN_GAP = 5
DAILY_CAP = 12
CACHE_TTL = 3600
LEASE_TTL = 300
MAX_PAGES = 3
MODE = "fixture"

class DiscoveryError(Exception):
    pass

class PolicyDenied(DiscoveryError):
    pass

class Deferred(DiscoveryError):
    pass

class BadPayload(DiscoveryError):
    pass

# Source-specific live policy is checked in the same local database.
def require_policy(source, mode, db=None, now=time.time):
    if source != SOURCE or mode not in (MODE,"live"):
        raise PolicyDenied("Source not approved for this mode")
    if mode=="live":
        if db is None: raise PolicyDenied("Live policy required")
        setup(db)
        row=db.execute("SELECT * FROM live_policy WHERE source=?",(SOURCE,)).fetchone()
        if not row or not row["enabled"] or row["expires"]<=int(now()) or row["revision"]!=POLICY_REVISION or row["scope"]!="local-personal":
            # Fail closed and remove imported payloads; user-authored tracker remains.
            with _transaction(db):
                db.execute("DELETE FROM discovery_jobs WHERE source=? AND mode='live'",(SOURCE,))
                db.execute("DELETE FROM discovery_cache WHERE source=? AND mode='live'",(SOURCE,))
            raise PolicyDenied("Live policy missing, disabled or expired")

POLICY_REVISION="himalayas-clause-113-reviewed-2026-12-10"
POLICY_URL="https://himalayas.app/terms"
LIVE_MAX_AGE=3600

def _url(value):
    if not isinstance(value, str) or not 1 <= len(value) <= 4096 or any(c.isspace() or ord(c)<32 or ord(c)==127 or c=="\\" for c in value):
        raise BadPayload("Invalid URL")
    try:
        u = urlsplit(value)
        if u.scheme != "https" or not u.hostname or u.username or u.password or u.port not in (None,443):
            raise BadPayload("Invalid HTTPS link")
    except ValueError as exc:
        raise BadPayload("Invalid URL") from exc
    return u

def detail_path(guid):
    u = _url(guid)
    if u.netloc != "himalayas.app" or u.query or u.fragment or not re.fullmatch(r"/companies/[A-Za-z0-9_-]+/jobs/[A-Za-z0-9_-]+",u.path):
        raise BadPayload("Unexpected provider identifier")
    return "/jobs/api" + u.path

def _text(obj, name, maximum, required=False):
    value = obj.get(name)
    if value is None and not required:
        return None
    if not isinstance(value,str) or (required and not value.strip()) or len(value)>maximum:
        raise BadPayload("Invalid " + name)
    return value

def _integer(obj, key):
    value=obj.get(key)
    if type(value) is not int or not 0 < value < 4102444800:
        raise BadPayload("Invalid " + key)
    return value

def _array(obj,key,numeric=False):
    v=obj.get(key)
    if v is None: return None
    if not isinstance(v,list) or len(v)>300: raise BadPayload("Invalid "+key)
    if numeric:
        if any(type(x) not in (int,float) or not math.isfinite(x) or not -14<=x<=14 for x in v): raise BadPayload("Invalid "+key)
    elif any(not isinstance(x,str) or not x.strip() or len(x)>160 for x in v):
        raise BadPayload("Invalid "+key)
    return v

def _salary(obj,key):
    v=obj.get(key)
    if v is None: return None
    if type(v) not in (int,float) or not math.isfinite(v) or not 0<=v<=1e12: raise BadPayload("Invalid salary")
    return v

def normalize(job):
    if not isinstance(job,dict): raise BadPayload("Invalid job")
    guid=_text(job,"guid",4096,True); detail_path(guid)
    apply=_text(job,"applicationLink",4096,True); _url(apply)
    low,high=_salary(job,"minSalary"),_salary(job,"maxSalary")
    if low is not None and high is not None and low>high: raise BadPayload("Invalid salary range")
    currency=_text(job,"currency",3)
    period=_text(job,"salaryPeriod",20)
    if currency and not re.fullmatch("[A-Z]{3}",currency): raise BadPayload("Invalid currency")
    if period and period not in ("hourly","weekly","fortnightly","monthly","annual"): raise BadPayload("Invalid salary period")
    # Do not retain provider HTML, logo, arbitrary metadata or raw payload.
    return dict(guid=guid, apply_url=apply, title=_text(job,"title",300,True),
        company=_text(job,"companyName",300,True), countries=_array(job,"locationRestrictions"),
        offsets=_array(job,"timezoneRestrictions",True), categories=_array(job,"categories"),
        seniority=_array(job,"seniority"), employment=_text(job,"employmentType",40),
        salary_min=low,salary_max=high,currency=currency,period=period,
        updated=_integer(job,"pubDate"),expires=_integer(job,"expiryDate"))

def ph_eligibility(job):
    """Geography only, never a claim of qualifications or legal work eligibility."""
    countries, offsets = job["countries"], job["offsets"]
    if countries is not None and countries and not any(x.casefold() in ("philippines","the philippines","ph") for x in countries):
        return "conflict"
    if offsets is not None and offsets and 8 not in offsets:
        return "conflict"
    if countries is None or offsets is None:
        return "unknown"
    return "compatible"

def parse_page(payload):
    if not isinstance(payload,dict) or not isinstance(payload.get("jobs"),list) or len(payload["jobs"])>20:
        raise BadPayload("Unexpected search response")
    # All-or-nothing page validation; invalid rows do not silently disappear.
    return [normalize(j) for j in payload["jobs"]]

class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs):
        return None

def http_candidate(path, params, *, opener=None, api_key=None):
    """Fixed-host GET transport; call through policy-gated live sync.
    Only documented paths; no redirects, proxy discovery, cookies or arbitrary URLs.
    Returns status, Retry-After, parsed body. Never logs bodies or credentials.
    """
    if path!="/jobs/api/search" and not re.fullmatch(r"/jobs/api/companies/[A-Za-z0-9_-]+/jobs/[A-Za-z0-9_-]+",path):
        raise PolicyDenied("Unapproved endpoint")
    if set(params)-{"q","country","sort","page"} or (path!="/jobs/api/search" and params):
        raise PolicyDenied("Unapproved parameters")
    req=Request(BASE+path+("?" + urlencode(params) if params else ""),headers={"Accept":"application/json","User-Agent":"TindioCareer/0.2 (job discovery preview)"},method="GET")
    if api_key:
        if len(api_key)>512 or any(ord(c)<33 or ord(c)>126 for c in api_key): raise PolicyDenied("Invalid API key format")
        req.add_header("Authorization","Bearer "+api_key)
    opener=opener or build_opener(ProxyHandler({}),NoRedirect())
    try:
        with opener.open(req,timeout=8) as response:
            code=response.status
            if code!=200: return code,response.headers.get("Retry-After"),None
            if response.headers.get_content_type()!="application/json": raise BadPayload("Unexpected response type")
            raw=response.read(MAX_BODY+1)
            if len(raw)>MAX_BODY: raise BadPayload("Response too large")
            try: return code,None,json.loads(raw)
            except (UnicodeError,ValueError) as exc: raise BadPayload("Invalid JSON") from exc
    except HTTPError as exc:
        try: return exc.code,exc.headers.get("Retry-After"),None
        finally: exc.close()
    except (URLError,TimeoutError,OSError) as exc:
        raise Deferred("Transport unavailable") from exc

def setup(db):
    db.row_factory=sqlite3.Row
    db.executescript("""
    CREATE TABLE IF NOT EXISTS live_policy (
        source TEXT PRIMARY KEY, revision TEXT NOT NULL, scope TEXT NOT NULL,
        accepted_at INTEGER NOT NULL, expires INTEGER NOT NULL, enabled INTEGER NOT NULL,
        evidence TEXT NOT NULL);
    CREATE TABLE IF NOT EXISTS discovery_state (
        source TEXT NOT NULL, mode TEXT NOT NULL, suspended INTEGER NOT NULL DEFAULT 0,
        next_allowed INTEGER NOT NULL DEFAULT 0, last_request INTEGER NOT NULL DEFAULT 0,
        utc_day INTEGER NOT NULL DEFAULT -1, requests INTEGER NOT NULL DEFAULT 0,
        failures INTEGER NOT NULL DEFAULT 0, health TEXT NOT NULL DEFAULT 'never run',
        lease_until INTEGER NOT NULL DEFAULT 0, lease_id TEXT,
        PRIMARY KEY(source,mode));
    CREATE TABLE IF NOT EXISTS discovery_jobs (
        source TEXT NOT NULL, mode TEXT NOT NULL, guid TEXT NOT NULL, payload TEXT NOT NULL,
        expires INTEGER NOT NULL, updated INTEGER NOT NULL, checked INTEGER NOT NULL,
        PRIMARY KEY(source,mode,guid));
    CREATE TABLE IF NOT EXISTS discovery_cache (
        source TEXT NOT NULL, mode TEXT NOT NULL, query_hash TEXT NOT NULL,
        checked INTEGER NOT NULL, complete INTEGER NOT NULL,
        PRIMARY KEY(source,mode,query_hash));
    CREATE TABLE IF NOT EXISTS discovery_runs (
        id INTEGER PRIMARY KEY, source TEXT NOT NULL, mode TEXT NOT NULL,
        started INTEGER NOT NULL, finished INTEGER NOT NULL, pages INTEGER NOT NULL,
        received INTEGER NOT NULL, outcome TEXT NOT NULL);
    """)
    db.execute("INSERT OR IGNORE INTO discovery_state(source,mode) VALUES(?,?)",(SOURCE,MODE))
    db.execute("INSERT OR IGNORE INTO discovery_state(source,mode) VALUES(?,?)",(SOURCE,"live"))
    db.commit()

@contextmanager
def _transaction(db):
    db.execute("BEGIN IMMEDIATE")
    try:
        yield
        db.commit()
    except BaseException:
        db.rollback()
        raise

def _state(db,mode=MODE):
    return db.execute("SELECT * FROM discovery_state WHERE source=? AND mode=?",(SOURCE,mode)).fetchone()

def _update(db, mode=MODE, **values):
    # Column names are internal, but enforce the allowed set at the boundary.
    allowed={"suspended","next_allowed","last_request","utc_day","requests","failures","health","lease_until","lease_id"}
    if not values or not set(values)<=allowed:
        raise ValueError("Invalid discovery state fields")
    db.execute("UPDATE discovery_state SET "+",".join(k+"=?" for k in values)+" WHERE source=? AND mode=?",(*values.values(),SOURCE,mode))

@contextmanager
def _lease(db, now, mode=MODE):
    import secrets
    lease=secrets.token_hex(16)
    with _transaction(db):
        s=_state(db,mode); t=int(now())
        if s["suspended"]: raise PolicyDenied("Source suspended after access denial")
        if s["lease_until"]>t: raise Deferred("Another sync is in progress")
        if s["next_allowed"]>t: raise Deferred("Source cooling down")
        _update(db,mode,lease_until=t+LEASE_TTL,lease_id=lease)
    try: yield lease
    finally:
        with _transaction(db):
            if _state(db,mode)["lease_id"]==lease: _update(db,mode,lease_until=0,lease_id=None)

def _reserve(db,lease,now,sleep,mode=MODE):
    with _transaction(db):
        s=_state(db,mode); t=int(now())
        if s["lease_id"]!=lease or s["lease_until"]<=t or s["suspended"]: raise Deferred("Lease or permission lost")
        wait=max(0,s["last_request"]+MIN_GAP-t)
        if s["next_allowed"]>t: raise Deferred("Source cooling down")
    if wait: sleep(wait)
    with _transaction(db):
        s=_state(db,mode); t=int(now())
        if s["lease_id"]!=lease or s["lease_until"]<=t or s["suspended"] or s["next_allowed"]>t or s["last_request"]+MIN_GAP>t: raise Deferred("Request deferred")
        day=t//86400; used=s["requests"] if s["utc_day"]==day else 0
        if used>=DAILY_CAP: raise Deferred("Daily request budget exhausted")
        _update(db,mode,utc_day=day,requests=used+1,last_request=t,lease_until=t+LEASE_TTL)

def _retry_after(raw, now):
    if raw is not None:
        try:
            if re.fullmatch(r"[0-9]{1,12}",str(raw)): return max(60,int(raw))
            date=parsedate_to_datetime(str(raw))
            if date.tzinfo is None: date=date.replace(tzinfo=timezone.utc)
            return max(60,math.ceil(date.timestamp()-now))
        except (TypeError,ValueError,OverflowError): pass
    return 3600

def _assert_active(db,lease,t,mode):
    s=_state(db,mode)
    if s["lease_id"]!=lease or s["lease_until"]<=t or s["suspended"]:
        raise Deferred("Lease or permission lost")
    if mode=="live":
        row=db.execute("SELECT * FROM live_policy WHERE source=?",(SOURCE,)).fetchone()
        if not row or not row["enabled"] or row["expires"]<=t or row["revision"]!=POLICY_REVISION or row["scope"]!="local-personal":
            raise PolicyDenied("Source policy changed")

def _request(db,lease,transport,path,params,now,sleep,allow_missing=False,mode=MODE):
    require_policy(SOURCE,mode,db,now)
    _reserve(db,lease,now,sleep,mode)
    require_policy(SOURCE,mode,db,now)
    try:
        code,retry,body=transport(path,params)
    except (Deferred,BadPayload,TimeoutError,OSError):
        with _transaction(db):
            _assert_active(db,lease,int(now()),mode)
            n=_state(db,mode)["failures"]+1
            _update(db,mode,failures=n,health="transport/payload failure",next_allowed=int(now())+min(3600,60*2**min(n-1,6)))
        raise Deferred("Transport or payload failure")
    if code==200 or (allow_missing and code in (404,410)):
        with _transaction(db):
            _assert_active(db,lease,int(now()),mode)
            _update(db,mode,failures=0,health="responding")
        return code,body
    with _transaction(db):
        _assert_active(db,lease,int(now()),mode)
        n=_state(db,mode)["failures"]+1
        if code in (401,403):
            _update(db,mode,suspended=1,health="access denied",failures=n)
            if mode=="live":
                db.execute("DELETE FROM discovery_jobs WHERE source=? AND mode=?", (SOURCE,mode))
                db.execute("DELETE FROM discovery_cache WHERE source=? AND mode=?", (SOURCE,mode))
        elif code==429:
            _update(db,mode,health="rate limited",next_allowed=int(now())+_retry_after(retry,int(now())),failures=n)
        else:
            _update(db,mode,health="unexpected HTTP status",next_allowed=int(now())+min(3600,60*2**min(n-1,6)),failures=n)
    if code in (401,403): raise PolicyDenied("Source access denied; suspended")
    raise Deferred("Source returned a non-success status")

def purge(db,now):
    with _transaction(db):
        db.execute("DELETE FROM discovery_jobs WHERE expires<=?",(int(now()),))
        db.execute("DELETE FROM discovery_jobs WHERE mode='live' AND checked<=?",(int(now())-86400,))
        db.execute("DELETE FROM discovery_cache WHERE checked<=?",(int(now())-CACHE_TTL,))
        db.execute("DELETE FROM discovery_runs WHERE finished<=?",(int(now())-30*86400,))

def _save(db,jobs,t,mode=MODE,*,lease=None,detail=False):
    with _transaction(db):
        if lease is not None: _assert_active(db,lease,t,mode)
        for j in jobs:
            j=dict(j)
            if mode=="live" and detail: j["detail_checked"]=t
            if j["expires"]<=t:
                db.execute("DELETE FROM discovery_jobs WHERE source=? AND mode=? AND guid=? AND updated<=?",(SOURCE,mode,j["guid"],j["updated"]))
                continue
            db.execute("""INSERT INTO discovery_jobs VALUES(?,?,?,?,?,?,?)
                ON CONFLICT(source,mode,guid) DO UPDATE SET payload=excluded.payload,
                expires=excluded.expires,updated=excluded.updated,checked=excluded.checked
                WHERE excluded.updated>=discovery_jobs.updated""",
                (SOURCE,mode,j["guid"],json.dumps(j,allow_nan=False),j["expires"],j["updated"],t))

def sync_search(db,transport,query="",pages=1,*,source=SOURCE,mode=MODE,now=time.time,sleep=time.sleep):
    require_policy(source,mode,db,now)
    if not isinstance(query,str) or len(query)>100 or any(ord(c)<32 for c in query): raise ValueError("Invalid search query")
    if type(pages) is not int or not 1<=pages<=MAX_PAGES: raise ValueError("Page budget out of range")
    setup(db); purge(db,now)
    key=hashlib.sha256(json.dumps([query.strip(),"PH",pages]).encode()).hexdigest()
    t=int(now())
    with _lease(db,now,mode) as lease:
        hit=db.execute("SELECT * FROM discovery_cache WHERE source=? AND mode=? AND query_hash=?",(SOURCE,mode,key)).fetchone()
        if hit and hit["checked"]+CACHE_TTL>t:
            return {"outcome":"cached","pages":0,"received":0,"complete":bool(hit["complete"])}
        count=0; read=0; complete=False; outcome="partial"
        try:
            for page in range(1,pages+1):
                _,body=_request(db,lease,transport,"/jobs/api/search",{"q":query.strip(),"country":"PH","sort":"recent","page":page},now,sleep,mode=mode)
                try: records=parse_page(body)
                except BadPayload:
                    with _transaction(db):
                        _assert_active(db,lease,int(now()),mode)
                        _update(db,mode,health="invalid schema",next_allowed=int(now())+300)
                    raise
                read+=1; count+=len(records)
                require_policy(source,mode,db,now)
                _save(db,records,int(now()),mode,lease=lease)
                if not records:
                    complete=True; outcome="complete"; break
            with _transaction(db):
                _assert_active(db,lease,int(now()),mode)
                db.execute("INSERT INTO discovery_cache VALUES(?,?,?,?,?) ON CONFLICT(source,mode,query_hash) DO UPDATE SET checked=excluded.checked,complete=excluded.complete",(SOURCE,mode,key,int(now()),int(complete)))
                _update(db,mode,health=outcome)
            return {"outcome":outcome,"pages":read,"received":count,"complete":complete}
        except DiscoveryError:
            outcome="failed" if read==0 else "partial error"
            raise
        finally:
            with _transaction(db):
                db.execute("INSERT INTO discovery_runs(source,mode,started,finished,pages,received,outcome) VALUES(?,?,?,?,?,?,?)",(SOURCE,mode,t,int(now()),read,count,outcome))

def recheck(db,transport,guid,*,source=SOURCE,mode=MODE,now=time.time,sleep=time.sleep):
    require_policy(source,mode,db,now); path=detail_path(guid); setup(db); purge(db,now)
    with _lease(db,now,mode) as lease:
        code,body=_request(db,lease,transport,path,{},now,sleep,allow_missing=True,mode=mode)
        if code in (404,410):
            with _transaction(db):
                _assert_active(db,lease,int(now()),mode)
                db.execute("DELETE FROM discovery_jobs WHERE source=? AND mode=? AND guid=?",(SOURCE,mode,guid))
            return "removed"
        if not isinstance(body,dict): raise BadPayload("Invalid detail response")
        job=normalize(body.get("job"))
        if job["guid"]!=guid: raise BadPayload("Provider identifier mismatch")
        require_policy(source,mode,db,now)
        _save(db,[job],int(now()),mode,lease=lease,detail=True)
        return "open" if job["expires"]>int(now()) else "removed"

def list_jobs(db,*,now=time.time,compatible_only=False,mode=MODE,detail_only=False):
    setup(db); require_policy(SOURCE,mode,db,now); purge(db,now)
    if mode=="live" and _state(db,mode)["suspended"]: return []
    rows=db.execute("SELECT payload,checked FROM discovery_jobs WHERE source=? AND mode=? ORDER BY updated DESC,guid",(SOURCE,mode)).fetchall()
    result=[]
    for row in rows:
        if mode=="live" and row["checked"]<=int(now())-LIVE_MAX_AGE: continue
        j=json.loads(row["payload"]); j["geo"]=ph_eligibility(j); j["checked"]=row["checked"]
        if mode=="live" and detail_only and not (int(now())-900<j.get("detail_checked",0)<=int(now())): continue
        if not compatible_only or j["geo"]=="compatible": result.append(j)
    return result

def health(db,mode=MODE):
    setup(db)
    s=_state(db,mode)
    return {k:s[k] for k in ("health","suspended","requests","utc_day","next_allowed")}

def demo_transport(path,params,*,now=time.time):
    """Synthetic job fixture; never makes a network request."""
    t=int(now())
    fixture=dict(guid=BASE+"/companies/tindio-fixture/jobs/demo-engineer",
        applicationLink=BASE+"/companies/tindio-fixture/jobs/demo-engineer?utm_source=api",
        title="DEMO — Python Automation Engineer",companyName="Fictional Demo Company",
        locationRestrictions=["Philippines"],timezoneRestrictions=[8],categories=["Python","Automation"],
        employmentType="Full Time",seniority=["Mid-level"],currency="PHP",minSalary=None,maxSalary=None,
        salaryPeriod="monthly",pubDate=t,expiryDate=t+86400)
    if path=="/jobs/api/search":
        q=params.get("q","").casefold()
        return 200,None,{"jobs":[fixture] if params.get("page")==1 and (not q or q in fixture["title"].casefold()) else []}
    if path==detail_path(fixture["guid"]): return 200,None,{"job":fixture}
    return 404,None,None
