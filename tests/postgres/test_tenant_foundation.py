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
