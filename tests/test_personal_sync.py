import pytest
from app import discovery as d,live,personal_sync,main
from app.core import connect
from fastapi.testclient import TestClient

class Clock:
    t=1800000000
    def now(self): return self.t
    def sleep(self,n): self.t+=n

def test_personal_refresh_and_early_closure(tmp_path,monkeypatch):
    monkeypatch.setenv("CAREER_MODE","protected-local")
    c=Clock(); calls=[]
    def transport(path,params):
        calls.append((path,params))
        return d.demo_transport(path,params,now=c.now)
    with connect(tmp_path/"local.sqlite3") as db:
        live.enable(db,accepted=True,now=c.now)
        live.sync(db,request=transport,now=c.now,sleep=c.sleep)
        assert live.jobs(db,now=c.now)==[]
        result=personal_sync.refresh(db,request=transport,now=c.now,sleep=c.sleep)
        assert result["detail_attempts"]==1
        rows=live.jobs(db,now=c.now)
        assert len(rows)==1
        assert rows[0]["apply_url"].endswith("?utm_source=api")
        assert all(not params.get("q") for _,params in calls)
        assert d.health(db,"live")["requests"]==2
        guid=rows[0]["guid"]
        c.t+=901
        assert live.jobs(db,now=c.now)==[]
        assert live.recheck(db,guid,request=lambda *_:(410,None,None),now=c.now,sleep=c.sleep)=="removed"
        assert d.health(db,"live")["requests"]==3

def test_revocation_fences_pending_search(tmp_path):
    c=Clock()
    with connect(tmp_path/"local.sqlite3") as db:
        live.enable(db,accepted=True,now=c.now)
        def revoke(path,params):
            live.disable(db)
            live.enable(db,accepted=True,now=c.now)
            return d.demo_transport(path,params,now=c.now)
        with pytest.raises(d.DiscoveryError):
            live.sync(db,request=revoke,now=c.now,sleep=c.sleep)
        assert db.execute("SELECT count(*) FROM discovery_jobs WHERE mode='live'").fetchone()[0]==0
        assert d.health(db,"live")["requests"]==1

def test_protected_refresh_route_requires_auth_and_policy(tmp_path,monkeypatch):
    monkeypatch.setattr(main,"DB",str(tmp_path/"ui.sqlite3"))
    monkeypatch.setenv("CAREER_MODE","development")
    c=TestClient(main.app)
    assert c.post("/discover/live/refresh",data={"token":main.TOKEN}).status_code==403
    monkeypatch.setenv("CAREER_MODE","protected-local")
    monkeypatch.setenv("CAREER_LOCAL_PASSWORD","synthetic-long-owner-password")
    auth=("owner","synthetic-long-owner-password")
    assert c.post("/discover/live/refresh",data={"token":main.TOKEN}).status_code==401
    assert c.post("/discover/live/refresh",auth=auth,data={"token":"wrong"}).status_code==403
    assert "policy" in c.post("/discover/live/refresh",auth=auth,data={"token":main.TOKEN}).text.lower()
