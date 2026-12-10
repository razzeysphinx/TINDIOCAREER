"""Tenant-scoped workspace methods for the isolated PostgreSQL adapter.

Only called inside tenant_transaction. No SQLite access, provider fetches,
external AI, or notification delivery. All SQL uses explicit ownership predicates.
"""
import re
from datetime import date,timedelta
from decimal import Decimal, InvalidOperation
from uuid import uuid4
from psycopg.rows import dict_row
from psycopg.types.json import Jsonb
from . import intelligence as ai
from .workspace import DEFAULT_SETTINGS, DOCUMENT_KINDS, WORKSPACE_STATUSES, POST_APPLICATION, local_today

def money(value,currency):
    if value in ("",None):
        return None,""
    try:
        n=Decimal(str(value))
        if not n.is_finite() or not 0<=n<=10**12 or n!=n.quantize(Decimal(".01")):
            raise ValueError("Invalid salary precision or range.")
    except (InvalidOperation,TypeError) as exc: raise ValueError("Invalid salary.") from exc
    if not re.fullmatch("[A-Z]{3}",currency): raise ValueError("Invalid currency.")
    return n,currency

def clean_text(value,limit,required=False):
    if not isinstance(value,str) or len(value)>limit or "\x00" in value or (required and not value.strip()):
        raise ValueError("Invalid text field.")
    return value.strip() if required else value

def validate_profile(payload):
    if not isinstance(payload,dict) or set(payload)!=set(ai.profile_data()):
        raise ValueError("Invalid confirmed profile schema.")
    keys=("skills","roles","certifications","not_held","target_roles","excluded")
    if any(not isinstance(payload[k],list) or len(payload[k])>300 or any(not isinstance(x,str) for x in payload[k]) for k in keys):
        raise ValueError("Invalid confirmed profile list.")
    p=payload.copy()
    for k in keys: p[k]=",".join(p[k])
    return ai.profile_data(**p)

class WorkspaceRepository:
    def _all(self,query,params=()):
        with self.conn.cursor(row_factory=dict_row) as cur:
            cur.execute(query,(self.user_id,*params))
            return cur.fetchall()

    def _one(self,query,params=()):
        rows=self._all(query,params)
        if not rows: raise LookupError("Record not found.")
        return rows[0]

    def confirm_profile(self,**fields):
        p=ai.profile_data(**fields)
        self.save_profile(p)
        return p

    def clear_profile(self):
        self.conn.execute("DELETE FROM career.profile_snapshots WHERE user_id=%s",(self.user_id,))
        self.conn.execute("DELETE FROM career.profiles WHERE user_id=%s",(self.user_id,))

    def snapshots(self):
        return self._all("SELECT id,name,created_at FROM career.profile_snapshots WHERE user_id=%s ORDER BY created_at DESC,id")

    def save_snapshot(self,name):
        name=clean_text(name,100,True)
        # Serialize snapshot limit checks for this owner.
        self.conn.execute("SELECT pg_advisory_xact_lock(hashtextextended(%s,1))",(str(self.user_id),))
        payload=self.read_profile()
        if payload is None: raise ValueError("Confirm a profile first.")
        payload=validate_profile(payload)
        if len(self.snapshots())>=30: raise ValueError("Maximum 30 snapshots.")
        ident=uuid4()
        self.conn.execute("INSERT INTO career.profile_snapshots(user_id,id,name,payload) VALUES(%s,%s,%s,%s)",(self.user_id,ident,name,Jsonb(payload)))
        return ident

    def snapshot(self,ident):
        return self._one("SELECT id,name,payload,created_at FROM career.profile_snapshots WHERE user_id=%s AND id=%s",(ident,))

    def restore_snapshot(self,ident):
        payload=validate_profile(self.snapshot(ident)["payload"])
        self.save_profile(payload)
        return payload

    def delete_snapshot(self,ident):
        if not self.conn.execute("DELETE FROM career.profile_snapshots WHERE user_id=%s AND id=%s",(self.user_id,ident)).rowcount: raise LookupError("Record not found.")

    def list_manual_jobs(self):
        return self._all("""SELECT j.id,j.title,j.company,j.location,j.url,j.skills,j.created_at,
          EXISTS(SELECT 1 FROM career.removed_opportunities m WHERE m.user_id=j.user_id AND m.source='manual' AND m.reference=j.id::text) AS removed
          FROM career.manual_jobs j WHERE j.user_id=%s ORDER BY j.created_at DESC,j.id LIMIT 500""")

    def items(self,include_archived=False):
        return self._all("""SELECT a.id,a.saved_id,s.source,s.label,j.id AS manual_job_id,
          coalesce(j.title,s.label) AS title,coalesce(j.company,'Provider listing unavailable') AS company,
          j.location,j.url AS apply_url,j.skills,a.status,a.notes,a.applied_date,a.follow_up_date,
          a.recruiter_name,a.recruiter_email,a.offered_salary,a.salary_currency,a.created_at,a.updated_at
          FROM career.applications a JOIN career.saved_opportunities s ON s.user_id=a.user_id AND s.id=a.saved_id
          LEFT JOIN career.manual_jobs j ON j.user_id=s.user_id AND j.id=s.manual_job_id
          WHERE a.user_id=%s AND (%s OR a.status<>'Archived') ORDER BY a.updated_at DESC,a.id LIMIT 500""",(include_archived,))

    def detail(self,ident):
        return self._one("""SELECT a.id,a.status,a.notes,a.applied_date,a.follow_up_date,a.recruiter_name,a.recruiter_email,
          a.offered_salary,a.salary_currency,s.label,s.source,
          coalesce(j.url,l.payload->>'apply_url') AS apply_url,l.payload->>'guid' AS source_url,l.checked AS source_checked
          FROM career.applications a JOIN career.saved_opportunities s ON s.user_id=a.user_id AND s.id=a.saved_id
          LEFT JOIN career.manual_jobs j ON j.user_id=s.user_id AND j.id=s.manual_job_id
          LEFT JOIN career.live_visible l ON s.source='himalayas' AND l.ref=s.provider_ref AND l.mode='local-personal'
          WHERE a.user_id=%s AND a.id=%s""",(ident,))

    def history(self,ident):
        self.detail(ident)
        return self._all("""SELECT old_status,new_status,detail,created_at FROM career.application_events
          WHERE user_id=%s AND application_id=%s ORDER BY created_at DESC,id DESC LIMIT 500""",(ident,))

    def update_details(self,ident,*,status,confirm_applied=False,applied_date="",follow_up_date="",recruiter_name="",recruiter_email="",offered_salary="",salary_currency="",notes=""):
        if status not in WORKSPACE_STATUSES: raise ValueError("Invalid status.")
        clean_text(recruiter_name,200); clean_text(recruiter_email,254); clean_text(notes,4000)
        if recruiter_email and not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+",recruiter_email): raise ValueError("Invalid email.")
        applied=date.fromisoformat(applied_date) if applied_date else None
        follow=date.fromisoformat(follow_up_date) if follow_up_date else None
        amount,currency=money(offered_salary,salary_currency)
        old=self._one("SELECT status FROM career.applications WHERE user_id=%s AND id=%s FOR UPDATE",(ident,))["status"]
        if status in POST_APPLICATION and old not in POST_APPLICATION:
            if not confirm_applied: raise ValueError("Confirm actual manual submission.")
            applied=applied or local_today(self.settings())
        self.conn.execute("""UPDATE career.applications SET status=%s,applied_date=%s,follow_up_date=%s,
          recruiter_name=%s,recruiter_email=%s,offered_salary=%s,salary_currency=%s,notes=%s,updated_at=now()
          WHERE user_id=%s AND id=%s""",(status,applied,follow,recruiter_name.strip(),recruiter_email.strip(),amount,currency,notes,self.user_id,ident))
        if old!=status:
            self.conn.execute("""INSERT INTO career.application_events(user_id,id,application_id,old_status,new_status,detail)
              VALUES(%s,%s,%s,%s,%s,%s)""",(self.user_id,uuid4(),ident,old,status,notes.strip()[:1000]))
        return self.detail(ident)

    def documents(self,app_id=None):
        if app_id is not None: self.detail(app_id)
        return self._all("""SELECT id,application_id,kind,title,created_at,updated_at FROM career.document_drafts
          WHERE user_id=%s AND (%s::uuid IS NULL OR application_id=%s::uuid) ORDER BY updated_at DESC,id LIMIT 500""",(app_id,app_id))

    def document(self,ident):
        return self._one("SELECT id,application_id,kind,title,content,created_at,updated_at FROM career.document_drafts WHERE user_id=%s AND id=%s",(ident,))

    def save_document(self,kind,title,content,application_id=None):
        if kind not in DOCUMENT_KINDS: raise ValueError("Invalid document type.")
        title=clean_text(title,200,True); clean_text(content,20000,True)
        if application_id is not None: self.detail(application_id)
        ident=uuid4()
        self.conn.execute("INSERT INTO career.document_drafts(user_id,id,application_id,kind,title,content) VALUES(%s,%s,%s,%s,%s,%s)",
            (self.user_id,ident,application_id,kind,title,content))
        return ident

    def update_document(self,ident,title,content):
        title=clean_text(title,200,True); clean_text(content,20000,True)
        if not self.conn.execute("UPDATE career.document_drafts SET title=%s,content=%s,updated_at=now() WHERE user_id=%s AND id=%s",(title,content,self.user_id,ident)).rowcount: raise LookupError("Record not found.")
        return self.document(ident)

    def delete_document(self,ident):
        if not self.conn.execute("DELETE FROM career.document_drafts WHERE user_id=%s AND id=%s",(self.user_id,ident)).rowcount: raise LookupError("Record not found.")

    def searches(self):
        return self._all("""SELECT id,name,query,geo,employment,compatible_only,min_salary,currency,use_preferences,sort_order,created_at
          FROM career.saved_searches WHERE user_id=%s ORDER BY created_at DESC,id LIMIT 500""")

    def save_search(self,*,name,query="",geo="any",employment="",compatible_only=False,min_salary="",currency="",use_preferences=False,sort_order="match"):
        name=clean_text(name,100,True); clean_text(query,100)
        if geo not in ("any","compatible","conflict","unknown") or employment not in ("","Full Time","Part Time","Contract","Freelance","Temporary","Internship") or sort_order not in ("match","newest"):
            raise ValueError("Invalid search filter.")
        amount,currency=money(min_salary,currency)
        ident=uuid4()
        self.conn.execute("""INSERT INTO career.saved_searches(user_id,id,name,query,geo,employment,compatible_only,min_salary,currency,use_preferences,sort_order)
          VALUES(%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)""",(self.user_id,ident,name,query.strip(),geo,employment,compatible_only,amount,currency,use_preferences,sort_order))
        return ident

    def delete_search(self,ident):
        if not self.conn.execute("DELETE FROM career.saved_searches WHERE user_id=%s AND id=%s",(self.user_id,ident)).rowcount: raise LookupError("Record not found.")

    def settings(self):
        rows=self._all("SELECT payload FROM career.workspace_settings WHERE user_id=%s")
        return {**DEFAULT_SETTINGS,**(rows[0]["payload"] if rows else {})}

    def save_settings(self,payload):
        if set(payload)!=set(DEFAULT_SETTINGS): raise ValueError("Invalid settings schema.")
        country=clean_text(payload["country"],80,True)
        if payload["work_mode"] not in ("Remote","Hybrid","On-site","Any") or payload["timezone"] not in ("Asia/Manila","UTC","America/New_York","Europe/London","Asia/Singapore","Australia/Sydney") or payload["summary_frequency"] not in ("off","daily","weekly"):
            raise ValueError("Invalid preferences.")
        types=payload["employment_types"]
        if not isinstance(types,list) or len(types)>6 or any(x not in ("Full-time","Part-time","Contract","Freelance","Temporary","Internship") for x in types) or len(set(types))!=len(types):
            raise ValueError("Invalid employment types.")
        if type(payload["reminders_enabled"]) is not bool: raise ValueError("Invalid reminder setting.")
        for k in ("quiet_start","quiet_end"):
            if not re.fullmatch(r"(?:[01]\d|2[0-3]):[0-5]\d",payload[k]): raise ValueError("Invalid quiet hours.")
        payload={**payload,"country":country}
        self.conn.execute("""INSERT INTO career.workspace_settings(user_id,payload) VALUES(%s,%s)
          ON CONFLICT(user_id) DO UPDATE SET payload=excluded.payload,updated_at=now()""",(self.user_id,Jsonb(payload)))
        return payload

    def reminders(self,today=None):
        settings=self.settings()
        if not settings["reminders_enabled"]: return []
        end=(today or local_today(settings))+timedelta(days=3)
        return self._all("""WITH due AS (
          SELECT a.id,s.label,a.status,a.follow_up_date,'follow-up' AS kind FROM career.applications a
          JOIN career.saved_opportunities s ON s.user_id=a.user_id AND s.id=a.saved_id
          WHERE a.user_id=%s AND a.follow_up_date<=%s AND a.status NOT IN ('Archived','Accepted','Rejected','Withdrawn')
          UNION ALL
          SELECT a.id,s.label,a.status,m.due_date,m.kind FROM career.application_milestones m
          JOIN career.applications a ON a.user_id=m.user_id AND a.id=m.application_id
          JOIN career.saved_opportunities s ON s.user_id=a.user_id AND s.id=a.saved_id
          WHERE m.user_id=%s AND m.due_date<=%s AND a.status NOT IN ('Archived','Accepted','Rejected','Withdrawn'))
          SELECT * FROM due ORDER BY follow_up_date,id,kind LIMIT 500""",(end,self.user_id,end))

    def dashboard(self):
        counts=self._all("SELECT status,count(*) AS n FROM career.applications WHERE user_id=%s GROUP BY status")
        c={r["status"]:r["n"] for r in counts}
        total=lambda statuses:sum(c.get(x,0) for x in statuses)
        return dict(total=sum(c.values()),saved=total(("Discovered","Saved","Interested","Preparing application")),
          applied=total(("Applied","Under review","Assessment","Interview scheduled","Final interview","Offer received")),
          interviews=total(("Interview scheduled","Assessment","Final interview")),offers=total(("Offer received","Accepted")),
          reminders=len(self.reminders()),recent=self.items(True)[:5])
