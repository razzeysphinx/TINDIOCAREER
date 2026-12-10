import os, secrets, html, csv, io, re, asyncio
from contextlib import closing
from urllib.parse import urlencode
from fastapi import FastAPI, Form, File, UploadFile, HTTPException
from fastapi.responses import HTMLResponse, RedirectResponse, PlainTextResponse, Response
from starlette.middleware.trustedhost import TrustedHostMiddleware
from .core import connect, extract_text, skills_in, split_skills, rank, add_job, canonical_url, STATUSES, MAX_BYTES
from .discovery_ui import discovery_html
from .live_ui import live_html
from .intelligence_ui import profile_html, match_html, versions_html
from .workspace_ui import dashboard_html, saved_html, applications_html, application_detail_html, compare_html, settings_html, notifications_html, assistant_html, manual_detail_html, draft_editor_html, attachment_html
from .shell import render_page
from .security import LocalSecurity
from .parser import parse_document
from . import intelligence as ai, live, discovery as discovery_engine, workspace, assistant, personal_sync, optional_ai

app=FastAPI(title="Tindio Career — local preview",docs_url=None,redoc_url=None,openapi_url=None)
app.add_middleware(TrustedHostMiddleware,allowed_hosts=["localhost","127.0.0.1","testserver"])
app.add_middleware(LocalSecurity)
DB=os.getenv("CAREER_DB","career.local.sqlite3")
TOKEN=secrets.token_urlsafe(32)
E=lambda value:html.escape(str(value),quote=True)

def check(token):
    if not secrets.compare_digest(token,TOKEN): raise HTTPException(403,"Invalid form token")

def hidden():
    return f'<input type="hidden" name="token" value="{TOKEN}">'

def page(content,active="dashboard",title="Tindio Career"):
    return render_page(content,active,title)

def error(exc,active="dashboard"):
    return page(f'<div class="notice warning">{E(exc)}</div><a class="pill-link" href="/">Return to dashboard</a>',active)

def back():
    return RedirectResponse("/",303)

def manual_jobs_section(db,profile):
    rows=db.execute("SELECT * FROM jobs ORDER BY id DESC").fetchall()
    cards=[]
    for row in rows:
        match=rank(profile.get("skills",[]),split_skills(row["skills"]))
        score=f'{match["score"]}% skill overlap' if match["score"] is not None else "No requirements entered"
        options="".join(f'<option{" selected" if status==row["status"] else ""}>{E(status)}</option>' for status in STATUSES)
        cards.append(f'<article class="job-card"><p class="eyebrow">MANUAL IMPORT · {E(row["company"])}</p><h2>{E(row["title"])}</h2><p class="score">{E(score)}</p><p>Matched: {E(", ".join(match["matched"]) or "None")} · Unconfirmed: {E(", ".join(match["gaps"]) or "None")}</p><div class="actions"><a class="pill-link" href="/jobs/{row["id"]}">Job details</a><a class="pill-link" href="{E(row["url"])}" target="_blank" rel="noopener noreferrer">Original listing</a></div><form method="post" action="/status">{hidden()}<input type="hidden" name="id" value="{row["id"]}"><label>Legacy status<select name="status">{options}</select></label><label class="inline-check"><input type="checkbox" name="confirm_applied" value="yes"> Confirm manual submission if moving to Applied or later</label><button class="small secondary">Update status</button></form></article>')
    if not cards: return ""
    return '<details class="panel"><summary><strong>Legacy manual imports</strong> <span class="muted">— original job records and compatibility status controls</span></summary>'+''.join(cards)+'</details>'

@app.get("/",response_class=HTMLResponse)
def home():
    with closing(connect(DB)) as db:
        stats=workspace.dashboard(db)
        profile=ai.read_profile(db)
        health=discovery_engine.health(db,"live")
        content=dashboard_html(stats,health,profile,E,hidden)+manual_jobs_section(db,profile)
        return page(content,"dashboard")

@app.post("/resume")
async def resume(token:str=Form(...),file:UploadFile=File(...)):
    check(token)
    try: found=skills_in(await asyncio.to_thread(parse_document,file.filename or "",await file.read(MAX_BYTES+1)))
    except Exception: return error("Unable to parse this file. Use a supported, valid text-based document within the size limits.","profile")
    finally: await file.close()
    return page(f'<h1>Review suggested skills</h1><p>Check and edit the extracted terms before saving. No résumé file or text is retained.</p><form method="post" action="/profile">{hidden()}<label>Confirmed skills<textarea name="skills">{E(", ".join(found))}</textarea></label><button>Confirm and save</button></form><a class="pill-link" href="/profile/advanced">Open full profile</a>',"profile")

@app.post("/profile")
def profile(token:str=Form(...),skills:str=Form("")):
    check(token)
    with closing(connect(DB)) as db:
        db.execute("INSERT INTO profile VALUES(1,?) ON CONFLICT(id) DO UPDATE SET skills=excluded.skills",(",".join(split_skills(skills)),))
        db.commit()
    return RedirectResponse("/profile/advanced",303)

@app.post("/jobs")
def jobs(token:str=Form(...),title:str=Form(...),company:str=Form(...),url:str=Form(...),location:str=Form(""),skills:str=Form("")):
    check(token)
    try:
        with closing(connect(DB)) as db:
            add_job(db,title,company,location,url,skills)
            job=db.execute("SELECT id FROM jobs WHERE url=?",(canonical_url(url),)).fetchone()
            workspace.save_manual(db,job["id"])
    except ValueError as exc: return error(exc)
    return RedirectResponse("/saved",303)

@app.get("/jobs/{job_id}",response_class=HTMLResponse)
def manual_job_detail(job_id:int):
    with closing(connect(DB)) as db:
        job=db.execute("SELECT * FROM jobs WHERE id=?",(job_id,)).fetchone()
        if not job: raise HTTPException(404,"Job not found")
        profile=ai.read_profile(db)
        matching=ai.match(profile,ai.job_data(job["title"],required=job["skills"],geo="unknown",requirements_reviewed=True)) if profile else None
        return page(manual_detail_html(job,matching,E,hidden),"discover")

@app.post("/status")
def status(token:str=Form(...),id:int=Form(...),status:str=Form(...),confirm_applied:str=Form("")):
    check(token)
    if status not in STATUSES: raise HTTPException(400,"Invalid status")
    try:
        with closing(connect(DB)) as db: workspace.update_legacy_status(db,"manual",id,status,confirm_applied=="yes")
    except ValueError as exc: return error(exc,"applications")
    return RedirectResponse("/saved",303)

@app.get("/discover",response_class=HTMLResponse)
def discover(compatible_only:bool=False):
    with closing(connect(DB)) as db:
        return page(discovery_html(db,E,compatible_only),"discover")

@app.get("/discover/live",response_class=HTMLResponse)
def discover_live(q:str="",geo:str="any",employment:str="",min_salary:str="",currency:str="PHP",sort:str="match",compatible_only:bool=False,use_preferences:bool=False):
    if len(q)>100 or geo not in ("any","compatible","conflict","unknown") or employment not in ("","Full Time","Part Time","Contract","Freelance","Temporary","Internship") or sort not in ("match","newest"):
        return error("One or more search filters are invalid.","discover")
    if min_salary:
        try: value=float(min_salary)
        except ValueError: return error("Enter a valid minimum monthly salary.","discover")
        if value<0 or value>1e12 or not value< float("inf"): return error("Enter a valid minimum monthly salary.","discover")
        if not re.fullmatch(r"[A-Za-z]{3}",currency): return error("Enter a three-letter currency code.","discover")
        currency=currency.upper()
    with closing(connect(DB)) as db:
        return page(live_html(db,E,hidden,compatible_only,q,geo,employment,min_salary,currency,sort,use_preferences),"discover")

@app.post("/discover/live/refresh")
def refresh_live(token:str=Form(...)):
    check(token)
    if os.getenv("CAREER_MODE")!="protected-local":
        raise HTTPException(403,"Use protected local mode for live refresh.")
    try:
        with closing(connect(DB)) as db: personal_sync.refresh(db)
    except (ValueError,discovery_engine.DiscoveryError) as exc: return error(exc,"discover")
    return RedirectResponse("/discover/live",303)

@app.post("/discover/live/save")
def save_live(token:str=Form(...),guid:str=Form(...),label:str=Form(...)):
    check(token)
    try:
        with closing(connect(DB)) as db:
            # Keep the W02 compatibility tracker while W04 adds a unified application record.
            live.save(db,guid,label)
            workspace.save_live(db,guid,label)
    except (ValueError,discovery_engine.DiscoveryError) as exc: return error(exc,"discover")
    return RedirectResponse("/saved",303)

@app.post("/discover/live/status")
def update_live_status(token:str=Form(...),id:int=Form(...),status:str=Form(...),notes:str=Form(""),confirm_applied:str=Form("")):
    check(token)
    try:
        with closing(connect(DB)) as db:
            live.setup_tracker(db)
            row=db.execute("SELECT reference FROM discovery_tracker WHERE id=?",(id,)).fetchone()
            if not row: raise ValueError("Saved label not found.")
            workspace.update_legacy_status(db,"himalayas",row["reference"],status,confirm_applied=="yes",notes)
    except ValueError as exc: return error(exc,"applications")
    return RedirectResponse("/applications",303)

@app.post("/searches/save")
def save_search(token:str=Form(...),name:str=Form(...),query:str=Form(""),geo:str=Form("any"),employment:str=Form(""),min_salary:str=Form(""),currency:str=Form("PHP"),compatible_only:str=Form(""),use_preferences:str=Form(""),sort_order:str=Form("match")):
    check(token)
    try:
        with closing(connect(DB)) as db:
            workspace.save_search(db,name=name,query=query,geo=geo,employment=employment,min_salary=min_salary,currency=currency.upper(),compatible_only=compatible_only in ("yes","true","1"),use_preferences=use_preferences in ("yes","true","1"),sort_order=sort_order)
    except ValueError as exc: return error(exc,"discover")
    return RedirectResponse("/discover/live",303)

@app.post("/searches/remove")
def delete_search(token:str=Form(...),search_id:int=Form(...)):
    check(token)
    with closing(connect(DB)) as db: workspace.remove_search(db,search_id)
    return RedirectResponse("/discover/live",303)

@app.get("/profile/advanced",response_class=HTMLResponse)
def advanced_profile():
    with closing(connect(DB)) as db:
        return page(profile_html(ai.read_profile(db),E,hidden),"profile")

@app.post("/profile/analyze")
async def analyze_profile(token:str=Form(...),file:UploadFile=File(...)):
    check(token)
    try: draft=ai.extract_profile(await asyncio.to_thread(parse_document,file.filename or "",await file.read(MAX_BYTES+1)))
    except Exception: return error("Unable to parse this résumé. Use a supported text-based document.","profile")
    finally: await file.close()
    with closing(connect(DB)) as db:
        return page(profile_html(ai.read_profile(db),E,hidden,draft),"profile")

@app.post("/profile/confirm")
def confirm_profile(token:str=Form(...),skills:str=Form(""),roles:str=Form(""),years:str=Form(""),education:str=Form(""),certifications:str=Form(""),not_held:str=Form(""),target_roles:str=Form(""),excluded:str=Form(""),minimum_salary:str=Form(""),currency:str=Form(""),skill_weight:float=Form(55),concept_weight:float=Form(35),title_weight:float=Form(10)):
    check(token)
    try:
        p=ai.profile_data(skills,roles,years,education,certifications,not_held,target_roles,excluded,minimum_salary,currency,[skill_weight,concept_weight,title_weight])
        with closing(connect(DB)) as db: ai.save_profile(db,p)
    except ValueError as exc: return error(exc,"profile")
    return RedirectResponse("/profile/advanced",303)

@app.post("/profile/clear")
def delete_profile(token:str=Form(...),confirm:str=Form("")):
    check(token)
    if confirm!="yes": raise HTTPException(400,"Explicit confirmation required")
    with closing(connect(DB)) as db: ai.clear_profile(db)
    return RedirectResponse("/profile/advanced",303)

@app.get("/profile/versions",response_class=HTMLResponse)
def profile_versions():
    with closing(connect(DB)) as db:
        return page(versions_html(ai.profile_snapshots(db),E,hidden),"profile")

@app.get("/profile/versions/{snapshot_id}",response_class=HTMLResponse)
def profile_version(snapshot_id:int):
    try:
        with closing(connect(DB)) as db:
            return page(versions_html(ai.profile_snapshots(db),E,hidden,ai.get_snapshot(db,snapshot_id)),"profile")
    except ValueError as exc: raise HTTPException(404,str(exc))

@app.post("/profile/versions/save")
def save_profile_version(token:str=Form(...),name:str=Form(...)):
    check(token)
    try:
        with closing(connect(DB)) as db: ai.save_snapshot(db,name)
    except ValueError as exc: return error(exc,"profile")
    return RedirectResponse("/profile/versions",303)

@app.post("/profile/versions/restore")
def restore_profile_version(token:str=Form(...),snapshot_id:int=Form(...),confirm:str=Form("")):
    check(token)
    if confirm!="yes": raise HTTPException(400,"Explicit confirmation required")
    try:
        with closing(connect(DB)) as db: ai.restore_snapshot(db,snapshot_id)
    except ValueError as exc: return error(exc,"profile")
    return RedirectResponse("/profile/advanced",303)

@app.post("/profile/versions/delete")
def delete_profile_version(token:str=Form(...),snapshot_id:int=Form(...),confirm:str=Form("")):
    check(token)
    if confirm!="yes": raise HTTPException(400,"Explicit confirmation required")
    try:
        with closing(connect(DB)) as db: ai.delete_snapshot(db,snapshot_id)
    except ValueError as exc: return error(exc,"profile")
    return RedirectResponse("/profile/versions",303)

@app.get("/match",response_class=HTMLResponse)
def match_view():
    return page(match_html(E,hidden),"assistant")

@app.post("/match/draft")
def draft_match(token:str=Form(...),title:str=Form(""),description:str=Form("")):
    check(token)
    try:
        if len(title)>300: raise ValueError("Title too long")
        return page(match_html(E,hidden,ai.description_draft(description),title=title),"assistant")
    except ValueError as exc: return error(exc,"assistant")

@app.post("/match/score")
def score_match(token:str=Form(...),title:str=Form(...),required:str=Form(""),preferred:str=Form(""),min_years:str=Form(""),certifications:str=Form(""),geo:str=Form("unknown"),reviewed:str=Form("")):
    check(token)
    try:
        job=ai.job_data(title,required=required,preferred=preferred,min_years=min_years,certifications=certifications,geo=geo,requirements_reviewed=reviewed=="yes")
        with closing(connect(DB)) as db: result=ai.match(ai.read_profile(db),job)
        return page(match_html(E,hidden,result=result,title=title,confirmed=job),"assistant")
    except ValueError as exc: return error(exc,"assistant")

@app.get("/saved",response_class=HTMLResponse)
def saved():
    with closing(connect(DB)) as db:
        return page(saved_html(workspace.items(db,include_archived=False),E,hidden),"saved")

@app.post("/saved/manual")
def save_manual(token:str=Form(...),job_id:int=Form(...)):
    check(token)
    try:
        with closing(connect(DB)) as db: workspace.save_manual(db,job_id)
    except ValueError as exc: return error(exc,"saved")
    return RedirectResponse("/saved",303)

@app.post("/saved/remove")
def remove_saved(token:str=Form(...),saved_id:int=Form(...),confirm:str=Form("")):
    check(token)
    if confirm!="yes": raise HTTPException(400,"Confirm removal first")
    with closing(connect(DB)) as db: workspace.remove_saved(db,saved_id)
    return RedirectResponse("/saved",303)

@app.post("/compare")
def compare_post(token:str=Form(...),ids:list[int]=Form([])):
    check(token)
    ids=list(dict.fromkeys(ids))
    if not 2<=len(ids)<=3: return error("Select two or three saved opportunities to compare.","saved")
    return RedirectResponse("/compare?"+urlencode({"ids":",".join(map(str,ids))}),303)

@app.get("/compare",response_class=HTMLResponse)
def compare_view(ids:str=""):
    try: selected=list(dict.fromkeys(int(x) for x in ids.split(",") if x))
    except ValueError: raise HTTPException(400,"Invalid comparison selection")
    if not 2<=len(selected)<=3: return error("Select two or three saved opportunities from the Saved page.","saved")
    with closing(connect(DB)) as db:
        all_items=workspace.items(db)
        choices=[x for x in all_items if x["saved_id"] in selected]
        if len(choices)!=len(selected): return error("One or more selected opportunities are no longer saved.","saved")
        choices.sort(key=lambda x:selected.index(x["saved_id"]))
        return page(compare_html(choices,E),"saved")

@app.get("/applications",response_class=HTMLResponse)
def applications(view:str="list",show_archived:bool=False):
    if view not in ("list","board"): view="list"
    with closing(connect(DB)) as db:
        return page(applications_html(workspace.items(db,include_archived=show_archived),E,view),"applications")

@app.get("/applications/{application_id}",response_class=HTMLResponse)
def application_detail(application_id:int):
    with closing(connect(DB)) as db:
        item=workspace.get_application(db,application_id)
        if not item: raise HTTPException(404,"Application record not found")
        return page(application_detail_html(item,workspace.history(db,application_id),workspace.drafts(db,application_id),E,hidden),"applications")

@app.post("/applications/update")
def update_application(token:str=Form(...),application_id:int=Form(...),status:str=Form(...),confirm_applied:str=Form(""),applied_date:str=Form(""),follow_up_date:str=Form(""),recruiter_name:str=Form(""),recruiter_email:str=Form(""),offered_salary:str=Form(""),salary_currency:str=Form(""),notes:str=Form("")):
    check(token)
    try:
        with closing(connect(DB)) as db:
            workspace.update_application(db,application_id,status=status,confirm_applied=confirm_applied=="yes",applied_date=applied_date,follow_up_date=follow_up_date,recruiter_name=recruiter_name,recruiter_email=recruiter_email,offered_salary=offered_salary,salary_currency=salary_currency.upper(),notes=notes)
    except ValueError as exc: return error(exc,"applications")
    return RedirectResponse(f"/applications/{application_id}",303)

@app.get("/settings",response_class=HTMLResponse)
def settings():
    with closing(connect(DB)) as db:
        return page(settings_html(workspace.get_settings(db),E,hidden),"settings")

@app.post("/settings/update")
def update_settings(token:str=Form(...),country:str=Form("Philippines"),work_mode:str=Form("Remote"),employment_types:list[str]=Form([]),timezone:str=Form("Asia/Manila"),reminders_enabled:str=Form(""),summary_frequency:str=Form("off"),quiet_start:str=Form("21:00"),quiet_end:str=Form("08:00")):
    check(token)
    try:
        with closing(connect(DB)) as db:
            workspace.update_settings(db,country=country,work_mode=work_mode,employment_types=employment_types,timezone=timezone,reminders_enabled=reminders_enabled=="yes",summary_frequency=summary_frequency,quiet_start=quiet_start,quiet_end=quiet_end)
    except ValueError as exc: return error(exc,"settings")
    return RedirectResponse("/settings",303)

@app.get("/notifications",response_class=HTMLResponse)
def notifications():
    with closing(connect(DB)) as db:
        settings=workspace.get_settings(db)
        return page(notifications_html(workspace.due_reminders(db),settings,E),"notifications")

@app.get("/assistant",response_class=HTMLResponse)
def application_assistant(application_id:int|None=None):
    with closing(connect(DB)) as db:
        item=workspace.get_application(db,application_id) if application_id else None
        if application_id and not item: raise HTTPException(404,"Application record not found")
        return page(assistant_html(ai.read_profile(db),workspace.drafts(db,application_id),E,hidden,application=item),"assistant")

@app.post("/assistant/generate")
def generate_documents(token:str=Form(...),title:str=Form(...),company:str=Form(...),achievement:str=Form(""),motivation:str=Form(""),tone:str=Form("professional"),application_id:str=Form(""),engine:str=Form("local"),consent:str=Form(""),kind:str=Form("cover-letter")):
    check(token)
    try:
        with closing(connect(DB)) as db:
            item=workspace.get_application(db,int(application_id)) if application_id else None
            if application_id and not item: raise ValueError("Application record not found.")
            profile=ai.read_profile(db)
            if engine=="openai":
                if os.getenv("CAREER_MODE")!="protected-local" or item is not None:
                    raise ValueError("External drafting requires protected mode and manually entered job details; no saved provider content.")
                generated=optional_ai.generate(db,profile,title=title,company=company,achievement=achievement,motivation=motivation,tone=tone,kind=kind,consent=consent=="yes")
            elif engine=="local":
                generated=assistant.generate(profile,title=title,company=company,achievement=achievement,motivation=motivation,tone=tone)
            else: raise ValueError("Unknown writing engine.")
            return page(assistant_html(ai.read_profile(db),workspace.drafts(db,int(application_id) if application_id else None),E,hidden,generated,item),"assistant")
    except ValueError as exc: return error(exc,"assistant")

@app.post("/assistant/save")
def save_document(token:str=Form(...),kind:str=Form(...),title:str=Form(...),content:str=Form(...),application_id:str=Form("")):
    check(token)
    try:
        app_id=int(application_id) if application_id else None
        with closing(connect(DB)) as db: workspace.save_draft(db,application_id=app_id,kind=kind,title=title,content=content)
    except ValueError as exc: return error(exc,"assistant")
    target=f"/assistant?application_id={app_id}" if app_id else "/assistant"
    return RedirectResponse(target,303)

@app.get("/assistant/attach",response_class=HTMLResponse)
def attach_document(application_id:str=""):
    try:
        with closing(connect(DB)) as db:
            item=workspace.get_application(db,int(application_id)) if application_id else None
            if application_id and not item: raise HTTPException(404,"Application record not found")
            return page(attachment_html(item,E,hidden),"assistant")
    except ValueError: raise HTTPException(400,"Invalid application ID")

@app.get("/assistant/drafts/{draft_id}",response_class=HTMLResponse)
def edit_document(draft_id:int):
    with closing(connect(DB)) as db: row=workspace.get_draft(db,draft_id)
    if not row: raise HTTPException(404,"Draft not found")
    return page(draft_editor_html(row,E,hidden),"assistant")

@app.post("/assistant/drafts/update")
def update_document(token:str=Form(...),draft_id:int=Form(...),title:str=Form(...),content:str=Form(...)):
    check(token)
    try:
        with closing(connect(DB)) as db: workspace.update_draft(db,draft_id,title=title,content=content)
    except ValueError as exc: return error(exc,"assistant")
    return RedirectResponse(f"/assistant/drafts/{draft_id}",303)

@app.post("/assistant/drafts/delete")
def delete_document(token:str=Form(...),draft_id:int=Form(...),confirm:str=Form("")):
    check(token)
    if confirm!="yes": raise HTTPException(400,"Explicit confirmation required")
    try:
        with closing(connect(DB)) as db: workspace.delete_draft(db,draft_id)
    except ValueError as exc: return error(exc,"assistant")
    return RedirectResponse("/assistant",303)

@app.get("/assistant/download/{draft_id}")
def download_document(draft_id:int):
    with closing(connect(DB)) as db: draft=workspace.get_draft(db,draft_id)
    if not draft: raise HTTPException(404,"Draft not found")
    return PlainTextResponse(draft["content"],headers={"Content-Disposition":f'attachment; filename="tindio-career-draft-{draft_id}.txt"',"Cache-Control":"no-store"})

@app.get("/export.csv")
def export_workspace():
    with closing(connect(DB)) as db: rows=workspace.export_rows(db)
    def safe_cell(value):
        if isinstance(value,str) and (value.lstrip().startswith(("=","+","-","@")) or value.startswith(("\t","\r","\n"))):
            return "'"+value
        return value
    stream=io.StringIO(); writer=csv.writer(stream)
    writer.writerow(["source","user_label","status","applied_date","follow_up_date","recruiter_name","recruiter_email","offered_salary","salary_currency","private_notes"])
    for row in rows:
        # For provider listings, export only the user's own label and tracker fields.
        label=row["label"] if row["source"]=="himalayas" else row["title"]
        writer.writerow([safe_cell(x) for x in [row["source"],label,row["status"],row["applied_date"],row["follow_up_date"],row["recruiter_name"],row["recruiter_email"],row["offered_salary"],row["salary_currency"],row["notes"]]])
    return Response(stream.getvalue(),media_type="text/csv",headers={"Content-Disposition":'attachment; filename="tindio-career-workspace.csv"',"Cache-Control":"no-store"})
