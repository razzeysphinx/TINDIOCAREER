from app import workspace, main, live, discovery as d
from app.core import connect, add_job
from fastapi.testclient import TestClient

def test_remove_persists_and_explicit_resave(tmp_path):
    with connect(tmp_path/"data.sqlite3") as db:
        add_job(db,"Analyst","Example","Remote","https://example.test/1","sql")
        app_id=workspace.save_manual(db,1)
        saved=workspace.get_application(db,app_id)
        workspace.remove_saved(db,saved["saved_id"])
        assert workspace.items(db)==[]
        assert db.execute("SELECT count(*) FROM jobs").fetchone()[0]==1
        workspace.save_manual(db,1)
        assert len(workspace.items(db))==1

def test_legacy_status_updates_same_record_and_preserves_notes(tmp_path,monkeypatch):
    monkeypatch.setattr(main,"DB",str(tmp_path/"route.sqlite3"))
    c=TestClient(main.app); token=main.TOKEN
    c.post("/jobs",data={"token":token,"title":"Analyst","company":"Example","url":"https://example.test/1","skills":"sql"})
    c.post("/applications/update",data={"token":token,"application_id":1,"status":"Interested","notes":"Private notes","recruiter_name":"Alex"})
    assert "actually submitted" in c.post("/status",data={"token":token,"id":1,"status":"Applied"}).text
    c.post("/status",data={"token":token,"id":1,"status":"Applied","confirm_applied":"yes"})
    with connect(main.DB) as db:
        item=workspace.get_application(db,1)
        assert item["status"]=="Applied" and item["notes"]=="Private notes" and item["recruiter_name"]=="Alex"
        assert db.execute("SELECT status FROM jobs WHERE id=1").fetchone()[0]=="Applied"
    assert "Applied" in c.get("/applications").text

def test_csv_formula_guard(tmp_path,monkeypatch):
    monkeypatch.setattr(main,"DB",str(tmp_path/"export.sqlite3"))
    c=TestClient(main.app); token=main.TOKEN
    c.post("/jobs",data={"token":token,"title":"=1+1","company":"Example","url":"https://example.test/1"})
    c.post("/applications/update",data={"token":token,"application_id":1,"status":"Saved","notes":"  @SUM(1,2)"})
    result=c.get("/export.csv")
    assert "'=1+1" in result.text and "'  @SUM(1,2)" in result.text

def test_removed_live_reference_is_not_recreated(tmp_path):
    with connect(tmp_path/"live.sqlite3") as db:
        live.setup_tracker(db)
        db.execute("INSERT INTO discovery_tracker(reference,label,created) VALUES(?,?,?)",("a"*64,"Own label",1))
        db.commit()
        item=workspace.items(db)[0]
        workspace.remove_saved(db,item["saved_id"])
        assert workspace.items(db)==[]
        assert db.execute("SELECT count(*) FROM discovery_tracker").fetchone()[0]==1
