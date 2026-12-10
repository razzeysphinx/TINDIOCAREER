"""Operator-triggered private reminder summaries with no job/provider text.

Generic aggregate counts only. External sends are off by default. A durable
reservation is written before sending; ambiguous failures are not retried.
"""
import os,re,json,smtplib,ssl
from email.message import EmailMessage
from datetime import datetime,timezone
from zoneinfo import ZoneInfo
from . import workspace,discovery as d
from .integration_http import request_json,IntegrationError

def setup(db):
    db.execute("""CREATE TABLE IF NOT EXISTS integration_delivery(
      channel TEXT NOT NULL,period TEXT NOT NULL,created INTEGER NOT NULL,
      state TEXT NOT NULL CHECK(state IN ('reserved','sent','uncertain')),
      PRIMARY KEY(channel,period))""")
    db.commit()

def quiet(settings,now):
    current=now.astimezone(ZoneInfo(settings["timezone"])).strftime("%H:%M")
    start,end=settings["quiet_start"],settings["quiet_end"]
    if start==end: return False
    return start<=current<end if start<end else current>=start or current<end

def _telegram(text,request=request_json):
    token=os.getenv("CAREER_TELEGRAM_TOKEN","")
    chat=os.getenv("CAREER_TELEGRAM_CHAT_ID","")
    if not re.fullmatch(r"[0-9]{5,20}:[A-Za-z0-9_-]{20,100}",token) or not re.fullmatch(r"[1-9][0-9]{0,19}",chat):
        raise IntegrationError("Private Telegram delivery not configured.")
    body=json.dumps({"chat_id":chat,"text":text,"allow_paid_broadcast":False}).encode()
    response=request("https://api.telegram.org/bot"+token+"/sendMessage",data=body,headers={"Content-Type":"application/json"},timeout=15)
    if response.get("ok") is not True: raise IntegrationError("Telegram delivery not confirmed.")

def _email(text):
    host=os.getenv("CAREER_SMTP_HOST","")
    user=os.getenv("CAREER_SMTP_USER","")
    password=os.getenv("CAREER_SMTP_PASSWORD","")
    recipient=os.getenv("CAREER_EMAIL_TO","")
    if not re.fullmatch(r"[A-Za-z0-9.-]{1,253}",host) or not user or not password:
        raise IntegrationError("SMTP delivery not configured.")
    if any(not re.fullmatch(r"[^@\s<>;,]+@[^@\s<>;,]+\.[^@\s<>;,]+",v) for v in (user,recipient)):
        raise IntegrationError("Configure a single private recipient and email sender.")
    msg=EmailMessage(); msg["Subject"]="TINDIOCAREER reminder"; msg["From"]=user; msg["To"]=recipient
    msg.set_content(text)
    try:
        with smtplib.SMTP_SSL(host,465,timeout=15,context=ssl.create_default_context()) as smtp:
            smtp.login(user,password)
            refused=smtp.send_message(msg,from_addr=user,to_addrs=[recipient])
            if refused: raise IntegrationError("Email delivery not confirmed.")
    except (OSError,smtplib.SMTPException):
        raise IntegrationError("Email delivery not confirmed.") from None

def tick(db,*,now=None,senders=None):
    if os.getenv("CAREER_ENABLE_NOTIFICATIONS")!="yes": return {"outcome":"disabled"}
    settings=workspace.get_settings(db)
    frequency=settings["summary_frequency"]
    if not settings["reminders_enabled"] or frequency not in ("daily","weekly"): return {"outcome":"unsubscribed"}
    now=now or datetime.now(timezone.utc)
    if now.tzinfo is None: raise ValueError("Timezone-aware time required.")
    if quiet(settings,now): return {"outcome":"quiet hours"}
    local=now.astimezone(ZoneInfo(settings["timezone"]))
    period=local.date().isoformat() if frequency=="daily" else "%04d-W%02d"%local.isocalendar()[:2]
    period=frequency+":"+period
    count=len(workspace.due_reminders(db,today=local.date()))
    if not count: return {"outcome":"nothing due"}
    channels=os.getenv("CAREER_NOTIFICATION_CHANNELS","").split(",")
    if not channels or any(x not in ("email","telegram") for x in channels) or len(set(channels))!=len(channels):
        raise IntegrationError("Choose explicit email and/or telegram channels.")
    senders=senders if senders is not None else {"email":_email,"telegram":_telegram}
    setup(db)
    results={}
    for channel in channels:
        with d._transaction(db):
            # Also enforce a rolling 20-hour minimum across preference changes.
            last=db.execute("SELECT max(created) FROM integration_delivery WHERE channel=?",(channel,)).fetchone()[0]
            if last is not None and int(now.timestamp())-last<20*3600:
                results[channel]="already attempted"; continue
            n=db.execute("INSERT OR IGNORE INTO integration_delivery(channel,period,created,state) VALUES(?,?,?,'reserved')",(channel,period,int(now.timestamp()))).rowcount
        if not n: results[channel]="already attempted"; continue
        state="sent"
        try: senders[channel](f"TINDIOCAREER: {count} follow-up reminder(s) due soon. Open your private workspace to review. No job or résumé details are included.")
        except Exception: state="uncertain"
        with d._transaction(db):
            db.execute("UPDATE integration_delivery SET state=? WHERE channel=? AND period=?",(state,channel,period))
        results[channel]=state
    return results
