"""Local-only live discovery and user-owned tracker UI."""
from . import discovery as d, live
from .core import STATUSES
from . import intelligence as ai
from .intelligence_ui import result_html
from .discovery_ui import _date

def live_html(db,E,hidden,compatible_only=False):
    try:
        rows=live.jobs(db,compatible_only=compatible_only)
        enabled=True
    except d.PolicyDenied:
        rows=[]; enabled=False
    state=d.health(db,"live")
    items=[]
    profile=ai.read_profile(db)
    for j,matching in ai.rank_listings(profile,rows):
        geo={"compatible":"PH geography compatible","conflict":"Geographic conflict","unknown":"Geography unknown"}[j["geo"]]
        salary="Salary not disclosed or period unknown"
        if j["currency"] and j["period"] and (j["salary_min"] is not None or j["salary_max"] is not None):
            low,high=j["salary_min"],j["salary_max"]
            amount=f"{low}–{high}" if low is not None and high is not None else (f"From {low}" if low is not None else f"Up to {high}")
            salary=f'{j["currency"]} {amount} / {j["period"]}'
        items.append(f'<article><small>{E(j["company"])} · {E(geo)}</small><h2>{E(j["title"])}</h2><p>{E(salary)} · {E(j["employment"] or "Type unknown")}</p><p>Categories, not mandatory requirements: {E(", ".join(j["categories"] or []) or "Unknown")}</p><small>Last synced {E(_date(j["checked"]))} · Provider updated {E(_date(j["updated"]))} · Expires {E(_date(j["expires"]))}</small>{result_html(matching,E)}<p>Source: <a href="{E(j["guid"])}" target="_blank" rel="noopener noreferrer">Himalayas</a></p><p><a class="apply" href="{E(j["apply_url"])}" target="_blank" rel="noopener noreferrer">Apply manually</a></p><form method="post" action="/discover/live/save">{hidden()}<input type="hidden" name="guid" value="{E(j["guid"])}"><label>Your own tracking label<input name="label" maxlength="200" required></label><button>Save to tracker</button></form></article>')
    trackers=[]
    for row in live.tracking(db):
        options="".join(f'<option{" selected" if s==row["status"] else ""}>{E(s)}</option>' for s in STATUSES)
        trackers.append(f'<article><h2>{E(row["label"])}</h2><form action="/discover/live/status" method="post">{hidden()}<input type="hidden" name="id" value="{row["id"]}"><label>Status<select name="status">{options}</select></label><label>Your notes<textarea name="notes" maxlength="4000">{E(row["notes"])}</textarea></label><button>Update tracker</button></form></article>')
    message="Local live policy enabled; stale results hidden after one hour. Jobs may close earlier." if enabled else "Live collection disabled or policy expired. Enable via CLI after reviewing the provider terms."
    return f'<p><a href="/">Dashboard</a> · <a href="/discover">Synthetic demo</a> · <a href="/profile/advanced">Edit profile</a></p><h2>Live remote opportunities</h2><section><p>{E(message)}</p><p>Source: <a href="https://himalayas.app/">Himalayas</a> · Engine: {E(state["health"])}</p><p>Run the local sync command to update; no automatic applications. Ranked using confirmed profile, job title and provider categories; full requirements are unknown. Geographic compatibility does not establish employment eligibility.</p></section><form method="get"><label><input style="width:auto" type="checkbox" name="compatible_only" value="true"{" checked" if compatible_only else ""}> PH geographic compatibility only</label><button>Filter</button></form>{"".join(items) or "<section>No fresh live jobs available.</section>"}<h2>Your application tracker</h2><p>Only your labels, statuses and notes persist after listing expiry. Do not copy provider data into your notes.</p>{"".join(trackers) or "<section>No saved opportunities.</section>"}'
