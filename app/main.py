import os, secrets, html
from contextlib import closing
from fastapi import FastAPI, Request, Form, File, UploadFile, HTTPException
from fastapi.responses import HTMLResponse, RedirectResponse
from starlette.middleware.trustedhost import TrustedHostMiddleware
from .discovery_ui import discovery_html
from .live_ui import live_html
from . import intelligence as ai
from .intelligence_ui import profile_html, match_html
from . import live, discovery as discovery_engine
from .core import connect, extract_text, skills_in, split_skills, rank, add_job, STATUSES, MAX_BYTES

app=FastAPI(title='Tindio Career — local preview',docs_url=None,redoc_url=None,openapi_url=None)
app.add_middleware(TrustedHostMiddleware,allowed_hosts=['localhost','127.0.0.1','testserver'])
DB=os.getenv('CAREER_DB','career.local.sqlite3'); TOKEN=secrets.token_urlsafe(32)
E=lambda s:html.escape(str(s),quote=True)
def check(token):
    if not secrets.compare_digest(token,TOKEN): raise HTTPException(403,'Invalid form token')
def hidden(): return f'<input type="hidden" name="token" value="{TOKEN}">'
def page(content):
    return HTMLResponse('''<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Tindio Career</title><style>body{font:16px system-ui;color:#172e29;background:#f4f7f5;margin:0}main{max-width:1000px;margin:auto;padding:32px 20px}header{border-bottom:1px solid #ccd9d2;margin-bottom:26px}small{color:#51665e}section,article{background:white;border:1px solid #dbe5df;padding:20px;margin:14px 0;border-radius:10px}h1{font-size:36px;letter-spacing:-1px}h2{font-size:20px}label{display:block;margin:10px 0}input,select,textarea,button{font:inherit;padding:9px;border:1px solid #aabbb2;border-radius:5px;max-width:100%;box-sizing:border-box}input:not([type=hidden]),textarea{width:100%}button,.apply{background:#145944;color:white;padding:10px 16px;border:0;text-decoration:none;display:inline-block;border-radius:5px;cursor:pointer}a{color:#145944}.grid{display:grid;grid-template-columns:1fr 1fr;gap:16px}.score{font-weight:bold;color:#145944}@media(max-width:700px){.grid{grid-template-columns:1fr}}</style><main><header><small>LOCAL DEVELOPMENT PREVIEW · PRIVATE WORKSPACE</small><h1>Tindio Career</h1><p>Discover opportunities. Apply on your terms.</p></header>'''+content+'</main></html>',headers={'Content-Security-Policy':"default-src 'none'; style-src 'unsafe-inline'; form-action 'self'; base-uri 'none'; frame-ancestors 'none'",'Cache-Control':'no-store','Referrer-Policy':'no-referrer','X-Content-Type-Options':'nosniff'})
def error(exc): return page(f'<p>{E(exc)}</p><a href="/">Return to dashboard</a>')
def back(): return RedirectResponse('/',303)
@app.get('/',response_class=HTMLResponse)
def home(q:str=''):
    with closing(connect(DB)) as db:
        p=db.execute('SELECT skills FROM profile WHERE id=1').fetchone(); profile=split_skills(p['skills']) if p else []
        rows=db.execute('SELECT * FROM jobs ORDER BY id DESC').fetchall()
    jobs=[(j,rank(profile,split_skills(j['skills']))) for j in rows if q.lower() in (' '.join([j['title'],j['company'],j['location'],j['skills']])).lower()]
    jobs.sort(key=lambda pair:pair[1]['score'] if pair[1]['score'] is not None else -1,reverse=True)
    items=''
    for j,m in jobs:
        options=''.join(f'<option{" selected" if s==j["status"] else ""}>{E(s)}</option>' for s in STATUSES)
        score=f'{m["score"]}% skill overlap' if m['score'] is not None else 'No requirements entered'
        items+=f'<article><small>{E(j["company"])} · {E(j["location"] or "Location unknown")} · Manual import</small><h2>{E(j["title"])}</h2><p class="score">{score}</p><p>Matched: {E(", ".join(m["matched"]) or "None")}<br>Unconfirmed: {E(", ".join(m["gaps"]) or "None")}</p><a class="apply" href="{E(j["url"])}" target="_blank" rel="noopener noreferrer">Open original listing</a><form method="post" action="/status">{hidden()}<input type="hidden" name="id" value="{j["id"]}"><label>Application status <select name="status">{options}</select></label><button>Update status</button></form></article>'
    return page(f'<div class="grid"><section><h2>1. Your résumé</h2><form method="post" action="/resume" enctype="multipart/form-data">{hidden()}<label>PDF, DOCX or TXT (5 MB)<input type="file" name="file" accept=".pdf,.docx,.txt" required></label><button>Extract skills for review</button></form><form method="post" action="/profile">{hidden()}<label>Confirmed skills (comma-separated)<textarea name="skills">{E(", ".join(profile))}</textarea></label><button>Save profile</button></form><small>Only confirmed skills are saved. No external AI calls.</small></section><section><h2>2. Save an opportunity</h2><form method="post" action="/jobs">{hidden()}<label>Job title<input name="title" required maxlength="200"></label><label>Company<input name="company" required maxlength="200"></label><label>Location<input name="location" maxlength="200"></label><label>Original HTTPS link<input name="url" type="url" required></label><label>Required skills (comma-separated)<input name="skills"></label><button>Save job</button></form></section></div><p><a href="/discover">Discover jobs — synthetic preview</a> · <a href="/discover/live">Live discovery</a> · <a href="/profile/advanced">Professional profile & matching</a></p><h2>Your opportunities · {len(rows)}</h2><p><small>Skill overlap is not hiring probability or eligibility. Live source access requires local policy opt-in.</small></p><form method="get"><label>Search saved jobs<input name="q" value="{E(q)}"></label><button>Search</button></form>{items or "<section>No jobs to show. Add a listing you have permission to save.</section>"}')
@app.post('/resume')
async def resume(token:str=Form(...),file:UploadFile=File(...)):
    check(token)
    try: found=skills_in(extract_text(file.filename or '',await file.read(MAX_BYTES+1)))
    except Exception: return error('Unable to parse this file. Use a supported, valid text-based document within the size limits.')
    finally: await file.close()
    return page(f'<h2>Review suggested skills</h2><p>Check and edit the extracted terms before saving. No résumé file or text is retained by the application.</p><form method="post" action="/profile">{hidden()}<label>Skills<textarea name="skills">{E(", ".join(found))}</textarea></label><button>Confirm and save</button></form><p><a href="/">Cancel</a></p>')
@app.post('/profile')
def profile(token:str=Form(...),skills:str=Form('')):
    check(token)
    with closing(connect(DB)) as db: db.execute('INSERT INTO profile VALUES(1,?) ON CONFLICT(id) DO UPDATE SET skills=excluded.skills',(','.join(split_skills(skills)),)); db.commit()
    return back()
@app.post('/jobs')
def jobs(token:str=Form(...),title:str=Form(...),company:str=Form(...),url:str=Form(...),location:str=Form(''),skills:str=Form('')):
    check(token)
    try:
        with closing(connect(DB)) as db: add_job(db,title,company,location,url,skills)
    except ValueError as exc: return error(exc)
    return back()
@app.post('/status')
def status(token:str=Form(...),id:int=Form(...),status:str=Form(...)):
    check(token)
    if status not in STATUSES: raise HTTPException(400,'Invalid status')
    with closing(connect(DB)) as db: db.execute('UPDATE jobs SET status=? WHERE id=?',(status,id)); db.commit()
    return back()

@app.get('/discover',response_class=HTMLResponse)
def discover(compatible_only:bool=False):
    with closing(connect(DB)) as db:
        return page(discovery_html(db,E,compatible_only))

@app.get('/discover/live',response_class=HTMLResponse)
def discover_live(compatible_only:bool=False):
    with closing(connect(DB)) as db:
        return page(live_html(db,E,hidden,compatible_only))

@app.post('/discover/live/save')
def save_live(token:str=Form(...),guid:str=Form(...),label:str=Form(...)):
    check(token)
    try:
        with closing(connect(DB)) as db: live.save(db,guid,label)
    except (ValueError,discovery_engine.DiscoveryError) as exc: return error(exc)
    return RedirectResponse('/discover/live',303)

@app.post('/discover/live/status')
def update_live_status(token:str=Form(...),id:int=Form(...),status:str=Form(...),notes:str=Form('')):
    check(token)
    try:
        with closing(connect(DB)) as db: live.set_status(db,id,status,notes)
    except ValueError as exc: return error(exc)
    return RedirectResponse('/discover/live',303)

@app.get('/profile/advanced',response_class=HTMLResponse)
def advanced_profile():
    with closing(connect(DB)) as db:
        return page(profile_html(ai.read_profile(db),E,hidden))

@app.post('/profile/analyze')
async def analyze_profile(token:str=Form(...),file:UploadFile=File(...)):
    check(token)
    try:
        draft=ai.extract_profile(extract_text(file.filename or '',await file.read(MAX_BYTES+1)))
    except Exception:
        return error('Unable to parse this résumé. Use a supported text-based document.')
    finally:
        await file.close()
    with closing(connect(DB)) as db:
        return page(profile_html(ai.read_profile(db),E,hidden,draft))

@app.post('/profile/confirm')
def confirm_profile(token:str=Form(...),skills:str=Form(''),roles:str=Form(''),years:str=Form(''),
                    education:str=Form(''),certifications:str=Form(''),not_held:str=Form(''),
                    target_roles:str=Form(''),excluded:str=Form(''),minimum_salary:str=Form(''),currency:str=Form(''),
                    skill_weight:float=Form(55),concept_weight:float=Form(35),title_weight:float=Form(10)):
    check(token)
    try:
        p=ai.profile_data(skills,roles,years,education,certifications,not_held,target_roles,excluded,minimum_salary,currency,[skill_weight,concept_weight,title_weight])
        with closing(connect(DB)) as db: ai.save_profile(db,p)
    except ValueError as exc: return error(exc)
    return RedirectResponse('/profile/advanced',303)

@app.post('/profile/clear')
def delete_profile(token:str=Form(...),confirm:str=Form('')):
    check(token)
    if confirm!='yes': raise HTTPException(400,'Explicit confirmation required')
    with closing(connect(DB)) as db: ai.clear_profile(db)
    return RedirectResponse('/profile/advanced',303)

@app.get('/match',response_class=HTMLResponse)
def match_view():
    return page(match_html(E,hidden))

@app.post('/match/draft')
def draft_match(token:str=Form(...),title:str=Form(''),description:str=Form('')):
    check(token)
    try:
        if len(title)>300: raise ValueError("Title too long")
        return page(match_html(E,hidden,ai.description_draft(description),title=title))
    except ValueError as exc: return error(exc)

@app.post('/match/score')
def score_match(token:str=Form(...),title:str=Form(...),required:str=Form(''),preferred:str=Form(''),
                min_years:str=Form(''),certifications:str=Form(''),geo:str=Form('unknown'),reviewed:str=Form('')):
    check(token)
    try:
        j=ai.job_data(title,required=required,preferred=preferred,min_years=min_years,certifications=certifications,geo=geo,requirements_reviewed=reviewed=='yes')
        with closing(connect(DB)) as db: result=ai.match(ai.read_profile(db),j)
        return page(match_html(E,hidden,result=result,title=title,confirmed=j))
    except ValueError as exc: return error(exc)
