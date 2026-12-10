"""W04 job discovery filters and source-aware live listing presentation."""
from urllib.parse import urlencode
import os
from . import discovery as d, live, intelligence as ai
from .intelligence_ui import result_html
from . import workspace

def live_html(db,E,hidden,compatible_only=False,q="",geo="any",employment="",min_salary="",currency="PHP",sort="match",use_preferences=False):
    try:
        rows=live.jobs(db,compatible_only=False); enabled=True
    except d.PolicyDenied:
        rows=[]; enabled=False
    except d.DiscoveryError:
        rows=[]; enabled=False
    state=d.health(db,"live")
    profile=ai.read_profile(db)
    query=q.strip().casefold()
    minimum=float(min_salary) if min_salary else None
    filtered=[]
    settings=workspace.get_settings(db)
    for job in rows:
        if use_preferences and not workspace.preference_matches(job,settings): continue
        if query and query not in " ".join([job["title"],job["company"]," ".join(job["categories"] or [])]).casefold(): continue
        if compatible_only and job["geo"]!="compatible": continue
        if geo!="any" and job["geo"]!=geo: continue
        if employment and (job["employment"] or "").casefold().replace("-"," ")!=employment.casefold().replace("-"," "): continue
        if minimum is not None:
            if job["salary_min"] is None or job["currency"]!=currency or job["period"]!="monthly" or job["salary_min"]<minimum: continue
        filtered.append(job)
    ranked=ai.rank_listings(profile,filtered)
    if sort=="newest": ranked.sort(key=lambda pair:(-pair[0]["updated"],pair[0]["title"].casefold()))
    cards=[]
    for j,m in ranked:
        geo_label={"compatible":"PH geography compatible","conflict":"Geographic conflict","unknown":"Geography unknown"}[j["geo"]]
        salary="Salary not disclosed or period unknown"
        if j["currency"] and j["period"] and (j["salary_min"] is not None or j["salary_max"] is not None):
            low,high=j["salary_min"],j["salary_max"]
            amount=f"{low}–{high}" if low is not None and high is not None else (f"From {low}" if low is not None else f"Up to {high}")
            salary=f'{j["currency"]} {amount} / {j["period"]}'
        categories=", ".join(j["categories"] or []) or "Not disclosed"
        cards.append(f"""<article class="job-card"><div class="toolbar"><span class="badge">{E(geo_label)}</span><span class="meta">{E(j["employment"] or "Employment type unknown")}</span></div>
<h2>{E(j["title"])}</h2><p><strong>{E(j["company"])}</strong></p><p class="meta">{E(salary)} · {E(", ".join(j["countries"] or []) or "Location restrictions not disclosed")}</p>
<p class="meta">Provider categories (not mandatory qualifications): {E(categories)}</p>{result_html(m,E)}
<p class="meta">Last checked {_date(j["checked"])} · Provider updated {_date(j["updated"])} · Expires {_date(j["expires"])}</p>
<p>Source: <a href="{E(j["guid"])}" target="_blank" rel="noopener noreferrer">Himalayas</a></p>
<p><a class="button" href="{E(j["apply_url"])}" target="_blank" rel="noopener noreferrer">Apply manually ↗</a></p>
<form method="post" action="/discover/live/save">{hidden()}<input type="hidden" name="guid" value="{E(j["guid"])}"><label>Your own tracking label<input name="label" maxlength="200" required placeholder="e.g. Automation Engineer — Company"></label><button class="secondary">Save opportunity</button></form></article>""")
    try: saved=workspace.searches(db)
    except Exception: saved=[]
    search_cards=[]
    for s in saved:
        params={"q":s["query"],"geo":s["geo"],"employment":s["employment"],"compatible_only":"true" if s["compatible_only"] else "false","min_salary":s["min_salary"] if s["min_salary"] is not None else "","currency":s["currency"],"sort":s["sort_order"],"use_preferences":"true" if s["use_preferences"] else "false"}
        link="/discover/live?"+urlencode(params)
        search_cards.append(f'<div class="list-row"><div><strong>{E(s["name"])}</strong><br><small>{E(s["query"] or "Any keyword")} · {E(s["geo"])} · {E(s["employment"] or "Any employment type")}</small></div><div class="actions"><a class="pill-link" href="{E(link)}">Run search</a><form method="post" action="/searches/remove">{hidden()}<input type="hidden" name="search_id" value="{s["id"]}"><button class="small danger">Remove</button></form></div></div>')
    message="Live source policy enabled; only fresh listings are shown. No automatic applications." if enabled else "Live collection is disabled, suspended or the policy has expired. Review provider terms and enable locally if appropriate."
    protected=os.getenv("CAREER_MODE")=="protected-local"
    refresh_control=(f'<section class="panel"><h2>Refresh authorized listings</h2><p>One generic Philippines search and up to three detail checks, subject to the shared 12-request daily cap. Only listings individually checked within 15 minutes are displayed. This may yield few or no results. Your résumé is not sent to Himalayas.</p><form method="post" action="/discover/live/refresh">{hidden()}<button>Refresh verified jobs</button></form><p><a href="https://himalayas.app/terms" target="_blank" rel="noopener noreferrer">Provider terms</a> · Enable the local policy through the documented CLI first.</p></section>' if protected else '<p class="muted">Synthetic development mode. Use the protected local launcher for verified live refresh.</p>')
    compatible_checked=" checked" if compatible_only else ""
    preferences_checked=" checked" if use_preferences else ""
    preference_note="Saved preferences are applied. This source supports remote jobs and Philippine geography checks only; another country or non-remote work mode yields no results." if use_preferences else "Optionally apply saved country, work mode and employment preferences."
    geo_options="".join(f'<option value="{v}"{" selected" if v==geo else ""}>{label}</option>' for v,label in (("any","Any geography"),("compatible","Philippines compatible"),("conflict","Known geographic conflict"),("unknown","Unknown geography")))
    emp_options="".join(f'<option value="{v}"{" selected" if v==employment else ""}>{label}</option>' for v,label in (("","Any employment type"),("Full Time","Full-time"),("Part Time","Part-time"),("Contract","Contract"),("Freelance","Freelance"),("Temporary","Temporary"),("Internship","Internship")))
    sort_options="".join(f'<option value="{v}"{" selected" if v==sort else ""}>{label}</option>' for v,label in (("match","Best relevance"),("newest","Recently updated")))
    no_results='<div class="empty"><h2>No matching live opportunities</h2><p>Try widening the filters, clearing the salary minimum, or synchronizing the approved source.</p></div>'
    legacy=[]
    for row in live.tracking(db):
        options="".join(f'<option{" selected" if status==row["status"] else ""}>{E(status)}</option>' for status in STATUSES)
        legacy.append(f'<div class="list-row"><div><strong>{E(row["label"])}</strong><br><small>W02 saved label · {E(row["created"])}</small></div><form method="post" action="/discover/live/status">{hidden()}<input type="hidden" name="id" value="{row["id"]}"><label>Legacy status<select name="status">{options}</select></label><label>Notes<textarea name="notes" maxlength="4000">{E(row["notes"])}</textarea></label><label class="inline-check"><input type="checkbox" name="confirm_applied" value="yes"> Confirm manual submission if moving to Applied or later</label><button class="small secondary">Update legacy status</button></form></div>')
    legacy_html='<section class="panel"><h2>Earlier W02 saved labels</h2><p class="muted">These legacy entries remain available for compatibility. The unified W04 tracker is the main application workspace.</p>'+("".join(legacy) or '<p class="muted">No earlier saved labels.</p>')+'</section>'
    return f"""
{_head("DISCOVER","Find your next opportunity","Search fresh listings, review why they match and open the original application page.",'<a class="button secondary" href="/saved">Saved opportunities</a>')}
<div class="notice">{E(message)} <span class="muted">Source status: {E(state["health"])}</span></div>
{refresh_control}
<form class="filter-row" method="get" action="/discover/live">
<label class="search-field">Search title, company or category<input name="q" value="{E(q)}" maxlength="100" placeholder="e.g. automation, customer support"></label>
<label>Geography<select name="geo">{geo_options}</select></label>
<label>Employment type<select name="employment">{emp_options}</select></label>
<label>Sort<select name="sort">{sort_options}</select></label>
<label>Minimum monthly salary<input name="min_salary" type="number" min="0" step="any" value="{E(min_salary)}" placeholder="Optional"></label>
<label>Currency<input name="currency" value="{E(currency)}" maxlength="3"></label>
<label class="inline-check"><input type="checkbox" name="compatible_only" value="true"{compatible_checked}> Philippines compatible only</label>
<label class="inline-check"><input type="checkbox" name="use_preferences" value="true"{preferences_checked}> Use saved preferences</label>
<div class="actions"><button>Apply filters</button><a class="pill-link" href="/discover/live">Clear</a></div>
</form>
<p class="muted">{E(preference_note)} <a href="/settings">Edit preferences</a></p>
<div class="toolbar"><span class="muted">{len(cards)} fresh listing(s) match these filters</span><a class="pill-link" href="/applications">Application tracker</a></div>
{"".join(cards) or no_results}
<section class="panel"><h2>Save this search</h2><form method="post" action="/searches/save" class="form-grid">{hidden()}
<label>Search name<input name="name" maxlength="100" required placeholder="My remote automation search"></label>
<input type="hidden" name="query" value="{E(q)}"><input type="hidden" name="geo" value="{E(geo)}"><input type="hidden" name="employment" value="{E(employment)}"><input type="hidden" name="min_salary" value="{E(min_salary)}"><input type="hidden" name="currency" value="{E(currency)}"><input type="hidden" name="sort_order" value="{E(sort)}"><input type="hidden" name="use_preferences" value="{"yes" if use_preferences else ""}">
<label class="inline-check"><input type="checkbox" name="compatible_only" value="yes"{" checked" if compatible_only else ""}> Keep Philippines-compatible filter</label><div><button>Save search</button></div></form>
<h2>Saved searches</h2>{"".join(search_cards) or '<p class="muted">No saved searches yet.</p>'}</section>
{legacy_html}
<p class="muted">The current provider supplies title, company, categories and structured restrictions, not a full job description. Categories are not treated as required skills. Philippine geography compatibility is not proof of work authorization. Salary filters include only explicitly disclosed monthly ranges in the selected currency.</p>
<p><a href="/">Dashboard</a> · <a href="/profile/advanced">Edit professional profile</a> · <a href="/assistant">Application assistant</a></p>"""

from .discovery_ui import _date as _date
from .workspace_ui import _head as _head
from .core import STATUSES
