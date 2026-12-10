import io
import pytest
from app import intelligence as ai, main, live, discovery as d
from app.core import connect, extract_text
from docx import Document
from pypdf import PdfWriter
from pypdf.generic import DictionaryObject, NameObject, DecodedStreamObject
from fastapi.testclient import TestClient

def test_profile_draft_negation_and_claims():
    draft=ai.extract_profile("Software engineer\nPython; React; no JavaScript\n3 years of professional experience\nEducation\nCertification pending")
    assert draft["skills"]==["python","react"]
    assert draft["roles"]==["software engineer"] and draft["years"]==3
    assert draft["review_education"] and draft["review_certification"]
    assert ai.extract_profile("2 years experience\n5 years experience")["years"] is None
    assert ai.extract_profile("Seeking software engineer")["roles"]==[]

def test_docx_table_extraction():
    doc=Document(); doc.add_paragraph("Data analyst")
    table=doc.add_table(rows=1,cols=1); table.cell(0,0).text="SQL and Power BI"
    file=io.BytesIO(); doc.save(file)
    assert ai.extract_profile(extract_text("resume.docx",file.getvalue()))["skills"]==["power bi","sql"]

def test_pdf_text_extraction():
    writer=PdfWriter(); page=writer.add_blank_page(width=612,height=792)
    font=DictionaryObject({NameObject("/Type"):NameObject("/Font"),NameObject("/Subtype"):NameObject("/Type1"),NameObject("/BaseFont"):NameObject("/Helvetica")})
    page[NameObject("/Resources")]=DictionaryObject({NameObject("/Font"):DictionaryObject({NameObject("/F1"):writer._add_object(font)})})
    stream=DecodedStreamObject(); stream.set_data(b"BT /F1 12 Tf 72 720 Td (Python and SQL) Tj ET")
    page[NameObject("/Contents")]=writer._add_object(stream)
    file=io.BytesIO(); writer.write(file)
    assert ai.extract_profile(extract_text("resume.pdf",file.getvalue()))["skills"]==["python","sql"]

def test_profile_roundtrip_and_legacy_skills(tmp_path):
    db=connect(tmp_path/"db.sqlite3")
    p=ai.profile_data("JS, SQL","Data analyst","4",certifications="Example certificate",not_held="python",minimum_salary="50000",currency="PHP")
    ai.save_profile(db,p); stored=ai.read_profile(db)
    assert stored["skills"]==["javascript","sql"] and stored["version"]==1 and stored["years"]==4
    db.execute("UPDATE profile SET skills='python' WHERE id=1"); db.commit()
    assert ai.read_profile(db)["not_held"]==[] and ai.read_profile(db)["skills"]==["python"]
    ai.clear_profile(db); assert ai.read_profile(db)["skills"]==[] and ai.read_profile(db)["version"]==0
    db.close()

@pytest.mark.parametrize("kwargs",[{"years":"NaN"},{"years":"61"},{"skills":"JS","not_held":"JavaScript"},{"weights":[0,0,0]},{"minimum_salary":"50000","currency":"bad"}])
def test_invalid_profile(kwargs):
    with pytest.raises(ValueError): ai.profile_data(**kwargs)

def test_conflicts_override_score():
    p=ai.profile_data("python,api","Automation engineer","2",not_held="docker",excluded="senior",minimum_salary="100000",currency="PHP")
    j=ai.job_data("Senior automation engineer",required="python,api,docker",min_years="5",geo="conflict",salary_max=80000,currency="PHP",period="monthly",requirements_reviewed=True)
    m=ai.match(p,j)
    assert m["tier"]=="conflict" and len(m["conflicts"])==5
    assert m["required_unconfirmed"]==["docker"]

def test_unknown_not_failure_or_pass():
    p=ai.profile_data("python","Software engineer")
    j=ai.job_data("Backend engineer",required="python,sql",certifications="example license")
    m=ai.match(p,j)
    assert not m["conflicts"] and "sql" in m["required_unconfirmed"] and any("credentials" in x for x in m["unknown"])
    assert any("Full mandatory" in x for x in m["unknown"])
    assert "qualified" not in m["tier"]

def test_categories_not_requirements_and_no_profile():
    j=ai.from_listing({"title":"Automation engineer","categories":["Python"],"geo":"compatible"})
    assert j["required"]==[] and not j["requirements_reviewed"]
    assert ai.match(ai.profile_data(),j)["score"] is None

def test_transferability_and_preference():
    p=ai.profile_data("customer support, crm","Customer service representative",target_roles="Customer success manager")
    m=ai.match(p,ai.job_data("Customer success manager",categories="customer success"))
    assert "customer operations" in m["related_concepts"] and m["score"]>0
    assert ai.career_options(p)
    j=ai.job_data("Customer success manager",geo="conflict")
    assert ai.match(p,j)["tier"]=="conflict"

def test_description_draft_and_preferred():
    draft=ai.description_draft("Required: Python, SQL\nPreferred: Docker\nNo JavaScript required\nExperience: 3 years")
    assert draft["required"]==["python","sql"] and draft["preferred"]==["docker"]
    assert "javascript" not in draft["mentioned"]

def test_ranking_conflicts_last():
    p=ai.profile_data("python,api","Automation engineer")
    jobs=[{"title":"Automation engineer","categories":["python","api"],"geo":"conflict","guid":"a"},{"title":"Integration engineer","categories":["api"],"geo":"compatible","guid":"b"}]
    assert ai.rank_listings(p,jobs)[0][0]["guid"]=="b"

def test_profile_ui_review_then_save(tmp_path,monkeypatch):
    path=tmp_path/"ui.sqlite3"; monkeypatch.setattr(main,"DB",str(path))
    c=TestClient(main.app); t=main.TOKEN
    assert c.get("/profile/advanced").status_code==200
    r=c.post("/profile/analyze",data={"token":t},files={"file":("cv.txt",b"Data analyst\nSQL and Excel\n4 years experience","text/plain")})
    assert "Review suggested skills" in r.text and "sql" in r.text
    db=connect(path); assert ai.read_profile(db)["skills"]==[]; db.close()
    assert c.post("/profile/confirm",data={"token":"wrong","skills":"sql"}).status_code==403
    c.post("/profile/confirm",data={"token":t,"skills":"sql,excel","roles":"Data analyst","years":"4"})
    assert "data analyst" in c.get("/profile/advanced").text
    result=c.post("/match/score",data={"token":t,"title":"Reporting analyst","required":"sql,python","min_years":"6","reviewed":"yes"})
    assert "Confirmed total experience below stated minimum" in result.text
    assert "python, sql</textarea>" in result.text and 'name="min_years" value="6.0"' in result.text
    assert c.post("/profile/clear",data={"token":t}).status_code==400
    c.post("/profile/clear",data={"token":t,"confirm":"yes"})
    db=connect(path); assert ai.read_profile(db)["skills"]==[]; db.close()

def test_live_list_relevance_no_auto_apply(tmp_path,monkeypatch):
    path=tmp_path/"live.sqlite3"; monkeypatch.setattr(main,"DB",str(path))
    db=connect(path); live.enable(db,accepted=True)
    item=d.demo_transport("/jobs/api/search",{"page":1})[2]["jobs"][0]
    ai.save_profile(db,ai.profile_data("python,automation","Automation engineer"))
    live.sync(db,request=lambda *_:(200,None,{"jobs":[item]})); db.close()
    page=TestClient(main.app).get("/discover/live").text
    assert "estimated relevance" in page and "Full mandatory requirements not reviewed" in page and "Apply manually" in page

def test_negation_does_not_bleed_across_lines():
    assert ai.detected_skills("No JavaScript\nPython;SQL")==["python","sql"]
