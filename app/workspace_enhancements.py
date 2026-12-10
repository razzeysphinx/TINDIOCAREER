"""Tenant-owned milestones, analytics and dismissible in-app match alerts."""
import hashlib,json,re
from datetime import date,timedelta
from . import intelligence as ai
from .postgres_workspace import validate_profile,money

def milestones(repo,ident):
    repo.detail(ident)
    return {kind:due for kind,due in repo.conn.execute("SELECT kind,due_date FROM career.application_milestones WHERE user_id=%s AND application_id=%s",(repo.user_id,ident))}

def save_milestones(repo,ident,*,deadline="",interview=""):
    repo.detail(ident)
    for kind,value in (("deadline",deadline),("interview",interview)):
        if value:
            due=date.fromisoformat(value)
            repo.conn.execute("""INSERT INTO career.application_milestones(user_id,application_id,kind,due_date)
               VALUES(%s,%s,%s,%s) ON CONFLICT(user_id,application_id,kind) DO UPDATE SET due_date=excluded.due_date""",(repo.user_id,ident,kind,due))
        else:
            repo.conn.execute("DELETE FROM career.application_milestones WHERE user_id=%s AND application_id=%s AND kind=%s",(repo.user_id,ident,kind))

def analytics(repo):
    statuses=repo.conn.execute("SELECT status,count(*) FROM career.applications WHERE user_id=%s GROUP BY status ORDER BY status",(repo.user_id,)).fetchall()
    activity=repo.conn.execute("""SELECT (created_at AT TIME ZONE %s)::date AS day,count(*)
      FROM career.application_events WHERE user_id=%s AND created_at>=now()-interval '30 days'
      GROUP BY day ORDER BY day""",(repo.settings()["timezone"],repo.user_id)).fetchall()
    return {"status":statuses,"activity":activity}

def key_for(row,reason,profile):
    return hashlib.sha256(json.dumps([str(row["id"]),row["title"],row["skills"],reason,profile],sort_keys=True,default=str).encode()).hexdigest()

def alerts(repo):
    if not repo.settings()["reminders_enabled"]: return []
    profile=repo.read_profile()
    if profile is None: return []
    profile=validate_profile(profile)
    dismissed={r[0] for r in repo.conn.execute("SELECT fingerprint FROM career.alert_dismissals WHERE user_id=%s",(repo.user_id,))}
    searches=repo.searches()
    result=[]
    for row in repo.items():
        if row["source"]!="manual" or row["status"] not in ("Saved","Interested","Discovered","Preparing application"): continue
        score=ai.match(profile,ai.job_data(row["title"],categories=row["skills"] or ""))
        reasons=[]
        if score["score"] is not None and score["score"]>=70 and not score["conflicts"]: reasons.append("High estimated relevance")
        for search in searches:
            # Manual imports lack verified country, salary and employment. Never
            # turn unknown conditions into a successful saved-filter match.
            if search["geo"]!="any" or search["compatible_only"] or search["employment"] or search["min_salary"] is not None or search["use_preferences"]: continue
            if search["query"] and search["query"].casefold() in (row["title"]+" "+row["company"]+" "+(row["skills"] or "")).casefold():
                reasons.append("Saved search: "+search["name"])
        for reason in reasons:
            fingerprint=key_for(row,reason,profile)
            if fingerprint not in dismissed:
                result.append({"fingerprint":fingerprint,"application_id":row["id"],"label":row["label"],"reason":reason})
                if len(result)>=50: return result
    return result

def dismiss(repo,fingerprint):
    if not isinstance(fingerprint,str) or not re.fullmatch("[a-f0-9]{64}",fingerprint): raise ValueError("Invalid alert reference")
    if not any(x["fingerprint"]==fingerprint for x in alerts(repo)): raise LookupError("Alert unavailable")
    repo.conn.execute("INSERT INTO career.alert_dismissals(user_id,fingerprint) VALUES(%s,%s) ON CONFLICT DO NOTHING",(repo.user_id,fingerprint))
