from datetime import datetime,timezone,timedelta
import json
import pytest
from app import optional_ai,notification_delivery as n,workspace,core,intelligence
from app.integration_http import IntegrationError

def test_ai_consent_budget_and_minimal_payload(tmp_path,monkeypatch):
    db=core.connect(tmp_path/"ai.sqlite3")
    p=intelligence.profile_data(skills="python,sql",roles="Analyst")
    calls=[]
    def fake(url,**kw):
        calls.append((url,kw))
        return {"status":"completed","output":[{"type":"message","role":"assistant","content":[{"type":"output_text","text":"Reviewable synthetic draft"}]}],"usage":{"input_tokens":100,"output_tokens":20}}
    fields=dict(title="Analyst",company="Example",request=fake,consent=True,now=lambda:1800000000)
    monkeypatch.delenv("CAREER_ENABLE_OPENAI",raising=False)
    with pytest.raises(IntegrationError): optional_ai.generate(db,p,**fields)
    monkeypatch.setenv("CAREER_ENABLE_OPENAI","yes")
    monkeypatch.setenv("CAREER_OPENAI_API_KEY","synthetic-key")
    monkeypatch.setenv("CAREER_OPENAI_MODEL","synthetic-model")
    monkeypatch.setenv("CAREER_AI_DAILY_REQUESTS","1")
    with pytest.raises(IntegrationError): optional_ai.generate(db,p,**{**fields,"consent":False})
    assert calls==[]
    assert optional_ai.generate(db,p,**fields)=={"cover-letter":"Reviewable synthetic draft"}
    payload=json.loads(calls[0][1]["data"])
    assert payload["store"] is False and payload["max_output_tokens"]==800 and "tools" not in payload
    assert "python" in payload["input"].lower()
    assert db.execute("SELECT attempts,input_tokens,output_tokens FROM integration_ai_usage").fetchone()[:]==(1,100,20)
    with pytest.raises(IntegrationError,match="budget"): optional_ai.generate(db,p,**fields)
    assert len(calls)==1
    db.close()

def test_notification_opt_in_quiet_hours_and_dedup(tmp_path,monkeypatch):
    db=core.connect(tmp_path/"notify.sqlite3")
    core.add_job(db,"Private role","Private company","Remote","https://example.test/reminder","sql")
    ident=workspace.save_manual(db,1)
    workspace.update_application(db,ident,status="Interested",follow_up_date="2026-12-10",notes="Secret notes")
    sent=[]
    senders={"telegram":lambda text:sent.append(text)}
    monkeypatch.delenv("CAREER_ENABLE_NOTIFICATIONS",raising=False)
    now=datetime(2026,12,10,2,tzinfo=timezone.utc)
    assert n.tick(db,now=now,senders=senders)=={"outcome":"disabled"}
    monkeypatch.setenv("CAREER_ENABLE_NOTIFICATIONS","yes")
    monkeypatch.setenv("CAREER_NOTIFICATION_CHANNELS","telegram")
    assert n.tick(db,now=now,senders=senders)=={"outcome":"unsubscribed"}
    workspace.update_settings(db,**{**workspace.DEFAULT_SETTINGS,"reminders_enabled":True,"summary_frequency":"daily"})
    assert n.tick(db,now=now+timedelta(hours=15),senders=senders)=={"outcome":"quiet hours"}
    assert n.tick(db,now=now,senders=senders)=={"telegram":"sent"}
    assert "1 follow-up" in sent[0] and "Private" not in sent[0] and "Secret" not in sent[0]
    assert n.tick(db,now=now,senders=senders)=={"telegram":"already attempted"}
    assert len(sent)==1
    db.close()

def test_notification_uncertain_no_retry(tmp_path,monkeypatch):
    db=core.connect(tmp_path/"notify.sqlite3")
    core.add_job(db,"Role","Example","Remote","https://example.test/notify","")
    ident=workspace.save_manual(db,1)
    workspace.update_application(db,ident,status="Interested",follow_up_date="2026-12-10")
    workspace.update_settings(db,**{**workspace.DEFAULT_SETTINGS,"reminders_enabled":True,"summary_frequency":"weekly"})
    monkeypatch.setenv("CAREER_ENABLE_NOTIFICATIONS","yes")
    monkeypatch.setenv("CAREER_NOTIFICATION_CHANNELS","telegram")
    now=datetime(2026,12,10,2,tzinfo=timezone.utc)
    calls=[]
    def fail(text): calls.append(text); raise TimeoutError()
    assert n.tick(db,now=now,senders={"telegram":fail})=={"telegram":"uncertain"}
    assert n.tick(db,now=now+timedelta(days=1),senders={"telegram":fail})=={"telegram":"already attempted"}
    assert len(calls)==1
    db.close()
