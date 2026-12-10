"""Synthetic-only recovered SQLite -> disposable PostgreSQL rehearsal.

No web routes, real-user CLI, cloud target, provider activation or writes to SQLite.
A verified owner must already exist in the isolated target. The rehearsal refuses
nonempty target tenants and any mismatch, and commits only after reconciliation.
"""
import hashlib
import json
import re
import sqlite3
from contextlib import closing
from datetime import date, datetime, timezone
from decimal import Decimal
from pathlib import Path
from uuid import UUID, uuid5

from psycopg import sql
from psycopg.types.json import Jsonb
from . import intelligence as ai
from .postgres_preview import tenant_transaction
from .core import canonical_url

COLUMNS={
    "profiles":("payload","version"),
    "profile_snapshots":("id","name","payload","created_at"),
    "manual_jobs":("id","title","company","location","url","skills","created_at"),
    "saved_opportunities":("id","source","manual_job_id","provider_ref","label","created_at"),
    "applications":("id","saved_id","status","applied_date","follow_up_date","recruiter_name","recruiter_email","offered_salary","salary_currency","notes","created_at","updated_at"),
    "application_events":("id","application_id","old_status","new_status","detail","created_at"),
    "document_drafts":("id","application_id","kind","title","content","created_at","updated_at"),
    "saved_searches":("id","name","query","geo","employment","compatible_only","min_salary","currency","use_preferences","sort_order","created_at"),
    "workspace_settings":("payload","updated_at"),
    "removed_opportunities":("source","reference"),
    "integration_ai_usage":("day","attempts","input_tokens","output_tokens"),
    "integration_delivery":("channel","period","created_at","state"),
    "manual_import_provenance":("manual_job_id","source","board","permission_ref","created_at"),
    "application_milestones":("application_id","kind","due_date"),
    "alert_dismissals":("fingerprint","created_at"),
}
REQUIRED={"profile","profile_details","profile_snapshots","jobs","saved_opportunities","applications",
          "application_events","document_drafts","saved_searches","workspace_settings","removed_opportunities",
          "live_policy","discovery_state","discovery_jobs","discovery_cache","discovery_runs"}
OPTIONAL={"discovery_tracker","sqlite_sequence","integration_ai_usage","integration_delivery"}
MAX_DB=64*1024*1024

def _rows(db,table):
    # All callers use fixed internal names.
    if table not in REQUIRED|OPTIONAL: raise ValueError("Unexpected table")
    return [dict(r) for r in db.execute("SELECT * FROM "+table)]

def _timestamp(value):
    if type(value) is int:
        return datetime.fromtimestamp(value,timezone.utc)
    if not isinstance(value,str): raise ValueError("Missing or invalid legacy timestamp")
    result=datetime.fromisoformat(value)
    return result.replace(tzinfo=timezone.utc) if result.tzinfo is None else result.astimezone(timezone.utc)

def _day(value):
    return date.fromisoformat(value) if value is not None else None

def _money(value):
    if value is None: return None
    number=Decimal(str(value))
    if not number.is_finite() or not 0<=number<=10**12 or number!=number.quantize(Decimal("0.01")):
        raise ValueError("Legacy salary cannot be represented exactly to two decimal places")
    return number.quantize(Decimal("0.01"))

def _flag(value):
    if type(value) is not int or value not in (0,1): raise ValueError("Invalid legacy boolean")
    return bool(value)

def _object(value):
    obj=json.loads(value)
    if not isinstance(obj,dict): raise ValueError("Expected JSON object")
    json.dumps(obj,allow_nan=False)
    return obj

def _ref(value):
    if not isinstance(value,str) or not re.fullmatch("[0-9a-f]{64}",value):
        raise ValueError("Invalid opaque provider reference")
    return value

def _key(owner,table,ident):
    if type(ident) is not int or ident<=0: raise ValueError("Invalid legacy ID")
    return uuid5(owner,f"tindiocareer:v1:{table}:{ident}")

def _manual_reference(value,jobs):
    if not isinstance(value,str) or not re.fullmatch("[1-9][0-9]*",value) or int(value) not in jobs:
        raise ValueError("Manual reference missing from legacy jobs")
    return int(value)

def _singleton(rows):
    if len(rows)>1 or any(r["id"]!=1 for r in rows): raise ValueError("Invalid local singleton")
    return rows[0] if rows else None

def prepare_recovered(source,owner):
    """Read an already recovered, fully initialized and sanitized synthetic DB."""
    owner=UUID(str(owner))
    path=Path(source).resolve(strict=True)
    with closing(sqlite3.connect(path.as_uri()+"?mode=ro",uri=True,timeout=5)) as db:
        db.row_factory=sqlite3.Row
        db.execute("PRAGMA query_only=ON")
        db.execute("PRAGMA trusted_schema=OFF")
        db.execute("BEGIN")
        if db.execute("PRAGMA page_count").fetchone()[0]*db.execute("PRAGMA page_size").fetchone()[0]>MAX_DB:
            raise ValueError("Recovered database too large")
        tables={r[0] for r in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        if not REQUIRED<=tables or tables-REQUIRED-OPTIONAL:
            raise ValueError("Recovered schema not fully supported; stop and reconcile")
        if [r[0] for r in db.execute("PRAGMA integrity_check")]!=["ok"] or db.execute("PRAGMA foreign_key_check").fetchone():
            raise ValueError("Recovered database failed integrity checks")
        if db.execute("SELECT 1 FROM live_policy WHERE enabled!=0").fetchone():
            raise ValueError("Live policy must be disabled in recovery")
        if db.execute("SELECT 1 FROM discovery_state WHERE lease_until!=0 OR lease_id IS NOT NULL").fetchone():
            raise ValueError("Active discovery lease in recovered database")
        if any(db.execute("SELECT 1 FROM "+t+" LIMIT 1").fetchone() for t in ("discovery_jobs","discovery_cache")):
            raise ValueError("Provider cache must be empty in recovery")
        rows={t:_rows(db,t) for t in REQUIRED if t not in ("discovery_jobs","discovery_cache")}
        tracker=_rows(db,"discovery_tracker") if "discovery_tracker" in tables else []
        for table in ("integration_ai_usage","integration_delivery"):
            rows[table]=_rows(db,table) if table in tables else []
    out={t:[] for t in COLUMNS}
    base=_singleton(rows["profile"]); details=_singleton(rows["profile_details"])
    if details and not base: raise ValueError("Profile details without base profile")
    if base:
        payload=ai.profile_data(skills=base["skills"])
        if details:
            extra=_object(details["details"])
            if set(extra)!=set(payload)-{"skills"}: raise ValueError("Unsupported profile details")
            payload.update(extra)
        if set(payload["skills"])&set(payload["not_held"]): raise ValueError("Conflicting profile skills")
        version=details["version"] if details else 1
        out["profiles"].append((payload,version))
    for r in rows["profile_snapshots"]:
        out["profile_snapshots"].append((_key(owner,"profile_snapshots",r["id"]),r["name"],_object(r["payload"]),_timestamp(r["created"])))
    jobs={r["id"]:r for r in rows["jobs"]}
    for r in jobs.values():
        if r["source"]!="manual" or canonical_url(r["url"])!=r["url"]:
            raise ValueError("Unsupported manual job source or URL")
        out["manual_jobs"].append((_key(owner,"jobs",r["id"]),r["title"],r["company"],r["location"],r["url"],r["skills"],_timestamp(r["created"])))
    removed={(r["source"],r["reference"]) for r in rows["removed_opportunities"]}
    for source,ref in removed:
        if source=="manual": mapped=str(_key(owner,"jobs",_manual_reference(ref,jobs)))
        elif source=="himalayas": mapped=_ref(ref)
        else: raise ValueError("Unsupported removal source")
        out["removed_opportunities"].append((source,mapped))
    saved={r["id"]:r for r in rows["saved_opportunities"]}
    by_ref={(r["source"],r["reference"]):r for r in saved.values()}
    apps={r["id"]:r for r in rows["applications"]}
    by_saved={r["saved_id"]:r for r in apps.values()}
    if set(by_saved)!=set(saved) or len(by_saved)!=len(apps) or len(by_ref)!=len(saved) or set(by_ref)&removed:
        raise ValueError("Inconsistent saved records, application links or removal markers")
    for r in jobs.values():
        key=("manual",str(r["id"]))
        if key not in removed and (key not in by_ref or by_saved[by_ref[key]["id"]]["status"]!=r["status"]):
            raise ValueError("Manual legacy mirror disagrees with unified tracker")
    for r in tracker:
        key=("himalayas",_ref(r["reference"]))
        if key in removed: continue
        s=by_ref.get(key)
        if not s or s["label"]!=r["label"] or any(by_saved[s["id"]][k]!=r[k] for k in ("status","notes")):
            raise ValueError("Live legacy mirror disagrees with unified tracker")
    for r in saved.values():
        source=r["source"]; ref=r["reference"]
        if source=="manual":
            manual=_key(owner,"jobs",_manual_reference(ref,jobs)); provider=None
        elif source=="himalayas":
            manual=None; provider=_ref(ref)
        else: raise ValueError("Unsupported saved source")
        out["saved_opportunities"].append((_key(owner,"saved_opportunities",r["id"]),source,manual,provider,r["label"],_timestamp(r["created"])))
    for r in apps.values():
        out["applications"].append((_key(owner,"applications",r["id"]),_key(owner,"saved_opportunities",r["saved_id"]),
            r["status"],_day(r["applied_date"]),_day(r["follow_up_date"]),r["recruiter_name"],r["recruiter_email"],
            _money(r["offered_salary"]),r["salary_currency"],r["notes"],_timestamp(r["created"]),_timestamp(r["updated"])))
    for r in rows["application_events"]:
        if r["application_id"] not in apps: raise ValueError("Orphan application event")
        out["application_events"].append((_key(owner,"application_events",r["id"]),_key(owner,"applications",r["application_id"]),
            r["old_status"],r["new_status"],r["detail"],_timestamp(r["created"])))
    for r in rows["document_drafts"]:
        parent=r["application_id"]
        if parent is not None and parent not in apps: raise ValueError("Orphan document")
        out["document_drafts"].append((_key(owner,"document_drafts",r["id"]),_key(owner,"applications",parent) if parent is not None else None,
            r["kind"],r["title"],r["content"],_timestamp(r["created"]),_timestamp(r["updated"])))
    for r in rows["saved_searches"]:
        out["saved_searches"].append((_key(owner,"saved_searches",r["id"]),r["name"],r["query"],r["geo"],r["employment"],
            _flag(r["compatible_only"]),_money(r["min_salary"]),r["currency"],_flag(r["use_preferences"]),r["sort_order"],_timestamp(r["created"])))
    settings=_singleton(rows["workspace_settings"])
    if settings:
        out["workspace_settings"].append((_object(settings["payload"]),_timestamp(settings["updated"])))
    for r in rows["integration_ai_usage"]:
        out["integration_ai_usage"].append((_day(r["day"]),r["attempts"],r["input_tokens"],r["output_tokens"]))
    for r in rows["integration_delivery"]:
        out["integration_delivery"].append((r["channel"],r["period"],_timestamp(r["created"]),r["state"]))
    return out

def _json_default(value):
    if isinstance(value,datetime): return value.astimezone(timezone.utc).isoformat()
    if isinstance(value,date): return value.isoformat()
    if isinstance(value,Decimal): return format(value,"f")
    if isinstance(value,UUID): return str(value)
    raise TypeError("Unsupported reconciliation value")

def manifest(rows):
    """Canonical content digest including relationship IDs; never print payloads."""
    return {table:{"count":len(items),"sha256":hashlib.sha256(
        "\n".join(sorted(json.dumps(row,sort_keys=True,separators=(",",":"),ensure_ascii=False,allow_nan=False,default=_json_default)
                         for row in items)).encode("utf-8")).hexdigest()} for table,items in rows.items()}

def _read_target(conn,owner):
    return {table:conn.execute(sql.SQL("SELECT {} FROM career.{} WHERE user_id=%s").format(
        sql.SQL(",").join(map(sql.Identifier,cols)),sql.Identifier(table)),(owner,)).fetchall()
        for table,cols in COLUMNS.items()}

def rehearse(conn,source,owner):
    """Only the CI test role and disposable loopback endpoint are permitted."""
    if conn.info.dbname!="career_test" or conn.info.host!="127.0.0.1" or conn.info.user!="career_app" or conn.info.port!=5432:
        raise ValueError("Refusing non-disposable PostgreSQL target")
    return transfer_prepared(conn,owner,prepare_recovered(source,owner))

def transfer_prepared(conn,owner,rows):
    """Shared atomic import. Call only after explicit target/owner/recovery approval."""
    owner=UUID(str(owner))
    expected=manifest(rows)
    with tenant_transaction(conn,owner):
        conn.execute("SELECT pg_advisory_xact_lock(hashtextextended(%s,0))",(str(owner),))
        if not conn.execute("SELECT 1 FROM career.accounts WHERE id=%s",(owner,)).fetchone():
            raise ValueError("Target owner not provisioned")
        if any(_read_target(conn,owner).values()):
            raise ValueError("Target tenant is not empty; no merge or overwrite allowed")
        for table,cols in COLUMNS.items():
            query=sql.SQL("INSERT INTO career.{} ({}) VALUES ({})").format(
                sql.Identifier(table),sql.SQL(",").join(map(sql.Identifier,("user_id",*cols))),
                sql.SQL(",").join(sql.Placeholder() for _ in range(len(cols)+1)))
            for row in rows[table]:
                values=tuple(Jsonb(x) if isinstance(x,dict) else x for x in row)
                conn.execute(query,(owner,*values))
        actual=manifest(_read_target(conn,owner))
        if expected!=actual: raise ValueError("Migration reconciliation failed; transaction rolled back")
    return expected
