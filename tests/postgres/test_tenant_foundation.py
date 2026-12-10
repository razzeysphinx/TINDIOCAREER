"""Requires a fresh disposable PostgreSQL instance; never use a hosted database."""
import os
from pathlib import Path
from uuid import uuid4
import pytest

psycopg=pytest.importorskip("psycopg")
from psycopg import errors
from app.postgres_preview import tenant_transaction

DSN=os.getenv("CAREER_TEST_PG_DSN")
pytestmark=pytest.mark.skipif(not DSN,reason="Disposable PostgreSQL not configured")
ROLE_DSN="postgresql://career_app:synthetic_ci_only@127.0.0.1:5432/career_test"

@pytest.fixture(scope="module")
def setup():
    # Fixed local test endpoint and database. Explicit guard against cloud/real data.
    if DSN!="postgresql://postgres:synthetic_ci_only@127.0.0.1:5432/career_test":
        pytest.fail("Refusing non-disposable database endpoint")
    with psycopg.connect(DSN,autocommit=True) as admin:
        assert admin.execute("SELECT current_database()").fetchone()[0]=="career_test"
        assert admin.execute("SELECT to_regnamespace('career')").fetchone()[0] is None
        admin.execute("CREATE ROLE career_app LOGIN PASSWORD 'synthetic_ci_only' NOSUPERUSER NOCREATEDB NOCREATEROLE NOBYPASSRLS NOINHERIT")
        admin.execute("CREATE ROLE career_auth LOGIN PASSWORD 'synthetic_ci_only' NOSUPERUSER NOCREATEDB NOCREATEROLE NOBYPASSRLS NOINHERIT")
        admin.execute("CREATE ROLE career_discovery LOGIN PASSWORD 'synthetic_ci_only' NOSUPERUSER NOCREATEDB NOCREATEROLE NOBYPASSRLS NOINHERIT")
        admin.execute("CREATE ROLE career_provisioner LOGIN PASSWORD 'synthetic_ci_only' NOSUPERUSER NOCREATEDB NOCREATEROLE NOBYPASSRLS NOINHERIT")
        admin.execute("REVOKE CREATE ON SCHEMA public FROM PUBLIC")
        from app.schema_migrations import apply
        assert apply(admin)==[1,2,3,4,5,6,7,8,9]
        assert apply(admin)==[]
        a,b=uuid4(),uuid4()
        admin.execute("INSERT INTO career.accounts(id) VALUES(%s),(%s)",(a,b))
        admin.execute("INSERT INTO career.auth_identities(issuer,subject,user_id) VALUES('https://synthetic.invalid','alice',%s),('https://synthetic.invalid','bob',%s)",(a,b))
    return a,b

@pytest.fixture
def conn(setup):
    with psycopg.connect(ROLE_DSN,autocommit=True) as db:
        yield db

def test_role_and_fail_closed(conn,setup):
    role=conn.execute("SELECT rolsuper,rolbypassrls,rolcreaterole FROM pg_roles WHERE rolname=current_user").fetchone()
    assert role==(False,False,False)
    assert conn.execute("SELECT count(*) FROM career.accounts").fetchone()[0]==0
    assert conn.execute("SELECT count(*) FROM career.profiles").fetchone()[0]==0
    with pytest.raises(errors.InsufficientPrivilege):
        conn.execute("SELECT * FROM career.auth_identities")
    with pytest.raises(errors.InsufficientPrivilege):
        conn.execute("TRUNCATE career.profiles")
    with pytest.raises(errors.InsufficientPrivilege):
        conn.execute("INSERT INTO career.profiles(user_id,payload) VALUES(%s,'{}')",(setup[0],))

def test_profiles_and_transaction_reset(conn,setup):
    a,b=setup
    with tenant_transaction(conn,a) as r:
        r.confirm_profile(skills="sql")
        assert r.read_profile()["skills"]==["sql"]
        with pytest.raises(RuntimeError):
            with tenant_transaction(conn,b): pass
    assert conn.execute("SELECT count(*) FROM career.profiles").fetchone()[0]==0
    with tenant_transaction(conn,b) as r:
        assert r.read_profile() is None
        r.confirm_profile(skills="python")
        assert conn.execute("SELECT user_id FROM career.profiles").fetchall()==[(b,)]
    with pytest.raises(ValueError):
        with tenant_transaction(conn,a) as r:
            r.confirm_profile(skills="uncommitted")
            raise ValueError("rollback")
    assert conn.execute("SELECT count(*) FROM career.profiles").fetchone()[0]==0
    with tenant_transaction(conn,a) as r: assert r.read_profile()["skills"]==["sql"]

def test_cross_tenant_read_update_delete_and_dedupe(conn,setup):
    a,b=setup; url="https://example.test/shared"
    with tenant_transaction(conn,a) as r:
        app=r.add_manual_job("Analyst","Example",url)
        assert r.add_manual_job("Analyst","Example",url)==app
        with pytest.raises(ValueError): r.update_status(app,"Applied")
        r.update_status(app,"Applied",confirm_applied=True,notes="Alice private note")
        doc=r.add_document(app,"Synthetic","Alice private document")
    with tenant_transaction(conn,b) as r:
        other=r.add_manual_job("Analyst","Example",url)
        assert other!=app and r.get_application(app) is None
        assert conn.execute("SELECT content FROM career.document_drafts WHERE id=%s",(doc,)).fetchone() is None
        assert conn.execute("UPDATE career.applications SET notes='changed' WHERE id=%s",(app,)).rowcount==0
        assert conn.execute("DELETE FROM career.applications WHERE id=%s",(app,)).rowcount==0
        with pytest.raises(LookupError): r.update_status(app,"Saved")
        with pytest.raises(LookupError): r.delete_application(app)
    with tenant_transaction(conn,a) as r:
        assert r.get_application(app)[1:]==("Applied","Alice private note")
        assert conn.execute("SELECT count(*) FROM career.application_events WHERE application_id=%s",(app,)).fetchone()[0]==2

def test_cross_tenant_foreign_key_and_insert_rejected(conn,setup):
    a,b=setup
    with tenant_transaction(conn,a) as r:
        app=r.add_manual_job("Private","Example","https://example.test/private")
    with pytest.raises(errors.ForeignKeyViolation):
        with tenant_transaction(conn,b):
            conn.execute("""INSERT INTO career.document_drafts(user_id,id,application_id,kind,title,content)
                VALUES(%s,%s,%s,'user-document','x','x')""",(b,uuid4(),app))
    with pytest.raises(errors.InsufficientPrivilege):
        with tenant_transaction(conn,b):
            conn.execute("INSERT INTO career.profile_snapshots(user_id,id,name,payload) VALUES(%s,%s,'x','{}')",(a,uuid4()))
    with pytest.raises(errors.InsufficientPrivilege):
        with tenant_transaction(conn,a):
            conn.execute("UPDATE career.profiles SET user_id=%s WHERE user_id=%s",(b,a))

def test_cascade_preserves_other_tenant(conn,setup):
    a,b=setup
    with tenant_transaction(conn,b) as r:
        other=r.add_manual_job("Other","Example","https://example.test/other")
    with tenant_transaction(conn,a) as r:
        app=r.add_manual_job("Delete","Example","https://example.test/delete")
        doc=r.add_document(app,"Delete","Synthetic")
        r.delete_application(app)
        assert r.get_application(app) is None
        assert conn.execute("SELECT count(*) FROM career.document_drafts WHERE id=%s",(doc,)).fetchone()[0]==0
        assert conn.execute("SELECT count(*) FROM career.application_events WHERE application_id=%s",(app,)).fetchone()[0]==0
    with tenant_transaction(conn,b) as r: assert r.get_application(other) is not None

def test_provider_reference_constraints(conn,setup):
    a,_=setup
    with pytest.raises(errors.CheckViolation):
        with tenant_transaction(conn,a):
            conn.execute("INSERT INTO career.saved_opportunities(user_id,id,source,provider_ref,label) VALUES(%s,%s,'himalayas','https://example.test/job','Own label')",(a,uuid4()))
    with tenant_transaction(conn,a):
        conn.execute("INSERT INTO career.saved_opportunities(user_id,id,source,provider_ref,label) VALUES(%s,%s,'himalayas',%s,'Own label')",(a,uuid4(),"a"*64))


@pytest.fixture
def migration_owner(setup):
    with psycopg.connect(DSN,autocommit=True) as admin:
        owner=uuid4()
        admin.execute("INSERT INTO career.accounts(id) VALUES(%s)",(owner,))
    return owner

@pytest.fixture
def recovered_db(tmp_path):
    from contextlib import closing
    from app import core, intelligence, workspace, live, backup, optional_ai, notification_delivery
    source=tmp_path/"source.sqlite3"
    encrypted=tmp_path/"synthetic.tcbackup"
    recovered=tmp_path/"recovered.sqlite3"
    password="synthetic rehearsal passphrase only"
    with closing(core.connect(source)) as db:
        intelligence.save_profile(db,intelligence.profile_data("python,sql","Analyst","3",target_roles="Data analyst"))
        intelligence.save_snapshot(db,"Analyst snapshot")
        core.add_job(db,"Synthetic analyst","Example","Remote","https://example.test/migrate","sql")
        app=workspace.save_manual(db,1)
        workspace.update_application(db,app,status="Applied",confirm_applied=True,applied_date="2026-12-01",
            follow_up_date="2026-12-20",recruiter_name="Synthetic recruiter",offered_salary="80000.25",salary_currency="PHP",notes="Synthetic note")
        workspace.save_draft(db,application_id=app,kind="user-document",title="Synthetic notes",content="Synthetic private document")
        workspace.save_draft(db,kind="cover-letter",title="Standalone",content="Synthetic standalone")
        workspace.save_search(db,name="Synthetic search",query="analyst",min_salary="0",currency="PHP",use_preferences=True,sort_order="newest")
        core.add_job(db,"Removed synthetic job","Example","Remote","https://example.test/removed","")
        removed_app=workspace.save_manual(db,2)
        workspace.remove_saved(db,workspace.get_application(db,removed_app)["saved_id"])
        live.setup_tracker(db)
        db.execute("INSERT INTO discovery_tracker(reference,label,status,notes,created) VALUES(?,?,?,?,?)",("a"*64,"Own live label","Interested","Own live note",1800000000))
        db.commit()
        workspace.setup(db)
        live.enable(db,accepted=True)
        optional_ai.setup(db); notification_delivery.setup(db)
        db.execute("INSERT INTO integration_ai_usage(day,attempts,input_tokens,output_tokens) VALUES('2026-12-10',2,100,20)")
        db.execute("INSERT INTO integration_delivery(channel,period,created,state) VALUES('telegram','daily:2026-12-10',1800000000,'uncertain')")
        db.execute("UPDATE discovery_state SET requests=7,suspended=1 WHERE mode='live'")
        db.execute("INSERT INTO discovery_jobs(source,mode,guid,payload,expires,updated,checked) VALUES('himalayas','live','https://example.test/provider-secret','{}',2000000000,1800000000,1800000000)")
        db.commit()
    backup.create_backup(source,encrypted,password)
    backup.restore_backup(encrypted,recovered,password)
    return source,recovered

def test_rehearsal_full_content_and_no_source_mutation(conn,migration_owner,recovered_db):
    from app import migration_rehearsal as m
    from hashlib import sha256
    source,recovered=recovered_db
    before=[sha256(p.read_bytes()).hexdigest() for p in (source,recovered)]
    expected=m.manifest(m.prepare_recovered(recovered,migration_owner))
    result=m.rehearse(conn,recovered,migration_owner)
    assert result==expected
    assert {k:v["count"] for k,v in result.items()}=={
        "profiles":1,"profile_snapshots":1,"manual_jobs":2,"saved_opportunities":2,
        "applications":2,"application_events":3,"document_drafts":2,"saved_searches":1,
        "workspace_settings":1,"removed_opportunities":1,"integration_ai_usage":1,"integration_delivery":1,"manual_import_provenance":0,"application_milestones":0,"alert_dismissals":0}
    assert before==[sha256(p.read_bytes()).hexdigest() for p in (source,recovered)]
    with tenant_transaction(conn,migration_owner):
        assert conn.execute("SELECT offered_salary,notes,applied_date::text FROM career.applications WHERE status='Applied'").fetchone()==(__import__("decimal").Decimal("80000.25"),"Synthetic note","2026-12-01")
        assert conn.execute("SELECT provider_ref,label FROM career.saved_opportunities WHERE source='himalayas'").fetchone()==("a"*64,"Own live label")
        assert conn.execute("SELECT count(*) FROM career.document_drafts WHERE application_id IS NULL").fetchone()[0]==1
        assert conn.execute("SELECT min_salary,sort_order,use_preferences FROM career.saved_searches").fetchone()==(0,"newest",True)
        assert conn.execute("SELECT to_regclass('career.discovery_jobs')").fetchone()[0] is None
        assert conn.execute("SELECT attempts,input_tokens,output_tokens FROM career.integration_ai_usage WHERE user_id=%s",(migration_owner,)).fetchone()==(2,100,20)
        assert conn.execute("SELECT state FROM career.integration_delivery WHERE user_id=%s",(migration_owner,)).fetchone()[0]=="uncertain"
    with pytest.raises(ValueError,match="not empty"):
        m.rehearse(conn,recovered,migration_owner)
    assert conn.execute("SELECT count(*) FROM career.applications").fetchone()[0]==0

def test_rehearsal_rejects_unsanitized_and_legacy_conflict(conn,migration_owner,recovered_db):
    import sqlite3
    from app import migration_rehearsal as m
    source,recovered=recovered_db
    with pytest.raises(ValueError,match="Live policy"):
        m.prepare_recovered(source,migration_owner)
    with sqlite3.connect(recovered) as db:
        db.execute("UPDATE discovery_tracker SET notes='conflicting note'")
    with pytest.raises(ValueError,match="mirror disagrees"):
        m.rehearse(conn,recovered,migration_owner)
    with tenant_transaction(conn,migration_owner):
        assert not any(m._read_target(conn,migration_owner).values())

def test_rehearsal_rolls_back_on_late_reconciliation_failure(conn,migration_owner,recovered_db,monkeypatch):
    from app import migration_rehearsal as m
    _,recovered=recovered_db
    original=m.manifest
    calls=0
    def mismatch(rows):
        nonlocal calls
        calls+=1
        result=original(rows)
        if calls==2: result["profiles"]["sha256"]="forced-test-mismatch"
        return result
    monkeypatch.setattr(m,"manifest",mismatch)
    with pytest.raises(ValueError,match="reconciliation failed"):
        m.rehearse(conn,recovered,migration_owner)
    with tenant_transaction(conn,migration_owner):
        assert not any(m._read_target(conn,migration_owner).values())

def test_rehearsal_rejects_precision_loss(conn,migration_owner,recovered_db):
    import sqlite3
    from app import migration_rehearsal as m
    _,recovered=recovered_db
    with sqlite3.connect(recovered) as db:
        db.execute("UPDATE applications SET offered_salary=1.234 WHERE status='Applied'")
    with pytest.raises(ValueError,match="represented exactly"):
        m.rehearse(conn,recovered,migration_owner)
    with tenant_transaction(conn,migration_owner):
        assert not any(m._read_target(conn,migration_owner).values())


@pytest.fixture
def auth_clients(setup):
    from cryptography.hazmat.primitives.asymmetric import rsa
    from fastapi.testclient import TestClient
    from app.auth_test_web import make_test_app,ORIGIN
    key=rsa.generate_private_key(public_exponent=65537,key_size=2048)
    app=make_test_app(key.public_key())
    with TestClient(app,base_url=ORIGIN,headers={"Origin":ORIGIN}) as a, TestClient(app,base_url=ORIGIN,headers={"Origin":ORIGIN}) as b:
        yield a,b,key

def signed_token(key,expected_nonce,sub="alice",**overrides):
    import time,jwt
    now=int(time.time())
    claims=dict(iss="https://synthetic.invalid",aud="tindio-career-ci",sub=sub,iat=now,exp=now+300,nonce=expected_nonce)
    claims.update(overrides)
    return jwt.encode(claims,key,algorithm="RS256")

def login(client,key,sub="alice"):
    challenge=client.post("/auth/start").json()
    r=client.post("/auth/test-callback",json={"state":challenge["state"],"id_token":signed_token(key,challenge["nonce"],sub)})
    assert r.status_code==200
    return r

def test_auth_role_boundaries(conn,setup):
    from app.auth_test_web import AUTH_DSN
    with pytest.raises(errors.InsufficientPrivilege):
        conn.execute("SELECT * FROM career.auth_sessions")
    with psycopg.connect(AUTH_DSN,autocommit=True) as auth:
        with pytest.raises(errors.InsufficientPrivilege):
            auth.execute("SELECT * FROM career.profiles")
        with pytest.raises(errors.InsufficientPrivilege):
            auth.execute("UPDATE career.auth_identities SET subject='changed'")
        with pytest.raises(errors.InsufficientPrivilege):
            auth.execute("UPDATE career.auth_sessions SET user_id=%s",(setup[0],))

def test_login_signature_state_nonce_and_replay(auth_clients):
    import time
    from cryptography.hazmat.primitives.asymmetric import rsa
    a,b,key=auth_clients
    assert a.get("/me").status_code==401
    assert a.post("/auth/start",headers={"Origin":"https://evil.invalid"}).status_code==403
    c=a.post("/auth/start").json()
    good=signed_token(key,c["nonce"])
    assert b.post("/auth/test-callback",json={"state":c["state"],"id_token":good}).status_code==401
    assert a.post("/auth/test-callback",json={"state":"x"*43,"id_token":good}).status_code==401
    r=a.post("/auth/test-callback",json={"state":c["state"],"id_token":good})
    assert r.status_code==200
    assert a.post("/auth/test-callback",json={"state":c["state"],"id_token":good}).status_code==401
    for overrides in [{"iss":"https://evil.invalid"},{"aud":"wrong"},{"exp":int(time.time())-60},{"azp":"wrong"},{"nonce":"wrong"},{"sub":"unprovisioned"}]:
        c=b.post("/auth/start").json()
        assert b.post("/auth/test-callback",json={"state":c["state"],"id_token":signed_token(key,c["nonce"],**overrides)}).status_code==401
    c=b.post("/auth/start").json()
    wrong=rsa.generate_private_key(public_exponent=65537,key_size=2048)
    assert b.post("/auth/test-callback",json={"state":c["state"],"id_token":signed_token(wrong,c["nonce"])}).status_code==401
    assert b.get("/me").status_code==401

def test_sessions_rotation_logout_and_csrf(auth_clients):
    from app.auth_test_web import SESSION
    a,b,key=auth_clients
    first=login(a,key)
    cookie=a.cookies.get(SESSION)
    header=first.headers.get_list("set-cookie")[0].lower()
    assert "secure" in header and "httponly" in header and "samesite=strict" in header and "path=/" in header and "domain=" not in header
    second=login(a,key)
    assert cookie!=a.cookies.get(SESSION)
    b.cookies.set(SESSION,cookie)
    assert b.get("/me").status_code==401
    assert a.post("/auth/logout").status_code==403
    assert a.post("/auth/logout",headers={"x-csrf-token":first.json()["csrf"]}).status_code==403
    current=a.cookies.get(SESSION)
    assert a.post("/auth/logout",headers={"x-csrf-token":second.json()["csrf"]}).status_code==200
    b.cookies.clear()
    b.cookies.set(SESSION,current)
    assert b.get("/me").status_code==401

def test_server_session_expiry_and_challenge_expiry(auth_clients):
    from app.auth_test_web import SESSION,LOGIN
    from app.auth_preview import digest
    a,b,key=auth_clients
    with psycopg.connect(DSN,autocommit=True) as admin:
        login(a,key)
        admin.execute("UPDATE career.auth_sessions SET last_seen=now()-interval '31 minutes' WHERE digest=%s",(digest(a.cookies.get(SESSION)),))
        assert a.get("/me").status_code==401
        login(b,key,"bob")
        admin.execute("UPDATE career.auth_sessions SET expires_at=now()-interval '1 second' WHERE digest=%s",(digest(b.cookies.get(SESSION)),))
        assert b.get("/me").status_code==401
        c=a.post("/auth/start").json()
        admin.execute("UPDATE career.login_challenges SET expires_at=now()-interval '1 second' WHERE digest=%s",(digest(a.cookies.get(LOGIN)),))
        assert a.post("/auth/test-callback",json={"state":c["state"],"id_token":signed_token(key,c["nonce"])}).status_code==401

def test_authenticated_web_routes_reject_cross_account_access(auth_clients,conn,setup):
    a,b,key=auth_clients
    alice,bob=setup
    with tenant_transaction(conn,alice) as r:
        app_id=r.add_manual_job("Auth route private","Example","https://example.test/auth-private")
        r.confirm_profile(skills="alice synthetic")
    with tenant_transaction(conn,bob) as r:
        r.confirm_profile(skills="bob synthetic")
    ca=login(a,key).json()["csrf"]
    cb=login(b,key,"bob").json()["csrf"]
    assert a.get("/me").json()["profile"]["skills"]==["alice synthetic"]
    assert b.get("/me",headers={"X-User-ID":str(alice)}).json()["profile"]["skills"]==["bob synthetic"]
    path=f"/applications/{app_id}"
    assert a.get(path).status_code==200
    assert b.get(path).status_code==404
    body={"status":"Interested","notes":"modified"}
    assert b.post(path,json=body,headers={"x-csrf-token":cb}).status_code==404
    assert a.post(path,json=body,headers={"x-csrf-token":cb}).status_code==403
    assert a.post(path,json={"status":"Applied"},headers={"x-csrf-token":ca}).status_code==400
    assert a.post(path,json=body,headers={"x-csrf-token":ca}).status_code==200
    assert a.get(path).json()["notes"]=="modified"


def test_workspace_profile_versions_and_isolation(auth_clients):
    a,b,key=auth_clients
    ca={"x-csrf-token":login(a,key).json()["csrf"]}
    cb={"x-csrf-token":login(b,key,"bob").json()["csrf"]}
    assert a.put("/workspace/profile",json={"skills":"sql,python"},headers=ca).status_code==200
    assert a.put("/workspace/profile",json={"skills":"sql","user_id":"forged"},headers=ca).status_code==422
    v=a.post("/workspace/snapshots",json={"name":"Analytics"},headers=ca).json()["id"]
    assert b.get(f"/workspace/snapshots/{v}").status_code==404
    assert b.post(f"/workspace/snapshots/{v}/restore?confirm=true",headers=cb).status_code==404
    assert a.put("/workspace/profile",json={"skills":"excel"},headers=ca).status_code==200
    assert a.post(f"/workspace/snapshots/{v}/restore?confirm=true",headers=ca).status_code==200
    assert a.get("/workspace/profile").json()["profile"]["skills"]==["python","sql"]
    assert a.delete("/workspace/profile",headers=ca).status_code==400
    assert a.delete("/workspace/profile?confirm=true",headers=ca).status_code==200
    assert a.get("/workspace/snapshots").json()==[]
    assert a.get("/workspace/profile").json()["profile"] is None
    assert b.get("/workspace/profile").json()["profile"] is not None

def test_workspace_application_document_flow(auth_clients):
    a,b,key=auth_clients
    ca={"x-csrf-token":login(a,key).json()["csrf"]}; cb={"x-csrf-token":login(b,key,"bob").json()["csrf"]}
    job={"title":"Postgres synthetic workspace","company":"Example","url":"https://example.test/workspace-new","skills":"sql"}
    ident=a.post("/workspace/jobs",json=job,headers=ca).json()["id"]
    assert a.post("/workspace/jobs",json=job,headers=ca).json()["id"]==ident
    path=f"/workspace/applications/{ident}"
    assert b.get(path).status_code==404
    assert a.put(path,json={"status":"Applied"},headers=ca).status_code==400
    body={"status":"Applied","confirm_applied":True,"applied_date":"2026-12-10","follow_up_date":"2026-12-11","offered_salary":"80000.25","salary_currency":"PHP","notes":"Synthetic note"}
    assert a.put(path,json=body,headers=ca).status_code==200
    assert b.put(path,json=body,headers=cb).status_code==404
    assert a.get(path).json()["notes"]=="Synthetic note"
    assert len(a.get(path+"/history").json())==2
    document={"application_id":ident,"kind":"user-document","title":"Notes","content":"Synthetic private text"}
    doc=a.post("/workspace/documents",json=document,headers=ca).json()["id"]
    assert b.post("/workspace/documents",json=document,headers=cb).status_code==404
    d=f"/workspace/documents/{doc}"
    assert b.get(d).status_code==404
    assert b.put(d,json={"title":"Other","content":"No"},headers=cb).status_code==404
    assert a.put(d,json={"title":"Edited","content":"New text"},headers=ca).status_code==200
    assert a.get(d).json()["content"]=="New text"
    assert a.delete(path+"?confirm=true",headers=ca).status_code==200
    assert a.get(d).status_code==404
    assert a.get(path).status_code==404
    assert next(x for x in a.get("/workspace/jobs").json() if x["url"]==job["url"])["removed"]
    assert a.post("/workspace/jobs",json=job,headers=ca).json()["id"]!=ident
    assert not next(x for x in a.get("/workspace/jobs").json() if x["url"]==job["url"])["removed"]

def test_workspace_preferences_searches_reminders_and_compare(auth_clients):
    from app.workspace import DEFAULT_SETTINGS
    a,b,key=auth_clients
    ca={"x-csrf-token":login(a,key).json()["csrf"]}; cb={"x-csrf-token":login(b,key,"bob").json()["csrf"]}
    prefs={**DEFAULT_SETTINGS,"reminders_enabled":True,"timezone":"Asia/Manila"}
    assert a.put("/workspace/settings",json=prefs,headers=ca).status_code==200
    assert b.get("/workspace/settings").json()["reminders_enabled"] is False
    search={"name":"Synthetic filter","query":"analyst","min_salary":"0","currency":"PHP","sort_order":"newest","use_preferences":True}
    sid=a.post("/workspace/searches",json=search,headers=ca).json()["id"]
    assert b.delete(f"/workspace/searches/{sid}",headers=cb).status_code==404
    row=next(x for x in a.get("/workspace/searches").json() if x["id"]==sid)
    assert float(row["min_salary"])==0 and row["sort_order"]=="newest" and row["use_preferences"]
    assert a.post("/workspace/searches",json={**search,"min_salary":"1.234"},headers=ca).status_code==400
    assert a.delete(f"/workspace/searches/{sid}",headers=ca).status_code==200
    ids=[]
    for i in range(2):
        ids.append(a.post("/workspace/jobs",json={"title":f"Compare {i}","company":"Example","url":f"https://example.test/compare-pg-{i}"},headers=ca).json()["id"])
    assert a.put(f"/workspace/applications/{ids[0]}",json={"status":"Interested","follow_up_date":"2000-01-01"},headers=ca).status_code==200
    assert any(x["id"]==ids[0] for x in a.get("/workspace/reminders").json())
    assert not b.get("/workspace/reminders").json()
    assert len(a.post("/workspace/compare",json={"ids":ids},headers=ca).json())==2
    assert b.post("/workspace/compare",json={"ids":ids},headers=cb).status_code==404
    assert a.get("/workspace/dashboard").json()["total"]>=2
    assert a.post("/workspace/jobs",json={"title":"No CSRF","company":"Example","url":"https://example.test/no-csrf"}).status_code==403
    assert a.put("/workspace/settings",json=prefs,headers={**ca,"Origin":"https://evil.invalid"}).status_code==403


def test_visual_workspace_forms_and_account_boundaries(auth_clients):
    import re
    a,b,key=auth_clients
    assert a.get("/ui/dashboard").status_code==401
    ca=login(a,key).json()["csrf"]; cb=login(b,key,"bob").json()["csrf"]
    def post(client,csrf,action,**fields):
        return client.post("/ui/action",data={"csrf":csrf,"action":action,**fields},follow_redirects=False)
    for page in ("dashboard","discover","saved","applications","profile","assistant","notifications","settings"):
        response=a.get("/ui/"+page)
        assert response.status_code==200 and "Synthetic PostgreSQL preview" in response.text
        assert 'aria-label="Main navigation"' in response.text
    assert post(a,cb,"job",title="Denied",company="Example",url="https://example.test/denied").status_code==403
    assert post(a,ca,"profile",skills="sql",skill_weight="55",concept_weight="35",title_weight="10").status_code==303
    assert post(a,ca,"job",title="<Synthetic visual>",company="Example",url="https://example.test/visual-job",skills="sql").status_code==303
    assert "&lt;Synthetic visual&gt;" in a.get("/ui/discover?q=visual").text
    assert "Synthetic visual" not in b.get("/ui/discover?q=visual").text
    rows=a.get("/workspace/applications").json()
    ident=next(x["id"] for x in rows if x["title"]=="<Synthetic visual>")
    assert b.get("/ui/applications?id="+ident).status_code==404
    assert post(b,cb,"application",id=ident,status="Interested").status_code==404
    assert post(a,ca,"application",id=ident,status="Applied").status_code==400
    assert post(a,ca,"application",id=ident,status="Applied",confirm_applied="yes").status_code==303
    assert post(a,ca,"match",title="Analyst",skills="sql",reviewed="yes").status_code==200
    draft=post(a,ca,"generate",title="Analyst",company="Example",kind="cover-letter",achievement="Synthetic project")
    assert draft.status_code==200 and "Synthetic project" in draft.text
    saved=post(a,ca,"document",title="Visual document",content="Synthetic text")
    assert saved.status_code==303
    doc=saved.headers["location"].split("=")[-1]
    assert a.get("/ui/download/"+doc).text=="Synthetic text"
    assert b.get("/ui/download/"+doc).status_code==404
    assert post(a,ca,"delete_document",id=doc,confirm="yes").status_code==303
    assert a.get("/ui/download/"+doc).status_code==404


def test_postgres_visual_chromium(auth_clients,tmp_path):
    """Real loopback HTTPS server with ephemeral self-signed test certificate."""
    from datetime import datetime,timezone,timedelta
    from pathlib import Path
    from ipaddress import ip_address
    import socket,threading,time
    import uvicorn
    from cryptography import x509
    from cryptography.hazmat.primitives import hashes,serialization
    from cryptography.hazmat.primitives.asymmetric import rsa
    from cryptography.x509.oid import NameOID
    from fastapi.testclient import TestClient
    from playwright.sync_api import sync_playwright,expect
    from app.auth_test_web import make_test_app,SESSION
    _,_,key=auth_clients
    tls_key=rsa.generate_private_key(public_exponent=65537,key_size=2048)
    name=x509.Name([x509.NameAttribute(NameOID.COMMON_NAME,"127.0.0.1")])
    now=datetime.now(timezone.utc)
    cert=(x509.CertificateBuilder().subject_name(name).issuer_name(name).public_key(tls_key.public_key())
      .serial_number(x509.random_serial_number()).not_valid_before(now-timedelta(minutes=1))
      .not_valid_after(now+timedelta(hours=1)).add_extension(x509.SubjectAlternativeName([x509.IPAddress(ip_address("127.0.0.1"))]),critical=False)
      .sign(tls_key,hashes.SHA256()))
    cert_path=tmp_path/"cert.pem"; key_path=tmp_path/"key.pem"
    cert_path.write_bytes(cert.public_bytes(serialization.Encoding.PEM))
    key_path.write_bytes(tls_key.private_bytes(serialization.Encoding.PEM,serialization.PrivateFormat.PKCS8,serialization.NoEncryption()))
    key_path.chmod(0o600)
    sock=socket.socket(); sock.bind(("127.0.0.1",0)); sock.listen(128)
    origin=f"https://127.0.0.1:{sock.getsockname()[1]}"
    app=make_test_app(key.public_key(),origin=origin)
    server=uvicorn.Server(uvicorn.Config(app,host="127.0.0.1",ssl_certfile=str(cert_path),ssl_keyfile=str(key_path),access_log=False,proxy_headers=False,log_level="warning"))
    thread=threading.Thread(target=server.run,kwargs={"sockets":[sock]},daemon=True)
    thread.start()
    try:
        for _ in range(100):
            if server.started: break
            time.sleep(.05)
        else: raise RuntimeError("Synthetic TLS server did not start")
        with TestClient(app,base_url=origin,headers={"Origin":origin}) as client,sync_playwright() as pw:
            login(client,key)
            browser=pw.chromium.launch()
            context=browser.new_context(viewport={"width":1440,"height":900},ignore_https_errors=True)
            context.add_cookies([{"name":name,"value":client.cookies.get(name),"url":origin,"secure":True,"httpOnly":True,"sameSite":"Strict"} for name in (SESSION,"__Host-tc-form")])
            # Do not intercept same-origin redirects. Block every external request.
            context.route("**/*",lambda route:route.continue_() if route.request.url.startswith(origin+"/") else route.abort())
            page=context.new_page()
            page.goto(origin+"/ui/discover")
            page.keyboard.press("Tab")
            assert page.locator(":focus").inner_text()=="Skip to content"
            page.keyboard.press("Enter")
            assert page.locator(":focus").get_attribute("id")=="main"
            page.locator("summary").filter(has_text="Add a job").click()
            job=page.locator("form").filter(has=page.get_by_role("button",name="Save job",exact=True))
            job.locator('[name=title]').fill("Chromium PG synthetic")
            job.locator('[name=company]').fill("Example")
            job.locator('[name=url]').fill("https://example.test/chromium-pg")
            job.locator('[name=skills]').fill("sql")
            with page.expect_response(lambda response:response.url==origin+"/ui/action" and response.request.method=="POST") as submitted:
                job.get_by_role("button").click()
            assert submitted.value.status==303
            assert submitted.value.headers["location"]=="/ui/discover"
            expect(page.get_by_role("heading",name="Chromium PG synthetic",exact=True)).to_be_visible(timeout=10000)
            assert any(x["title"]=="Chromium PG synthetic" for x in client.get("/workspace/jobs").json())
            page.goto(origin+"/ui/profile")
            page.locator('input[type=file]').set_input_files({"name":"synthetic.txt","mimeType":"text/plain","buffer":b"Data Analyst\nPython and SQL\n3 years of experience"})
            page.get_by_role("button",name="Review résumé").click()
            expect(page.get_by_role("heading",name="Review résumé suggestions")).to_be_visible()
            expect(page.locator('input[name=skills]')).to_have_value("python, sql")
            page.get_by_role("button",name="Confirm profile").click()
            expect(page.get_by_role("heading",name="Professional profile")).to_be_visible()
            assert client.get("/workspace/profile").json()["profile"]["skills"]==["python","sql"]
            out=Path("postgres-browser-artifacts"); out.mkdir(exist_ok=True)
            for width in (390,768,1024,1440):
                page.set_viewport_size({"width":width,"height":900})
                for name in ("dashboard","discover","saved","applications","profile","assistant","notifications","settings"):
                    response=page.goto(origin+"/ui/"+name)
                    assert response and response.status==200,(width,name)
                    assert page.locator("main").count()==1
                    assert page.locator("main h1").count()==1
                    assert page.locator('nav[aria-label="Main navigation"] [aria-current="page"]').count()==1
                    assert page.locator("html").get_attribute("lang")=="en"
                    assert page.title().strip()
                    unlabeled=page.evaluate("""() => [...document.querySelectorAll('input:not([type=hidden]),select,textarea')].filter(e => e.getClientRects().length && !(e.labels && e.labels.length) && !e.getAttribute('aria-label') && !e.getAttribute('aria-labelledby')).map(e=>e.name)""")
                    assert not unlabeled,(width,name,unlabeled)
                    unnamed=page.evaluate("""() => [...document.querySelectorAll('button,a[href]')].filter(e=>e.getClientRects().length && !e.textContent.trim() && !e.getAttribute('aria-label') && !e.getAttribute('aria-labelledby')).map(e=>e.outerHTML.slice(0,120))""")
                    assert not unnamed,(width,name,unnamed)
                    dims=page.evaluate("({scroll:document.documentElement.scrollWidth,width:innerWidth})")
                    assert dims["scroll"]<=dims["width"]+1,(width,name,dims)
                    if width==390:
                        nav=page.locator('nav[aria-label="Main navigation"] a')
                        assert nav.count()==8 and all(nav.nth(i).is_visible() for i in range(8))
                        assert nav.evaluate_all("(items)=>items.every(e=>e.getBoundingClientRect().height>=44)")
                    if name=="discover":
                        assert page.locator(".discovery-tools details:not([open])").count()==3
                        assert page.get_by_role("button",name="Filter catalog").is_visible()
                        assert page.locator(".discovery-filters details:not([open])").count()==1
                        page.locator(".discovery-filters summary").click()
                        assert page.get_by_label("Ranking method").is_visible()
                        page.locator(".discovery-filters summary").click()
                    if name in ("dashboard","discover","profile","settings"):
                        page.screenshot(path=str(out/f"{width}-{name}.png"),full_page=True)
            browser.close()
    finally:
        server.should_exit=True
        thread.join(timeout=10)
        sock.close()
        assert not thread.is_alive()
    print("PostgreSQL Chromium: 32 real loopback HTTPS route checks, import redirect and résumé upload/review/confirm.")

def test_postgres_resume_upload_review_and_isolation(auth_clients):
    from io import BytesIO
    from docx import Document
    a,b,key=auth_clients
    ca=login(a,key).json()["csrf"]; cb=login(b,key,"bob").json()["csrf"]
    old=a.get("/workspace/profile").json()
    other=b.get("/workspace/profile").json()
    path="/ui/profile/upload"
    text=b"Data Analyst\nPython and SQL\n3 years of experience\nsynthetic@example.test"
    def upload(client,csrf,name,data):
        return client.post(path,data={"csrf":csrf},files={"file":(name,data,"application/octet-stream")})
    assert upload(a,cb,"synthetic.txt",text).status_code==403
    r=upload(a,ca,"synthetic.txt",text)
    assert r.status_code==200 and "Review résumé suggestions" in r.text and "python, sql" in r.text
    assert "synthetic@example.test" not in r.text
    assert a.get("/workspace/profile").json()==old
    doc=Document(); doc.add_paragraph("Data Analyst"); doc.add_paragraph("Python and SQL")
    buf=BytesIO(); doc.save(buf)
    assert upload(a,ca,"synthetic.docx",buf.getvalue()).status_code==200
    assert upload(a,ca,"invalid.pdf",b"bad").status_code==400
    assert upload(a,ca,"invalid.exe",b"bad").status_code==400
    assert upload(a,ca,"large.txt",b"x"*(5*1024*1024+65537)).status_code==413
    assert a.get("/workspace/profile").json()==old
    assert b.get("/workspace/profile").json()==other


@pytest.fixture
def catalog(setup):
    from app import postgres_discovery as pg
    with psycopg.connect("postgresql://career_discovery:synthetic_ci_only@127.0.0.1:5432/career_test",autocommit=True) as db:
        with psycopg.connect(DSN,autocommit=True) as admin:
            admin.execute("DELETE FROM career.fixture_listings")
            admin.execute("UPDATE career.fixture_source SET enabled=false,suspended=false,requests=0,next_allowed='1970-01-01 00:00:00+00',policy_expires='1970-01-01 00:00:00+00',budget_day=(now() AT TIME ZONE 'UTC')::date")
        yield db
        pg.configure(db,False)

def test_fixture_policy_and_role_boundaries(catalog,conn,setup):
    from app import postgres_discovery as pg
    assert pg.sync_fixture(catalog)=="denied"
    with pytest.raises(errors.InsufficientPrivilege): catalog.execute("SELECT * FROM career.profiles")
    with pytest.raises(errors.InsufficientPrivilege): conn.execute("SELECT * FROM career.fixture_listings")
    with pytest.raises(errors.InsufficientPrivilege): conn.execute("UPDATE career.fixture_source SET enabled=true")
    pg.configure(catalog,True)
    assert pg.sync_fixture(catalog)=="fixture partial"
    assert pg.sync_fixture(catalog)=="not due"
    with tenant_transaction(conn,setup[0]) as r:
        r.confirm_profile(skills="python")
        results=pg.ranked(r,geo="compatible",employment="Full Time")
        assert len(results)==1 and "python" in results[0]["match"]["matched"]
        assert "apply_url" not in results[0] and "guid" not in results[0]
        assert pg.ranked(r,minimum="1")==[]
        assert pg.ranked(r,geo="conflict")==[]
    pg.configure(catalog,False)
    assert conn.execute("SELECT count(*) FROM career.fixture_visible").fetchone()[0]==0

def test_fixture_dedup_expiry_and_private_tracker(catalog,conn,setup):
    from app import postgres_discovery as pg,discovery as d
    from datetime import datetime,timezone
    pg.configure(catalog,True)
    def duplicate(path,params,*,now):
        code,retry,payload=d.demo_transport(path,params,now=now)
        return code,retry,{"jobs":payload["jobs"]*2}
    assert pg.sync_fixture(catalog,transport=duplicate)=="fixture partial"
    assert catalog.execute("SELECT count(*) FROM career.fixture_listings").fetchone()[0]==1
    with tenant_transaction(conn,setup[0]) as r:
        ref=pg.ranked(r)[0]["ref"]
        app=pg.save_fixture(r,ref,"My private fixture label")
        assert pg.save_fixture(r,ref,"Duplicate label")==app
    with tenant_transaction(conn,setup[1]) as r:
        assert r.get_application(app) is None
    catalog.execute("UPDATE career.fixture_listings SET expires=now()-interval '1 second'")
    with tenant_transaction(conn,setup[0]) as r:
        assert pg.ranked(r)==[]
        assert r.detail(app)["label"]=="My private fixture label" and r.detail(app)["apply_url"] is None
        with pytest.raises(LookupError): pg.save_fixture(r,ref,"Expired")
        r.delete_application(app)
    pg.configure(catalog,False)
    assert catalog.execute("SELECT count(*) FROM career.fixture_listings").fetchone()[0]==0

def test_fixture_rate_limit_and_suspension(catalog):
    from app import postgres_discovery as pg
    from datetime import datetime,timezone,timedelta
    now=datetime.now(timezone.utc)
    pg.configure(catalog,True,now=now)
    assert pg.sync_fixture(catalog,now=now,transport=lambda *a,**k:(429,"7200",None))=="deferred"
    assert pg.sync_fixture(catalog,now=now+timedelta(seconds=7199))=="not due"
    assert pg.sync_fixture(catalog,now=now+timedelta(seconds=7201),transport=lambda *a,**k:(403,None,None))=="suspended"
    pg.configure(catalog,True,now=now)
    assert pg.sync_fixture(catalog,now=now+timedelta(seconds=8000))=="denied"
    assert catalog.execute("SELECT requests FROM career.fixture_source").fetchone()[0]==2

def test_fixture_visual_filter_and_save(catalog,auth_clients):
    from app import postgres_discovery as pg
    a,b,key=auth_clients
    ca=login(a,key).json()["csrf"]; login(b,key,"bob")
    pg.configure(catalog,True)
    assert pg.sync_fixture(catalog)=="fixture partial"
    body=a.get("/ui/discover?geo=compatible").text
    assert "DEMO — Python Automation Engineer" in body and "Synthetic catalog" in body
    assert "utm_source=api" not in body
    assert "DEMO — Python Automation Engineer" not in a.get("/ui/discover?geo=conflict").text
    ref=catalog.execute("SELECT ref FROM career.fixture_listings").fetchone()[0]
    result=a.post("/ui/action",data={"csrf":ca,"action":"save_fixture","ref":ref,"label":"My own discovery label"},follow_redirects=False)
    assert result.status_code==303
    assert "My own discovery label" in a.get("/ui/saved").text
    assert "My own discovery label" not in b.get("/ui/saved").text
    pg.configure(catalog,False)
    assert "DEMO — Python Automation Engineer" not in a.get("/ui/discover").text
    assert "My own discovery label" in a.get("/ui/saved").text


@pytest.fixture
def live_catalog(setup):
    with psycopg.connect("postgresql://career_discovery:synthetic_ci_only@127.0.0.1:5432/career_test",autocommit=True) as db:
        with psycopg.connect(DSN,autocommit=True) as admin:
            admin.execute("DELETE FROM career.live_candidates")
            admin.execute("""UPDATE career.live_source SET enabled=false,suspended=false,requests=0,
                budget_day=(now() AT TIME ZONE 'UTC')::date,next_allowed='1970-01-01',next_search='1970-01-01',reservation=NULL""")
        yield db
        from app import postgres_live as live
        live.configure(db,setup[0],enabled=False)

def test_live_candidate_search_detail_and_owner_scope(live_catalog,conn,setup):
    from app import postgres_live as live,discovery as d
    from datetime import datetime,timezone,timedelta
    a,b=setup; now=datetime.now(timezone.utc)
    clock=lambda:now
    assert live.tick(live_catalog,clock=clock,transport=d.demo_transport)=="denied"
    with pytest.raises(ValueError): live.configure(live_catalog,a)
    live.configure(live_catalog,a,accepted=True,clock=clock)
    assert live.tick(live_catalog,clock=clock)=="rehearsal transport required"
    assert live.tick(live_catalog,clock=clock,transport=d.demo_transport)=="search partial"
    with tenant_transaction(conn,a) as r: assert live.ranked(r)==[]
    now+=timedelta(seconds=6)
    assert live.tick(live_catalog,clock=clock,transport=d.demo_transport)=="detail checked"
    with tenant_transaction(conn,a) as r:
        rows=live.ranked(r,geo="compatible")
        assert len(rows)==1 and rows[0]["mode"]=="rehearsal" and rows[0]["apply_url"] is None
    with tenant_transaction(conn,b) as r: assert live.ranked(r)==[]
    with pytest.raises(errors.InsufficientPrivilege): conn.execute("SELECT * FROM career.live_confirmed")
    # Exact URLs are preserved internally, never clickable for synthetic mode.
    raw=live_catalog.execute("SELECT payload FROM career.live_confirmed").fetchone()[0]
    assert raw["apply_url"].endswith("?utm_source=api")
    live_catalog.execute("UPDATE career.live_confirmed SET checked=now()-interval '16 minutes'")
    with tenant_transaction(conn,a) as r: assert live.ranked(r)==[]
    live.configure(live_catalog,a,enabled=False)
    assert live_catalog.execute("SELECT count(*) FROM career.live_candidates").fetchone()[0]==0

def test_live_candidate_closure_and_fencing(live_catalog,conn,setup):
    from app import postgres_live as live,discovery as d
    from datetime import datetime,timezone,timedelta
    now=datetime.now(timezone.utc); clock=lambda:now
    live.configure(live_catalog,setup[0],accepted=True,clock=clock)
    assert live.tick(live_catalog,clock=clock,transport=d.demo_transport)=="search partial"
    now+=timedelta(seconds=6)
    assert live.tick(live_catalog,clock=clock,transport=lambda *a,**k:(410,None,None))=="closed"
    assert live_catalog.execute("SELECT count(*) FROM career.live_candidates").fetchone()[0]==0
    now+=timedelta(hours=1)
    def revoke(path,params,**kw):
        live.configure(live_catalog,setup[0],enabled=False,clock=clock)
        return d.demo_transport(path,params,**kw)
    assert live.tick(live_catalog,clock=clock,transport=revoke)=="superseded"
    assert live_catalog.execute("SELECT count(*) FROM career.live_candidates").fetchone()[0]==0
    assert live_catalog.execute("SELECT requests FROM career.live_source").fetchone()[0]==3

def test_live_candidate_policy_suspension_retry(live_catalog,setup):
    from app import postgres_live as live
    from datetime import datetime,timezone,timedelta
    from email.utils import format_datetime
    now=datetime.now(timezone.utc); clock=lambda:now
    live.configure(live_catalog,setup[0],accepted=True,clock=clock)
    assert live.tick(live_catalog,clock=clock,transport=lambda *a,**k:(429,format_datetime(now+timedelta(hours=2)),None))=="deferred"
    now+=timedelta(minutes=90)
    assert live.tick(live_catalog,clock=clock,transport=lambda *a,**k:pytest.fail("unexpected request"))=="not due"
    now+=timedelta(minutes=31)
    assert live.tick(live_catalog,clock=clock,transport=lambda *a,**k:(403,None,None))=="suspended"
    live.configure(live_catalog,setup[0],accepted=True,clock=clock)
    assert live.tick(live_catalog,clock=clock,transport=lambda *a,**k:pytest.fail("unexpected request"))=="denied"


def test_verified_tracker_lifecycle(live_catalog,conn,setup,auth_clients):
    from app import postgres_live as live,discovery as d
    from datetime import datetime,timezone,timedelta
    a,b,key=auth_clients
    ca=login(a,key).json()["csrf"]; cb=login(b,key,"bob").json()["csrf"]
    now=datetime.now(timezone.utc); clock=lambda:now
    live.configure(live_catalog,setup[0],accepted=True,clock=clock)
    assert live.tick(live_catalog,clock=clock,transport=d.demo_transport)=="search partial"
    now+=timedelta(seconds=6)
    assert live.tick(live_catalog,clock=clock,transport=d.demo_transport)=="detail checked"
    ref=live_catalog.execute("SELECT ref FROM career.live_confirmed").fetchone()[0]
    assert "Save verified opportunity" in a.get("/ui/discover").text
    data={"action":"save_verified","ref":ref,"label":"My detail-checked rehearsal"}
    assert b.post("/ui/action",data={**data,"csrf":cb},follow_redirects=False).status_code==404
    assert a.post("/ui/action",data={**data,"csrf":cb},follow_redirects=False).status_code==403
    assert a.post("/ui/action",data={**data,"csrf":ca},follow_redirects=False).status_code==303
    assert a.post("/ui/action",data={**data,"csrf":ca,"label":"Duplicate"},follow_redirects=False).status_code==303
    with tenant_transaction(conn,setup[0]) as r:
        matches=[x for x in r.items() if x["label"]==data["label"]]
        assert len(matches)==1
        ident=matches[0]["id"]
        assert r.detail(ident)["apply_url"] is None
        assert len(r.history(ident))==1
    live.configure(live_catalog,setup[0],enabled=False)
    assert a.post("/ui/action",data={**data,"csrf":ca},follow_redirects=False).status_code==404
    assert data["label"] in a.get("/ui/saved").text
    assert data["label"] not in b.get("/ui/saved").text


def test_configured_google_oidc_flow_and_no_test_callback(setup,conn):
    import base64,hashlib,json,time
    from urllib.parse import urlsplit,parse_qs
    from cryptography.hazmat.primitives.asymmetric import rsa
    from fastapi.testclient import TestClient
    import jwt
    from app import google_oidc as g
    from app.configured_web import _make_app,SESSION,FORM
    from app.auth_test_web import AUTH_DSN,APP_DSN
    a,b=setup
    with psycopg.connect(DSN,autocommit=True) as admin:
        admin.execute("INSERT INTO career.auth_identities(issuer,subject,user_id) VALUES(%s,'google-synthetic-owner',%s)",(g.ISSUER,a))
    with tenant_transaction(conn,a) as r:
        r.confirm_profile(skills="python")
    key=rsa.generate_private_key(public_exponent=65537,key_size=2048)
    jwk=json.loads(jwt.algorithms.RSAAlgorithm.to_jwk(key.public_key()))
    jwk.update(kid="test-key",use="sig",alg="RS256")
    config=g.GoogleConfig("https://testserver","synthetic.apps.googleusercontent.com","synthetic-secret")
    challenge={}; calls=[]
    def fake(url,**kwargs):
        calls.append(url)
        if url==g.TOKEN:
            fields=parse_qs(kwargs["data"].decode())
            assert fields["grant_type"]==["authorization_code"]
            assert fields["redirect_uri"]==[config.redirect_uri]
            verifier=fields["code_verifier"][0]
            actual=base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).decode().rstrip("=")
            assert actual==challenge["code_challenge"][0]
            now=int(time.time())
            claims=dict(iss=g.ISSUER,sub="google-synthetic-owner",aud=config.client_id,
              nonce=challenge["nonce"][0],iat=now,exp=now+300)
            return {"id_token":jwt.encode(claims,key,algorithm="RS256",headers={"kid":"test-key"}),"access_token":"discarded-synthetic"}
        assert url==g.JWKS
        return {"keys":[jwk]}
    app=_make_app(config,AUTH_DSN,APP_DSN,request_json_fn=fake)
    with TestClient(app,base_url=config.origin,headers={"Origin":config.origin},follow_redirects=False) as client:
        assert client.get("/ui/dashboard").status_code==401
        assert client.post("/auth/test-callback",json={}).status_code==404
        assert client.post("/auth/google/start",headers={"Origin":"https://evil.invalid"}).status_code==403
        start=client.post("/auth/google/start")
        assert start.status_code==303
        challenge.update(parse_qs(urlsplit(start.headers["location"]).query))
        assert challenge["scope"]==["openid"] and challenge["code_challenge_method"]==["S256"]
        assert client.get("/auth/google/callback",params={"code":"synthetic-code","state":"x"*43}).status_code==401
        assert calls==[]
        result=client.get("/auth/google/callback",params={"code":"synthetic-code","state":challenge["state"][0]})
        assert result.status_code==303 and result.headers["location"]=="/ui/dashboard"
        assert any("__Host-tc-form=" in h and "samesite=lax" in h.lower() for h in result.headers.get_list("set-cookie"))
        assert client.get("/healthz").json()=={"status":"ok"}
        assert calls==[g.TOKEN,g.JWKS]
        assert client.get("/ui/dashboard").status_code==200
        assert "Sign out" in client.get("/ui/dashboard").text
        assert "python" in client.get("/ui/profile").text
        assert "Synthetic catalog" not in client.get("/ui/discover").text
        csrf=client.cookies.get(FORM)
        assert client.post("/ui/action",data={"csrf":csrf,"action":"save_verified","ref":"a"*64,"label":"No"}).status_code==403
        assert client.get("/auth/google/callback",params={"code":"synthetic-code","state":challenge["state"][0]}).status_code==401
        assert client.post("/auth/logout",data={"csrf":"x"*43}).status_code==403
        assert client.post("/auth/logout",data={"csrf":csrf}).status_code==303
        assert client.get("/ui/dashboard").status_code==401

def test_configured_factory_disabled_by_default(monkeypatch):
    from app.configured_web import create_configured_app
    monkeypatch.delenv("CAREER_ENABLE_CONFIGURED_STAGING",raising=False)
    with pytest.raises(RuntimeError,match="disabled"): create_configured_app()


def test_schema_registry_refuses_changed_history(setup):
    from app.schema_migrations import apply
    with psycopg.connect(DSN,autocommit=True) as admin:
        old=admin.execute("SELECT sha256 FROM career.migration_registry WHERE version=1").fetchone()[0]
        admin.execute("UPDATE career.migration_registry SET sha256='changed' WHERE version=1")
        try:
            with pytest.raises(ValueError,match="checksum"): apply(admin)
        finally: admin.execute("UPDATE career.migration_registry SET sha256=%s WHERE version=1",(old,))
        assert apply(admin)==[]

def test_private_workspace_export_and_account_delete(conn,migration_owner,setup):
    import json
    from app.postgres_privacy import export_workspace,delete_account
    with tenant_transaction(conn,migration_owner) as r:
        r.confirm_profile(skills="sql")
        app=r.add_manual_job("Privacy synthetic","Example","https://example.test/privacy-delete")
        r.save_document("user-document","Private note","Own document",app)
        export=json.loads(export_workspace(r))
        assert export["workspace"]["profiles"][0]["payload"]["skills"]==["sql"]
        assert len(export["workspace"]["manual_jobs"])==1
        assert export["workspace"]["document_drafts"][0]["content"]=="Own document"
        assert "auth_sessions" not in export["workspace"]
        assert "fixture_listings" not in export["workspace"]
    with tenant_transaction(conn,setup[0]) as r:
        assert "Privacy synthetic" not in export_workspace(r)
    with tenant_transaction(conn,migration_owner) as r: delete_account(r)
    with psycopg.connect(DSN,autocommit=True) as admin:
        assert not admin.execute("SELECT 1 FROM career.accounts WHERE id=%s",(migration_owner,)).fetchone()
        assert not admin.execute("SELECT 1 FROM career.document_drafts WHERE user_id=%s",(migration_owner,)).fetchone()
        assert admin.execute("SELECT count(*) FROM career.accounts WHERE id IN (%s,%s)",setup).fetchone()[0]==2


def test_postgres_optional_integrations_owner_budget_and_delivery(conn,migration_owner,setup,monkeypatch):
    from app import postgres_integrations as pi
    from app.workspace import DEFAULT_SETTINGS
    from app.integration_http import IntegrationError
    from datetime import datetime,timezone
    owner=migration_owner
    with tenant_transaction(conn,owner) as r:
        r.confirm_profile(skills="python,sql")
        ident=r.add_manual_job("Private PG role","Example","https://example.test/pg-notify")
        r.update_details(ident,status="Interested",follow_up_date="2026-12-10")
        r.save_settings({**DEFAULT_SETTINGS,"reminders_enabled":True,"summary_frequency":"daily"})
    monkeypatch.setenv("CAREER_INTEGRATION_OWNER",str(owner))
    monkeypatch.setenv("CAREER_ENABLE_OPENAI","yes")
    monkeypatch.setenv("CAREER_OPENAI_API_KEY","synthetic-key")
    monkeypatch.setenv("CAREER_OPENAI_MODEL","synthetic-model")
    monkeypatch.setenv("CAREER_AI_DAILY_REQUESTS","1")
    calls=[]
    def fake(url,**kwargs):
        calls.append(url)
        return {"status":"completed","output":[{"type":"message","role":"assistant","content":[{"type":"output_text","text":"Synthetic draft"}]}],"usage":{"input_tokens":100,"output_tokens":20}}
    fields=dict(title="Analyst",company="Example",consent=True,request=fake,now=lambda:1800000000)
    with pytest.raises(IntegrationError,match="owner"): pi.generate_ai(conn,setup[0],**fields)
    with pytest.raises(IntegrationError): pi.generate_ai(conn,owner,**{**fields,"consent":False})
    assert pi.generate_ai(conn,owner,**fields)=={"cover-letter":"Synthetic draft"}
    with pytest.raises(IntegrationError,match="budget"): pi.generate_ai(conn,owner,**fields)
    assert len(calls)==1
    with tenant_transaction(conn,owner):
        assert conn.execute("SELECT attempts,input_tokens,output_tokens FROM career.integration_ai_usage").fetchone()==(1,100,20)
    with tenant_transaction(conn,setup[0]):
        assert conn.execute("SELECT count(*) FROM career.integration_ai_usage").fetchone()[0]==0
    monkeypatch.setenv("CAREER_ENABLE_NOTIFICATIONS","yes")
    monkeypatch.setenv("CAREER_NOTIFICATION_CHANNELS","telegram")
    now=datetime(2026,12,10,2,tzinfo=timezone.utc)
    sent=[]
    assert pi.notification_tick(conn,owner,now=now,senders={"telegram":sent.append})=={"telegram":"sent"}
    assert "1 career reminder" in sent[0] and "Private PG role" not in sent[0]
    assert pi.notification_tick(conn,owner,now=now,senders={"telegram":sent.append})=={"telegram":"already attempted"}
    with tenant_transaction(conn,setup[0]):
        assert conn.execute("SELECT count(*) FROM career.integration_delivery").fetchone()[0]==0


def test_encrypted_postgres_backup_recovery(conn,migration_owner,setup,tmp_path):
    from app import postgres_backup as pg
    from app.migration_rehearsal import manifest
    from psycopg.types.json import Jsonb
    from uuid import UUID
    from datetime import date
    owner=migration_owner
    with tenant_transaction(conn,owner) as r:
        r.confirm_profile(skills="python,sql",years="3")
        ident=r.add_manual_job("Private recovery synthetic","Example","https://example.test/recovery-pg")
        r.update_details(ident,status="Interested",offered_salary="80000.25",salary_currency="PHP",notes="Private recovery marker")
        r.save_snapshot("Recovery profile")
        r.save_document("user-document","Private draft","Private text",ident)
        conn.execute("INSERT INTO career.integration_ai_usage(user_id,day,attempts,input_tokens,output_tokens) VALUES(%s,%s,2,100,20)",(owner,date(2026,12,10)))
    path=tmp_path/"postgres.tcbackup"; pw="synthetic PostgreSQL backup password only"
    expected=pg.create(conn,owner,path,pw)
    assert b"Private recovery marker" not in path.read_bytes()
    assert manifest(pg.inspect(path,pw,owner))==expected
    with pytest.raises(ValueError,match="authentication"): pg.inspect(path,"another invalid passphrase",owner)
    with pytest.raises(ValueError,match="owner"): pg.inspect(path,pw,setup[0])
    with pytest.raises(ValueError,match="not empty"): pg.restore(conn,path,pw,owner)
    # Isolated disposable recovery: remove/re-provision only this test tenant.
    with psycopg.connect(DSN,autocommit=True) as admin:
        admin.execute("DELETE FROM career.accounts WHERE id=%s",(owner,))
        admin.execute("INSERT INTO career.accounts(id) VALUES(%s)",(owner,))
    assert pg.restore(conn,path,pw,owner)==expected
    assert manifest(pg.capture(conn,owner))==expected
    with tenant_transaction(conn,owner) as r:
        assert r.detail(ident)["notes"]=="Private recovery marker"
    with tenant_transaction(conn,setup[0]) as r:
        assert r.get_application(ident) is None


def test_workspace_import_milestones_board_and_alerts(auth_clients,conn,setup):
    from app import authorized_import,workspace_enhancements as e
    from app.workspace import DEFAULT_SETTINGS
    from datetime import date
    a,b,key=auth_clients
    ca=login(a,key).json()["csrf"]; cb=login(b,key,"bob").json()["csrf"]
    raw="title,company,url,location,skills\nSynthetic Analyst,Authorized Example,https://example.test/batch-2026,Remote,sql\n"
    form={"action":"batch_import","format":"csv","raw":raw,"permission":"synthetic authorization","csrf":ca}
    assert a.post("/ui/action",data=form,follow_redirects=False).status_code==400
    assert a.post("/ui/action",data={**form,"confirm":"yes"},follow_redirects=False).status_code==303
    assert a.post("/ui/action",data={**form,"confirm":"yes"},follow_redirects=False).status_code==303
    assert "Authorized Example" in a.get("/ui/discover").text and "Authorized Example" not in b.get("/ui/discover").text
    with tenant_transaction(conn,setup[0]) as r:
        rows=[x for x in r.items() if x["title"]=="Synthetic Analyst"]
        assert len(rows)==1
        ident=rows[0]["id"]; job=rows[0]["manual_job_id"]
        assert conn.execute("SELECT permission_ref FROM career.manual_import_provenance WHERE manual_job_id=%s",(job,)).fetchone()[0]=="synthetic authorization"
        r.confirm_profile(skills="sql",target_roles="Synthetic Analyst")
        r.save_settings({**DEFAULT_SETTINGS,"reminders_enabled":True})
        r.save_search(name="Authorized company",query="Authorized Example")
        e.save_milestones(r,ident,deadline="2026-12-11",interview="2026-12-12")
        assert {x["kind"] for x in r.reminders(date(2026,12,10)) if x["id"]==ident}=={"deadline","interview"}
        alerts=[x for x in e.alerts(r) if x["application_id"]==ident]
        assert alerts
        fingerprint=alerts[0]["fingerprint"]
    assert "Grouped board" in a.get("/ui/applications?view=board").text
    assert b.post("/ui/action",data={"csrf":cb,"action":"dismiss_alert","fingerprint":fingerprint},follow_redirects=False).status_code==404
    assert a.post("/ui/action",data={"csrf":ca,"action":"dismiss_alert","fingerprint":fingerprint},follow_redirects=False).status_code==303
    with tenant_transaction(conn,setup[0]) as r: assert fingerprint not in {x["fingerprint"] for x in e.alerts(r)}
    assert b.post("/ui/action",data={"csrf":cb,"action":"delete_import","id":str(job),"confirm":"yes"},follow_redirects=False).status_code==404
    assert a.post("/ui/action",data={"csrf":ca,"action":"delete_import","id":str(job),"confirm":"yes"},follow_redirects=False).status_code==303
    with tenant_transaction(conn,setup[0]) as r:
        assert r.get_application(ident) is None
        assert conn.execute("SELECT count(*) FROM career.application_milestones WHERE application_id=%s",(ident,)).fetchone()[0]==0

def test_ats_offline_import_formats():
    from app.authorized_import import parse
    import json
    params={"company":"Synthetic Employer","board":"synthetic","permission":"synthetic permission","accepted":True}
    greenhouse={"jobs":[{"title":"Analyst","absolute_url":"https://example.test/gh?ref=original","location":{"name":"Remote"},"content":"not retained"}]}
    lever=[{"text":"Analyst","hostedUrl":"https://example.test/lever","categories":{"location":"Remote"},"description":"not retained"}]
    ashby={"jobs":[{"title":"Analyst","jobUrl":"https://example.test/ashby","isListed":True,"location":"Remote"},{"title":"Hidden","jobUrl":"https://example.test/hidden","isListed":False}]}
    for source,data in (("greenhouse",greenhouse),("lever",lever),("ashby",ashby)):
        rows=parse(source,json.dumps(data),**params)
        assert len(rows)==1 and rows[0]["title"]=="Analyst" and rows[0]["skills"]==""
        assert "not retained" not in str(rows)
        with pytest.raises(ValueError): parse(source,json.dumps(data),**{**params,"accepted":False})
    assert parse("greenhouse",json.dumps(greenhouse),**params)[0]["url"].endswith("?ref=original")


def test_provisioner_least_privilege(setup):
    from app.google_oidc import ISSUER
    with psycopg.connect("postgresql://career_provisioner:synthetic_ci_only@127.0.0.1:5432/career_test",autocommit=True) as c:
        owner=uuid4()
        c.execute("INSERT INTO career.accounts(id) VALUES(%s)",(owner,))
        c.execute("INSERT INTO career.auth_identities(issuer,subject,user_id) VALUES(%s,%s,%s)",(ISSUER,"provisioned-synthetic",owner))
        assert c.execute("SELECT user_id FROM career.auth_identities WHERE subject='provisioned-synthetic'").fetchone()[0]==owner
        for query in ("SELECT * FROM career.profiles","SELECT * FROM career.auth_sessions","DELETE FROM career.accounts","UPDATE career.auth_identities SET subject='changed'"):
            with pytest.raises(errors.InsufficientPrivilege): c.execute(query)

def test_source_quota_reconciliation(live_catalog,setup,recovered_db):
    import sqlite3,hashlib
    from datetime import datetime,timezone,timedelta
    from app.source_reconciliation import reconcile
    _,recovery=recovered_db
    now=datetime.now(timezone.utc)
    with sqlite3.connect(recovery) as db:
        db.execute("UPDATE discovery_state SET utc_day=?,requests=7,suspended=1,last_request=?,next_allowed=? WHERE mode='live'",(int(now.timestamp())//86400,int(now.timestamp()),int(now.timestamp()+3600)))
    sha=hashlib.sha256(recovery.read_bytes()).hexdigest()
    live_catalog.execute("UPDATE career.live_source SET owner_id=%s,enabled=false,requests=2,reconciled_hash=NULL WHERE source='himalayas'",(setup[0],))
    assert reconcile(live_catalog,setup[0],recovery,sha,now=now)=="reconciled disabled"
    state=live_catalog.execute("SELECT enabled,suspended,requests,next_allowed FROM career.live_source").fetchone()
    assert state[:3]==(False,True,9) and state[3]>=now+timedelta(seconds=3599)
    assert reconcile(live_catalog,setup[0],recovery,sha,now=now)=="already reconciled"
    assert live_catalog.execute("SELECT requests FROM career.live_source").fetchone()[0]==9
    assert hashlib.sha256(recovery.read_bytes()).hexdigest()==sha


def test_authorized_ats_snapshot_lifecycle(conn,setup,auth_clients):
    from app import authorized_boards as boards
    from datetime import datetime,timezone,timedelta
    a,b,key=auth_clients
    ca=login(a,key).json()["csrf"]; cb=login(b,key,"bob").json()["csrf"]
    owner=setup[0]
    now=datetime.now(timezone.utc); clock=lambda:now
    calls=[]
    def fake(source,board):
        calls.append((source,board))
        return 200,None,{"jobs":[{"title":"Authorized ATS synthetic","absolute_url":"https://example.test/approved-ats?ref=exact","location":{"name":"Remote"},"content":"unretained description"}]}
    assert boards.tick(conn,owner,"greenhouse",transport=fake,clock=clock)=="denied"
    with pytest.raises(ValueError): boards.configure(conn,owner,"greenhouse","example","Synthetic company","permission")
    boards.configure(conn,owner,"greenhouse","example","Synthetic company","permission",accepted=True,now=now)
    assert boards.tick(conn,owner,"greenhouse",transport=fake,clock=clock)=="snapshot checked"
    assert boards.tick(conn,owner,"greenhouse",transport=fake,clock=clock)=="not due" and len(calls)==1
    with tenant_transaction(conn,owner) as r:
        rows=boards.visible(r)
        assert len(rows)==1 and "unretained description" not in str(rows)
        ref=rows[0]["ref"]
    with tenant_transaction(conn,setup[1]) as r: assert boards.visible(r)==[]
    assert "Authorized ATS synthetic" in a.get("/ui/discover").text
    assert "Authorized ATS synthetic" not in b.get("/ui/discover").text
    data={"action":"save_board","source":"greenhouse","ref":ref}
    assert b.post("/ui/action",data={**data,"csrf":cb},follow_redirects=False).status_code==404
    assert a.post("/ui/action",data={**data,"csrf":ca},follow_redirects=False).status_code==303
    boards.configure(conn,owner,"greenhouse","example","Synthetic company","permission",enabled=False,now=now)
    with tenant_transaction(conn,owner) as r:
        assert boards.visible(r)==[]
        assert any(x["title"]=="Authorized ATS synthetic" for x in r.items())
        assert conn.execute("SELECT requests FROM career.authorized_board_policy WHERE user_id=%s AND source='greenhouse'",(owner,)).fetchone()[0]==1
    assert a.post("/ui/action",data={**data,"csrf":ca},follow_redirects=False).status_code==404
    boards.configure(conn,owner,"greenhouse","example","Synthetic company","permission",accepted=True,now=now)
    now+=timedelta(hours=13)
    assert boards.tick(conn,owner,"greenhouse",transport=lambda *_:(403,None,None),clock=clock)=="suspended"
    boards.configure(conn,owner,"greenhouse","example","Synthetic company","permission",accepted=True,now=now)
    assert boards.tick(conn,owner,"greenhouse",transport=fake,clock=clock)=="denied"

def test_experimental_match_form(auth_clients):
    a,_,key=auth_clients
    csrf=login(a,key).json()["csrf"]
    response=a.post("/ui/action",data={"csrf":csrf,"action":"match","title":"Data analyst","skills":"sql","semantic":"yes"},follow_redirects=False)
    assert response.status_code==200 and "Experimental learned signal" in response.text


def test_concurrent_private_workspace_reads(setup):
    """Four independent synthetic owners; bounded repository load, not SaaS capacity."""
    from concurrent.futures import ThreadPoolExecutor
    import time
    owners=[uuid4() for _ in range(4)]
    with psycopg.connect(DSN,autocommit=True) as admin:
        for owner in owners: admin.execute("INSERT INTO career.accounts(id) VALUES(%s)",(owner,))
    try:
        with psycopg.connect(ROLE_DSN,autocommit=True) as c:
            for index,owner in enumerate(owners):
                with tenant_transaction(c,owner) as r:
                    r.confirm_profile(skills="sql",roles="Data analyst")
                    for n in range(100):
                        r.add_manual_job(f"Load {index} role {n}",f"Private tenant {index}",f"https://example.test/load-{index}-{n}","Remote","sql")
        def read(i):
            owner=owners[i%4]
            with psycopg.connect(ROLE_DSN,autocommit=True) as c:
                with tenant_transaction(c,owner) as r:
                    items=r.items()
                    assert len(items)==100 and all(x["company"]==f"Private tenant {i%4}" for x in items)
                    assert r.dashboard()["total"]==100
                assert c.execute("SELECT count(*) FROM career.applications").fetchone()[0]==0
            return True
        start=time.perf_counter()
        with ThreadPoolExecutor(max_workers=4) as pool:
            assert all(pool.map(read,range(32)))
        print(f"Concurrent private read rehearsal: 400 synthetic jobs, 4 owners, 32 reads, {time.perf_counter()-start:.3f}s.")
    finally:
        with psycopg.connect(DSN,autocommit=True) as admin:
            for owner in owners: admin.execute("DELETE FROM career.accounts WHERE id=%s",(owner,))

def test_learned_catalog_selection(catalog,auth_clients):
    from app import postgres_discovery as pg
    a,_,key=auth_clients
    login(a,key)
    pg.configure(catalog,True)
    assert pg.sync_fixture(catalog)=="fixture partial"
    response=a.get("/ui/discover?ranker=learned")
    assert response.status_code==200 and "Experimental learned ranking" in response.text and "DEMO" in response.text
    assert a.get("/ui/discover?ranker=invalid").status_code==400
