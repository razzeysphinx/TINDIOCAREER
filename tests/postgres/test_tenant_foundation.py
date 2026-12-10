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
        admin.execute("REVOKE CREATE ON SCHEMA public FROM PUBLIC")
        with admin.transaction():
            admin.execute(Path("db/postgres/001_tenant_foundation.sql").read_text(),prepare=False)
        a,b=uuid4(),uuid4()
        admin.execute("INSERT INTO career.accounts(id) VALUES(%s),(%s)",(a,b))
        admin.execute("INSERT INTO career.auth_identities(issuer,subject,user_id) VALUES('https://synthetic.invalid','alice',%s)",(a,))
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
        r.save_profile({"skills":["sql"]})
        assert r.read_profile()=={"skills":["sql"]}
        with pytest.raises(RuntimeError):
            with tenant_transaction(conn,b): pass
    assert conn.execute("SELECT count(*) FROM career.profiles").fetchone()[0]==0
    with tenant_transaction(conn,b) as r:
        assert r.read_profile() is None
        r.save_profile({"skills":["python"]})
        assert conn.execute("SELECT user_id FROM career.profiles").fetchall()==[(b,)]
    with pytest.raises(ValueError):
        with tenant_transaction(conn,a) as r:
            r.save_profile({"skills":["uncommitted"]})
            raise ValueError("rollback")
    assert conn.execute("SELECT count(*) FROM career.profiles").fetchone()[0]==0
    with tenant_transaction(conn,a) as r: assert r.read_profile()=={"skills":["sql"]}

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
    from app import core, intelligence, workspace, live, backup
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
        "workspace_settings":1,"removed_opportunities":1}
    assert before==[sha256(p.read_bytes()).hexdigest() for p in (source,recovered)]
    with tenant_transaction(conn,migration_owner):
        assert conn.execute("SELECT offered_salary,notes,applied_date::text FROM career.applications WHERE status='Applied'").fetchone()==(__import__("decimal").Decimal("80000.25"),"Synthetic note","2026-12-01")
        assert conn.execute("SELECT provider_ref,label FROM career.saved_opportunities WHERE source='himalayas'").fetchone()==("a"*64,"Own live label")
        assert conn.execute("SELECT count(*) FROM career.document_drafts WHERE application_id IS NULL").fetchone()[0]==1
        assert conn.execute("SELECT min_salary,sort_order,use_preferences FROM career.saved_searches").fetchone()==(0,"newest",True)
        assert conn.execute("SELECT to_regclass('career.discovery_jobs')").fetchone()[0] is None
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
