"""Authenticated JSON workspace routes, mounted only by the synthetic test harness."""
from contextlib import contextmanager,closing
from typing import Literal
from uuid import UUID
from fastapi import Request,HTTPException
from pydantic import BaseModel,Field,ConfigDict
import psycopg
from .postgres_preview import tenant_transaction

class Input(BaseModel):
    model_config=ConfigDict(extra="forbid")

class Profile(Input):
    skills:str=Field("",max_length=10000)
    roles:str=Field("",max_length=5000)
    years:str=Field("",max_length=20)
    education:str=Field("",max_length=300)
    certifications:str=Field("",max_length=5000)
    not_held:str=Field("",max_length=10000)
    target_roles:str=Field("",max_length=5000)
    excluded:str=Field("",max_length=5000)
    minimum_salary:str=Field("",max_length=32)
    currency:str=Field("",max_length=3)
    weights:list[float]=Field(default_factory=lambda:[55,35,10],min_length=3,max_length=3)

class Name(Input):
    name:str=Field(min_length=1,max_length=100)

class Job(Input):
    title:str=Field(min_length=1,max_length=200)
    company:str=Field(min_length=1,max_length=200)
    url:str=Field(max_length=4096)
    location:str=Field("",max_length=300)
    skills:str=Field("",max_length=3000)

class Details(Input):
    status:str=Field(max_length=50)
    confirm_applied:bool=False
    applied_date:str=Field("",max_length=10)
    follow_up_date:str=Field("",max_length=10)
    recruiter_name:str=Field("",max_length=200)
    recruiter_email:str=Field("",max_length=254)
    offered_salary:str=Field("",max_length=32)
    salary_currency:str=Field("",max_length=3)
    notes:str=Field("",max_length=4000)

class Document(Input):
    title:str=Field(min_length=1,max_length=200)
    content:str=Field(min_length=1,max_length=20000)

class NewDocument(Document):
    kind:Literal["cover-letter","recruiter-message","follow-up","interview-prep","user-document"]
    application_id:UUID|None=None

class Search(Input):
    name:str=Field(min_length=1,max_length=100)
    query:str=Field("",max_length=100)
    geo:str=Field("any",max_length=20)
    employment:str=Field("",max_length=40)
    compatible_only:bool=False
    min_salary:str=Field("",max_length=32)
    currency:str=Field("",max_length=3)
    use_preferences:bool=False
    sort_order:str=Field("match",max_length=10)

class Settings(Input):
    country:str=Field(min_length=1,max_length=80)
    work_mode:Literal["Remote","Hybrid","On-site","Any"]
    employment_types:list[str]=Field(max_length=6)
    timezone:str=Field(max_length=80)
    reminders_enabled:bool
    summary_frequency:Literal["off","daily","weekly"]
    quiet_start:str=Field(max_length=5)
    quiet_end:str=Field(max_length=5)

class Compare(Input):
    ids:list[UUID]=Field(min_length=2,max_length=3)

def mount_workspace(app,auth_dsn,app_dsn,auth,current):
    @contextmanager
    def repo(request,write=False):
        with closing(psycopg.connect(auth_dsn,autocommit=True)) as conn:
            session=current(request,auth(conn),write)
        try:
            with closing(psycopg.connect(app_dsn,autocommit=True)) as conn:
                with tenant_transaction(conn,session.user_id) as r:
                    yield r
        except LookupError: raise HTTPException(404,"Record not found")
        except (ValueError,psycopg.errors.CheckViolation,psycopg.errors.StringDataRightTruncation): raise HTTPException(400,"Invalid workspace input")

    @app.get("/workspace/dashboard")
    def dashboard(request:Request):
        with repo(request) as r: return r.dashboard()

    @app.get("/workspace/profile")
    def profile(request:Request):
        with repo(request) as r: return {"profile":r.read_profile()}

    @app.put("/workspace/profile")
    def confirm(request:Request,body:Profile):
        with repo(request,True) as r: return r.confirm_profile(**body.model_dump())

    @app.delete("/workspace/profile")
    def clear(request:Request,confirm:bool=False):
        with repo(request,True) as r:
            if not confirm: raise HTTPException(400,"Confirmation required")
            r.clear_profile()
        return {"deleted":True}

    @app.get("/workspace/snapshots")
    def snapshots(request:Request):
        with repo(request) as r: return r.snapshots()

    @app.post("/workspace/snapshots")
    def save_snapshot(request:Request,body:Name):
        with repo(request,True) as r: return {"id":r.save_snapshot(body.name)}

    @app.get("/workspace/snapshots/{ident}")
    def snapshot(request:Request,ident:UUID):
        with repo(request) as r: return r.snapshot(ident)

    @app.post("/workspace/snapshots/{ident}/restore")
    def restore(request:Request,ident:UUID,confirm:bool=False):
        with repo(request,True) as r:
            if not confirm: raise HTTPException(400,"Confirmation required")
            return r.restore_snapshot(ident)

    @app.delete("/workspace/snapshots/{ident}")
    def delete_snapshot(request:Request,ident:UUID,confirm:bool=False):
        with repo(request,True) as r:
            if not confirm: raise HTTPException(400,"Confirmation required")
            r.delete_snapshot(ident)
        return {"deleted":True}

    @app.get("/workspace/jobs")
    def jobs(request:Request):
        with repo(request) as r: return r.list_manual_jobs()

    @app.post("/workspace/jobs")
    def add(request:Request,body:Job):
        with repo(request,True) as r: return {"id":r.add_manual_job(**body.model_dump())}

    @app.get("/workspace/applications")
    def applications(request:Request,include_archived:bool=False):
        with repo(request) as r: return r.items(include_archived)

    @app.get("/workspace/applications/{ident}")
    def detail(request:Request,ident:UUID):
        with repo(request) as r: return r.detail(ident)

    @app.put("/workspace/applications/{ident}")
    def update(request:Request,ident:UUID,body:Details):
        with repo(request,True) as r: return r.update_details(ident,**body.model_dump())

    @app.get("/workspace/applications/{ident}/history")
    def history(request:Request,ident:UUID):
        with repo(request) as r: return r.history(ident)

    @app.delete("/workspace/applications/{ident}")
    def delete(request:Request,ident:UUID,confirm:bool=False):
        with repo(request,True) as r:
            if not confirm: raise HTTPException(400,"Confirmation required")
            r.delete_application(ident)
        return {"deleted":True}

    @app.post("/workspace/compare")
    def compare(request:Request,body:Compare):
        with repo(request,True) as r:
            if len(set(body.ids))!=len(body.ids): raise HTTPException(400,"Choose distinct applications")
            return [r.detail(i) for i in body.ids]

    @app.get("/workspace/documents")
    def documents(request:Request,application_id:UUID|None=None):
        with repo(request) as r: return r.documents(application_id)

    @app.post("/workspace/documents")
    def save_document(request:Request,body:NewDocument):
        with repo(request,True) as r: return {"id":r.save_document(**body.model_dump())}

    @app.get("/workspace/documents/{ident}")
    def document(request:Request,ident:UUID):
        with repo(request) as r: return r.document(ident)

    @app.put("/workspace/documents/{ident}")
    def update_document(request:Request,ident:UUID,body:Document):
        with repo(request,True) as r: return r.update_document(ident,**body.model_dump())

    @app.delete("/workspace/documents/{ident}")
    def delete_document(request:Request,ident:UUID,confirm:bool=False):
        with repo(request,True) as r:
            if not confirm: raise HTTPException(400,"Confirmation required")
            r.delete_document(ident)
        return {"deleted":True}

    @app.get("/workspace/searches")
    def searches(request:Request):
        with repo(request) as r: return r.searches()

    @app.post("/workspace/searches")
    def save_search(request:Request,body:Search):
        with repo(request,True) as r: return {"id":r.save_search(**body.model_dump())}

    @app.delete("/workspace/searches/{ident}")
    def delete_search(request:Request,ident:UUID):
        with repo(request,True) as r: r.delete_search(ident)
        return {"deleted":True}

    @app.get("/workspace/settings")
    def settings(request:Request):
        with repo(request) as r: return r.settings()

    @app.put("/workspace/settings")
    def save_settings(request:Request,body:Settings):
        with repo(request,True) as r: return r.save_settings(body.model_dump())

    @app.get("/workspace/reminders")
    def reminders(request:Request):
        with repo(request) as r: return r.reminders()
