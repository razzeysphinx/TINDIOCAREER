import subprocess,json,os
import pytest
from app import strict_parser as sp,source_transport as st
from app.discovery import Deferred

def test_configured_parser_scanner_gate(monkeypatch):
    calls=[]
    monkeypatch.setattr(sp,"sandbox_command",lambda program,**kw:["sandbox",*program])
    def infected(cmd,**kw):
        calls.append((cmd,kw))
        return subprocess.CompletedProcess(cmd,1)
    with pytest.raises(ValueError,match="scan rejected"): sp.parse_strict("cv.txt",b"synthetic",run=infected)
    assert len(calls)==1 and calls[0][1]["env"]=={}
    def clean(cmd,**kw):
        calls.append((cmd,kw))
        return subprocess.CompletedProcess(cmd,0,stdout=b"Python and SQL")
    assert sp.parse_strict("cv.txt",b"synthetic",run=clean)=="Python and SQL"
    assert calls[-1][1]["timeout"]==10 and calls[-1][1]["env"]=={}
    monkeypatch.setattr(sp,"sandbox_command",lambda *a,**kw: (_ for _ in ()).throw(ValueError("sandbox unavailable")))
    with pytest.raises(ValueError,match="sandbox unavailable"): sp.parse_strict("cv.txt",b"synthetic",run=clean)

def test_bounded_source_transport_secret_and_deadline(monkeypatch):
    monkeypatch.setenv("CAREER_APP_DSN","synthetic-private-db")
    monkeypatch.setenv("HIMALAYAS_API_KEY","synthetic-key")
    def fake(cmd,**kw):
        assert "synthetic-key" not in str(cmd) and "CAREER_APP_DSN" not in kw["env"]
        assert kw["timeout"]==20 and kw["env"]["HIMALAYAS_API_KEY"]=="synthetic-key"
        assert json.loads(kw["input"])=={"path":"/jobs/api/search","params":{"country":"PH"}}
        return subprocess.CompletedProcess(cmd,0,stdout=b'[200,null,{"jobs":[]}]')
    assert st.bounded("/jobs/api/search",{"country":"PH"},run=fake)==(200,None,{"jobs":[]})
    def timeout(*a,**kw): raise subprocess.TimeoutExpired("test",20)
    with pytest.raises(Deferred): st.bounded("/jobs/api/search",{},run=timeout)


def test_internal_sql_identifier_and_manual_url_guards(tmp_path):
    from app import discovery as d,core
    db=core.connect(tmp_path/"audit.sqlite3")
    try:
        d.setup(db)
        with pytest.raises(ValueError,match="state fields"):
            d._update(db,**{"health='changed' WHERE 1=1 --": "x"})
        assert core.canonical_url("https://EXAMPLE.test/job?ref=exact#part")=="https://example.test/job?ref=exact"
        for bad in ("https://example.test\\@other.test/job","https://example.test/\x00job","https://example.test:65536/job","https://example.test:0/job","https://@example.test/job"):
            with pytest.raises(ValueError): core.canonical_url(bad)
    finally: db.close()
