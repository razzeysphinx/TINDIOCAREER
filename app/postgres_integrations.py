"""Personal-owner optional integrations using the configured PostgreSQL database.

No external credentials stored in the database. No requests during startup.
Network effects happen outside database transactions after durable reservation.
"""
import os
from uuid import UUID
from datetime import date,datetime,timezone
from zoneinfo import ZoneInfo
from . import optional_ai,notification_delivery as notify
from .integration_http import IntegrationError
from .postgres_preview import tenant_transaction

def owner_allowed(owner):
    try: return UUID(os.environ.get("CAREER_INTEGRATION_OWNER",""))==UUID(str(owner))
    except (ValueError,TypeError): return False

def generate_ai(conn,owner,*,request=None,**fields):
    if not owner_allowed(owner): raise IntegrationError("Optional AI is restricted to the configured personal owner.")
    # Request reservation is committed even if external generation fails.
    with tenant_transaction(conn,owner) as r:
        profile=r.read_profile()
        if profile is None: raise IntegrationError("Confirm a profile first.")
        prepared=optional_ai.prepare(profile,**fields)
        day=date.fromisoformat(prepared["day"]); cap=prepared["cap"]
        conn.execute("SELECT pg_advisory_xact_lock(hashtextextended(%s,17))",(str(owner),))
        if conn.execute("SELECT 1 FROM career.integration_ai_usage WHERE user_id=%s AND day>%s",(owner,day)).fetchone():
            raise IntegrationError("Clock moved backward; AI request refused.")
        conn.execute("INSERT INTO career.integration_ai_usage(user_id,day) VALUES(%s,%s) ON CONFLICT DO NOTHING",(owner,day))
        reserved=conn.execute("UPDATE career.integration_ai_usage SET attempts=attempts+1 WHERE user_id=%s AND day=%s AND attempts<%s RETURNING attempts",(owner,day,cap)).fetchone()
        if not reserved: raise IntegrationError("Daily AI request budget exhausted.")
    draft,counts=optional_ai.invoke(prepared,request) if request is not None else optional_ai.invoke(prepared)
    with tenant_transaction(conn,owner):
        conn.execute("UPDATE career.integration_ai_usage SET input_tokens=input_tokens+%s,output_tokens=output_tokens+%s WHERE user_id=%s AND day=%s",(*counts,owner,day))
    return draft

def notification_tick(conn,owner,*,now=None,senders=None):
    if os.getenv("CAREER_ENABLE_NOTIFICATIONS")!="yes": return {"outcome":"disabled"}
    if not owner_allowed(owner): raise IntegrationError("Notification delivery restricted to the configured personal owner.")
    now=now or datetime.now(timezone.utc)
    if now.tzinfo is None: raise ValueError("Timezone-aware time required")
    with tenant_transaction(conn,owner) as r:
        settings=r.settings()
        frequency=settings["summary_frequency"]
        if not settings["reminders_enabled"] or frequency not in ("daily","weekly"): return {"outcome":"unsubscribed"}
        if notify.quiet(settings,now): return {"outcome":"quiet hours"}
        local=now.astimezone(ZoneInfo(settings["timezone"]))
        count=len(r.reminders(local.date()))
    if not count: return {"outcome":"nothing due"}
    period=frequency+":"+(local.date().isoformat() if frequency=="daily" else "%04d-W%02d"%local.isocalendar()[:2])
    channels=os.getenv("CAREER_NOTIFICATION_CHANNELS","").split(",")
    if not channels or any(c not in ("email","telegram") for c in channels) or len(set(channels))!=len(channels):
        raise IntegrationError("Choose explicit email and/or telegram channels.")
    senders=senders if senders is not None else {"email":notify._email,"telegram":notify._telegram}
    result={}
    for channel in channels:
        with tenant_transaction(conn,owner) as r:
            conn.execute("SELECT pg_advisory_xact_lock(hashtextextended(%s,18))",(str(owner),))
            # Recheck consent before reserving each delivery.
            current=r.settings()
            if not current["reminders_enabled"] or current["summary_frequency"]!=frequency or notify.quiet(current,now):
                result[channel]="unsubscribed"; continue
            last=conn.execute("SELECT max(created_at) FROM career.integration_delivery WHERE user_id=%s AND channel=%s",(owner,channel)).fetchone()[0]
            if last is not None and (now-last).total_seconds()<20*3600:
                result[channel]="already attempted"; continue
            reserved=conn.execute("""INSERT INTO career.integration_delivery(user_id,channel,period,created_at,state)
              VALUES(%s,%s,%s,%s,'reserved') ON CONFLICT DO NOTHING RETURNING period""",(owner,channel,period,now)).fetchone()
        if not reserved: result[channel]="already attempted"; continue
        state="sent"
        try: senders[channel](f"TINDIOCAREER: {count} follow-up reminder(s) due soon. Open your private workspace to review. No job or résumé details are included.")
        except Exception: state="uncertain"
        with tenant_transaction(conn,owner):
            conn.execute("UPDATE career.integration_delivery SET state=%s WHERE user_id=%s AND channel=%s AND period=%s",(state,owner,channel,period))
        result[channel]=state
    return result
