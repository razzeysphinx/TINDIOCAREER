"""W04 single-user workspace with source-aware retention boundaries."""
import json, math, re, time
from datetime import date, datetime
from zoneinfo import ZoneInfo
from . import discovery, live

WORKSPACE_STATUSES=("Discovered","Saved","Interested","Preparing application","Applied","Under review","Interview scheduled","Assessment","Final interview","Offer received","Accepted","Rejected","Withdrawn","Archived")
POST_APPLICATION={"Applied","Under review","Interview scheduled","Assessment","Final interview","Offer received","Accepted","Rejected","Withdrawn"}
DEFAULT_SETTINGS={"country":"Philippines","work_mode":"Remote","employment_types":["Full-time","Part-time","Contract","Freelance"],"timezone":"Asia/Manila","reminders_enabled":False,"summary_frequency":"off","quiet_start":"21:00","quiet_end":"08:00"}

def _has_table(db,name):
    return db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name=?",(name,)).fetchone() is not None

def _ensure_application(db,saved_id,status="Saved",notes="",created=None):
    t=int(created if created is not None else time.time())
    db.execute("INSERT OR IGNORE INTO applications(saved_id,status,notes,created,updated) VALUES(?,?,?,?,?)",(saved_id,status,notes,t,t))
    row=db.execute("SELECT id,status FROM applications WHERE saved_id=?",(saved_id,)).fetchone()
    if row and not db.execute("SELECT 1 FROM application_events WHERE application_id=?",(row["id"],)).fetchone():
        db.execute("INSERT INTO application_events(application_id,old_status,new_status,detail,created) VALUES(?,NULL,?,?,?)",(row["id"],status,"Imported into W04 workspace",t))
    return row["id"]

def setup(db):
    discovery.setup(db)
    db.execute("PRAGMA foreign_keys=ON")
    db.executescript("""
    CREATE TABLE IF NOT EXISTS saved_opportunities (
      id INTEGER PRIMARY KEY, source TEXT NOT NULL CHECK(source IN ('manual','himalayas')),
      reference TEXT NOT NULL, label TEXT NOT NULL, created INTEGER NOT NULL, UNIQUE(source,reference));
    CREATE TABLE IF NOT EXISTS applications (
      id INTEGER PRIMARY KEY, saved_id INTEGER NOT NULL UNIQUE REFERENCES saved_opportunities(id) ON DELETE CASCADE,
      status TEXT NOT NULL DEFAULT 'Saved', applied_date TEXT, follow_up_date TEXT,
      recruiter_name TEXT NOT NULL DEFAULT '', recruiter_email TEXT NOT NULL DEFAULT '',
      offered_salary REAL, salary_currency TEXT NOT NULL DEFAULT '', notes TEXT NOT NULL DEFAULT '',
      created INTEGER NOT NULL, updated INTEGER NOT NULL);
    CREATE TABLE IF NOT EXISTS application_events (
      id INTEGER PRIMARY KEY, application_id INTEGER NOT NULL REFERENCES applications(id) ON DELETE CASCADE,
      old_status TEXT, new_status TEXT NOT NULL, detail TEXT NOT NULL DEFAULT '', created INTEGER NOT NULL);
    CREATE TABLE IF NOT EXISTS document_drafts (
      id INTEGER PRIMARY KEY, application_id INTEGER REFERENCES applications(id) ON DELETE SET NULL,
      kind TEXT NOT NULL, title TEXT NOT NULL, content TEXT NOT NULL, created INTEGER NOT NULL, updated INTEGER NOT NULL);
    CREATE TABLE IF NOT EXISTS saved_searches (
      id INTEGER PRIMARY KEY, name TEXT NOT NULL, query TEXT NOT NULL DEFAULT '', geo TEXT NOT NULL DEFAULT 'any',
      employment TEXT NOT NULL DEFAULT '', compatible_only INTEGER NOT NULL DEFAULT 0,
      min_salary REAL, currency TEXT NOT NULL DEFAULT '', created INTEGER NOT NULL);
    CREATE TABLE IF NOT EXISTS removed_opportunities (
      source TEXT NOT NULL, reference TEXT NOT NULL, PRIMARY KEY(source,reference));
    CREATE TABLE IF NOT EXISTS workspace_settings (
      id INTEGER PRIMARY KEY CHECK(id=1), payload TEXT NOT NULL, updated INTEGER NOT NULL);
    """)
    with db:
        columns={r["name"] for r in db.execute("PRAGMA table_info(saved_searches)")}
        if "use_preferences" not in columns:
            db.execute("ALTER TABLE saved_searches ADD COLUMN use_preferences INTEGER NOT NULL DEFAULT 0")
        if "sort_order" not in columns:
            db.execute("ALTER TABLE saved_searches ADD COLUMN sort_order TEXT NOT NULL DEFAULT 'match'")
        if _has_table(db,"jobs"):
            for row in db.execute("SELECT id,title,company,status FROM jobs").fetchall():
                if db.execute("SELECT 1 FROM removed_opportunities WHERE source=? AND reference=?",("manual",str(row["id"]))).fetchone(): continue
                label=(row["title"]+" — "+row["company"]).strip(" —")[:200]
                db.execute("INSERT OR IGNORE INTO saved_opportunities(source,reference,label,created) VALUES('manual',?,?,?)",(str(row["id"]),label,int(time.time())))
                saved=db.execute("SELECT id FROM saved_opportunities WHERE source='manual' AND reference=?",(str(row["id"]),)).fetchone()
                status=row["status"] if row["status"] in WORKSPACE_STATUSES else "Saved"
                _ensure_application(db,saved["id"],status,created=int(time.time()))
        if _has_table(db,"discovery_tracker"):
            for row in db.execute("SELECT reference,label,status,notes,created FROM discovery_tracker").fetchall():
                if db.execute("SELECT 1 FROM removed_opportunities WHERE source=? AND reference=?",("himalayas",row["reference"])).fetchone(): continue
                db.execute("INSERT OR IGNORE INTO saved_opportunities(source,reference,label,created) VALUES('himalayas',?,?,?)",(row["reference"],row["label"],row["created"]))
                saved=db.execute("SELECT id FROM saved_opportunities WHERE source='himalayas' AND reference=?",(row["reference"],)).fetchone()
                status=row["status"] if row["status"] in WORKSPACE_STATUSES else "Saved"
                _ensure_application(db,saved["id"],status,notes=row["notes"],created=row["created"])
        db.execute("INSERT OR IGNORE INTO workspace_settings(id,payload,updated) VALUES(1,?,?)",(json.dumps(DEFAULT_SETTINGS),int(time.time())))

def save_manual(db,job_id):
    setup(db)
    row=db.execute("SELECT id,title,company FROM jobs WHERE id=?",(job_id,)).fetchone()
    if not row: raise ValueError("That manually imported job no longer exists.")
    label=(row["title"]+" — "+row["company"]).strip(" —")[:200]
    with db:
        db.execute("DELETE FROM removed_opportunities WHERE source='manual' AND reference=?",(str(job_id),))
        db.execute("INSERT OR IGNORE INTO saved_opportunities(source,reference,label,created) VALUES('manual',?,?,?)",(str(job_id),label,int(time.time())))
        saved=db.execute("SELECT id FROM saved_opportunities WHERE source='manual' AND reference=?",(str(job_id),)).fetchone()
        _ensure_application(db,saved["id"])
    return db.execute("SELECT id FROM applications WHERE saved_id=?",(saved["id"],)).fetchone()["id"]

def save_live(db,guid,label,*,now=time.time):
    setup(db)
    discovery.detail_path(guid)
    label=label.strip()
    if not label or len(label)>200: raise ValueError("Enter your own short tracking label.")
    if not any(j["guid"]==guid for j in live.jobs(db,now=now)):
        raise discovery.PolicyDenied("This listing is no longer available in the fresh live catalog.")
    reference=live.ref(guid)
    with db:
        db.execute("DELETE FROM removed_opportunities WHERE source='himalayas' AND reference=?",(reference,))
        db.execute("INSERT OR IGNORE INTO saved_opportunities(source,reference,label,created) VALUES('himalayas',?,?,?)",(reference,label,int(now())))
        saved=db.execute("SELECT id FROM saved_opportunities WHERE source='himalayas' AND reference=?",(reference,)).fetchone()
        _ensure_application(db,saved["id"])
    return db.execute("SELECT id FROM applications WHERE saved_id=?",(saved["id"],)).fetchone()["id"]

def _live_map(db):
    try: rows=live.jobs(db)
    except discovery.DiscoveryError: rows=[]
    return {live.ref(j["guid"]):j for j in rows}

def items(db,*,include_archived=True):
    setup(db)
    live_map=_live_map(db)
    from . import intelligence
    profile=intelligence.read_profile(db)
    rows=db.execute("""SELECT s.*,a.id AS application_id,a.status,a.applied_date,a.follow_up_date,
      a.recruiter_name,a.recruiter_email,a.offered_salary,a.salary_currency,a.notes,
      a.created AS application_created,a.updated AS application_updated
      FROM saved_opportunities s JOIN applications a ON a.saved_id=s.id
      ORDER BY a.updated DESC,s.id DESC""").fetchall()
    result=[]
    for row in rows:
        if not include_archived and row["status"]=="Archived": continue
        j=None; manual=None
        if row["source"]=="manual":
            try: manual=db.execute("SELECT * FROM jobs WHERE id=?",(int(row["reference"]),)).fetchone()
            except (ValueError,TypeError): manual=None
        else: j=live_map.get(row["reference"])
        title=manual["title"] if manual else (j["title"] if j else row["label"])
        company=manual["company"] if manual else (j["company"] if j else ("Manual job unavailable" if row["source"]=="manual" else "Himalayas listing unavailable"))
        location=manual["location"] if manual else (", ".join(j["countries"] or []) if j and j["countries"] else ("Manual job unavailable" if row["source"]=="manual" else ("Geography unknown" if j is None else "Remote; restrictions not disclosed")))
        apply_url=manual["url"] if manual else (j["apply_url"] if j else None)
        salary=None; employment=None; geo="unknown"; matching=None
        if j:
            geo=j["geo"]; employment=j["employment"]
            if j["currency"] and j["period"] and (j["salary_min"] is not None or j["salary_max"] is not None):
                low,high=j["salary_min"],j["salary_max"]
                amount=f"{low}–{high}" if low is not None and high is not None else (f"From {low}" if low is not None else f"Up to {high}")
                salary=f'{j["currency"]} {amount} / {j["period"]}'
            matching=intelligence.match(profile,intelligence.from_listing(j)) if profile else None
        elif manual and profile:
            matching=intelligence.match(profile,intelligence.job_data(manual["title"],required=manual["skills"],geo="unknown",requirements_reviewed=True))
        result.append(dict(saved_id=row["id"],application_id=row["application_id"],source=row["source"],
          source_name="Himalayas" if row["source"]=="himalayas" else "Manual import",source_url=j["guid"] if j else None,label=row["label"],
          title=title,company=company,location=location,apply_url=apply_url,available=bool(manual or j),
          salary=salary,employment=employment,geo=geo,match=matching,status=row["status"],
          applied_date=row["applied_date"],follow_up_date=row["follow_up_date"],
          recruiter_name=row["recruiter_name"],recruiter_email=row["recruiter_email"],
          offered_salary=row["offered_salary"],salary_currency=row["salary_currency"],notes=row["notes"],
          updated=row["application_updated"],created=row["application_created"],
          categories=(j["categories"] if j else []),skills=(manual["skills"] if manual else "")))
    return result

def get_application(db,application_id):
    return next((x for x in items(db) if x["application_id"]==application_id),None)

def history(db,application_id):
    setup(db)
    return db.execute("SELECT * FROM application_events WHERE application_id=? ORDER BY created DESC,id DESC",(application_id,)).fetchall()

def update_application(db,application_id,*,status,confirm_applied=False,applied_date="",follow_up_date="",recruiter_name="",recruiter_email="",offered_salary="",salary_currency="",notes=""):
    setup(db)
    if status not in WORKSPACE_STATUSES: raise ValueError("Choose a valid application status.")
    for value,limit,label in ((recruiter_name,200,"Recruiter name"),(recruiter_email,254,"Recruiter email"),(notes,4000,"Notes")):
        if len(value)>limit: raise ValueError(f"{label} is too long.")
    if recruiter_email and not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+",recruiter_email): raise ValueError("Enter a valid recruiter email.")
    for value,label in ((applied_date,"application date"),(follow_up_date,"follow-up date")):
        if value:
            try: date.fromisoformat(value)
            except ValueError: raise ValueError(f"Enter a valid {label}.")
    salary=None
    if offered_salary:
        try: salary=float(offered_salary)
        except ValueError: raise ValueError("Enter a valid offered salary.")
        if not math.isfinite(salary) or salary<0 or salary>1e12: raise ValueError("Enter a valid offered salary.")
        if not re.fullmatch(r"[A-Z]{3}",salary_currency): raise ValueError("Use a three-letter currency code.")
    else: salary_currency=""
    row=db.execute("SELECT * FROM applications WHERE id=?",(application_id,)).fetchone()
    if not row: raise ValueError("Application not found.")
    old=row["status"]
    if status in POST_APPLICATION and old not in POST_APPLICATION and not confirm_applied:
        raise ValueError("Confirm that you actually submitted the application before moving it to Applied or a later stage.")
    if status in POST_APPLICATION and old not in POST_APPLICATION and not applied_date: applied_date=local_today(get_settings(db)).isoformat()
    t=int(time.time())
    with db:
        db.execute("""UPDATE applications SET status=?,applied_date=?,follow_up_date=?,recruiter_name=?,recruiter_email=?,
          offered_salary=?,salary_currency=?,notes=?,updated=? WHERE id=?""",
          (status,applied_date or None,follow_up_date or None,recruiter_name.strip(),recruiter_email.strip(),salary,salary_currency,notes,t,application_id))
        if old!=status:
            db.execute("INSERT INTO application_events(application_id,old_status,new_status,detail,created) VALUES(?,?,?,?,?)",
                       (application_id,old,status,notes.strip()[:1000],t))
        saved=db.execute("SELECT source,reference FROM saved_opportunities WHERE id=?",(row["saved_id"],)).fetchone()
        if saved["source"]=="manual":
            db.execute("UPDATE jobs SET status=? WHERE id=?",(status,int(saved["reference"])))
        elif _has_table(db,"discovery_tracker"):
            db.execute("UPDATE discovery_tracker SET status=?,notes=? WHERE reference=?",(status,notes,saved["reference"]))
    return get_application(db,application_id)

def update_legacy_status(db,source,reference,status,confirm_applied=False,notes=None):
    setup(db)
    record=db.execute("SELECT a.* FROM applications a JOIN saved_opportunities s ON a.saved_id=s.id WHERE s.source=? AND s.reference=?",(source,str(reference))).fetchone()
    if not record: raise ValueError("Save this opportunity again before updating its status.")
    return update_application(db,record["id"],status=status,confirm_applied=confirm_applied,
        applied_date=record["applied_date"] or "",follow_up_date=record["follow_up_date"] or "",
        recruiter_name=record["recruiter_name"],recruiter_email=record["recruiter_email"],
        offered_salary=str(record["offered_salary"]) if record["offered_salary"] is not None else "",
        salary_currency=record["salary_currency"],notes=record["notes"] if notes is None else notes)

def remove_saved(db,saved_id):
    setup(db)
    saved=db.execute("SELECT source,reference FROM saved_opportunities WHERE id=?",(saved_id,)).fetchone()
    if not saved: raise ValueError("Saved opportunity not found.")
    app=db.execute("SELECT id FROM applications WHERE saved_id=?",(saved_id,)).fetchone()
    with db:
        db.execute("INSERT OR IGNORE INTO removed_opportunities(source,reference) VALUES(?,?)",(saved["source"],saved["reference"]))
        if app: db.execute("DELETE FROM document_drafts WHERE application_id=?",(app["id"],))
        db.execute("DELETE FROM saved_opportunities WHERE id=?",(saved_id,))

def save_search(db,*,name,query="",geo="any",employment="",compatible_only=False,min_salary="",currency="",use_preferences=False,sort_order="match"):
    setup(db); name=name.strip()
    if not name or len(name)>100: raise ValueError("Give this saved search a name (up to 100 characters).")
    if len(query)>100 or len(employment)>40: raise ValueError("Search filter is too long.")
    if geo not in ("any","compatible","conflict","unknown"): raise ValueError("Invalid geography filter.")
    if employment not in ("","Full Time","Part Time","Contract","Freelance","Temporary","Internship"): raise ValueError("Invalid employment filter.")
    if sort_order not in ("match","newest"): raise ValueError("Invalid sort order.")
    salary=None
    if min_salary:
        try: salary=float(min_salary)
        except ValueError: raise ValueError("Enter a valid minimum salary.")
        if not math.isfinite(salary) or not 0<=salary<=1e12 or not re.fullmatch(r"[A-Z]{3}",currency): raise ValueError("Enter a valid salary and three-letter currency.")
    with db:
        db.execute("INSERT INTO saved_searches(name,query,geo,employment,compatible_only,min_salary,currency,created,use_preferences,sort_order) VALUES(?,?,?,?,?,?,?,?,?,?)",
          (name,query.strip(),geo,employment.strip(),int(bool(compatible_only)),salary,currency if salary is not None else "",int(time.time()),int(bool(use_preferences)),sort_order))
    return db.execute("SELECT last_insert_rowid()").fetchone()[0]

def searches(db):
    setup(db)
    return db.execute("SELECT * FROM saved_searches ORDER BY created DESC,id DESC").fetchall()

def remove_search(db,search_id):
    setup(db)
    with db: db.execute("DELETE FROM saved_searches WHERE id=?",(search_id,))

def get_settings(db):
    setup(db); row=db.execute("SELECT payload FROM workspace_settings WHERE id=1").fetchone()
    result=dict(DEFAULT_SETTINGS)
    if row:
        try: result.update(json.loads(row["payload"]))
        except (ValueError,TypeError): pass
    return result

def update_settings(db,*,country,work_mode,employment_types,timezone,reminders_enabled,summary_frequency,quiet_start,quiet_end):
    if work_mode not in ("Remote","Hybrid","On-site","Any"): raise ValueError("Choose a valid work mode.")
    if len(country)>80 or not country.strip(): raise ValueError("Enter a country or choose Any.")
    allowed=("Full-time","Part-time","Contract","Freelance","Temporary","Internship")
    types=[x for x in employment_types if x in allowed]
    if len(types)!=len(set(types)): raise ValueError("Duplicate employment types.")
    if timezone not in ("Asia/Manila","UTC","America/New_York","Europe/London","Asia/Singapore","Australia/Sydney"): raise ValueError("Choose a supported time zone.")
    if summary_frequency not in ("off","daily","weekly"): raise ValueError("Choose a valid summary frequency.")
    for value in (quiet_start,quiet_end):
        if not re.fullmatch(r"(?:[01]\d|2[0-3]):[0-5]\d",value): raise ValueError("Use HH:MM for quiet hours.")
    payload=dict(country=country.strip(),work_mode=work_mode,employment_types=types,timezone=timezone,
      reminders_enabled=bool(reminders_enabled),summary_frequency=summary_frequency,quiet_start=quiet_start,quiet_end=quiet_end)
    setup(db)
    with db: db.execute("UPDATE workspace_settings SET payload=?,updated=? WHERE id=1",(json.dumps(payload),int(time.time())))

def local_today(settings):
    return datetime.now(ZoneInfo(settings["timezone"])).date()

def due_reminders(db,*,today=None):
    if not get_settings(db)["reminders_enabled"]: return []
    today=today or local_today(get_settings(db)); end=today.toordinal()+3
    return [x for x in items(db) if x["follow_up_date"] and date.fromisoformat(x["follow_up_date"]).toordinal()<=end and x["status"] not in ("Archived","Accepted","Rejected","Withdrawn")]

def dashboard(db):
    rows=items(db)
    return dict(total=len(rows),
      saved=sum(1 for x in rows if x["status"] in ("Discovered","Saved","Interested","Preparing application")),
      applied=sum(1 for x in rows if x["status"] in ("Applied","Under review","Assessment","Interview scheduled","Final interview","Offer received")),
      interviews=sum(1 for x in rows if x["status"] in ("Interview scheduled","Assessment","Final interview")),
      offers=sum(1 for x in rows if x["status"] in ("Offer received","Accepted")),
      reminders=len(due_reminders(db)),recent=rows[:5])

DOCUMENT_KINDS=("cover-letter","recruiter-message","follow-up","interview-prep","user-document")

def save_draft(db,*,application_id=None,kind,title,content):
    setup(db)
    if kind not in DOCUMENT_KINDS: raise ValueError("Invalid document type.")
    if not title.strip() or len(title)>200 or not content.strip() or len(content)>20000: raise ValueError("Draft title or content is invalid.")
    if application_id is not None and not db.execute("SELECT 1 FROM applications WHERE id=?",(application_id,)).fetchone(): raise ValueError("Application not found.")
    t=int(time.time())
    with db:
        db.execute("INSERT INTO document_drafts(application_id,kind,title,content,created,updated) VALUES(?,?,?,?,?,?)",(application_id,kind,title.strip(),content,t,t))
    return db.execute("SELECT last_insert_rowid()").fetchone()[0]

def drafts(db,application_id=None):
    setup(db)
    if application_id is None: return db.execute("SELECT * FROM document_drafts ORDER BY updated DESC,id DESC").fetchall()
    return db.execute("SELECT * FROM document_drafts WHERE application_id=? ORDER BY updated DESC,id DESC",(application_id,)).fetchall()

def get_draft(db,draft_id):
    setup(db)
    return db.execute("SELECT * FROM document_drafts WHERE id=?",(draft_id,)).fetchone()

def export_rows(db):
    return items(db)

def preference_matches(job,settings):
    """Opt-in filters for the current Philippines-scoped remote source only."""
    country=settings["country"].strip().casefold()
    if country not in ("any","philippines","the philippines","ph"): return False
    if country!="any" and job["geo"]!="compatible": return False
    if settings["work_mode"] not in ("Remote","Any"): return False
    normalize=lambda value: " ".join((value or "").casefold().replace("-"," ").split())
    allowed={normalize(value) for value in settings["employment_types"]}
    return not allowed or normalize(job["employment"]) in allowed


def update_draft(db,draft_id,*,title,content):
    setup(db)
    if not title.strip() or len(title)>200 or not content.strip() or len(content)>20000:
        raise ValueError("Draft title or content is invalid.")
    with db:
        if not db.execute("UPDATE document_drafts SET title=?,content=?,updated=? WHERE id=?",(title.strip(),content,int(time.time()),draft_id)).rowcount:
            raise ValueError("Draft not found.")

def delete_draft(db,draft_id):
    setup(db)
    with db:
        if not db.execute("DELETE FROM document_drafts WHERE id=?",(draft_id,)).rowcount:
            raise ValueError("Draft not found.")
