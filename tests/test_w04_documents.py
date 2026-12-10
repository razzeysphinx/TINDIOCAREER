from app import main, intelligence as ai, workspace, assistant
from app.core import connect, add_job
from fastapi.testclient import TestClient
import pytest

def test_profile_snapshots_restore_and_clear(tmp_path):
    with connect(tmp_path/"profile.sqlite3") as db:
        with pytest.raises(ValueError): ai.save_snapshot(db,"Empty")
        ai.save_profile(db,ai.profile_data("python,sql","Analyst","3",target_roles="Data analyst",minimum_salary="0",currency="PHP"))
        ident=ai.save_snapshot(db,"Analytics")
        ai.save_profile(db,ai.profile_data("excel","Assistant","1"))
        ai.restore_snapshot(db,ident)
        p=ai.read_profile(db)
        assert p["skills"]==["python","sql"] and p["years"]==3 and p["minimum_salary"]==0
        assert p["target_roles"]==["data analyst"]
        ai.clear_profile(db)
        assert ai.profile_snapshots(db)==[] and ai.read_profile(db)["skills"]==[]

def test_snapshot_routes_and_confirmation(tmp_path,monkeypatch):
    monkeypatch.setattr(main,"DB",str(tmp_path/"routes.sqlite3"))
    c=TestClient(main.app); t=main.TOKEN
    c.post("/profile/confirm",data={"token":t,"skills":"sql","roles":"Analyst"})
    c.post("/profile/versions/save",data={"token":t,"name":"<Synthetic>"})
    assert "&lt;Synthetic&gt;" in c.get("/profile/versions/1").text
    assert c.post("/profile/versions/restore",data={"token":t,"snapshot_id":1}).status_code==400
    assert c.post("/profile/versions/delete",data={"token":"bad","snapshot_id":1,"confirm":"yes"}).status_code==403
    c.post("/profile/confirm",data={"token":t,"skills":"python"})
    c.post("/profile/versions/restore",data={"token":t,"snapshot_id":1,"confirm":"yes"})
    assert "sql" in c.get("/profile/advanced").text
    c.post("/profile/versions/delete",data={"token":t,"snapshot_id":1,"confirm":"yes"})
    assert c.get("/profile/versions/1").status_code==404

def test_text_attachment_edit_delete_and_cascade(tmp_path,monkeypatch):
    monkeypatch.setattr(main,"DB",str(tmp_path/"docs.sqlite3"))
    c=TestClient(main.app); t=main.TOKEN
    c.post("/jobs",data={"token":t,"title":"Synthetic job","company":"Example","url":"https://example.test/job"})
    assert "Add a text document" in c.get("/assistant/attach?application_id=1").text
    c.post("/assistant/save",data={"token":t,"application_id":1,"kind":"user-document","title":"Interview notes","content":"Synthetic only"})
    assert "Interview notes" in c.get("/applications/1").text
    assert c.get("/assistant/drafts/1").status_code==200
    c.post("/assistant/drafts/update",data={"token":t,"draft_id":1,"title":"Revised","content":"<script>synthetic</script>"})
    assert "&lt;script&gt;" in c.get("/assistant/drafts/1").text
    assert c.get("/assistant/download/1").text=="<script>synthetic</script>"
    assert c.post("/assistant/drafts/delete",data={"token":t,"draft_id":1}).status_code==400
    c.post("/assistant/drafts/delete",data={"token":t,"draft_id":1,"confirm":"yes"})
    assert c.get("/assistant/download/1").status_code==404
    c.post("/assistant/save",data={"token":t,"application_id":1,"kind":"user-document","title":"Another","content":"Synthetic"})
    c.post("/saved/remove",data={"token":t,"saved_id":1,"confirm":"yes"})
    with connect(main.DB) as db: assert workspace.drafts(db)==[]

def test_interview_preparation_is_not_employer_prediction():
    p=ai.profile_data("sql","Analyst","3")
    text=assistant.generate(p,title="Analyst",company="Example",achievement="Built a report")["interview-prep"]
    assert "SQL" in text and "Built a report" in text and "not predictions" in text
    assert "actual outcome" in text
