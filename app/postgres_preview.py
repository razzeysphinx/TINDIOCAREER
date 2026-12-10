"""Isolated PostgreSQL repository experiment. Not connected to the running web app.

Only a verified server-side identity may supply the tenant UUID in a future
request adapter. A custom GUC is defense in depth, NOT an authentication boundary
against arbitrary SQL execution by the application role.
"""
from contextlib import contextmanager
from uuid import UUID, uuid4
from psycopg.pq import TransactionStatus
from psycopg.types.json import Jsonb
from .core import canonical_url
from .workspace import WORKSPACE_STATUSES, POST_APPLICATION
from .postgres_workspace import WorkspaceRepository,validate_profile

@contextmanager
def tenant_transaction(conn,user_id):
    uid=UUID(str(user_id))
    if conn.info.transaction_status != TransactionStatus.IDLE:
        raise RuntimeError("Tenant context requires a fresh transaction.")
    with conn.transaction():
        conn.execute("SET LOCAL statement_timeout='15s'")
        conn.execute("SET LOCAL lock_timeout='5s'")
        conn.execute("SELECT set_config('career.user_id',%s,true)",(str(uid),))
        yield TenantRepository(conn,uid)

class TenantRepository(WorkspaceRepository):
    def __init__(self,conn,user_id):
        self.conn=conn
        self.user_id=user_id

    def save_profile(self,payload):
        payload=validate_profile(payload)
        self.conn.execute("""INSERT INTO career.profiles(user_id,payload) VALUES(%s,%s)
            ON CONFLICT(user_id) DO UPDATE SET payload=excluded.payload,version=career.profiles.version+1""",
            (self.user_id,Jsonb(payload)))

    def read_profile(self):
        row=self.conn.execute("SELECT payload FROM career.profiles WHERE user_id=%s",(self.user_id,)).fetchone()
        return row[0] if row else None

    def add_manual_job(self,title,company,url,location="",skills=""):
        title=title.strip(); company=company.strip()
        if not 1<=len(title)<=200 or not 1<=len(company)<=200:
            raise ValueError("Invalid title or company.")
        url=canonical_url(url)
        job_id=self.conn.execute("""INSERT INTO career.manual_jobs(user_id,id,title,company,location,url,skills)
            VALUES(%s,%s,%s,%s,%s,%s,%s) ON CONFLICT(user_id,url) DO UPDATE SET url=excluded.url RETURNING id""",
            (self.user_id,uuid4(),title,company,location,url,skills)).fetchone()[0]
        self.conn.execute("DELETE FROM career.removed_opportunities WHERE user_id=%s AND source='manual' AND reference=%s",(self.user_id,str(job_id)))
        saved_id=self.conn.execute("""INSERT INTO career.saved_opportunities(user_id,id,source,manual_job_id,label)
            VALUES(%s,%s,'manual',%s,%s) ON CONFLICT(user_id,manual_job_id) DO UPDATE SET manual_job_id=excluded.manual_job_id RETURNING id""",
            (self.user_id,uuid4(),job_id,(title+" — "+company)[:200])).fetchone()[0]
        row=self.conn.execute("""INSERT INTO career.applications(user_id,id,saved_id)
            VALUES(%s,%s,%s) ON CONFLICT(user_id,saved_id) DO NOTHING RETURNING id""",
            (self.user_id,uuid4(),saved_id)).fetchone()
        if row:
            app_id=row[0]
            self.conn.execute("INSERT INTO career.application_events(user_id,id,application_id,new_status) VALUES(%s,%s,%s,'Saved')",(self.user_id,uuid4(),app_id))
        else:
            app_id=self.conn.execute("SELECT id FROM career.applications WHERE user_id=%s AND saved_id=%s",(self.user_id,saved_id)).fetchone()[0]
        return app_id

    def get_application(self,app_id):
        return self.conn.execute("SELECT id,status,notes FROM career.applications WHERE user_id=%s AND id=%s",(self.user_id,app_id)).fetchone()

    def update_status(self,app_id,status,*,confirm_applied=False,notes=""):
        if status not in WORKSPACE_STATUSES or len(notes)>4000: raise ValueError("Invalid status or notes.")
        row=self.conn.execute("SELECT status FROM career.applications WHERE user_id=%s AND id=%s FOR UPDATE",(self.user_id,app_id)).fetchone()
        if not row: raise LookupError("Application not found.")
        old=row[0]
        if status in POST_APPLICATION and old not in POST_APPLICATION and not confirm_applied:
            raise ValueError("Confirm actual manual submission.")
        self.conn.execute("""UPDATE career.applications SET status=%s,notes=%s,updated_at=now()
            WHERE user_id=%s AND id=%s""",(status,notes,self.user_id,app_id))
        if old!=status:
            self.conn.execute("""INSERT INTO career.application_events(user_id,id,application_id,old_status,new_status,detail)
                VALUES(%s,%s,%s,%s,%s,%s)""",(self.user_id,uuid4(),app_id,old,status,notes[:1000]))

    def add_document(self,app_id,title,content):
        if not self.get_application(app_id): raise LookupError("Application not found.")
        doc=uuid4()
        self.conn.execute("""INSERT INTO career.document_drafts(user_id,id,application_id,kind,title,content)
            VALUES(%s,%s,%s,'user-document',%s,%s)""",(self.user_id,doc,app_id,title,content))
        return doc

    def delete_application(self,app_id):
        # Remove saved opportunity and dependent records together, never another tenant's.
        row=self.conn.execute("""SELECT a.saved_id,s.source,s.manual_job_id,s.provider_ref FROM career.applications a JOIN career.saved_opportunities s ON s.user_id=a.user_id AND s.id=a.saved_id WHERE a.user_id=%s AND a.id=%s FOR UPDATE OF a,s""",(self.user_id,app_id)).fetchone()
        if not row: raise LookupError("Application not found.")
        self.conn.execute("INSERT INTO career.removed_opportunities(user_id,source,reference) VALUES(%s,%s,%s) ON CONFLICT DO NOTHING",(self.user_id,row[1],str(row[2]) if row[1]=="manual" else row[3]))
        self.conn.execute("DELETE FROM career.saved_opportunities WHERE user_id=%s AND id=%s",(self.user_id,row[0]))
