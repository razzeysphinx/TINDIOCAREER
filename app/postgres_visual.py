"""Server-rendered PostgreSQL workspace, only in synthetic HTTPS test harness."""
import html
import asyncio
from contextlib import closing,contextmanager
from urllib.parse import parse_qs
from uuid import UUID
from fastapi import Request,HTTPException
from fastapi.responses import RedirectResponse,PlainTextResponse
from starlette.concurrency import run_in_threadpool
from starlette.datastructures import UploadFile
from .parser import parse_document
from .core import MAX_BYTES
import psycopg
from .auth_preview import Denied
from .postgres_preview import tenant_transaction
from .shell import render_page,NAV
from .workspace import WORKSPACE_STATUSES,DEFAULT_SETTINGS
from . import intelligence as ai,assistant,postgres_discovery as pgd,postgres_live as pgl
from .postgres_workspace import validate_profile,clean_text,money
from . import authorized_import as imports,workspace_enhancements as enhancements,authorized_boards as boards,learned_match
import os
from urllib.parse import urlencode

E=lambda v:html.escape(str(v if v is not None else ""),quote=True)
NAV_UI=tuple((key,"/ui/"+key,label,icon) for key,_,label,icon in NAV)
PAGES={k for k,_,_,_ in NAV_UI}
KINDS=("cover-letter","recruiter-message","follow-up","interview-prep","user-document")
FIELDS=("skills","roles","years","education","certifications","not_held","target_roles","excluded","minimum_salary","currency")

def field(label,name,value="",typ="text"):
    return f'<label>{E(label)}<input name="{E(name)}" type="{typ}" value="{E(value)}"></label>'

def area(label,name,value=""):
    return f'<label>{E(label)}<textarea name="{E(name)}">{E(value)}</textarea></label>'

def select(label,name,options,value="",*,labels=None):
    labels=labels or {}
    opts="".join(f'<option value="{E(x)}"'+(" selected" if x==value else "")+f'>{E(labels.get(x,x))}</option>' for x in options)
    return f'<label>{E(label)}<select name="{E(name)}">{opts}</select></label>'

def check(label,name,checked=False):
    return f'<label class="inline-check"><input type="checkbox" name="{E(name)}" value="yes"'+(" checked" if checked else "")+f'> {E(label)}</label>'

def link(page,label,ident=None):
    suffix=f"?id={E(ident)}" if ident else ""
    return f'<a class="pill-link" href="/ui/{page}{suffix}">{E(label)}</a>'

def panel(title,content):
    return f'<section class="panel"><h2>{E(title)}</h2>{content}</section>'

def disclosure(title,content,*,opened=False,danger=False):
    return f'<details class="disclosure{" danger-zone" if danger else ""}"{" open" if opened else ""}><summary>{E(title)}</summary><div class="disclosure-body">{content}</div></details>'

def empty(message):
    return f'<div class="empty"><p>{E(message)}</p></div>'

def form(token,action,content,label,ident=None):
    hidden=f'<input type="hidden" name="csrf" value="{E(token)}"><input type="hidden" name="action" value="{E(action)}">'
    if ident: hidden+=f'<input type="hidden" name="id" value="{E(ident)}">'
    return f'<form method="post" action="/ui/action">{hidden}{content}<button type="submit">{E(label)}</button></form>'

def profile_of(r):
    p=r.read_profile()
    return validate_profile(p) if p is not None else ai.profile_data()

def application_cards(rows):
    return "".join(f'<article class="job-card"><h2>{E(x["title"])}</h2><p class="meta">{E(x["company"])}</p><span class="badge">{E(x["status"])}</span><div>{link("applications","Manage application",x["id"])}</div></article>' for x in rows) or empty("No saved opportunities yet. Discover a job or import an authorized record to get started.")

def match_view(p,title,skills,reviewed=False,semantic=False,**details):
    job=ai.job_data(title,required=skills,requirements_reviewed=reviewed,**details)
    result=learned_match.match(p,job) if semantic else ai.match(p,job)
    score="Insufficient evidence" if result["score"] is None else str(result["score"])+"% estimated relevance"
    method=f'<p>Experimental learned signal: {E(result.get("semantic_score"))}/100 · rule score: {E(result.get("rule_score"))}/100. Authored training corpus; not verified hiring likelihood.</p>' if semantic else ""
    return method+f'<p><strong>{E(score)}</strong> · {E(result["tier"])} · Evidence coverage: {E(result["coverage"])}%</p><p>Matched: {E(", ".join(result["matched"]) or "None")}</p><p>Known conflicts: {E("; ".join(result["conflicts"]) or "None recorded")}</p><p>Unknowns: {E("; ".join(result["unknown"]) or "None recorded")}</p>'

def profile_fields(p):
    fields=""
    for k in FIELDS:
        value=p[k]
        fields+=field(k.replace("_"," ").title(),k,", ".join(value) if isinstance(value,list) else value)
    for i,k in enumerate(("skill_weight","concept_weight","title_weight")):
        fields+=field(k.replace("_"," ").title(),k,p["weights"][i])
    return fields

def page_content(r,page,token,ident=None,q="",geo="any",employment="",minimum="",currency="PHP",sort="match",configured=False,source_enabled=False,view_mode="list",ranker="rules"):
    if page=="dashboard":
        d=r.dashboard()
        stats="".join(f'<div class="stat"><span class="label">{E(k.title())}</span><span class="value">{d[k]}</span></div>' for k in ("saved","applied","interviews","offers","reminders"))
        metrics=enhancements.analytics(r)
        maximum=max((n for _,n in metrics["status"]),default=1)
        counts="".join(f'<div class="metric-row"><span>{E(status)}</span><strong>{n}</strong></div><div class="metric-track" aria-hidden="true"><span style="width:{round(100*n/maximum)}%"></span></div>' for status,n in metrics["status"])
        activity="".join(f'<li>{E(day)}: {E(n)} status events</li>' for day,n in metrics["activity"])
        return f'<h1>Career workspace</h1><p class="page-intro">Confirm your profile, discover relevant roles and track the applications you submit.</p><div class="inline-actions">{link("discover","Discover jobs")}{link("profile","Update profile")}</div><div class="stats">{stats}</div><div class="split">'+panel("Recent opportunities",application_cards(d["recent"]))+"<div>"+panel("Application stages",counts or empty("No application activity yet."))+panel("Last 30 days · status activity","<ul>"+activity+"</ul>" if activity else empty("No recent status changes."))+"</div></div>"
    if page=="discover":
        rows=[x for x in r.list_manual_jobs() if not q or q.casefold() in (x["title"]+" "+x["company"]+" "+x["skills"]).casefold()]
        p=profile_of(r)
        provenance={str(row[0]):row[1] for row in r.conn.execute("SELECT manual_job_id,source FROM career.manual_import_provenance WHERE user_id=%s",(r.user_id,))}
        results="".join(panel(x["title"],f'<p>{E(x["company"])} · {E(x["location"])}</p>'+match_view(p,x["title"],x["skills"],semantic=ranker=="learned")+f'<a href="{E(x["url"])}" target="_blank" rel="noopener noreferrer">Original listing (manual import)</a><p>{"Removed from tracker" if x["removed"] else "Saved in workspace"} · {E(provenance.get(str(x["id"]),"manual"))} import; verify current availability.</p>'+disclosure("Manage imported record",form(token,"delete_import",check("Confirm permanent deletion of imported job and linked tracker records","confirm"),"Delete import",x["id"]),danger=True)) for x in rows)
        catalog=[] if configured else pgd.ranked(r,q,geo,employment,minimum or None,currency,sort,ranker=ranker)
        advanced='<div class="form-grid">'+select("Geography","geo",("any","compatible","conflict","unknown"),geo,labels={"any":"Any location","compatible":"Compatible with Philippines","conflict":"Known location conflict","unknown":"Unconfirmed eligibility"})+select("Employment","employment",("","Full Time","Part Time","Contractor","Temporary","Intern","Volunteer","Other"),employment,labels={"":"Any employment type"})+field("Minimum monthly salary","minimum",minimum)+field("Currency","currency",currency)+select("Sort","sort",("match","newest"),sort,labels={"match":"Best match","newest":"Newest first"})+select("Ranking method","ranker",("rules","learned"),ranker,labels={"rules":"Evidence-based (default)","learned":"Experimental hybrid"})+"</div>"
        active_filters=geo!="any" or bool(employment or minimum) or currency!="PHP" or sort!="match" or ranker!="rules"
        filters=f'<form method="get" action="/ui/discover" class="discovery-filters">{field("Keyword","q",q)}'+disclosure("Advanced filters",advanced,opened=active_filters)+'<div class="inline-actions"><button>Filter catalog</button><a href="/ui/discover">Reset filters</a></div><p class="meta">Geography, employment and salary constraints apply to Himalayas results. Employer snapshots and manual imports use keyword search only.</p></form>'
        if ranker=="learned": filters+='<p>Experimental learned ranking blends 20% local semantic similarity with the evidence score. Not independently validated. Required skills and eligibility still need review.</p>'
        fixture_cards=[]
        for j in catalog:
            m=j["match"]
            relevance="Insufficient evidence" if m["score"] is None else str(m["score"])+"% estimated relevance"
            fixture_cards.append(panel(j["title"],f'<p>{E(j["company"])} · {E(j["geo"])} · {E(j["employment"])}</p><p>{E(relevance)} — {E(m["tier"])}</p><p>Known conflicts: {E("; ".join(m["conflicts"]) or "None recorded")}</p><p>Unknowns: {E("; ".join(m["unknown"]) or "None recorded")}</p><p>Synthetic Himalayas-shaped fixture; no external Apply link.</p>'+form(token,"save_fixture",f'<input type="hidden" name="ref" value="{E(j["ref"])}">'+field("Your own tracking label","label"),"Save fixture")))
        fixture_section=panel("Synthetic catalog","".join(fixture_cards) or empty("No fresh matching fixtures."))
        live_cards=[]
        for j in ([] if configured and not source_enabled else pgl.ranked(r,q=q,geo=geo,employment=employment,minimum=minimum or None,currency=currency,sort=sort,ranker=ranker)):
            if configured and j["mode"]!="local-personal": continue
            m=j["match"]
            relevance="Insufficient evidence" if m["score"] is None else str(m["score"])+"% estimated relevance"
            source=(f'<p>Source: <a href="{E(j["source_url"])}" target="_blank" rel="noopener noreferrer">Himalayas</a></p><a href="{E(j["apply_url"])}" target="_blank" rel="noopener noreferrer">Apply manually (original link)</a>' if j["mode"]=="local-personal" else '<p>Synthetic detail-confirmation rehearsal. No external Apply link.</p>')
            live_cards.append(panel(j["title"],f'<p>{E(j["company"])} · {E(j["geo"])} · {E(j["employment"])}</p><p>{E(relevance)} · {E(m["tier"])}</p><p>Checked: {E(j["checked"])} UTC</p><p>Unknowns: {E("; ".join(m["unknown"]) or "None recorded")}</p><p>Known conflicts: {E("; ".join(m["conflicts"]) or "None recorded")}</p>'+source+form(token,"save_verified",f'<input type="hidden" name="ref" value="{E(j["ref"])}">'+field("Your own tracking label","label"),"Save verified opportunity")))
        fixture_section+=panel("Detail-verified source catalog","".join(live_cards) or "<p>No fresh detail-verified listings. Live source is disabled by default.</p>")
        if configured:
            fixture_section=panel("Source access",("".join(live_cards) or empty("No fresh authorized listings. Check again after the next permitted synchronization.")) if source_enabled else empty("Live catalog is disabled until source permissions and operational acceptance are verified."))
        board_section=""
        if not configured or (os.getenv("CAREER_ENABLE_AUTHORIZED_ATS")=="yes" and os.getenv("CAREER_INTEGRATION_OWNER")==str(r.user_id)):
            cards=[]
            for j in boards.visible(r):
                if q and q.casefold() not in (j["title"]+" "+j["company"]+" "+j["location"]).casefold(): continue
                cards.append(panel(j["title"],f'<p>{E(j["company"])} · {E(j["location"])} · {E(j["source"])} · snapshot checked {E(j["checked_at"])}. Confirm availability on the employer page.</p>'+match_view(p,j["title"],"",semantic=ranker=="learned")+f'<a href="{E(j["url"])}" target="_blank" rel="noopener noreferrer">Original employer listing</a>'+form(token,"save_board",f'<input type="hidden" name="source" value="{E(j["source"])}"><input type="hidden" name="ref" value="{E(j["ref"])}">',"Save permitted record")))
            board_section=panel("Employer-authorized board snapshots","".join(cards) or "<p>No fresh approved employer snapshots.</p>")
        batch=disclosure("Import permitted records",'<p>Paste user-created CSV or employer-authorized Greenhouse, Lever or Ashby JSON. No remote fetch. Import only records you have permission to retain; entries are historical tracking records, not verified open vacancies. CSV columns: title,company,url,location,skills (last two optional).</p>'+form(token,"batch_import",select("Format","format",imports.FORMATS,"csv")+field("Employer name (ATS formats)","company")+field("Board identifier (ATS formats)","board")+field("Permission record reference (not secret)","permission")+area("CSV or authorized JSON","raw")+check("I have permission to retain these records for my private use","confirm"),"Import records"))
        manual=disclosure("Add a job",form(token,"job",field("Job title","title")+field("Company","company")+field("Location","location")+field("Original HTTPS URL","url",typ="url")+field("Listed skills","skills"),"Save job"))
        review=disclosure("Check a job's requirements",form(token,"match",field("Job title","title")+area("Explicitly required skills","skills")+area("Preferred skills","preferred")+field("Minimum years of experience","min_years")+field("Required credentials","certifications")+select("Geographic eligibility","match_geo",("unknown","compatible","conflict"),"unknown")+field("Monthly salary maximum","salary_max")+field("Salary currency","salary_currency")+check("I reviewed the requirements","reviewed")+check("Compare experimental learned semantic match","semantic"),"Estimate relevance"))
        return '<h1>Discover jobs</h1><p class="page-intro">Review opportunities from authorized sources. Matching estimates relevance, not eligibility or hiring odds. Apply only on the original employer page.</p>'+panel("Search and filter",filters)+'<div class="discovery-tools">'+manual+batch+review+'</div>'+fixture_section+board_section+panel("Your imported jobs",results or empty("No matching imports. Add a job or import authorized records above."))

    if page=="saved":
        rows=r.items()
        options="".join(check(x["title"],"compare_"+str(x["id"])) for x in rows)
        return '<h1>Saved opportunities</h1>'+application_cards(rows)+disclosure("Compare two or three",form(token,"compare",options,"Compare selected"))
    if page=="applications":
        if not ident:
            rows=r.items(True)
            controls='<p><a class="pill-link" href="/ui/applications?view=list">List view</a> <a class="pill-link" href="/ui/applications?view=board">Grouped board</a></p>'
            if view_mode=="board":
                return '<h1>Application tracker</h1>'+controls+'<div class="stage-board">'+"".join(f'<section class="stage-lane"><h2>{E(status)} · {sum(x["status"]==status for x in rows)}</h2>'+application_cards([x for x in rows if x["status"]==status])+'</section>' for status in WORKSPACE_STATUSES if any(x["status"]==status for x in rows))+"</div>"+(empty("No applications yet.") if not rows else "")
            return '<h1>Application tracker</h1>'+controls+application_cards(rows)
        x=r.detail(ident)
        fields=select("Status","status",WORKSPACE_STATUSES,x["status"])
        for k in ("applied_date","follow_up_date","recruiter_name","recruiter_email","offered_salary","salary_currency"):
            fields+=field(k.replace("_"," ").title(),k,x[k], "date" if k.endswith("_date") else "text")
        fields+=area("Private notes","notes",x["notes"])+check("Confirm actual manual submission","confirm_applied")
        dates=enhancements.milestones(r,ident)
        fields+=field("Application deadline","deadline",dates.get("deadline",""),"date")+field("Interview date","interview",dates.get("interview",""),"date")
        events="".join(f'<p>{E(e["new_status"])} · {E(e["created_at"])} · {E(e["detail"])}</p>' for e in r.history(ident))
        if configured and not source_enabled and x["source"]=="himalayas": x={**x,"apply_url":None,"source_url":None}
        original=f'<a href="{E(x["apply_url"])}" target="_blank" rel="noopener noreferrer">Open original listing manually</a>' if x["apply_url"] else '<p>Provider listing unavailable.</p>'
        if x["source_url"]:
            original+=f'<p>Source: <a href="{E(x["source_url"])}" target="_blank" rel="noopener noreferrer">Himalayas</a> · Last checked: {E(x["source_checked"])} UTC. Verify availability on the original page.</p>'
        return f'<h1>{E(x["label"])}</h1>'+original+panel("Application details",form(token,"application",fields,"Save application details",ident))+panel("Status history",events)+disclosure("Remove opportunity",form(token,"delete_application",check("Confirm permanent removal of application and linked documents","confirm"),"Delete opportunity",ident),danger=True)
    if page=="profile":
        p=profile_of(r)
        fields=profile_fields(p)
        versions="".join(panel(x["name"],form(token,"restore",check("Confirm replace current profile","confirm"),"Restore version",x["id"])+form(token,"delete_snapshot",check("Confirm delete version","confirm"),"Delete version",x["id"])) for x in r.snapshots())
        upload=f'<form method="post" action="/ui/profile/upload" enctype="multipart/form-data"><input type="hidden" name="csrf" value="{E(token)}"><label>Résumé (PDF, DOCX or TXT, up to 5 MiB)<input type="file" name="file" accept=".pdf,.docx,.txt" required></label><button>Review résumé</button></form>'
        return '<h1>Professional profile</h1><p>Synthetic documents only. Review all suggestions before confirming. Original files are not retained.</p>'+panel("Upload résumé",upload)+panel("Confirmed profile",form(token,"profile",fields,"Confirm profile"))+panel("Save résumé version",form(token,"snapshot",field("Version name","name"),"Save version"))+versions+disclosure("Clear profile",form(token,"clear_profile",check("Confirm deletion of profile and versions","confirm"),"Clear profile"),danger=True)
    if page=="assistant":
        if ident:
            d=r.document(ident)
            return f'<h1>{E(d["title"])}</h1>'+panel("Edit document",form(token,"edit_document",field("Title","title",d["title"])+area("Content","content",d["content"]),"Save document",ident))+f'<p><a href="/ui/download/{E(ident)}">Download text</a></p>'+panel("Delete document",form(token,"delete_document",check("Confirm deletion","confirm"),"Delete document",ident))
        docs="".join(panel(x["title"],link("assistant","Edit document",x["id"])) for x in r.documents())
        from . import optional_ai,postgres_integrations
        external=""
        if configured and optional_ai.enabled() and postgres_integrations.owner_allowed(r.user_id):
            external=panel("Optional external AI",'<p>Provider charges may apply. Send only your own manually entered details and confirmed profile. Do not paste provider listings. Review every statement; no application is sent.</p>'+form(token,"generate_ai",field("Job title","title")+field("Company","company")+area("Your real achievement","achievement")+area("Your motivation","motivation")+select("Document type","kind",KINDS[:-1],"cover-letter")+check("I consent to sending this draft context to OpenAI","consent"),"Generate AI draft"))
        return '<h1>Application assistant</h1><p>Local templates are the default; no automated sending.</p>'+external+panel("Generate a draft",form(token,"generate",field("Job title","title")+field("Company","company")+area("Your real achievement","achievement")+area("Your motivation","motivation")+select("Document type","kind",KINDS[:-1],"cover-letter"),"Generate draft"))+panel("Save text document",form(token,"document",field("Title","title")+area("Content","content"),"Save text"))+docs
    if page=="notifications":
        rows=r.reminders()
        alerts=enhancements.alerts(r)
        cards="".join(panel(x["label"],f'<p>{E(x["kind"])} · {E(x["follow_up_date"])} · {E(x["status"])}</p>'+link("applications","Manage",x["id"])) for x in rows)
        found="".join(panel(x["label"],f'<p>{E(x["reason"])}</p>'+link("applications","Manage",x["application_id"])+form(token,"dismiss_alert",f'<input type="hidden" name="fingerprint" value="{E(x["fingerprint"])}">',"Dismiss")) for x in alerts)
        return '<h1>Reminders and matches</h1>'+panel("Upcoming milestones",cards or "<p>No reminders due. Enable reminders in Settings.</p>")+panel("Matches in your private imported jobs",found or "<p>No new matching alerts.</p>")
    if page=="settings":
        s=r.settings()
        fields=field("Country","country",s["country"])+select("Work mode","work_mode",("Remote","Hybrid","On-site","Any"),s["work_mode"])+field("Employment types, comma-separated","employment_types",", ".join(s["employment_types"]))+select("Time zone","timezone",("Asia/Manila","UTC","America/New_York","Europe/London","Asia/Singapore","Australia/Sydney"),s["timezone"])+check("Enable follow-up reminders","reminders_enabled",s["reminders_enabled"])+select("Summary preference (requires operator delivery configuration)","summary_frequency",("off","daily","weekly"),s["summary_frequency"])+field("Quiet start","quiet_start",s["quiet_start"],"time")+field("Quiet end","quiet_end",s["quiet_end"],"time")
        def replay(x):
            params={"q":x["query"],"geo":"compatible" if x["compatible_only"] else x["geo"],"employment":x["employment"],"minimum":str(x["min_salary"]) if x["min_salary"] is not None else "","currency":x["currency"],"sort":x["sort_order"]}
            return "/ui/discover?"+urlencode(params)
        searches="".join(panel(x["name"],f'<p>{E(x["query"])} · {E(x["sort_order"])}</p><a href="{E(replay(x))}">Run saved search</a>'+form(token,"delete_search","","Delete search",x["id"])) for x in r.searches())
        privacy='<section class="panel"><h2>Your data</h2><p><a href="/ui/export-workspace">Download your private workspace as JSON</a></p><p>Provider catalogs and authentication tokens are excluded.</p></section>'
        if configured: privacy+='<section class="panel"><h2>Delete your account</h2><p>This deletes the active account and private workspace. Reauthenticate first. Backup retention and external provider copies are separate.</p><form method="post" action="/auth/delete-account"><input type="hidden" name="csrf" value="'+E(token)+'"><label>Type DELETE MY ACCOUNT<input name="confirmation" required></label><button class="danger">Permanently delete account</button></form></section>'
        return '<h1>Workspace settings</h1>'+privacy+panel("Preferences",form(token,"settings",fields,"Save preferences"))+panel("Save search",form(token,"search",field("Search name","name")+field("Keyword","query")+select("Geography","geo",("any","compatible","conflict","unknown"),"any")+field("Minimum monthly salary","min_salary")+field("Currency","currency")+select("Sort","sort_order",("match","newest"),"match"),"Save search"))+searches
    raise HTTPException(404,"Page not found")

def mount_visual(app,auth_dsn,app_dsn,auth,current,*,configured=False,source_enabled=False):
    @contextmanager
    def repo(request,submitted=None):
        with closing(psycopg.connect(auth_dsn,autocommit=True)) as conn:
            service=auth(conn)
            session=current(request,service)
            csrf=request.cookies.get("__Host-tc-form")
            try:
                service.require_csrf(session,csrf)
                if submitted is not None: service.require_csrf(session,submitted)
            except Denied: raise HTTPException(403,"Form session invalid")
        try:
            with closing(psycopg.connect(app_dsn,autocommit=True)) as conn:
                with tenant_transaction(conn,session.user_id) as r: yield r,csrf
        except LookupError: raise HTTPException(404,"Record not found")
        except (ValueError,TypeError,psycopg.errors.CheckViolation,psycopg.errors.StringDataRightTruncation): raise HTTPException(400,"Invalid workspace input")

    def render(body,page,csrf=None):
        title=next((label for key,_,label,_ in NAV_UI if key==page),"Career workspace")
        if configured:
            logout=(f'<form method="post" action="/auth/logout"><input type="hidden" name="csrf" value="{E(csrf)}"><button class="secondary">Sign out</button></form>' if csrf else "")
            return render_page('<div class="notice">Private configured staging — synthetic data only until release acceptance.</div>'+logout+body,page,title=title,navigation=NAV_UI,preview_label="CONFIGURED STAGING · PRIVATE")
        return render_page('<div class="notice">Synthetic PostgreSQL preview — not for production or real CVs.</div>'+body,page,title=title,navigation=NAV_UI,preview_label="POSTGRESQL TEST · PRIVATE")

    @app.get("/ui")
    def start(request:Request):
        with repo(request): return RedirectResponse("/ui/dashboard",303)

    @app.get("/ui/export-workspace")
    def export_workspace(request:Request):
        from .postgres_privacy import export_workspace as export
        from fastapi.responses import Response
        with repo(request) as (r,_):
            return Response(export(r),media_type="application/json",headers={"Content-Disposition":"attachment; filename=tindiocareer-workspace.json"})

    @app.get("/ui/download/{ident}")
    def download(request:Request,ident:UUID):
        with repo(request) as (r,_):
            d=r.document(ident)
            return PlainTextResponse(d["content"],headers={"Content-Disposition":f'attachment; filename="draft-{ident}.txt"'})

    @app.get("/ui/{page}")
    def view(request:Request,page:str,id:UUID|None=None,q:str="",geo:str="any",employment:str="",minimum:str="",currency:str="PHP",sort:str="match",view:str="list",ranker:str="rules"):
        if ranker not in ("rules","learned"): raise HTTPException(400,"Invalid ranking engine")
        if view not in ("list","board"): raise HTTPException(400,"Invalid view")
        if page not in PAGES or len(q)>100: raise HTTPException(404,"Page not found")
        with repo(request) as (r,csrf): return render(page_content(r,page,csrf,id,q,geo,employment,minimum,currency,sort,configured,source_enabled,view,ranker),page,csrf)

    def perform(request,data):
        action=data.get("action","")
        if configured and (action=="save_fixture" or (action=="save_verified" and not source_enabled)): raise HTTPException(403,"Source integration disabled in configured staging")
        val=lambda k:data.get(k,"")
        def confirmed():
            if val("confirm")!="yes": raise HTTPException(400,"Confirmation required")
        def ident(): return UUID(val("id"))
        target="dashboard"
        if action=="generate_ai":
            from . import optional_ai,postgres_integrations
            if not configured or not optional_ai.enabled(): raise HTTPException(403,"External AI disabled")
            with repo(request,val("csrf")) as (r,csrf): owner=r.user_id
            try:
                with closing(psycopg.connect(app_dsn,autocommit=True)) as conn:
                    drafts=postgres_integrations.generate_ai(conn,owner,title=val("title"),company=val("company"),achievement=val("achievement"),motivation=val("motivation"),kind=val("kind"),consent=val("consent")=="yes")
            except ValueError as exc: raise HTTPException(400,"External draft request denied or unavailable")
            # Verify current session again before displaying the response.
            with repo(request,val("csrf")) as (r,csrf):
                if r.user_id!=owner: raise HTTPException(403,"Session changed")
                kind,text=next(iter(drafts.items()))
                return render("<h1>Review AI-generated draft</h1><p>AI output may be inaccurate. Confirm every claim before saving.</p>"+panel("Edit before saving",form(csrf,"document",field("Title","title",kind)+f'<input type="hidden" name="kind" value="{E(kind)}">'+area("Content","content",text),"Save text")),"assistant",csrf)
        with repo(request,val("csrf")) as (r,csrf):
            if action=="job":
                for k,limit in (("title",200),("company",200),("url",4096),("location",300),("skills",3000)): clean_text(val(k),limit)
                r.add_manual_job(val("title"),val("company"),val("url"),val("location"),val("skills")); target="discover"
            elif action=="save_board":
                if configured and (os.getenv("CAREER_ENABLE_AUTHORIZED_ATS")!="yes" or os.getenv("CAREER_INTEGRATION_OWNER")!=str(r.user_id)): raise HTTPException(403,"Employer source disabled")
                boards.save(r,val("source"),val("ref")); target="saved"
            elif action=="batch_import":
                imports.save(r,val("format"),val("raw"),company=val("company"),board=val("board"),permission=val("permission"),accepted=val("confirm")=="yes"); target="discover"
            elif action=="delete_import":
                confirmed()
                if not r.conn.execute("DELETE FROM career.manual_jobs WHERE user_id=%s AND id=%s",(r.user_id,ident())).rowcount: raise LookupError("Import unavailable")
                r.conn.execute("DELETE FROM career.removed_opportunities WHERE user_id=%s AND source='manual' AND reference=%s",(r.user_id,str(ident())))
                target="discover"
            elif action=="dismiss_alert": enhancements.dismiss(r,val("fingerprint")); target="notifications"
            elif action=="save_fixture":
                pgd.save_fixture(r,val("ref"),val("label")); target="saved"
            elif action=="save_verified":
                if configured and not r.conn.execute("SELECT 1 FROM career.live_visible WHERE ref=%s AND mode='local-personal'",(val("ref"),)).fetchone():
                    raise HTTPException(404,"Listing unavailable")
                pgl.save_verified(r,val("ref"),val("label")); target="saved"
            elif action=="profile":
                fields={k:val(k) for k in FIELDS}
                fields["weights"]=[float(val(k)) for k in ("skill_weight","concept_weight","title_weight")]
                r.confirm_profile(**fields); target="profile"
            elif action=="snapshot": r.save_snapshot(val("name")); target="profile"
            elif action=="restore": confirmed(); r.restore_snapshot(ident()); target="profile"
            elif action=="delete_snapshot": confirmed(); r.delete_snapshot(ident()); target="profile"
            elif action=="clear_profile": confirmed(); r.clear_profile(); target="profile"
            elif action=="application":
                r.update_details(ident(),**{k:val(k) for k in ("status","applied_date","follow_up_date","recruiter_name","recruiter_email","offered_salary","salary_currency","notes")},confirm_applied=val("confirm_applied")=="yes")
                enhancements.save_milestones(r,ident(),deadline=val("deadline"),interview=val("interview"))
                target="applications?id="+str(ident())
            elif action=="delete_application": confirmed(); r.delete_application(ident()); target="applications"
            elif action=="compare":
                ids=[UUID(k[8:]) for k,v in data.items() if k.startswith("compare_") and v=="yes"]
                if not 2<=len(ids)<=3: raise HTTPException(400,"Choose two or three opportunities")
                body="".join(panel(x["label"],f'<p>{E(x["status"])} · {E(x["offered_salary"])} {E(x["salary_currency"])}</p>'+link("applications","Manage",x["id"])) for x in (r.detail(i) for i in ids))
                return render("<h1>Compare opportunities</h1>"+body,"saved",csrf)
            elif action=="match":
                salary,currency=money(val("salary_max"),val("salary_currency"))
                return render("<h1>Match evidence</h1>"+panel(val("title"),match_view(profile_of(r),val("title"),val("skills"),val("reviewed")=="yes",semantic=val("semantic")=="yes",preferred=val("preferred"),min_years=val("min_years"),certifications=val("certifications"),geo=val("match_geo") or "unknown",salary_max=salary,currency=currency,period="monthly" if salary is not None else None)),"discover",csrf)
            elif action=="generate":
                if val("kind") not in KINDS[:-1]: raise ValueError("Invalid kind")
                text=assistant.generate(profile_of(r),title=val("title"),company=val("company"),achievement=val("achievement"),motivation=val("motivation"))[val("kind")]
                return render("<h1>Review generated draft</h1>"+panel("Edit before saving",form(csrf,"document",field("Title","title",val("kind"))+f'<input type="hidden" name="kind" value="{E(val("kind"))}">'+area("Content","content",text),"Save text")),"assistant",csrf)
            elif action=="document":
                doc=r.save_document(val("kind") or "user-document",val("title"),val("content")); target="assistant?id="+str(doc)
            elif action=="edit_document": r.update_document(ident(),val("title"),val("content")); target="assistant?id="+str(ident())
            elif action=="delete_document": confirmed(); r.delete_document(ident()); target="assistant"
            elif action=="settings":
                fields={k:val(k) for k in DEFAULT_SETTINGS if k not in ("employment_types","reminders_enabled")}
                fields.update(employment_types=[x.strip() for x in val("employment_types").split(",") if x.strip()],reminders_enabled=val("reminders_enabled")=="yes")
                r.save_settings(fields); target="settings"
            elif action=="search": r.save_search(name=val("name"),query=val("query"),geo=val("geo") or "any",min_salary=val("min_salary"),currency=val("currency"),sort_order=val("sort_order") or "match"); target="settings"
            elif action=="delete_search": r.delete_search(ident()); target="settings"
            else: raise HTTPException(400,"Unknown action")
        return RedirectResponse("/ui/"+target,303)

    @app.post("/ui/profile/upload")
    async def upload_resume(request:Request):
        # Check authenticated session before accepting an upload. No DB transaction
        # remains open while receiving or processing the document.
        def authenticate(submitted=None):
            with repo(request,submitted) as (r,csrf): return profile_of(r),csrf
        await run_in_threadpool(authenticate)
        if not request.headers.get("content-type","").startswith("multipart/form-data;"):
            raise HTTPException(415,"Multipart upload required")
        buf=bytearray()
        try:
            async with asyncio.timeout(15):
                async for part in request.stream():
                    buf.extend(part)
                    if len(buf)>MAX_BYTES+65536: raise HTTPException(413,"Upload exceeds allowed size")
        except TimeoutError: raise HTTPException(408,"Upload timed out")
        delivered=False
        async def receive():
            nonlocal delivered
            if delivered: return {"type":"http.request","body":b"","more_body":False}
            delivered=True
            return {"type":"http.request","body":bytes(buf),"more_body":False}
        replay=Request(request.scope,receive)
        try:
            async with replay.form(max_files=1,max_fields=1,max_part_size=1024) as fields:
                if set(fields.keys())!={"csrf","file"} or len(fields.multi_items())!=2 or not isinstance(fields["csrf"],str) or not isinstance(fields["file"],UploadFile):
                    raise HTTPException(400,"Invalid upload fields")
                current_profile,csrf=await run_in_threadpool(authenticate,fields["csrf"])
                file=fields["file"]
                data=await file.read(MAX_BYTES+1)
                try:
                    if configured:
                        from .strict_parser import parse_strict
                        text=await run_in_threadpool(parse_strict,file.filename or "",data)
                    else: text=await run_in_threadpool(parse_document,file.filename or "",data)
                    suggestions=ai.extract_profile(text)
                except ValueError: raise HTTPException(400,"Document could not be processed")
        finally:
            buf.clear()
        # No raw text, filenames, or extracted contact details are persisted.
        draft={**current_profile,**{k:suggestions[k] for k in ("skills","roles","years")}}
        review='<h1>Review résumé suggestions</h1><p>These are suggestions, not verified qualifications. Edit or remove incorrect fields. Confirming replaces the current profile; existing named snapshots remain.</p>'
        if suggestions["review_education"]: review+='<p>Education mentioned: confirm the details manually.</p>'
        if suggestions["review_certification"]: review+='<p>Certification mentioned: confirm the details manually.</p>'
        return render(review+panel("Review and confirm",form(csrf,"profile",profile_fields(draft),"Confirm profile")),"profile")

    @app.post("/ui/action")
    async def action(request:Request):
        if request.headers.get("content-type","").split(";")[0]!="application/x-www-form-urlencoded": raise HTTPException(415,"Form encoding required")
        buf=bytearray()
        async for part in request.stream():
            buf.extend(part)
            if len(buf)>256000: raise HTTPException(413,"Form too large")
        try:
            fields=parse_qs(buf.decode("utf-8"),keep_blank_values=True,max_num_fields=550,strict_parsing=True,errors="strict")
            if any(len(v)!=1 for v in fields.values()): raise ValueError("Duplicate field")
            data={k:v[0] for k,v in fields.items()}
        except (ValueError,UnicodeError): raise HTTPException(400,"Invalid form")
        return await run_in_threadpool(perform,request,data)
