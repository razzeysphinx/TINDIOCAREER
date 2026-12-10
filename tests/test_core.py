import pytest
from app.core import *
from app import main
from fastapi.testclient import TestClient

def test_skills():
    assert skills_in('Python, React and PostgreSQL; no JavaScript')==['javascript','postgresql','python','react']
    assert rank(['python'],['python','sql'])=={'score':50,'matched':['python'],'gaps':['sql']}
    assert rank([],[])['score'] is None

def test_url():
    assert canonical_url('https://Example.com/jobs/1#info')=='https://example.com/jobs/1'
    for value in ['javascript:alert(1)','http://example.com','https://u:p@example.com']:
        with pytest.raises(ValueError): canonical_url(value)

def test_dedupe(tmp_path):
    db=connect(tmp_path/'test.sqlite3')
    for _ in range(2): add_job(db,'Engineer','Example','Remote','https://example.com/jobs/1','Python')
    assert db.execute('SELECT count(*) FROM jobs').fetchone()[0]==1
    db.close()

def test_text():
    assert extract_text('cv.txt',b'Python')=='Python'
    with pytest.raises(ValueError): extract_text('cv.exe',b'Python')

def test_flow(tmp_path,monkeypatch):
    monkeypatch.setattr(main,'DB',str(tmp_path/'test.sqlite3'))
    c=TestClient(main.app); t=main.TOKEN
    assert c.get('/').status_code==200
    assert c.post('/profile',data={'token':'wrong','skills':'python'}).status_code==403
    r=c.post('/resume',data={'token':t},files={'file':('cv.txt',b'Python and React','text/plain')}); assert 'Review suggested skills' in r.text
    c.post('/profile',data={'token':t,'skills':'Python'})
    c.post('/jobs',data={'token':t,'title':'<script>','company':'Example','url':'https://example.com/1','skills':'python,sql'})
    r=c.get('/'); assert '50% skill overlap' in r.text and '&lt;script&gt;' in r.text and '<script>' not in r.text
    assert 'Saved' in r.text
    assert 'actually submitted' in c.post('/status',data={'token':t,'id':1,'status':'Applied'}).text
    c.post('/status',data={'token':t,'id':1,'status':'Applied','confirm_applied':'yes'})
    assert '<option selected>Applied</option>' in c.get('/').text
