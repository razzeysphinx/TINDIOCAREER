"""W03 local evidence-aware résumé and role matching.

No network calls, paid models, training, or inferred credentials. Concept overlap
is a small curated semantic heuristic, not a learned embedding or hiring prediction.
"""
import json
import math
import re
from .core import SKILLS, split_skills

VERSION="local-concepts-v1"
# Canonical aliases are deliberately conservative; related skills are not equivalent.
ALIASES={
    "postgres":"postgresql","postgres sql":"postgresql","js":"javascript",
    "ts":"typescript","react.js":"react","reactjs":"react","nodejs":"node.js",
    "ms excel":"excel","microsoft excel":"excel","google spreadsheet":"google sheets",
    "search engine optimization":"seo","application programming interface":"api",
    "apis":"api","customer support":"customer service","technical support":"technical support",
    "crm":"crm","customer relationship management":"crm","qa":"quality assurance",
    "quality assurance":"quality assurance","accounts payable":"accounts payable",
    "accounts receivable":"accounts receivable","quickbooks":"quickbooks",
    "adobe premiere pro":"premiere pro","premiere pro":"premiere pro",
    "capcut":"capcut","adobe photoshop":"photoshop","photoshop":"photoshop",
    "wordpress":"wordpress","html":"html","css":"css","git":"git",
    "power bi":"power bi","tableau":"tableau","hubspot":"hubspot","salesforce":"salesforce",
    "lead generation":"lead generation","appointment setting":"appointment setting",
    "email management":"email management","calendar management":"calendar management",
    "workflow automation":"automation","process automation":"automation",
    "rest api":"api","rest apis":"api","restful api":"api","software testing":"quality assurance",
    "financial reporting":"financial reporting","content writing":"copywriting",
    "administrative support":"administrative support","data entry":"data entry",
    "digital marketing":"digital marketing","social media management":"social media management",
    "paid advertising":"paid advertising","machine learning":"machine learning",
    "linux":"linux","aws":"aws","kubernetes":"kubernetes","figma":"figma",
    "customer success":"customer success","technical writing":"technical writing",
    "recruitment":"recruitment","human resources":"human resources","payroll":"payroll",
    "accounting":"accounting","financial analysis":"financial analysis","illustrator":"illustrator",
    "video production":"video production","motion graphics":"motion graphics","ui design":"ui design",
    "ux design":"ux design","user research":"user research","project coordination":"project coordination",
    "agile":"agile","scrum":"scrum","jira":"jira","notion":"notion","slack":"slack",
}
VOCAB={x:x for x in SKILLS}|ALIASES
# Each concept has separate title phrases and associated skills. Shared concepts
# indicate adjacency, never certification or proof of a specific skill.
CONCEPTS={
    "software engineering":(("software engineer","software developer","full stack developer","full-stack developer","backend engineer","backend developer","frontend engineer","frontend developer","web developer","application developer"),("python","javascript","typescript","react","next.js","node.js","fastapi","html","css","git","github","docker","api","wordpress","sql")),
    "automation":(("automation engineer","automation specialist","workflow specialist","integration engineer","process automation specialist","ai automation specialist","rpa developer","business systems specialist"),("automation","n8n","zapier","api","python")),
    "data analytics":(("data analyst","business intelligence analyst","bi analyst","reporting analyst","analytics specialist","data scientist","business analyst"),("data analysis","sql","excel","power bi","tableau","python","machine learning","google sheets")),
    "customer operations":(("customer support specialist","customer service representative","customer success manager","support agent","help desk specialist","customer experience specialist","technical support specialist"),("customer service","customer success","technical support","crm","communication","hubspot","salesforce")),
    "administration":(("virtual assistant","executive assistant","administrative assistant","operations assistant","office coordinator","administrative coordinator","personal assistant","data entry specialist"),("virtual assistant","administrative support","calendar management","email management","data entry","google sheets","excel","communication","notion")),
    "sales":(("sales representative","sales development representative","business development representative","appointment setter","lead generation specialist","account executive","sales associate"),("sales","lead generation","appointment setting","crm","hubspot","salesforce","communication")),
    "marketing":(("digital marketing specialist","seo specialist","content strategist","copywriter","social media manager","marketing coordinator","performance marketer"),("seo","copywriting","digital marketing","social media management","paid advertising","canva")),
    "creative production":(("video editor","motion designer","graphic designer","visual designer","content creator","video producer"),("video editing","video production","premiere pro","capcut","motion graphics","photoshop","illustrator","canva")),
    "product design":(("product designer","ui designer","ux designer","ui ux designer","user experience designer","ux researcher"),("figma","ui design","ux design","user research","photoshop")),
    "finance":(("bookkeeper","accountant","accounts payable specialist","accounts receivable specialist","finance analyst","financial analyst","payroll specialist"),("bookkeeping","accounting","quickbooks","accounts payable","accounts receivable","financial reporting","financial analysis","payroll","excel")),
    "delivery":(("project manager","project coordinator","scrum master","delivery manager","operations manager","program coordinator"),("project management","project coordination","agile","scrum","jira","communication")),
    "people operations":(("recruiter","talent acquisition specialist","human resources specialist","hr coordinator","recruitment coordinator"),("recruitment","human resources","communication","payroll")),
    "infrastructure":(("devops engineer","cloud engineer","site reliability engineer","systems administrator","platform engineer"),("linux","aws","docker","kubernetes","git","github")),
    "quality":(("qa engineer","quality assurance analyst","software tester","test engineer","quality assurance specialist"),("quality assurance","python","jira","api")),
}
TITLE_TERMS=sorted({t for titles,_ in CONCEPTS.values() for t in titles},key=lambda x:(-len(x),x))
TOKEN=re.compile(r"(?<![\w])({})(?![\w])".format("|".join(re.escape(x) for x in sorted(VOCAB,key=lambda x:(-len(x),x)))),re.I)
ROLE_TOKEN=re.compile(r"(?<![\w])({})(?![\w])".format("|".join(re.escape(x) for x in TITLE_TERMS)),re.I)
NEG=re.compile(r"\b(?:no|not|without|never|lack(?:s|ing)?|unfamiliar with|learning|want to learn|interested in|aspiring)\b",re.I)
# This is intentionally a conservative, line/clause-based negation heuristic.
def _mentions(text, pattern, aliases):
    found=set()
    for part in re.split(r"[\n;]|[.!?](?=\s|$)|\bbut\b",text[:100000],flags=re.I):
        for m in pattern.finditer(part):
            prefix=part[max(0,m.start()-80):m.start()]
            if NEG.search(prefix): continue
            found.add(aliases.get(m.group().lower(),m.group().lower()))
    return sorted(found)

def normalize_skills(text):
    return sorted({VOCAB.get(x,x) for x in split_skills(text)})

def detected_skills(text):
    return _mentions(text,TOKEN,VOCAB)

def detected_roles(text):
    return _mentions(text,ROLE_TOKEN,{})

def extract_profile(text):
    """Review draft only. Do not retain raw text, names, contacts or snippets."""
    text=text[:100000]
    skills=detected_skills(text)
    # Suggest roles only from short role-like lines; never infer a held title from skills.
    roles=set()
    for line in text.splitlines():
        if len(line.strip())<=110 and not re.search(r"\b(?:seeking|objective|target|aspiring|looking for|interested in)\b",line,re.I):
            roles.update(detected_roles(line))
    # Explicit total-years claims only; no summing overlapping jobs or guessing dates.
    years=[]
    for line in text.splitlines():
        if NEG.search(line): continue
        for match in re.finditer(r"\b(\d{1,2}(?:\.\d)?)\+?\s+years?\s+(?:of\s+)?(?:total\s+|professional\s+|work\s+)?experience\b",line,re.I):
            value=float(match.group(1))
            if 0<=value<=60: years.append(value)
    # Multiple distinct claims can refer to different fields: do not select one.
    experience=years[0] if years and len(set(years))==1 else None
    # Education and certification cues are shown as a prompt, not inferred facts.
    review_education=bool(re.search(r"\b(?:education|bachelor|master|degree|diploma)\b",text,re.I))
    review_certification=bool(re.search(r"\b(?:certifications?|certified|licen[cs]e)\b",text,re.I))
    return dict(skills=skills,roles=sorted(roles)[:15],years=experience,
                review_education=review_education,review_certification=review_certification)

def _clean_list(value,max_items=30,max_len=100):
    if not isinstance(value,str) or len(value)>5000: raise ValueError("Field is too long")
    return sorted({x.strip().casefold() for x in value.split(",") if x.strip() and len(x.strip())<=max_len})[:max_items]

def _years(value):
    if value is None or value=="": return None
    try: result=float(value)
    except (ValueError,TypeError): raise ValueError("Years must be a number from 0 to 60")
    if not math.isfinite(result) or not 0<=result<=60: raise ValueError("Years must be a number from 0 to 60")
    return result

def profile_data(skills="",roles="",years="",education="",certifications="",not_held="",target_roles="",excluded="",minimum_salary="",currency="",weights=None):
    if len(skills)>10000 or len(not_held)>10000: raise ValueError("Skills field too long")
    confirmed=normalize_skills(skills); absent=normalize_skills(not_held)
    if set(confirmed)&set(absent): raise ValueError("A skill cannot be both confirmed and explicitly not held")
    if len(education)>300: raise ValueError("Education field too long")
    salary=None
    if minimum_salary not in ("",None):
        try: salary=float(minimum_salary)
        except (ValueError,TypeError): raise ValueError("Invalid minimum monthly salary")
        if not math.isfinite(salary) or not 0<=salary<=1e12: raise ValueError("Invalid minimum monthly salary")
        if not re.fullmatch("[A-Z]{3}",currency): raise ValueError("Choose a three-letter currency for minimum salary")
    weights=weights or [55,35,10]
    if len(weights)!=3 or any(type(w) not in (int,float) or not math.isfinite(w) or w<0 or w>100 for w in weights) or sum(weights)<=0:
        raise ValueError("Invalid matching weights")
    return dict(skills=confirmed,roles=_clean_list(roles),years=_years(years),education=education.strip(),
                certifications=_clean_list(certifications),not_held=absent,target_roles=_clean_list(target_roles),
                excluded=_clean_list(excluded),minimum_salary=salary,currency=currency if salary is not None else "",
                weights=weights)

def setup(db):
    db.execute("""CREATE TABLE IF NOT EXISTS profile_details (
        id INTEGER PRIMARY KEY CHECK(id=1), details TEXT NOT NULL, version INTEGER NOT NULL)""")
    db.execute("""CREATE TABLE IF NOT EXISTS profile_snapshots (
        id INTEGER PRIMARY KEY, name TEXT NOT NULL, payload TEXT NOT NULL,
        created TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP)""")
    db.commit()

def read_profile(db):
    setup(db)
    base=db.execute("SELECT skills FROM profile WHERE id=1").fetchone()
    row=db.execute("SELECT details,version FROM profile_details WHERE id=1").fetchone()
    p=profile_data(skills=base["skills"] if base else "")
    if row:
        p.update(json.loads(row["details"]))
        # Existing profile.skills remains the sole source of confirmed skills.
        p["skills"]=normalize_skills(base["skills"] if base else "")
        p["not_held"]=[x for x in p["not_held"] if x not in p["skills"]]
    p["version"]=row["version"] if row else 0
    return p

def save_profile(db,p):
    setup(db)
    details={k:v for k,v in p.items() if k not in ("skills","version")}
    with db:
        db.execute("INSERT INTO profile VALUES(1,?) ON CONFLICT(id) DO UPDATE SET skills=excluded.skills",(",".join(p["skills"]),))
        db.execute("""INSERT INTO profile_details VALUES(1,?,1)
          ON CONFLICT(id) DO UPDATE SET details=excluded.details,version=profile_details.version+1""",(json.dumps(details,allow_nan=False),))

def clear_profile(db):
    setup(db)
    with db:
        db.execute("DELETE FROM profile_snapshots")
        db.execute("DELETE FROM profile_details")
        db.execute("DELETE FROM profile")

def concepts(roles,skills):
    """Sparse, curated concept vector. No external embeddings or learned model."""
    result={}
    skillset=set(skills)
    title_set=set(detected_roles(" ; ".join(roles)))|set(roles)
    for name,(titles,related) in CONCEPTS.items():
        # A held or targeted title is stronger evidence than generic tool overlap.
        title=1.0 if title_set.intersection(titles) else 0.0
        overlap=len(skillset.intersection(related))
        weight=title+min(1.0,overlap/3)*0.65
        if weight: result[name]=weight
    return result

def cosine(a,b):
    denom=math.sqrt(sum(x*x for x in a.values())*sum(x*x for x in b.values()))
    return sum(x*b.get(k,0) for k,x in a.items())/denom if denom else None

def career_options(p):
    held=set(p["roles"]); confirmed=set(p["skills"])
    cv=concepts(p["roles"],confirmed)
    choices=[]
    for domain,value in sorted(cv.items(),key=lambda t:(-t[1],t[0])):
        titles,related=CONCEPTS[domain]
        support=sorted(confirmed.intersection(related))
        if not support and not held.intersection(titles): continue
        for title in titles[:3]:
            if title not in held:
                choices.append(dict(title=title,domain=domain,skills=support,kind="Explore, not a qualification claim"))
    return choices[:8]

def description_draft(text):
    """Suggest candidates for user confirmation, not an authoritative requirements parser."""
    if not isinstance(text,str) or len(text)>30000: raise ValueError("Description must be at most 30,000 characters")
    required=set(); preferred=set()
    for line in text.splitlines():
        if re.search(r"\b(?:preferred|nice to have|bonus|desirable|optional|not required)\b",line,re.I):
            preferred.update(detected_skills(line))
        elif re.search(r"\b(?:required|requirements?|must have|mandatory|minimum)\b",line,re.I):
            required.update(detected_skills(line))
    return {"required":sorted(required-preferred),"preferred":sorted(preferred-required),
            "mentioned":detected_skills(text)}

def job_data(title, categories="", required="",preferred="",min_years="",certifications="",geo="unknown",requirements_reviewed=False,salary_max=None,currency=None,period=None):
    if not isinstance(title,str) or not title.strip() or len(title)>300: raise ValueError("Enter a job title up to 300 characters")
    if geo not in ("compatible","conflict","unknown"): raise ValueError("Invalid geography state")
    if len(categories)>5000 or len(required)>5000 or len(preferred)>5000: raise ValueError("Skill field too long")
    req=normalize_skills(required); pref=normalize_skills(preferred)
    return dict(title=title.strip(),categories=normalize_skills(categories),required=req,preferred=[x for x in pref if x not in req],
                min_years=_years(min_years),certifications=_clean_list(certifications),geo=geo,
                requirements_reviewed=bool(requirements_reviewed),salary_max=salary_max,currency=currency,period=period)

def from_listing(j):
    # Categories are topics only; the adapter does not retain job descriptions.
    return job_data(j["title"],categories=",".join(j.get("categories") or []),geo=j.get("geo","unknown"),
                    salary_max=j.get("salary_max"),currency=j.get("currency"),period=j.get("period"))

def match(p,j):
    skills=set(p["skills"]); req=set(j["required"]); pref=set(j["preferred"]); cats=set(j["categories"])
    missing=req-skills
    known_missing=missing.intersection(p["not_held"])
    conflicts=[]; unknown=[]
    if j["geo"]=="conflict": conflicts.append("Known geographic restriction")
    elif j["geo"]=="unknown": unknown.append("Geographic compatibility not established")
    else: unknown.append("Geography compatible only; legal work eligibility not verified")
    if known_missing: conflicts.append("Explicitly not held: "+", ".join(sorted(known_missing)))
    if missing-known_missing: unknown.append("Required skills not confirmed: "+", ".join(sorted(missing-known_missing)))
    if j["min_years"] is not None:
        if p["years"] is None: unknown.append("Experience not confirmed")
        elif p["years"]<j["min_years"]: conflicts.append("Confirmed total experience below stated minimum")
    else: unknown.append("Minimum experience not established")
    cert_missing=set(j["certifications"])-set(p["certifications"])
    if cert_missing: unknown.append("Required credentials not confirmed: "+", ".join(sorted(cert_missing)))
    if not j["requirements_reviewed"]: unknown.append("Full mandatory requirements not reviewed")
    excludes=[x for x in p["excluded"] if re.search(r"(?<![\w])"+re.escape(x)+r"(?![\w])",j["title"].casefold())]
    if excludes: conflicts.append("Excluded title term: "+", ".join(excludes))
    if p["minimum_salary"] is not None:
        if j["salary_max"] is not None and j["currency"]==p["currency"] and j["period"]=="monthly":
            if j["salary_max"]<p["minimum_salary"]: conflicts.append("Disclosed monthly maximum below your minimum")
        else: unknown.append("Comparable monthly salary not established")
    # Use only evidence that exists. Missing requirements are not scored as a pass.
    topic=req|pref|cats
    exact=len(skills&topic)/len(topic) if topic and skills else (0.0 if topic and p["roles"] else None)
    similarity=cosine(concepts(p["roles"]+p["target_roles"],skills),concepts([j["title"]],topic))
    title_targets=p["target_roles"] or p["roles"]
    direct=1.0 if j["title"].casefold() in title_targets else (0.0 if title_targets else None)
    parts=[exact,similarity,direct]; weights=p["weights"]
    present=[(v,w) for v,w in zip(parts,weights) if v is not None and w>0]
    score=round(100*sum(v*w for v,w in present)/sum(w for _,w in present)) if present else None
    coverage=round(100*sum(w for _,w in present)/sum(weights))
    # A hard conflict always overrides relevance, and no unknown eligibility becomes a strong qualification claim.
    if conflicts: tier="conflict"
    elif score is None: tier="insufficient"
    elif score>=70: tier="high relevance — review eligibility"
    elif score>=35: tier="explore"
    else: tier="lower relevance"
    return dict(score=score,coverage=coverage,tier=tier,conflicts=conflicts,unknown=unknown,
                matched=sorted(skills&topic),required_matched=sorted(skills&req),required_unconfirmed=sorted(missing),
                preferred_unconfirmed=sorted(pref-skills),related_concepts=sorted(set(concepts(p["roles"]+p["target_roles"],skills))&set(concepts([j["title"]],topic))),
                version=VERSION)

def rank_listings(p,rows):
    ranked=[(j,match(p,from_listing(j))) for j in rows]
    return sorted(ranked,key=lambda pair:(bool(pair[1]["conflicts"]),pair[1]["score"] is None,-(pair[1]["score"] or 0),pair[0]["title"].casefold(),pair[0]["guid"]))


def profile_snapshots(db):
    setup(db)
    return db.execute("SELECT id,name,created FROM profile_snapshots ORDER BY id DESC").fetchall()

def save_snapshot(db,name):
    name=name.strip()
    if not name or len(name)>100: raise ValueError("Enter a version name up to 100 characters.")
    profile=read_profile(db)
    if not db.execute("SELECT 1 FROM profile WHERE id=1").fetchone():
        raise ValueError("Confirm your professional profile before saving a version.")
    with db:
        if db.execute("SELECT count(*) FROM profile_snapshots").fetchone()[0]>=30:
            raise ValueError("Keep up to 30 versions; delete an older version first.")
        cur=db.execute("INSERT INTO profile_snapshots(name,payload) VALUES(?,?)",(name,json.dumps(profile,allow_nan=False)))
        return cur.lastrowid

def get_snapshot(db,snapshot_id):
    setup(db)
    row=db.execute("SELECT * FROM profile_snapshots WHERE id=?",(snapshot_id,)).fetchone()
    if not row: raise ValueError("Profile version not found.")
    return row, json.loads(row["payload"])

def restore_snapshot(db,snapshot_id):
    _,p=get_snapshot(db,snapshot_id)
    # Revalidate stored fields with the same contract as the normal confirmation form.
    checked=profile_data(",".join(p["skills"]),",".join(p["roles"]),p["years"],
        p["education"],",".join(p["certifications"]),",".join(p["not_held"]),
        ",".join(p["target_roles"]),",".join(p["excluded"]),p["minimum_salary"],p["currency"],p["weights"])
    save_profile(db,checked)

def delete_snapshot(db,snapshot_id):
    setup(db)
    with db:
        if not db.execute("DELETE FROM profile_snapshots WHERE id=?",(snapshot_id,)).rowcount:
            raise ValueError("Profile version not found.")
