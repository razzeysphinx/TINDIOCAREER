"""Synthetic HTTPS ASGI harness, not a deployment entry point.

The test callback accepts a synthetic signed token, NOT a real browser OIDC
callback. Production authorization-code exchange, PKCE and JWKS are not present.
"""
from contextlib import closing
from uuid import UUID
from fastapi import FastAPI, Request, HTTPException
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field
from starlette.middleware.trustedhost import TrustedHostMiddleware
import psycopg
from .auth_preview import Auth, Denied, CHALLENGE_SECONDS, ABSOLUTE_SECONDS
from .postgres_preview import tenant_transaction

ORIGIN="https://testserver"
AUTH_DSN="postgresql://career_auth:synthetic_ci_only@127.0.0.1:5432/career_test"
APP_DSN="postgresql://career_app:synthetic_ci_only@127.0.0.1:5432/career_test"
LOGIN="__Host-tc-login"
SESSION="__Host-tc-session"

class Callback(BaseModel):
    state:str=Field(max_length=128)
    id_token:str=Field(max_length=16384)

class StatusUpdate(BaseModel):
    status:str=Field(max_length=50)
    notes:str=Field(default="",max_length=4000)
    confirm_applied:bool=False

def make_test_app(public_key,*,origin=ORIGIN):
    from urllib.parse import urlsplit
    u=urlsplit(origin)
    if origin!=ORIGIN and (u.scheme!='https' or u.hostname!='127.0.0.1' or not u.port or u.path or u.query or u.fragment or u.username or u.password):
        raise ValueError('Synthetic HTTPS loopback only')
    app=FastAPI(docs_url=None,redoc_url=None,openapi_url=None)
    app.add_middleware(TrustedHostMiddleware,allowed_hosts=[u.hostname])

    @app.middleware("http")
    async def guards(request,call_next):
        if request.url.scheme!="https":
            return JSONResponse({"detail":"HTTPS required"},status_code=403)
        if request.method not in ("GET","HEAD","OPTIONS") and request.headers.get("origin")!=origin:
            return JSONResponse({"detail":"Origin denied"},status_code=403)
        response=await call_next(request)
        response.headers["Cache-Control"]="no-store"
        response.headers["Referrer-Policy"]="same-origin"
        response.headers["X-Content-Type-Options"]="nosniff"
        return response

    def auth(conn):
        return Auth(conn,public_key)

    def current(request,service,mutating=False):
        try:
            session=service.session(request.cookies.get(SESSION))
        except Denied:
            raise HTTPException(401,"Authentication required")
        if mutating:
            try: service.require_csrf(session,request.headers.get("x-csrf-token"))
            except Denied: raise HTTPException(403,"CSRF denied")
        return session

    @app.post("/auth/start")
    def start():
        with closing(psycopg.connect(AUTH_DSN,autocommit=True)) as conn:
            cookie,state,nonce=auth(conn).begin()
        r=JSONResponse({"state":state,"nonce":nonce})
        r.set_cookie(LOGIN,cookie,max_age=CHALLENGE_SECONDS,secure=True,httponly=True,samesite="lax",path="/")
        return r

    @app.post("/auth/test-callback")
    def callback(request:Request,body:Callback):
        try:
            with closing(psycopg.connect(AUTH_DSN,autocommit=True)) as conn:
                raw,csrf=auth(conn).finish(request.cookies.get(LOGIN),body.state,body.id_token,request.cookies.get(SESSION))
        except Denied:
            raise HTTPException(401,"Login denied")
        r=JSONResponse({"csrf":csrf})
        r.set_cookie(SESSION,raw,max_age=ABSOLUTE_SECONDS,secure=True,httponly=True,samesite="strict",path="/")
        r.set_cookie("__Host-tc-form",csrf,max_age=ABSOLUTE_SECONDS,secure=True,httponly=True,samesite="strict",path="/")
        r.delete_cookie(LOGIN,secure=True,httponly=True,samesite="lax",path="/")
        return r

    @app.post("/auth/logout")
    def logout(request:Request):
        with closing(psycopg.connect(AUTH_DSN,autocommit=True)) as conn:
            service=auth(conn)
            service.logout(current(request,service,True))
        r=JSONResponse({"signed_out":True})
        r.delete_cookie("__Host-tc-form",secure=True,httponly=True,samesite="strict",path="/")
        r.delete_cookie(SESSION,secure=True,httponly=True,samesite="strict",path="/")
        return r

    @app.get("/me")
    def me(request:Request):
        with closing(psycopg.connect(AUTH_DSN,autocommit=True)) as conn:
            session=current(request,auth(conn))
        with closing(psycopg.connect(APP_DSN,autocommit=True)) as conn:
            with tenant_transaction(conn,session.user_id) as repository:
                return {"profile":repository.read_profile()}

    @app.get("/applications/{app_id}")
    def get_application(request:Request,app_id:UUID):
        with closing(psycopg.connect(AUTH_DSN,autocommit=True)) as conn:
            session=current(request,auth(conn))
        with closing(psycopg.connect(APP_DSN,autocommit=True)) as conn:
            with tenant_transaction(conn,session.user_id) as repository:
                row=repository.get_application(app_id)
                if not row: raise HTTPException(404,"Application not found")
                return {"id":str(row[0]),"status":row[1],"notes":row[2]}

    @app.post("/applications/{app_id}")
    def update(request:Request,app_id:UUID,body:StatusUpdate):
        with closing(psycopg.connect(AUTH_DSN,autocommit=True)) as conn:
            session=current(request,auth(conn),True)
        with closing(psycopg.connect(APP_DSN,autocommit=True)) as conn:
            with tenant_transaction(conn,session.user_id) as repository:
                try: repository.update_status(app_id,body.status,confirm_applied=body.confirm_applied,notes=body.notes)
                except LookupError: raise HTTPException(404,"Application not found")
                except ValueError: raise HTTPException(400,"Invalid application update")
        return {"updated":True}
    from .postgres_test_routes import mount_workspace
    mount_workspace(app,AUTH_DSN,APP_DSN,auth,current)
    from .postgres_visual import mount_visual
    mount_visual(app,AUTH_DSN,APP_DSN,auth,current)
    return app
