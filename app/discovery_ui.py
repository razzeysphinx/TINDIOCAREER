"""Read-only discovery preview; live listings and applying to fixtures disabled."""
from datetime import datetime, timezone
from .discovery import list_jobs, health

def _date(t):
    return datetime.fromtimestamp(t,timezone.utc).strftime("%Y-%m-%d %H:%M UTC")

def discovery_html(db,E,compatible_only):
    rows=list_jobs(db,compatible_only=compatible_only)
    status=health(db)
    items=[]
    for j in rows:
        geo={"compatible":"PH geography compatible (fixture)","conflict":"Geographic restriction (fixture)","unknown":"Geography unknown"}[j["geo"]]
        salary="Salary not disclosed"
        if j["currency"] and j["period"] and (j["salary_min"] is not None or j["salary_max"] is not None):
            values=[str(x) for x in (j["salary_min"],j["salary_max"]) if x is not None]
            salary=j["currency"]+" "+"–".join(values)+" / "+j["period"]
        items.append(f'<article><small>SYNTHETIC FIXTURE · {E(j["company"])}</small><h2>{E(j["title"])}</h2><p>{E(geo)} · {E(j["employment"] or "Employment type unknown")}</p><p>{E(salary)}</p><p>Provider categories (not requirements): {E(", ".join(j["categories"] or []) or "Unknown")}</p><small>Updated {E(_date(j["updated"]))} · Expires {E(_date(j["expires"]))}</small><p>Source adapter: Himalayas (synthetic data) · Apply disabled for demo</p></article>')
    return f'<p><a href="/">Back to dashboard</a></p><h2>Discover jobs — W02 preview</h2><section><strong>Live collection disabled.</strong><p>Only synthetic fixtures appear here. Nothing is sent to job websites. These are not real vacancies and cannot be applied to.</p><p>Fixture engine status: {E(status["health"])}</p><p>Run <code>python -m app.discovery_cli demo</code> locally to populate the preview.</p></section><form method="get"><label><input style="width:auto" type="checkbox" name="compatible_only" value="true"{" checked" if compatible_only else ""}> PH geographic compatibility only</label><button>Filter</button></form>{"".join(items) or "<section>No fixture jobs. Run the demo command first.</section>"}'
