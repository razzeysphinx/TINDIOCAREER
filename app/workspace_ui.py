"""W04 accessible server-rendered pages for the career workspace."""
from .workspace import WORKSPACE_STATUSES

def _field(E,label,name,value="",typ="text",full=False):
    cls=' class="field-full"' if full else ""
    step=' step="any"' if typ=="number" else ""
    return f'<label{cls}>{E(label)}<input type="{typ}"{step} name="{name}" value="{E(value if value is not None else "")}"></label>'

def _area(E,label,name,value="",full=False):
    cls=' class="field-full"' if full else ""
    return f'<label{cls}>{E(label)}<textarea name="{name}">{E(value)}</textarea></label>'

def _options(values,selected):
    parts=[]
    for value in values:
        attr=" selected" if value==selected else ""
        parts.append(f'<option value="{value}"{attr}>{value}</option>')
    return "".join(parts)

def _head(kicker,title,description,actions=""):
    return f'<div class="page-head"><div><p class="eyebrow">{kicker}</p><h1>{title}</h1><p>{description}</p></div><div class="actions">{actions}</div></div>'

def _status(E,status):
    cls="good" if status in ("Applied","Interview scheduled","Final interview","Offer received","Accepted") else ("warn" if status in ("Interested","Preparing application","Assessment","Under review") else ("bad" if status in ("Rejected","Withdrawn") else ""))
    return f'<span class="badge {cls}">{E(status)}</span>'

def _source(E,item):
    return f'<a href="{E(item["source_url"])}" target="_blank" rel="noopener noreferrer">Himalayas</a>' if item.get("source_url") else E(item["source_name"])

def _job_title(E,item):
    return f'<div class="job-title">{E(item["title"])}</div><div class="meta">{E(item["company"])} · {_source(E,item)}</div>'

def dashboard_html(stats,health,profile,E,hidden):
    count=sum(bool(x) for x in (profile.get("skills"),profile.get("roles"),profile.get("years") is not None,profile.get("target_roles")))
    pct=round(count/4*100)
    recent=[]
    for x in stats["recent"]:
        recent.append(f'<div class="list-row"><div>{_job_title(E,x)}<small>{E(x["status"])} · {E(x["follow_up_date"] or "No follow-up scheduled")}</small></div><a class="pill-link" href="/applications/{x["application_id"]}">Open</a></div>')
    source_state=E(health.get("health","unknown"))
    notice="Live listings are hidden while the source is suspended." if health.get("suspended") else "The connector is opt-in; no background sync is running."
    body="".join(recent) or '<div class="empty"><h3>Your workspace is ready</h3><p>Discover an approved listing or add a job you found manually.</p><a class="button" href="/discover/live">Explore opportunities</a></div>'
    return _head("OVERVIEW","Your career workspace","A clear view of the opportunities you are considering and the applications you are managing.",'<a class="button" href="/discover/live">Discover jobs</a>')+f"""
<div class="stats">
<div class="stat"><span class="label">Saved opportunities</span><span class="value">{stats["saved"]}</span><span class="label">Ready to explore</span></div>
<div class="stat"><span class="label">Applications in progress</span><span class="value">{stats["applied"]}</span><span class="label">Submitted or beyond</span></div>
<div class="stat"><span class="label">Interviews</span><span class="value">{stats["interviews"]}</span><span class="label">Scheduled or assessment</span></div>
<div class="stat"><span class="label">Offers</span><span class="value">{stats["offers"]}</span><span class="label">Received or accepted</span></div>
</div>
<div class="split"><section class="panel"><p class="eyebrow">YOUR PIPELINE</p><h2>Recent opportunities</h2>{body}
<div class="actions"><a class="pill-link" href="/saved">View saved jobs</a><a class="pill-link" href="/applications">Open tracker</a></div></section>
<div>
<section class="panel"><p class="eyebrow">PROFILE READINESS</p><h2>Professional profile</h2><div class="score">{pct}% profile details confirmed</div><div style="height:8px;background:#eaf1ed;border-radius:5px;margin:10px 0 14px"><div style="height:8px;width:{pct}%;background:#145944;border-radius:5px"></div></div><p class="muted">Confirm your skills, past roles, experience and target roles to improve relevance ranking.</p><a class="button secondary" href="/profile/advanced">Review profile</a></section>
<section class="panel"><p class="eyebrow">SOURCE STATUS</p><h2>Himalayas connector</h2><p>{source_state}</p><p class="muted">{E(notice)}</p><a class="pill-link" href="/discover/live">Open discovery</a></section>
<section class="panel"><p class="eyebrow">FOLLOW-UP REMINDERS</p><h2>{stats["reminders"]} reminders due soon</h2><p class="muted">In-app reminders are opt-in. Email and Telegram delivery are not connected.</p><a class="pill-link" href="/notifications">Review reminders</a></section>
</div></div>
<details class="panel"><summary><strong>Add a job you found manually</strong> <span class="muted">— no automated collection required</span></summary>
<form method="post" action="/jobs" class="form-grid">{hidden()} {_field(E,"Job title","title")} {_field(E,"Company","company")} {_field(E,"Location","location")} {_field(E,"Original HTTPS job link","url","","url",True)} {_field(E,"Skills explicitly listed (comma-separated)","skills","","text",True)}<div class="field-full"><button>Save manual job</button></div></form></details>"""

def saved_html(items,E,hidden):
    cards=[]
    for x in items:
        available=f'<a class="pill-link" href="{E(x["apply_url"])}" target="_blank" rel="noopener noreferrer">Open original listing</a>' if x["apply_url"] else '<span class="badge warn">Source listing unavailable or expired</span>'
        score=f'<span class="score">{x["match"]["score"]}% relevance estimate</span>' if x["match"] and x["match"]["score"] is not None else '<span class="meta">No relevance score available</span>'
        cards.append(f'<article class="job-card"><div class="toolbar"><label class="inline-check"><input type="checkbox" name="ids" value="{x["saved_id"]}"> Select to compare</label>{_status(E,x["status"])}</div>{_job_title(E,x)}<p class="meta">{E(x["location"])} · {E(x["salary"] or "Salary not disclosed")}</p><p>{score}</p><div class="actions"><a class="pill-link" href="/applications/{x["application_id"]}">Manage application</a>{available}</div></article>')
    if cards:
        body=f'<form method="post" action="/compare">{hidden()}<div class="toolbar"><span class="muted">{len(items)} saved opportunities</span><button class="small">Compare selected</button></div>{"".join(cards)}</form>'
    else:
        body='<div class="empty"><h2>No saved opportunities yet</h2><p>Save an opportunity from live discovery or add a job manually from your dashboard.</p><a class="button" href="/discover/live">Discover jobs</a></div>'
    return _head("SAVED","Saved opportunities","Keep promising roles in one place. Compare up to three saved opportunities.",'<a class="button secondary" href="/discover/live">Find more jobs</a>')+body

def applications_html(items,E,view="list"):
    list_attr=' aria-current="page"' if view=="list" else ""
    board_attr=' aria-current="page"' if view=="board" else ""
    tabs=f'<div class="toolbar"><div class="actions"><a class="pill-link" href="/applications?view=list"{list_attr}>List view</a><a class="pill-link" href="/applications?view=board"{board_attr}>Board view</a></div><span class="muted">{len(items)} tracked opportunities</span></div>'
    if view=="board":
        groups=(("To prepare",("Discovered","Saved","Interested","Preparing application")),("Applied",("Applied","Under review","Assessment")),("Interviews",("Interview scheduled","Final interview")),("Decisions",("Offer received","Accepted","Rejected","Withdrawn","Archived")))
        columns=[]
        for label,statuses in groups:
            cards=[]
            for x in items:
                if x["status"] in statuses:
                    cards.append(f'<article class="application-card"><small>{E(x["company"])} · {_source(E,x)}</small><h4>{E(x["title"])}</h4>{_status(E,x["status"])}<p class="meta">{E(x["follow_up_date"] or "No follow-up")}</p><a class="pill-link" href="/applications/{x["application_id"]}">Open record</a></article>')
            columns.append(f'<section class="board-column"><h3>{label}<span class="badge">{len(cards)}</span></h3>{"".join(cards) or "<p class=muted>No records</p>"}</section>')
        body=f'<div class="board">{"".join(columns)}</div>'
    else:
        rows="".join(f'<tr><td><strong>{E(x["title"])}</strong><br><small>{E(x["company"])} · {_source(E,x)}</small></td><td>{_status(E,x["status"])}</td><td>{E(x["applied_date"] or "—")}</td><td>{E(x["follow_up_date"] or "—")}</td><td><a class="pill-link" href="/applications/{x["application_id"]}">Manage</a></td></tr>' for x in items)
        body=f'<div class="table-wrap"><table><thead><tr><th>Opportunity</th><th>Status</th><th>Applied</th><th>Next follow-up</th><th></th></tr></thead><tbody>{rows or "<tr><td colspan=5>No applications or saved opportunities yet.</td></tr>"}</tbody></table></div>'
    return _head("APPLICATIONS","Application tracker","Manage every opportunity from first interest through interview, offer or archive.")+tabs+body

def application_detail_html(item,history,drafts,E,hidden):
    options="".join(f'<option value="{E(s)}"{" selected" if s==item["status"] else ""}>{E(s)}</option>' for s in WORKSPACE_STATUSES)
    apply=f'<a class="button" href="{E(item["apply_url"])}" target="_blank" rel="noopener noreferrer">Open original application page ↗</a>' if item["apply_url"] else '<span class="badge warn">Original listing unavailable or expired. Check your saved source independently.</span>'
    timeline="".join(f'<div class="list-row"><div><strong>{E(x["new_status"])}</strong><br><small>{E(x["detail"] or "Status updated")} · {E(x["created"])}</small></div></div>' for x in history)
    documents="".join(f'<div class="list-row"><div><strong>{E(x["title"])}</strong><br><small>{E(x["kind"])}</small></div><div class="actions"><a class="pill-link" href="/assistant/drafts/{x["id"]}">Edit</a><a class="pill-link" href="/assistant/download/{x["id"]}">Download .txt</a></div></div>' for x in drafts)
    title=E(item["title"])
    return _head("APPLICATION RECORD",title,f'{E(item["company"])} · {_source(E,item)}',apply)+f"""
<div class="split"><section class="panel"><h2>Application details</h2>
<form method="post" action="/applications/update">{hidden()}<input type="hidden" name="application_id" value="{item["application_id"]}">
<label>Pipeline status<select name="status">{options}</select></label>
<div class="form-grid">{_field(E,"Date applied","applied_date",item["applied_date"],"date")}{_field(E,"Next follow-up","follow_up_date",item["follow_up_date"],"date")}{_field(E,"Recruiter name","recruiter_name",item["recruiter_name"])}{_field(E,"Recruiter email","recruiter_email",item["recruiter_email"],"email")}{_field(E,"Offered salary","offered_salary",item["offered_salary"],"number")}{_field(E,"Salary currency","salary_currency",item["salary_currency"])}</div>
{_area(E,"Private notes and interview details","notes",item["notes"],True)}
<label class="inline-check"><input type="checkbox" name="confirm_applied" value="yes"> I confirm I actually submitted this application (required when moving to Applied or a later stage).</label>
<button>Save application details</button></form>
<div class="divider"></div><h3>Source and opportunity</h3><p>{E(item["location"])} · {E(item["salary"] or "Salary not disclosed")}</p><p>{E(item["employment"] or "Employment type not disclosed")} · {E(item["geo"])}</p><p class="muted">Opening the employer's page does not change this application status. Confirm submission separately after you apply.</p>
</section><div>
<section class="panel"><p class="eyebrow">STATUS HISTORY</p><h2>Activity</h2>{timeline or '<p class="muted">No history yet.</p>'}</section>
<section class="panel"><p class="eyebrow">APPLICATION DOCUMENTS</p><h2>Saved drafts and text documents</h2>{documents or '<p class="muted">No saved drafts for this record.</p>'}<div class="actions"><a class="button secondary" href="/assistant?application_id={item["application_id"]}">Prepare application documents</a><a class="pill-link" href="/assistant/attach?application_id={item["application_id"]}">Attach text document</a></div></section>
<section class="panel"><form method="post" action="/saved/remove">{hidden()}<input type="hidden" name="saved_id" value="{item["saved_id"]}"><label class="inline-check"><input type="checkbox" name="confirm" value="yes" required> Confirm permanent removal</label><button class="danger">Delete this saved record</button></form><small>Deletes this record, its status history and linked drafts. This does not affect the original job source.</small></section>
</div></div>"""

def compare_html(items,E):
    if not items:
        return _head("COMPARE","Compare opportunities","Select two or three saved opportunities.")+'<div class="empty">No valid comparison choices. Return to <a href="/saved">Saved jobs</a>.</div>'
    rows=[]
    for label,key,fallback in (("Opportunity","title",""),("Company","company",""),("Location","location","Unknown"),("Salary","salary","Not disclosed"),("Employment type","employment","Unknown"),("Source","source_name",""),("Status","status","")):
        cells="".join(f'<td>{_source(E,x) if key=="source_name" else E(x[key] or fallback)}</td>' for x in items)
        rows.append(f'<tr><th>{label}</th>{cells}</tr>')
    manage=[]
    for x in items:
        manage.append(f'<td><a class="pill-link" href="/applications/{x["application_id"]}">Open record</a></td>')
    relevance=[]; conflicts=[]; unknowns=[]
    for x in items:
        m=x["match"]
        relevance.append(E(f'{m["score"]}% estimated relevance') if m and m["score"] is not None else "Not enough evidence")
        conflicts.append(E("; ".join(m["conflicts"]) if m and m["conflicts"] else "No known conflict recorded"))
        unknowns.append(E("; ".join(m["unknown"]) if m and m["unknown"] else "No unknowns recorded"))
    rows.append(f'<tr><th>Match relevance</th>{"".join(f"<td>{v}</td>" for v in relevance)}</tr>')
    rows.append(f'<tr><th>Known conflicts</th>{"".join(f"<td>{v}</td>" for v in conflicts)}</tr>')
    rows.append(f'<tr><th>Unknowns</th>{"".join(f"<td>{v}</td>" for v in unknowns)}</tr>')
    rows.append(f'<tr><th>Manage</th>{"".join(manage)}</tr>')
    headers="".join(f"<th>Option {i+1}</th>" for i in range(len(items)))
    return _head("COMPARE","Compare opportunities","Compare saved roles using the information currently available.")+f'<div class="table-wrap"><table><thead><tr><th>Criteria</th>{headers}</tr></thead><tbody>{"".join(rows)}</tbody></table></div><p class="muted">A comparison is not a qualification decision. Unknown information remains unknown; verify details on the original listing.</p>'

def settings_html(settings,E,hidden):
    selected=set(settings["employment_types"])
    checks="".join(f'<label class="inline-check"><input type="checkbox" name="employment_types" value="{v}"{" checked" if v in selected else ""}>{v}</label>' for v in ("Full-time","Part-time","Contract","Freelance","Temporary","Internship"))
    return _head("SETTINGS","Search and notification preferences","Set your preferred work arrangements and choose which local reminders you want to see.")+f"""
<section class="panel"><form method="post" action="/settings/update">{hidden()}
<div class="form-grid">{_field(E,"Preferred country","country",settings["country"])}<label>Work arrangement<select name="work_mode">{_options(("Remote","Hybrid","On-site","Any"),settings["work_mode"])}</select></label><label>Time zone<select name="timezone">{_options(("Asia/Manila","UTC","America/New_York","Europe/London","Asia/Singapore","Australia/Sydney"),settings["timezone"])}</select></label><label>Summary preference<select name="summary_frequency">{_options(("off","daily","weekly"),settings["summary_frequency"])}</select></label></div>
<h3>Employment types</h3><div class="grid-3">{checks}</div><div class="divider"></div>
<label class="inline-check"><input type="checkbox" name="reminders_enabled" value="yes"{" checked" if settings["reminders_enabled"] else ""}> Enable in-app follow-up reminders</label>
<div class="form-grid">{_field(E,"Quiet hours start","quiet_start",settings["quiet_start"],"time")}{_field(E,"Quiet hours end","quiet_end",settings["quiet_end"],"time")}</div>
<p class="muted">Quiet hours and daily/weekly summaries are saved preferences for future delivery. W04 currently shows local in-app follow-up reminders only; no email, Telegram or scheduled digest is sent.</p><button>Save preferences</button></form></section>
<section class="panel"><h2>Data controls</h2><p>Export user-owned saved labels, application notes and status fields. Provider listing details and links are excluded.</p><div class="actions"><a class="button secondary" href="/export.csv">Export workspace CSV</a><a class="pill-link" href="/profile/advanced">Manage or delete professional profile</a></div></section>"""

def notifications_html(reminders,settings,E):
    from .workspace import local_today
    cards=[]; today=local_today(settings).isoformat()
    for x in reminders:
        label="Overdue" if x["follow_up_date"]<today else "Due soon"
        cards.append(f'<article class="job-card"><div class="toolbar">{_status(E,x["status"])}<span class="badge warn">{label}</span></div>{_job_title(E,x)}<p>Follow-up date: <strong>{E(x["follow_up_date"])}</strong></p><a class="pill-link" href="/applications/{x["application_id"]}">Open application</a></article>')
    body="".join(cards) if cards else '<div class="empty"><h2>No reminders due</h2><p>Enable in-app reminders in Settings and add a follow-up date to an application.</p><a class="button secondary" href="/settings">Notification settings</a></div>'
    return _head("REMINDERS","Follow-up reminders","A quiet, local view of the next actions you have scheduled.")+body+f'<p class="muted">Reminder preference: {"enabled" if settings["reminders_enabled"] else "disabled"} · Time zone: {E(settings["timezone"])}. Email and Telegram delivery are not connected.</p>'

def assistant_html(profile,drafts,E,hidden,generated=None,application=None):
    import os
    from . import optional_ai
    external=''
    if not application and os.getenv("CAREER_MODE")=="protected-local" and optional_ai.enabled():
        external='<div class="notice">Optional external AI: only use manually entered job details and your confirmed profile. Review provider privacy and billing terms. No provider listing content or raw CV. Output may be wrong; review before saving.</div><label>Writing engine<select name="engine"><option value="local">Local templates (free)</option><option value="openai">OpenAI (may incur charges)</option></select></label><label>External draft type<select name="kind"><option value="cover-letter">Cover letter</option><option value="recruiter-message">Recruiter message</option><option value="follow-up">Follow-up</option><option value="interview-prep">Interview preparation</option></select></label><label class="inline-check"><input type="checkbox" name="consent" value="yes"> I consent to sending the confirmed draft context to OpenAI for this request.</label>'
    output=[]
    for kind,content in (generated or {}).items():
        label={"cover-letter":"Cover letter","recruiter-message":"Recruiter message","follow-up":"Follow-up email","interview-prep":"Interview preparation"}[kind]
        app_id=str(application["application_id"] if application else "")
        output.append(f'<section class="panel"><h2>{label}</h2><form method="post" action="/assistant/save">{hidden()}<input type="hidden" name="kind" value="{kind}"><input type="hidden" name="application_id" value="{app_id}">{_field(E,"Draft title","title",label+" draft")}<label>Editable draft<textarea name="content" rows="12">{E(content)}</textarea></label><button>Save draft</button></form></section>')
    saved="".join(f'<div class="list-row"><div><strong>{E(x["title"])}</strong><br><small>{E(x["kind"])}</small></div><div class="actions"><a class="pill-link" href="/assistant/drafts/{x["id"]}">Edit</a><a class="pill-link" href="/assistant/download/{x["id"]}">Download .txt</a></div></div>' for x in drafts)
    app_id=str(application["application_id"] if application else "")
    title=application["title"] if application else ""
    company=application["company"] if application else ""
    return _head("APPLICATION ASSISTANT","Prepare your application","Create editable, truthful starting drafts from your confirmed profile and the details you provide.")+f"""
<section class="panel"><div class="notice">Local templates are the default. Optional external AI requires explicit enablement and consent. Review every statement before using it; no application is sent.</div>
<form method="post" action="/assistant/generate">{hidden()}<input type="hidden" name="application_id" value="{app_id}">
<div class="form-grid">{_field(E,"Job title","title",title)}{_field(E,"Company","company",company)}<label>Writing tone<select name="tone"><option value="professional">Professional</option><option value="warm">Warm</option><option value="concise">Concise</option></select></label></div>
{_area(E,"Your own relevant achievement or example (optional)","achievement","",True)}{_area(E,"Why this role interests you (optional)","motivation","",True)}
{external}<p class="muted">Only confirmed skills, roles and experience are used from your profile. Your achievement and motivation are inserted as you provide them.</p><button>Generate editable drafts</button></form></section>
{"".join(output)}<section class="panel"><h2>Saved application documents</h2>{saved or '<p class="muted">No saved documents yet.</p>'}<a class="pill-link" href="/assistant/attach?application_id={app_id}">Add a text document</a></section>"""

def manual_detail_html(job,matching,E,hidden):
    score=f'<span class="score">{matching["score"]}% estimated relevance</span>' if matching and matching["score"] is not None else '<span class="muted">No relevance score available</span>'
    return _head("MANUAL JOB","Job details",f'{E(job["company"])} · {E(job["location"])}')+f'<section class="panel"><h2>{E(job["title"])}</h2><p>{score}</p><p>Skills entered: {E(job["skills"] or "Not provided")}</p><a class="button secondary" href="{E(job["url"])}" target="_blank" rel="noopener noreferrer">Open original job page ↗</a><form method="post" action="/saved/manual">{hidden()}<input type="hidden" name="job_id" value="{job["id"]}"><button>Save to opportunities</button></form></section>'


def draft_editor_html(row,E,hidden):
    ident=row["id"]
    return _head("DOCUMENTS","Edit saved document","Review and edit your own draft. Nothing is sent automatically.")+f"""
<section class="panel"><form method="post" action="/assistant/drafts/update">{hidden()}<input type="hidden" name="draft_id" value="{ident}">
{_field(E,"Title","title",row["title"])}<label>Document content<textarea name="content" rows="16" maxlength="20000" required>{E(row["content"])}</textarea></label><button>Save changes</button></form>
<div class="actions"><a class="pill-link" href="/assistant/download/{ident}">Download .txt</a><a class="pill-link" href="/assistant">All documents</a></div></section>
<section class="panel"><form method="post" action="/assistant/drafts/delete">{hidden()}<input type="hidden" name="draft_id" value="{ident}"><label class="inline-check"><input type="checkbox" name="confirm" value="yes" required> Permanently delete this document</label><button class="danger">Delete document</button></form></section>"""

def attachment_html(application,E,hidden):
    app_id=application["application_id"] if application else ""
    context=E(application["label"]) if application else "General document library"
    return _head("DOCUMENTS","Add a text document",context)+f"""
<section class="panel"><p class="notice">Synthetic text only in this local preview. Paste your own text; binary files and original résumé storage remain disabled until secure upload storage is ready.</p>
<form method="post" action="/assistant/save">{hidden()}<input type="hidden" name="kind" value="user-document"><input type="hidden" name="application_id" value="{app_id}">
<label>Document title<input name="title" maxlength="200" required></label><label>Document content<textarea name="content" rows="14" maxlength="20000" required></textarea></label><button>Save text document</button></form></section>"""
