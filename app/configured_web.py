"""Credential-gated private staging candidate. Never mount synthetic login routes.

Production use is NOT approved by this factory. A real TLS reverse proxy,
restricted DB roles, account provisioning and operator acceptance remain gates.
No public deployment, source activation, external AI or notifications here.
"""
import os,asyncio,time
from collections import deque
from contextlib import closing
from urllib.parse import urlsplit,parse_qs
from fastapi import FastAPI,Request,HTTPException
from fastapi.responses import HTMLResponse,JSONResponse,RedirectResponse
from starlette.middleware.trustedhost import TrustedHostMiddleware
from starlette.concurrency import run_in_threadpool
from psycopg.conninfo import conninfo_to_dict
import psycopg
from .google_oidc import GoogleAuth,GoogleConfig
from .auth_preview import Denied,CHALLENGE_SECONDS,ABSOLUTE_SECONDS
from .integration_http import request_json
from .postgres_visual import mount_visual

LOGIN="__Host-tc-login"
SESSION="__Host-tc-session"
FORM="__Host-tc-form"
BODY_LIMIT=6*1024*1024

class RequestGuard:
    def __init__(self,app,origin):
        self.app=app; self.origin=origin; self.host=urlsplit(origin).netloc.encode()
        self.slots=asyncio.Semaphore(16)
        self.login_attempts={}
        self.login_global=deque()
    async def __call__(self,scope,receive,send):
        if scope["type"]!="http": return await self.app(scope,receive,send)
        if self.slots.locked():
            return await JSONResponse({"detail":"Server busy"},status_code=503,headers={"Cache-Control":"no-store","Retry-After":"5"})(scope,receive,send)
        async with self.slots:
            await self._http(scope,receive,send)
    async def _http(self,scope,receive,send):
        headers={}
        async def reject(status,message):
            await JSONResponse({"detail":message},status_code=status,headers={"Cache-Control":"no-store"})(scope,receive,send)
        for key,value in scope["headers"]:
            if key in (b"host",b"origin",b"content-length",b"cookie") and key in headers:
                return await reject(400,"Duplicate header")
            headers[key]=value
        if scope["scheme"]!="https" or headers.get(b"host")!=self.host:
            return await reject(403,"HTTPS origin required")
        if scope["method"] not in ("GET","HEAD","OPTIONS"):
            if headers.get(b"origin")!=self.origin.encode(): return await reject(403,"Origin denied")
            if scope["path"]=="/auth/google/start":
                # Per-process coarse rate limits, using ASGI peer only (never
                # arbitrary X-Forwarded-For). Private staging may share one proxy IP.
                now=time.monotonic()
                while self.login_global and self.login_global[0]<=now-60: self.login_global.popleft()
                self.login_attempts={k:v for k,v in self.login_attempts.items() if v and v[-1]>now-60}
                if len(self.login_global)>=30: return await reject(429,"Login temporarily limited")
                peer=(scope.get("client") or ("unknown",0))[0]
                queue=self.login_attempts.setdefault(peer,deque())
                while queue and queue[0]<=now-60: queue.popleft()
                if len(queue)>=10: return await reject(429,"Login temporarily limited")
                queue.append(now); self.login_global.append(now)
            length=headers.get(b"content-length")
            if length is not None and (not length.isdigit() or len(length)>9 or int(length)>BODY_LIMIT):
                return await reject(413,"Request too large")
            buf=bytearray()
            try:
                async with asyncio.timeout(15):
                    while True:
                        part=await receive()
                        if part["type"]=="http.disconnect": return
                        buf.extend(part.get("body",b""))
                        if len(buf)>BODY_LIMIT: return await reject(413,"Request too large")
                        if not part.get("more_body",False): break
            except TimeoutError: return await reject(408,"Request timed out")
            if length is not None and len(buf)!=int(length): return await reject(400,"Request length mismatch")
            original=receive; sent=False
            async def replay():
                nonlocal sent
                if not sent:
                    sent=True
                    return {"type":"http.request","body":bytes(buf),"more_body":False}
                return await original()
            receive=replay
        async def secure_send(msg):
            if msg["type"]=="http.response.start":
                overrides={b"cache-control":b"no-store",b"referrer-policy":b"same-origin",b"x-content-type-options":b"nosniff",
                  b"x-frame-options":b"DENY",b"strict-transport-security":b"max-age=31536000",
                  b"permissions-policy":b"camera=(), microphone=(), geolocation=()"}
                msg={**msg,"headers":[(k,v) for k,v in msg.get("headers",[]) if k.lower() not in overrides]+list(overrides.items())}
            await send(msg)
        return await self.app(scope,receive,secure_send)

def _make_app(config,auth_dsn,app_dsn,*,request_json_fn=request_json,source_enabled=False):
    app=FastAPI(title="TINDIOCAREER private staging candidate",docs_url=None,redoc_url=None,openapi_url=None)
    app.add_middleware(TrustedHostMiddleware,allowed_hosts=[urlsplit(config.origin).hostname])
    app.add_middleware(RequestGuard,origin=config.origin)

    def auth(conn): return GoogleAuth(conn,config,request_json_fn)

    def current(request,service,mutating=False):
        try:
            session=service.session(request.cookies.get(SESSION))
        except Denied: raise HTTPException(401,"Sign in required: /login")
        if mutating:
            try: service.require_csrf(session,request.headers.get("x-csrf-token"))
            except Denied: raise HTTPException(403,"CSRF denied")
        return session

    @app.get("/healthz")
    def health():
        # Generic readiness only: no DB identity, secrets or account information.
        try:
            for dsn in (app_dsn,auth_dsn):
                with closing(psycopg.connect(dsn,autocommit=True,connect_timeout=3)) as conn:
                    conn.execute("SET statement_timeout='3s'")
                    conn.execute("SELECT 1").fetchone()
        except psycopg.Error:
            return JSONResponse({"status":"unavailable"},status_code=503)
        return {"status":"ok"}

    @app.get("/")
    def home(): return RedirectResponse("/login",303)

    @app.get("/login")
    def login(request:Request):
        try:
            with closing(psycopg.connect(auth_dsn,autocommit=True)) as conn:
                current(request,auth(conn))
            return RedirectResponse("/ui/dashboard",303)
        except HTTPException:
            return HTMLResponse('<!doctype html><html lang="en"><meta charset="utf-8"><title>TINDIOCAREER sign in</title><h1>Private staging sign-in</h1><p>Only pre-provisioned accounts may sign in. No public registration.</p><form method="post" action="/auth/google/start"><button>Continue with Google</button></form></html>',
                headers={"Content-Security-Policy":"default-src 'none'; form-action 'self' https://accounts.google.com; frame-ancestors 'none'; base-uri 'none'"})

    @app.post("/auth/google/start")
    def start():
        try:
            with closing(psycopg.connect(auth_dsn,autocommit=True)) as conn:
                cookie,url=auth(conn).begin()
        except Denied: raise HTTPException(429,"Login temporarily unavailable")
        r=RedirectResponse(url,303)
        r.set_cookie(LOGIN,cookie,max_age=CHALLENGE_SECONDS,secure=True,httponly=True,samesite="lax",path="/")
        return r

    @app.get("/auth/google/callback")
    def callback(request:Request,code:str="",state:str="",error:str=""):
        if error or len(request.query_params.getlist("code"))!=1 or len(request.query_params.getlist("state"))!=1:
            raise HTTPException(401,"Login denied")
        try:
            with closing(psycopg.connect(auth_dsn,autocommit=True)) as conn:
                raw,csrf=auth(conn).finish(request.cookies.get(LOGIN),state,code,request.cookies.get(SESSION))
        except Denied: raise HTTPException(401,"Login denied")
        r=RedirectResponse("/ui/dashboard",303)
        r.set_cookie(SESSION,raw,max_age=ABSOLUTE_SECONDS,secure=True,httponly=True,samesite="lax",path="/")
        # Lax permits the initial top-level navigation after Google's callback.
        # Exact Origin + per-session CSRF token still protect every mutation.
        r.set_cookie(FORM,csrf,max_age=ABSOLUTE_SECONDS,secure=True,httponly=True,samesite="lax",path="/")
        r.delete_cookie(LOGIN,secure=True,httponly=True,samesite="lax",path="/")
        return r

    @app.post("/auth/logout")
    async def logout(request:Request):
        if request.headers.get("content-type","").split(";")[0]!="application/x-www-form-urlencoded":
            raise HTTPException(415,"Form required")
        body=await request.body()
        if len(body)>512: raise HTTPException(413,"Form too large")
        try:
            values=parse_qs(body.decode(),strict_parsing=True,max_num_fields=1)
            if set(values)!={"csrf"} or len(values["csrf"])!=1: raise ValueError()
            csrf=values["csrf"][0]
        except (ValueError,UnicodeError): raise HTTPException(403,"CSRF denied")
        def revoke():
            with closing(psycopg.connect(auth_dsn,autocommit=True)) as conn:
                service=auth(conn); session=current(request,service)
                try: service.require_csrf(session,csrf)
                except Denied: raise HTTPException(403,"CSRF denied")
                service.logout(session)
        await run_in_threadpool(revoke)
        r=RedirectResponse("/login",303)
        r.delete_cookie(SESSION,secure=True,httponly=True,samesite="lax",path="/")
        r.delete_cookie(FORM,secure=True,httponly=True,samesite="lax",path="/")
        return r
    @app.post("/auth/delete-account")
    async def delete_account(request:Request):
        if request.headers.get("content-type","").split(";")[0]!="application/x-www-form-urlencoded":
            raise HTTPException(415,"Form required")
        body=await request.body()
        if len(body)>1024: raise HTTPException(413,"Form too large")
        try:
            values=parse_qs(body.decode(),strict_parsing=True,max_num_fields=2)
            if set(values)!={"csrf","confirmation"} or any(len(v)!=1 for v in values.values()) or values["confirmation"][0]!="DELETE MY ACCOUNT":
                raise ValueError()
            csrf=values["csrf"][0]
        except (ValueError,UnicodeError): raise HTTPException(400,"Explicit deletion confirmation required")
        def remove():
            from .postgres_preview import tenant_transaction
            from .postgres_privacy import delete_account as purge
            with closing(psycopg.connect(auth_dsn,autocommit=True)) as conn:
                service=auth(conn); session=current(request,service)
                try: service.require_csrf(session,csrf)
                except Denied: raise HTTPException(403,"CSRF denied")
                if not conn.execute("SELECT 1 FROM career.auth_sessions WHERE digest=%s AND created_at>now()-interval '5 minutes'",(session.digest,)).fetchone():
                    raise HTTPException(403,"Reauthenticate before deletion")
            with closing(psycopg.connect(app_dsn,autocommit=True)) as conn:
                with tenant_transaction(conn,session.user_id) as repo: purge(repo)
        await run_in_threadpool(remove)
        r=RedirectResponse("/login",303)
        r.delete_cookie(SESSION,secure=True,httponly=True,samesite="lax",path="/")
        r.delete_cookie(FORM,secure=True,httponly=True,samesite="lax",path="/")
        return r

    mount_visual(app,auth_dsn,app_dsn,auth,current,configured=True,source_enabled=source_enabled)
    return app

def _validate_dsn(dsn,role):
    values=conninfo_to_dict(dsn)
    if values.get("user")!=role or values.get("sslmode")!="verify-full" or not values.get("host") or not values.get("dbname") or values.get("hostaddr") or values.get("service"):
        raise ValueError("Separate role credentials and sslmode=verify-full required")
    with closing(psycopg.connect(dsn,autocommit=True,connect_timeout=5)) as conn:
        row=conn.execute("""SELECT current_user,rolsuper,rolbypassrls,rolcreaterole,rolcreatedb,
          EXISTS(SELECT 1 FROM pg_auth_members WHERE member=(SELECT oid FROM pg_roles WHERE rolname=current_user))
          FROM pg_roles WHERE rolname=current_user""").fetchone()
        if row!=(role,False,False,False,False,False):
            raise ValueError("Restricted database role required; no privileged memberships")
        if not conn.execute("SELECT ssl FROM pg_stat_ssl WHERE pid=pg_backend_pid()").fetchone()[0]:
            raise ValueError("Encrypted database transport required")
        owns=conn.execute("""SELECT EXISTS(SELECT 1 FROM pg_namespace WHERE nspname='career' AND nspowner=(SELECT oid FROM pg_roles WHERE rolname=current_user))
          OR EXISTS(SELECT 1 FROM pg_class c JOIN pg_namespace n ON n.oid=c.relnamespace WHERE n.nspname='career' AND c.relowner=(SELECT oid FROM pg_roles WHERE rolname=current_user))""").fetchone()[0]
        if owns: raise ValueError("Runtime role must not own the workspace schema or relations")

def create_configured_app():
    # Factory is intentionally gated and is not referenced by a deploy workflow.
    if os.getenv("CAREER_ENABLE_CONFIGURED_STAGING")!="yes":
        raise RuntimeError("Configured private staging is disabled")
    config=GoogleConfig(os.environ["CAREER_STAGING_ORIGIN"],os.environ["CAREER_GOOGLE_CLIENT_ID"],os.environ["CAREER_GOOGLE_CLIENT_SECRET"])
    auth_dsn=os.environ["CAREER_AUTH_DSN"]; app_dsn=os.environ["CAREER_APP_DSN"]
    _validate_dsn(auth_dsn,"career_auth"); _validate_dsn(app_dsn,"career_app")
    from .schema_migrations import files
    expected=[(x[0],) for x in files()]
    for dsn in (auth_dsn,app_dsn):
        with closing(psycopg.connect(dsn,autocommit=True,connect_timeout=5)) as conn:
            if conn.execute("SELECT version FROM career.schema_version ORDER BY version").fetchall()!=expected:
                raise RuntimeError("Staging schema does not match this release")
    left,right=conninfo_to_dict(auth_dsn),conninfo_to_dict(app_dsn)
    if any(left.get(k)!=right.get(k) for k in ("host","port","dbname")):
        raise ValueError("One authoritative PostgreSQL database required")
    return _make_app(config,auth_dsn,app_dsn,source_enabled=os.getenv("CAREER_ENABLE_CONFIGURED_SOURCE")=="yes")
