import csv
import io
from datetime import date
import pytest
from fastapi.testclient import TestClient
from app import workspace, live, discovery as d, main, assistant, intelligence as ai
from app.core import connect, add_job

class Clock:
    t=1800000000
    def now(self): return self.t
    def sleep(self,n): self.t+=n

@pytest.fixture
def dbctx(tmp_path):
    db=connect(tmp_path/"workspace.sqlite3"); clock=Clock()
    try: yield db,clock
    finally: db.close()

def fixture_job(clock):
    return d.demo_transport("/jobs/api/search",{"page":1},now=clock.now)[2]["jobs"][0]

def test_migrate_manual_jobs_and_legacy_w02_tracker(dbctx):
    db,clock=dbctx
    add_job(db,"Legacy analyst","Example","Remote","https://example.test/job/1","sql")
    live.setup_tracker(db)
    db.execute("INSERT INTO discovery_tracker(reference,label,status,notes,created) VALUES(?,?,?,?,?)",("a"*64,"My saved remote role","Applied","User note",clock.now()))
    db.commit()
    workspace.setup(db)
    rows=db.execute("SELECT source,reference,label FROM saved_opportunities ORDER BY source").fetchall()
    assert {(x["source"],x["label"]) for x in rows}=={("manual","Legacy analyst — Example"),("himalayas","My saved remote role")}
    live_item=next(x for x in workspace.items(db) if x["source"]=="himalayas")
    assert live_item["title"]=="My saved remote role" and not live_item["available"]
    assert live_item["status"]=="Applied" and live_item["notes"]=="User note"
    assert "guid" not in [x[1] for x in db.execute("PRAGMA table_info(saved_opportunities)")]
    workspace.setup(db)
    assert db.execute("SELECT count(*) FROM saved_opportunities").fetchone()[0]==2
    assert db.execute("SELECT count(*) FROM applications").fetchone()[0]==2

def test_live_save_uses_hash_and_user_owned_label(dbctx):
    db,clock=dbctx
    live.enable(db,accepted=True,now=clock.now)
    job=fixture_job(clock)
    live.sync(db,request=lambda *_:(200,None,{"jobs":[job]}),now=clock.now,sleep=clock.sleep)
    app_id=workspace.save_live(db,job["guid"],"My own role label",now=clock.now)
    row=db.execute("SELECT s.*,a.status FROM saved_opportunities s JOIN applications a ON a.saved_id=s.id").fetchone()
    assert row["source"]=="himalayas" and row["reference"]==live.ref(job["guid"])
    assert len(row["reference"])==64 and row["label"]=="My own role label" and row["status"]=="Saved"
    item=workspace.get_application(db,app_id)
    assert item["available"] and item["title"]==job["title"] and item["apply_url"]==job["applicationLink"]

def test_application_requires_explicit_submission_and_records_history(dbctx):
    db,clock=dbctx
    add_job(db,"Analyst","Example","Remote","https://example.test/job/2","sql,excel")
    app_id=workspace.save_manual(db,1)
    with pytest.raises(ValueError,match="actually submitted"):
        workspace.update_application(db,app_id,status="Applied")
    item=workspace.update_application(db,app_id,status="Applied",confirm_applied=True,applied_date=date.today().isoformat(),follow_up_date=date.today().isoformat(),recruiter_name="Alex",recruiter_email="alex@example.com",offered_salary="80000",salary_currency="PHP",notes="Sent application")
    assert item["status"]=="Applied" and item["offered_salary"]==80000
    assert [x["new_status"] for x in workspace.history(db,app_id)]==["Applied","Saved"]
    assert workspace.update_application(db,app_id,status="Interview scheduled")["status"]=="Interview scheduled"

def test_application_validation_and_cascade(dbctx):
    db,_=dbctx
    add_job(db,"Designer","Studio","Remote","https://example.test/job/3","figma")
    app_id=workspace.save_manual(db,1)
    with pytest.raises(ValueError,match="valid recruiter email"):
        workspace.update_application(db,app_id,status="Saved",recruiter_email="not-an-email")
    with pytest.raises(ValueError,match="valid application date"):
        workspace.update_application(db,app_id,status="Saved",applied_date="yesterday")
    workspace.save_draft(db,application_id=app_id,kind="cover-letter",title="Cover",content="Draft")
    saved_id=db.execute("SELECT saved_id FROM applications WHERE id=?",(app_id,)).fetchone()["saved_id"]
    workspace.remove_saved(db,saved_id)
    assert db.execute("SELECT count(*) FROM applications").fetchone()[0]==0
    assert db.execute("SELECT count(*) FROM application_events").fetchone()[0]==0
    assert db.execute("SELECT count(*) FROM document_drafts").fetchone()[0]==0

def test_settings_searches_and_in_app_reminders(dbctx):
    db,_=dbctx
    add_job(db,"Support specialist","Example","Remote","https://example.test/job/4","customer service")
    app_id=workspace.save_manual(db,1)
    workspace.update_application(db,app_id,status="Applied",confirm_applied=True,follow_up_date=date.today().isoformat())
    workspace.update_settings(db,country="Philippines",work_mode="Remote",employment_types=["Full-time","Contract"],timezone="Asia/Manila",reminders_enabled=True,summary_frequency="weekly",quiet_start="21:00",quiet_end="08:00")
    assert len(workspace.due_reminders(db))==1
    assert workspace.dashboard(db)["applied"]==1
    assert workspace.get_settings(db)["summary_frequency"]=="weekly"
    sid=workspace.save_search(db,name="Remote support",query="support",geo="compatible",employment="Full Time",compatible_only=True,min_salary="50000",currency="PHP")
    row=workspace.searches(db)[0]
    assert row["id"]==sid and row["min_salary"]==50000 and row["compatible_only"]==1
    workspace.remove_search(db,sid)
    assert workspace.searches(db)==[]

def test_truthful_assistant_uses_only_confirmed_facts():
    profile=ai.profile_data("python,sql","Data analyst","4",certifications="Google Data Analytics")
    docs=assistant.generate(profile,title="Reporting Analyst",company="Example",achievement="Built a monthly report",motivation="I enjoy evidence-led work")
    cover=docs["cover-letter"]
    assert "Data Analyst" in cover and "Python" in cover and "4 years" in cover
    assert "Built a monthly report" in cover and "Google Data Analytics" not in cover
    empty=assistant.generate(ai.profile_data(),title="Assistant",company="Example")
    empty_text="\n".join(empty.values())
    assert "I have confirmed" not in empty_text and "certified" not in empty_text.lower()

def test_workspace_routes_and_responsive_shell(tmp_path,monkeypatch):
    path=tmp_path/"routes.sqlite3"; monkeypatch.setattr(main,"DB",str(path))
    c=TestClient(main.app); token=main.TOKEN
    home=c.get("/")
    assert home.status_code==200 and "Tindio Career" in home.text and 'aria-label="Main navigation"' in home.text
    assert "@media(max-width:760px)" in home.text and "Skip to content" in home.text
    c.post("/jobs",data={"token":token,"title":"Analyst","company":"Example","location":"Remote","url":"https://example.test/role","skills":"sql,excel"})
    c.post("/jobs",data={"token":token,"title":"Support Specialist","company":"Another Example","location":"Remote","url":"https://example.test/role-2","skills":"customer service"})
    saved=c.get("/saved")
    assert "Analyst" in saved.text and "Select to compare" in saved.text
    c.post("/saved/manual",data={"token":token,"job_id":"1"})
    c.post("/saved/manual",data={"token":token,"job_id":"2"})
    record=c.get("/applications/1")
    assert "Opening the employer's page does not change this application status" in record.text
    rejected=c.post("/applications/update",data={"token":token,"application_id":"1","status":"Applied"})
    assert "actually submitted" in rejected.text
    updated=c.post("/applications/update",data={"token":token,"application_id":"1","status":"Applied","confirm_applied":"yes","notes":"Applied manually"},follow_redirects=False)
    assert updated.status_code==303
    assert "Applied" in c.get("/applications?view=board").text
    compare=c.post("/compare",data={"token":token,"ids":["1","2"]},follow_redirects=False)
    assert compare.status_code==303
    assert "Compare opportunities" in c.get("/compare?ids=1%2C2").text
    assert c.get("/settings").status_code==200
    assert c.get("/notifications").status_code==200
    assert "user_label" in c.get("/export.csv").text

def test_assistant_routes_and_download(tmp_path,monkeypatch):
    path=tmp_path/"assistant.sqlite3"; monkeypatch.setattr(main,"DB",str(path))
    c=TestClient(main.app); token=main.TOKEN
    c.post("/profile/confirm",data={"token":token,"skills":"python,sql","roles":"Data analyst","years":"3"})
    r=c.post("/assistant/generate",data={"token":token,"title":"Analyst","company":"Example","achievement":"Built a dashboard","motivation":"I like data","tone":"professional"})
    assert r.status_code==200 and "Built a dashboard" in r.text
    r=c.post("/assistant/save",data={"token":token,"kind":"cover-letter","title":"My cover letter","content":"My editable draft"},follow_redirects=False)
    assert r.status_code==303
    r=c.get("/assistant/download/1")
    assert r.status_code==200 and r.text=="My editable draft"
    assert "attachment" in r.headers["content-disposition"]

def test_live_workspace_export_does_not_copy_provider_fields(tmp_path,monkeypatch):
    path=tmp_path/"export.sqlite3"; monkeypatch.setattr(main,"DB",str(path))
    db=connect(path); clock=Clock(); live.enable(db,accepted=True,now=clock.now)
    job=fixture_job(clock); job["title"]="Provider Secret Job Title"
    live.sync(db,request=lambda *_:(200,None,{"jobs":[job]}),now=clock.now,sleep=clock.sleep)
    workspace.save_live(db,job["guid"],"My private label",now=clock.now); db.close()
    response=TestClient(main.app).get("/export.csv")
    assert response.status_code==200 and "My private label" in response.text
    assert "Provider Secret Job Title" not in response.text and job["applicationLink"] not in response.text

def test_live_search_filters_and_saved_search_form(tmp_path,monkeypatch):
    path=tmp_path/"search.sqlite3"; monkeypatch.setattr(main,"DB",str(path))
    db=connect(path); clock=Clock(); live.enable(db,accepted=True,now=clock.now)
    job=fixture_job(clock)
    live.sync(db,request=lambda *_:(200,None,{"jobs":[job]}),now=clock.now,sleep=clock.sleep); db.close()
    c=TestClient(main.app); token=main.TOKEN
    page=c.get("/discover/live?q=Python&geo=compatible")
    assert page.status_code==200 and job["title"] in page.text
    assert c.get("/discover/live?geo=conflict").status_code==200
    saved=c.post("/searches/save",data={"token":token,"name":"Python PH","query":"Python","geo":"compatible","compatible_only":"yes"},follow_redirects=False)
    assert saved.status_code==303 and "Python PH" in c.get("/discover/live").text
