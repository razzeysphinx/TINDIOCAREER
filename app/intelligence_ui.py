"""Server-rendered W03 local profile and matching forms."""
from . import intelligence as ai

def _joined(items): return ", ".join(items)
def _field(E,label,name,value="",typ="text"):
    step=' step="any"' if typ=="number" else ""
    return f'<label>{E(label)}<input type="{typ}"{step} name="{name}" value="{E(value if value is not None else "")}"></label>'
def _area(E,label,name,value=""):
    return f'<label>{E(label)}<textarea name="{name}">{E(value)}</textarea></label>'

def profile_html(p,E,hidden,draft=None):
    p=dict(p)
    if draft:
        p["skills"]=draft["skills"]
        p["roles"]=draft["roles"]
        p["years"]=draft["years"]
    suggestions=""
    if draft:
        suggestions='<section><h2>Review suggested skills and experience</h2><p>These are unconfirmed terms, not proof of qualifications. Check the role titles and total experience. Raw résumé text is not saved.</p>'
        if draft["review_education"]: suggestions+='<p>Education mentioned: enter your confirmed qualification if relevant.</p>'
        if draft["review_certification"]: suggestions+='<p>Certification mentioned: enter only credentials you actually hold.</p>'
        suggestions+='</section>'
    weights=p["weights"]
    careers="".join(f'<li>{E(x["title"])} — {E(_joined(x["skills"]) or x["domain"])} <small>Explore, not confirmed eligibility</small></li>' for x in ai.career_options(p)) if not draft else ""
    return f'<p><a href="/">Dashboard</a> · <a href="/discover/live">Live discovery</a></p><h2>Professional profile</h2><section><p>Local preview — use synthetic documents only until privacy hardening is complete. No external AI calls.</p><form method="post" action="/profile/analyze" enctype="multipart/form-data">{hidden()}<label>Upload PDF, DOCX or TXT (5 MB)<input type="file" name="file" accept=".pdf,.docx,.txt" required></label><button>Analyze résumé</button></form></section>{suggestions}<section><form method="post" action="/profile/confirm">{hidden()}{_area(E,"Confirmed skills, comma-separated","skills",_joined(p["skills"]))}{_area(E,"Previously held role titles, comma-separated","roles",_joined(p["roles"]))}{_field(E,"Confirmed total years of experience (blank if unknown)","years",p["years"],"number")}{_field(E,"Confirmed education (optional)","education",p["education"])}{_area(E,"Confirmed certifications, comma-separated","certifications",_joined(p["certifications"]))}{_area(E,"Skills you explicitly do not hold, comma-separated","not_held",_joined(p["not_held"]))}{_area(E,"Target role titles, comma-separated","target_roles",_joined(p["target_roles"]))}{_area(E,"Excluded job title terms, comma-separated","excluded",_joined(p["excluded"]))}{_field(E,"Minimum monthly salary (optional)","minimum_salary",p["minimum_salary"],"number")}{_field(E,"Salary currency, e.g. PHP","currency",p["currency"])}<h3>Ranking weights (0–100 each)</h3>{_field(E,"Skill/topic overlap","skill_weight",weights[0],"number")}{_field(E,"Related role concepts","concept_weight",weights[1],"number")}{_field(E,"Exact target title","title_weight",weights[2],"number")}<p><small>Only submit information you confirm. Excluded terms and known conflicts are flagged separately.</small></p><button>Confirm and save</button></form></section><section><h2>Alternative roles to explore</h2><ul>{careers or "<li>Confirm a profile first.</li>"}</ul></section><section><form method="post" action="/profile/clear">{hidden()}<label><input style="width:auto" type="checkbox" name="confirm" value="yes" required> Clear my stored profile and skills</label><button>Delete profile</button></form></section><p><a href="/match">Analyze a job description</a></p>'

def result_html(m,E):
    score=f'{m["score"]}% estimated relevance' if m["score"] is not None else "Insufficient profile or job evidence"
    return f'<section><strong>{E(score)}</strong><p>{E(m["tier"])} · Evidence coverage {m["coverage"]}%</p><p>Matched terms: {E(_joined(m["matched"]) or "None confirmed")}</p><p>Related concepts: {E(_joined(m["related_concepts"]) or "None")}</p><p>Required terms matched: {E(_joined(m["required_matched"]) or "None confirmed")}</p><p>Unconfirmed requirements: {E(_joined(m["required_unconfirmed"]) or "None identified")}</p><p>Unconfirmed preferred terms: {E(_joined(m["preferred_unconfirmed"]) or "None identified")}</p><p>Known conflicts: {E("; ".join(m["conflicts"]) or "None established")}</p><p>Unknowns: {E("; ".join(m["unknown"]) or "None recorded")}</p><small>Local concept heuristic; not a hiring probability. Coverage is the weight of available ranking signals, not completeness of job requirements.</small></section>'

def match_html(E,hidden,draft=None,result=None,title="",confirmed=None):
    confirmed=confirmed or {}
    req=_joined(draft["required"]) if draft else _joined(confirmed.get("required",[])); pref=_joined(draft["preferred"]) if draft else _joined(confirmed.get("preferred",[]))
    proposed=f'<p>Other mentioned terms: {E(_joined(draft["mentioned"]) or "None")}. Review all candidates; extraction can miss context.</p>' if draft else ""
    geo_options="".join(f'<option value="{value}"{" selected" if value==confirmed.get("geo","unknown") else ""}>{label}</option>' for value,label in (("unknown","Unknown"),("compatible","Geographically compatible"),("conflict","Known conflict")))
    reviewed=" checked" if confirmed.get("requirements_reviewed") else ""
    return f'<p><a href="/profile/advanced">Professional profile</a> · <a href="/discover/live">Live discovery</a></p><h2>Analyze a job description</h2><section><p>Use a synthetic description or text you have permission to process. It is not persisted or sent to an external service.</p><form method="post" action="/match/draft">{hidden()}{_field(E,"Job title","title",title)}{_area(E,"Job description (up to 30,000 characters)","description")}<button>Suggest requirements</button></form></section><section><h2>Confirm job requirements</h2>{proposed}<form method="post" action="/match/score">{hidden()}{_field(E,"Job title","title",title)}{_area(E,"Mandatory skills (comma-separated)","required",req)}{_area(E,"Preferred skills (comma-separated)","preferred",pref)}{_field(E,"Minimum total experience if explicitly stated","min_years",confirmed.get("min_years"),"number")}{_area(E,"Required certifications","certifications",_joined(confirmed.get("certifications",[])))}<label>Geographic evidence<select name="geo">{geo_options}</select></label><label><input style="width:auto" type="checkbox" name="reviewed" value="yes"{reviewed}> I reviewed the full mandatory requirements</label><button>Compare to confirmed profile</button></form></section>{result_html(result,E) if result else ""}'
