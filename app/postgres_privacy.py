"""Single-account export and deletion. All calls require a verified tenant context."""
import json
from psycopg import sql

TABLES=("profiles","profile_snapshots","manual_jobs","saved_opportunities","applications","application_events",
        "document_drafts","saved_searches","workspace_settings","removed_opportunities",
        "integration_ai_usage","integration_delivery","manual_import_provenance","application_milestones","alert_dismissals")

def export_workspace(repo):
    # One SQL statement yields a consistent snapshot. Never join provider data,
    # authentication token tables, or other tenants' records.
    parts=[]
    params=[]
    for table in TABLES:
        parts.append(sql.SQL("{} , (SELECT coalesce(jsonb_agg(to_jsonb(t)-'user_id'),'[]'::jsonb) FROM career.{} t WHERE t.user_id=%s)").format(sql.Literal(table),sql.Identifier(table)))
        params.append(repo.user_id)
    query=sql.SQL("SELECT jsonb_build_object({})").format(sql.SQL(",").join(parts))
    data=repo.conn.execute(query,params).fetchone()[0]
    raw=json.dumps({"format":"tindiocareer-workspace-v1","workspace":data},ensure_ascii=False,default=str,indent=2)
    if len(raw.encode("utf-8"))>16*1024*1024: raise ValueError("Export exceeds preview limit.")
    return raw

def delete_account(repo):
    # RLS restricts account deletion to the current tenant. FK cascades remove
    # identity mapping, sessions, private rows, counters and document history.
    if repo.conn.execute("DELETE FROM career.accounts WHERE id=%s",(repo.user_id,)).rowcount!=1:
        raise LookupError("Account unavailable")
