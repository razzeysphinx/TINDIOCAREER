import pytest
from app import live, discovery as d, main
from app.core import connect
from fastapi.testclient import TestClient

class Clock:
    t=1800000000
    def now(self): return self.t
    def sleep(self,n): self.t+=n

@pytest.fixture
def ctx(tmp_path):
    db=connect(tmp_path/"live.sqlite3"); c=Clock()
    try: yield db,c
    finally: db.close()

def fixture(c):
    return d.demo_transport("/jobs/api/search",{"page":1},now=c.now)[2]["jobs"][0]

def transport(c):
    return lambda path,params: d.demo_transport(path,params,now=c.now)

def sync(db,c,req=None,**kw):
    return live.sync(db,request=req or transport(c),now=c.now,sleep=c.sleep,**kw)

def test_live_default_deny(ctx):
    db,c=ctx
    with pytest.raises(d.PolicyDenied): sync(db,c,lambda *_:pytest.fail("network"))
    with pytest.raises(d.PolicyDenied): live.enable(db,accepted=False,now=c.now)

def test_separate_modes_and_revoke(ctx):
    db,c=ctx
    d.sync_search(db,transport(c),now=c.now,sleep=c.sleep)
    live.enable(db,accepted=True,now=c.now)
    assert sync(db,c)["received"]==1
    assert len(live.jobs(db,now=c.now))==len(d.list_jobs(db,now=c.now))==1
    live.disable(db)
    with pytest.raises(d.PolicyDenied): live.jobs(db,now=c.now)
    assert len(d.list_jobs(db,now=c.now))==1

def test_tracker_survives_expiry_without_payload(ctx):
    db,c=ctx; live.enable(db,accepted=True,now=c.now); sync(db,c)
    j=fixture(c)
    live.save(db,j["guid"],"My label",now=c.now)
    live.save(db,j["guid"],"Duplicate",now=c.now)
    row=live.tracking(db)[0]
    live.set_status(db,row["id"],"Applied","My own note")
    assert len(live.tracking(db))==1
    c.t+=86401
    assert live.jobs(db,now=c.now)==[]
    row=live.tracking(db)[0]
    assert row["label"]=="My label" and row["status"]=="Applied" and row["notes"]=="My own note"
    assert j["title"] not in str(tuple(row)) and j["guid"] not in str(tuple(row))

def test_stale_and_policy_expiry(ctx):
    db,c=ctx; live.enable(db,accepted=True,now=c.now); sync(db,c)
    c.t+=3601
    assert live.jobs(db,now=c.now)==[]
    c.t+=30*86400
    with pytest.raises(d.PolicyDenied): sync(db,c,lambda *_:pytest.fail("expired"))
    assert db.execute("SELECT count(*) FROM discovery_jobs WHERE mode='live'").fetchone()[0]==0

def test_suspension_not_reset_by_enable(ctx):
    db,c=ctx; live.enable(db,accepted=True,now=c.now); sync(db,c)
    with pytest.raises(d.PolicyDenied): sync(db,c,lambda *_:(403,None,None),query="new")
    assert live.jobs(db,now=c.now)==[]
    live.enable(db,accepted=True,now=c.now)
    with pytest.raises(d.PolicyDenied): sync(db,c,lambda *_:pytest.fail("access denied"),query="again")

def test_scheduler(ctx):
    db,c=ctx; live.enable(db,accepted=True,now=c.now)
    assert live.scheduled_tick(db,request=transport(c),now=c.now,sleep=c.sleep)["received"]==1
    assert live.scheduled_tick(db,request=lambda *_:pytest.fail("not due"),now=c.now,sleep=c.sleep)=={"outcome":"not due"}
    c.t+=live.INTERVAL
    assert live.scheduled_tick(db,request=transport(c),now=c.now,sleep=c.sleep)["received"]==1

def test_live_ui_exact_link_and_manual_status(tmp_path,monkeypatch):
    path=tmp_path/"ui.sqlite3"; monkeypatch.setattr(main,"DB",str(path))
    db=connect(path); live.enable(db,accepted=True)
    item=d.demo_transport("/jobs/api/search",{"page":1})[2]["jobs"][0]
    item["title"]="Synthetic test role"; item["applicationLink"]="https://himalayas.app/path?x=1&y=2"
    live.sync(db,request=lambda *_:(200,None,{"jobs":[item]})); db.close()
    c=TestClient(main.app)
    html=c.get("/discover/live").text
    assert 'href="https://himalayas.app/path?x=1&amp;y=2"' in html and "Himalayas</a>" in html
    assert c.post("/discover/live/save",data={"token":"wrong","guid":item["guid"],"label":"My role"}).status_code==403
    c.post("/discover/live/save",data={"token":main.TOKEN,"guid":item["guid"],"label":"My role"})
    assert "My role" in c.get("/discover/live").text and '<option selected>Saved</option>' in c.get("/discover/live").text
    assert "actually submitted" in c.post("/discover/live/status",data={"token":main.TOKEN,"id":1,"status":"Applied","notes":"My note"}).text
    c.post("/discover/live/status",data={"token":main.TOKEN,"id":1,"status":"Applied","notes":"My note","confirm_applied":"yes"})
    assert '<option selected>Applied</option>' in c.get("/discover/live").text
