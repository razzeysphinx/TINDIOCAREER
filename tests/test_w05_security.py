import base64
from app import main
from app.security import MAX_BODY, LocalSecurity
from app.parser import parse_document
from fastapi.testclient import TestClient
import pytest

@pytest.fixture
def client(tmp_path,monkeypatch):
    monkeypatch.setattr(main,"DB",str(tmp_path/"db.sqlite3"))
    monkeypatch.setenv("CAREER_MODE","development")
    return TestClient(main.app)

def test_origin_and_host_guards(client):
    assert client.get("/",headers={"Host":"evil.example"}).status_code==400
    assert client.get("/",headers={"Sec-Fetch-Site":"cross-site"}).status_code==403
    assert client.post("/profile",data={"token":main.TOKEN,"skills":"sql"},headers={"Origin":"http://evil.example"}).status_code==403
    assert client.post("/profile",data={"token":main.TOKEN,"skills":"sql"},headers={"Origin":"null"}).status_code==403
    assert client.get("/").headers["referrer-policy"]=="same-origin"
    assert client.post("/profile",data={"token":main.TOKEN,"skills":"sql"},headers={"Origin":"http://testserver"}).status_code==200

def test_request_bound_and_security_headers(client):
    assert client.post("/profile",content=b"x"*(MAX_BODY+1)).status_code==413
    # No Content-Length (streaming content).
    assert client.post("/profile",content=iter([b"x"*MAX_BODY,b"y"])).status_code==413
    response=client.get("/not-found")
    assert response.headers["cache-control"]=="no-store"
    assert response.headers["x-frame-options"]=="DENY"
    assert response.headers["x-content-type-options"]=="nosniff"

def test_protected_mode(client,monkeypatch):
    monkeypatch.setenv("CAREER_MODE","protected-local")
    monkeypatch.delenv("CAREER_LOCAL_PASSWORD",raising=False)
    assert client.get("/").status_code==503
    password="synthetic-long-owner-password"
    monkeypatch.setenv("CAREER_LOCAL_PASSWORD",password)
    assert client.get("/").status_code==401
    assert client.get("/export.csv").status_code==401
    assert client.get("/",auth=("owner",password)).status_code==200
    assert client.post("/profile",auth=("owner",password),data={"token":"bad","skills":"sql"}).status_code==403
    monkeypatch.setenv("CAREER_MODE","production")
    assert client.get("/",auth=("owner",password)).status_code==503

def test_parser_subprocess():
    assert parse_document("cv.txt",b"Python and SQL")=="Python and SQL"
    for name,data in [("cv.exe",b"test"),("cv.pdf",b"bad"),("cv.docx",b"bad"),("cv.txt",b"")]:
        with pytest.raises(ValueError): parse_document(name,data)


def test_remote_peer_rejected_even_with_local_host(client):
    from starlette.applications import Starlette
    from starlette.responses import PlainTextResponse
    from starlette.routing import Route
    app=Starlette(routes=[Route("/",lambda request: PlainTextResponse("ok"))])
    wrapped=LocalSecurity(app)
    assert TestClient(wrapped,client=("203.0.113.8",12345)).get("/",headers={"Host":"localhost"}).status_code==403

def test_authentication_failure_limit(monkeypatch):
    from starlette.applications import Starlette
    from starlette.responses import PlainTextResponse
    from starlette.routing import Route
    app=Starlette(routes=[Route("/",lambda request: PlainTextResponse("ok"))])
    monkeypatch.setenv("CAREER_MODE","protected-local")
    monkeypatch.setenv("CAREER_LOCAL_PASSWORD","synthetic-long-owner-password")
    c=TestClient(LocalSecurity(app))
    for _ in range(8): assert c.get("/",auth=("owner","incorrect")).status_code==401
    r=c.get("/",auth=("owner","synthetic-long-owner-password"))
    assert r.status_code==429 and "retry-after" in r.headers
