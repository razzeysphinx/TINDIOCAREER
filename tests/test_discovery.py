import sqlite3
import json
from io import BytesIO
from email.message import Message
import pytest
from app import discovery as d
from app import main
from app.core import connect, add_job
from fastapi.testclient import TestClient

class Clock:
    def __init__(self): self.t=1800000000
    def now(self): return self.t
    def sleep(self,n): self.t+=n

@pytest.fixture
def env(tmp_path):
    db=connect(tmp_path/"test.sqlite3"); clock=Clock()
    try: yield db,clock
    finally: db.close()

def job(c,**changes):
    data=d.demo_transport("/jobs/api/search",{"page":1},now=c.now)[2]["jobs"][0]
    data.update(changes); return data

def run(db,c,transport,**kw):
    return d.sync_search(db,transport,now=c.now,sleep=c.sleep,**kw)

def test_policy_denies_before_transport(env):
    db,c=env
    def forbidden(*a): pytest.fail("Transport called")
    with pytest.raises(d.PolicyDenied): run(db,c,forbidden,mode="live")
    with pytest.raises(d.PolicyDenied): run(db,c,forbidden,source="unknown")

def test_normalize_and_exact_link(env):
    db,c=env
    j=job(c,applicationLink="https://himalayas.app/path?x=1&utm_source=api#keep",description="<script>bad</script>")
    result=d.normalize(j)
    assert result["apply_url"]==j["applicationLink"]
    assert "description" not in result and result["updated"]==j["pubDate"]
    assert d.ph_eligibility(result)=="compatible"

@pytest.mark.parametrize("changes",[
    {"applicationLink":"javascript:alert(1)"},
    {"guid":"https://evil.example/companies/x/jobs/y"},
    {"guid":"https://himalayas.app/companies/a/jobs/../b"},
    {"expiryDate":True},
    {"minSalary":100,"maxSalary":50},
    {"timezoneRestrictions":["8"]},
])
def test_bad_payload(env,changes):
    db,c=env
    with pytest.raises(d.BadPayload): d.normalize(job(c,**changes))

def test_geography(env):
    _,c=env
    assert d.ph_eligibility(d.normalize(job(c,locationRestrictions=[],timezoneRestrictions=[])))=="compatible"
    assert d.ph_eligibility(d.normalize(job(c,locationRestrictions=["United States"])))=="conflict"
    assert d.ph_eligibility(d.normalize(job(c,timezoneRestrictions=[-5])))=="conflict"
    assert d.ph_eligibility(d.normalize(job(c,locationRestrictions=None)))=="unknown"

def test_pagination_short_page_duplicate_cache(env):
    db,c=env; calls=[]
    def transport(path,p):
        calls.append((p["page"],c.now()))
        return 200,None,{"jobs":[job(c)] if p["page"]<3 else []}
    r=run(db,c,transport,pages=3)
    assert r=={"outcome":"complete","pages":3,"received":2,"complete":True}
    assert [x[0] for x in calls]==[1,2,3]
    assert calls[1][1]-calls[0][1]>=5
    assert len(d.list_jobs(db,now=c.now))==1
    assert run(db,c,transport,pages=3)["outcome"]=="cached"
    assert len(calls)==3

def test_partial_preserves_existing_and_manual(env):
    db,c=env
    add_job(db,"Saved role","Example","Remote","https://example.com/a","Python")
    assert run(db,c,lambda *_:(200,None,{"jobs":[job(c)]}))["complete"] is False
    run(db,c,lambda *_:(200,None,{"jobs":[]}),query="unrelated")
    assert len(d.list_jobs(db,now=c.now))==1
    assert db.execute("SELECT count(*) FROM jobs").fetchone()[0]==1
    c.t+=86401
    assert not d.list_jobs(db,now=c.now)
    assert db.execute("SELECT count(*) FROM jobs").fetchone()[0]==1

@pytest.mark.parametrize("status",[401,403])
def test_access_denial_persistent(env,status):
    db,c=env
    with pytest.raises(d.PolicyDenied): run(db,c,lambda *_:(status,None,None))
    assert d.health(db)["suspended"]==1
    with pytest.raises(d.PolicyDenied): run(db,c,lambda *_:pytest.fail("blocked source called"),query="new")

def test_retry_after(env):
    db,c=env
    with pytest.raises(d.Deferred): run(db,c,lambda *_:(429,"120",None))
    assert d.health(db)["next_allowed"]==c.t+120
    c.t+=119
    with pytest.raises(d.Deferred): run(db,c,lambda *_:pytest.fail("cooldown bypass"))
    c.t+=1
    assert run(db,c,lambda *_:(200,None,{"jobs":[]}))["complete"]

def test_timeout_and_bad_schema(env):
    db,c=env
    def timeout(*_): raise TimeoutError()
    with pytest.raises(d.Deferred): run(db,c,timeout)
    c.t+=60
    with pytest.raises(d.BadPayload): run(db,c,lambda *_:(200,None,{"unexpected":[]}))
    assert d.health(db)["health"]=="invalid schema"

def test_budget_persists(env):
    db,c=env
    for i in range(12): run(db,c,lambda *_:(200,None,{"jobs":[]}),query=str(i))
    with pytest.raises(d.Deferred): run(db,c,lambda *_:pytest.fail("budget bypass"),query="overflow")
    assert d.health(db)["requests"]==12

def test_recheck_removes_early_closed(env):
    db,c=env
    run(db,c,lambda *_:(200,None,{"jobs":[job(c)]}))
    guid=job(c)["guid"]
    assert d.recheck(db,lambda *_:(410,None,None),guid,now=c.now,sleep=c.sleep)=="removed"
    assert d.list_jobs(db,now=c.now)==[]

def test_lease_prevents_overlap(env):
    db,c=env; d.setup(db)
    with d._lease(db,c.now):
        with pytest.raises(d.Deferred): run(db,c,lambda *_:pytest.fail("overlap"))

def test_http_candidate_fixed_path_and_encoding():
    class Opener:
        def open(self,req,timeout):
            assert req.full_url=="https://himalayas.app/jobs/api/search?q=python+%26+sql&country=PH&page=1"
            assert req.get_method()=="GET" and timeout==8
            class Response(BytesIO):
                status=200
                headers=Message()
            Response.headers["Content-Type"]="application/json"
            return Response(b'{"jobs":[]}')
    assert d.http_candidate("/jobs/api/search",{"q":"python & sql","country":"PH","page":1},opener=Opener())==(200,None,{"jobs":[]})
    with pytest.raises(d.PolicyDenied): d.http_candidate("https://evil.example",{},opener=Opener())

def test_discovery_ui_is_fixture_only(tmp_path,monkeypatch):
    db_path=tmp_path/"web.sqlite3"; monkeypatch.setattr(main,"DB",str(db_path))
    db=connect(db_path)
    d.sync_search(db,d.demo_transport); db.close()
    c=TestClient(main.app)
    response=c.get("/discover?compatible_only=true")
    assert response.status_code==200
    assert "SYNTHETIC FIXTURE" in response.text and "Live collection disabled" in response.text
    assert "Apply disabled" in response.text and 'href="https://himalayas.app/companies/tindio-fixture' not in response.text
    assert "Discover jobs" in c.get("/").text
