"""One explicitly approved personal board per ATS, with daily cap and expiry.

No permission inferred from public endpoints. No CV/keywords sent. Configured
operator process only; a synthetic transport is used for disposable CI.
Catalog snapshots expire after one hour; historical retention requires the
operator's explicit permission covering both collection and retained tracker rows.
"""
import hashlib,json,os,subprocess,sys
from datetime import datetime,timezone,timedelta
from uuid import UUID,uuid4
from psycopg.types.json import Jsonb
from . import ats_transport,authorized_import,postgres_live
from .postgres_preview import tenant_transaction
from .postgres_workspace import clean_text
from .integration_http import IntegrationError

def _owner(owner,configured):
    owner=UUID(str(owner))
    if configured and (os.getenv("CAREER_ENABLE_AUTHORIZED_ATS")!="yes" or os.getenv("CAREER_INTEGRATION_OWNER")!=str(owner)):
        raise ValueError("Authorized ATS integration disabled or owner not approved")
    return owner

def configure(conn,owner,source,board,company,permission,*,accepted=False,enabled=True,configured=False,now=None):
    owner=_owner(owner,configured)
    ats_transport.endpoint(source,board)
    company=clean_text(company,200,True); permission=clean_text(permission,300,True)
    if enabled and not accepted: raise ValueError("Explicit employer and provider collection/retention permission required.")
    now=now or datetime.now(timezone.utc)
    with tenant_transaction(conn,owner):
        conn.execute("""INSERT INTO career.authorized_board_policy(user_id,source,board,company,permission_ref,enabled,expires_at,generation,next_allowed)
          VALUES(%s,%s,%s,%s,%s,%s,%s,%s,%s) ON CONFLICT(user_id,source) DO UPDATE
          SET board=excluded.board,company=excluded.company,permission_ref=excluded.permission_ref,enabled=excluded.enabled,
          expires_at=excluded.expires_at,generation=excluded.generation,reservation=NULL""",
          (owner,source,board,company,permission,enabled,now+timedelta(days=30) if enabled else now,uuid4(),now))
        conn.execute("DELETE FROM career.authorized_board_rows WHERE user_id=%s AND source=%s",(owner,source))

def bounded(source,board):
    ats_transport.endpoint(source,board)
    env={k:v for k,v in os.environ.items() if k in ("PATH","LANG","LC_ALL","SYSTEMROOT","WINDIR")}
    env["PYTHONNOUSERSITE"]="1"
    r=subprocess.run([sys.executable,"-m","app.ats_transport"],input=json.dumps({"source":source,"board":board}).encode(),
       stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,env=env,timeout=20,check=True)
    if len(r.stdout)>3*ats_transport.MAX: raise IntegrationError("ATS response too large")
    result=json.loads(r.stdout)
    if not isinstance(result,list) or len(result)!=3 or type(result[0]) is not int: raise IntegrationError("Invalid ATS response")
    return result

def tick(conn,owner,source,*,configured=False,transport=None,clock=None):
    owner=_owner(owner,configured)
    if source not in ats_transport.ENDPOINTS: raise ValueError("Invalid ATS")
    if configured and transport is not None: raise ValueError("Injected production transport denied")
    if not configured and transport is None: raise ValueError("Synthetic transport required")
    clock=clock or (lambda:datetime.now(timezone.utc))
    now=clock(); day=now.astimezone(timezone.utc).date()
    with tenant_transaction(conn,owner):
        conn.execute("DELETE FROM career.authorized_board_rows WHERE user_id=%s AND source=%s AND checked_at<=%s",(owner,source,now-timedelta(hours=1)))
        row=conn.execute("""SELECT board,company,permission_ref,enabled,suspended,expires_at,generation,budget_day,requests,next_allowed
         FROM career.authorized_board_policy WHERE user_id=%s AND source=%s FOR UPDATE""",(owner,source)).fetchone()
        if not row or not row[3] or row[4] or row[5]<=now:
            conn.execute("DELETE FROM career.authorized_board_rows WHERE user_id=%s AND source=%s",(owner,source))
            return "denied"
        if row[7]>day or row[9]>now: return "not due"
        used=row[8] if row[7]==day else 0
        if used>=2: return "budget exhausted"
        reservation=uuid4()
        conn.execute("""UPDATE career.authorized_board_policy SET budget_day=%s,requests=%s,next_allowed=%s,reservation=%s
          WHERE user_id=%s AND source=%s""",(day,used+1,now+timedelta(hours=12),reservation,owner,source))
    status=0; retry=None; records=[]
    try:
        status,retry,payload=(transport or bounded)(source,row[0])
        if status==200:
            entries=payload if source=="lever" else payload.get("jobs") if isinstance(payload,dict) else None
            if not isinstance(entries,list) or len(entries)>100: raise ValueError("Board response exceeds supported snapshot")
            if entries:
                # Strip descriptions before passing to existing importer. Preserve
                # only documented fields; unlisted Ashby jobs are omitted.
                if source=="greenhouse":
                    reduced={"jobs":[{k:x.get(k) for k in ("title","absolute_url","location")} for x in entries]}
                elif source=="lever":
                    reduced=[{k:x.get(k) for k in ("text","hostedUrl","categories")} for x in entries]
                else:
                    reduced={"jobs":[{k:x.get(k) for k in ("title","jobUrl","isListed","location")} for x in entries if x.get("isListed") is True]}
                if source!="ashby" or reduced["jobs"]:
                    records=authorized_import.parse(source,json.dumps(reduced),company=row[1],board=row[0],permission=row[2],accepted=True)
    except Exception: status=0; records=[]
    end=clock()
    with tenant_transaction(conn,owner):
        state=conn.execute("""SELECT enabled,suspended,expires_at,generation,reservation
          FROM career.authorized_board_policy WHERE user_id=%s AND source=%s FOR UPDATE""",(owner,source)).fetchone()
        if not state or not state[0] or state[1] or state[2]<=end or state[3]!=row[6] or state[4]!=reservation: return "superseded"
        # Failed/partial refresh never leaves an old snapshot visible.
        conn.execute("DELETE FROM career.authorized_board_rows WHERE user_id=%s AND source=%s",(owner,source))
        if status in (401,403):
            conn.execute("UPDATE career.authorized_board_policy SET suspended=true,reservation=NULL WHERE user_id=%s AND source=%s",(owner,source))
            return "suspended"
        if status!=200:
            delay=max(12*3600,postgres_live._retry_delay(retry,end))
            conn.execute("UPDATE career.authorized_board_policy SET next_allowed=%s,reservation=NULL WHERE user_id=%s AND source=%s",(end+timedelta(seconds=delay),owner,source))
            return "deferred"
        for item in records:
            ref=hashlib.sha256(item["url"].encode()).hexdigest()
            conn.execute("INSERT INTO career.authorized_board_rows(user_id,source,ref,payload,checked_at) VALUES(%s,%s,%s,%s,%s)",(owner,source,ref,Jsonb(item),end))
        conn.execute("UPDATE career.authorized_board_policy SET reservation=NULL WHERE user_id=%s AND source=%s",(owner,source))
    return "snapshot checked"

def visible(repo):
    return [dict(source=s,ref=ref,checked_at=checked,**payload) for s,ref,payload,checked in repo.conn.execute("""SELECT r.source,r.ref,r.payload,r.checked_at
      FROM career.authorized_board_rows r JOIN career.authorized_board_policy p USING(user_id,source)
      WHERE r.user_id=%s AND p.enabled AND NOT p.suspended AND p.expires_at>now()
      AND r.checked_at>now()-interval '1 hour' ORDER BY r.checked_at DESC,r.source,r.ref LIMIT 300""",(repo.user_id,))]

def save(repo,source,key):
    row=repo.conn.execute("""SELECT r.payload,p.board,p.permission_ref FROM career.authorized_board_rows r
      JOIN career.authorized_board_policy p USING(user_id,source)
      WHERE r.user_id=%s AND r.source=%s AND r.ref=%s AND p.enabled AND NOT p.suspended
      AND p.expires_at>now() AND r.checked_at>now()-interval '1 hour' FOR UPDATE OF p""",(repo.user_id,source,key)).fetchone()
    if not row: raise LookupError("Board record unavailable")
    ident=repo.add_manual_job(**row[0])
    job=repo.conn.execute("SELECT id FROM career.manual_jobs WHERE user_id=%s AND url=%s",(repo.user_id,row[0]["url"])).fetchone()[0]
    repo.conn.execute("""INSERT INTO career.manual_import_provenance(user_id,manual_job_id,source,board,permission_ref)
       VALUES(%s,%s,%s,%s,%s) ON CONFLICT(user_id,manual_job_id) DO NOTHING""",(repo.user_id,job,source,row[1],row[2]))
    return ident
