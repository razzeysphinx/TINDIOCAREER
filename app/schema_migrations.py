"""Forward-only, atomic, checksummed PostgreSQL schema runner.

No automatic migration from app startup. Existing unregistered schemas are
rejected, not silently adopted. Run using the schema owner's approved role.
"""
import hashlib,re
from pathlib import Path

ROOT=Path(__file__).resolve().parent.parent/"db"/"postgres"

def files():
    out=[]
    for path in sorted(ROOT.glob("*.sql")):
        if not re.fullmatch(r"\d{3}_[a-z0-9_]+\.sql",path.name): raise ValueError("Unexpected migration file")
        raw=path.read_bytes()
        out.append((int(path.name[:3]),path.name,hashlib.sha256(raw).hexdigest(),raw.decode("utf-8")))
    if not out or [x[0] for x in out]!=list(range(1,len(out)+1)): raise ValueError("Missing migration version")
    return out

def apply(conn):
    if not conn.autocommit: raise ValueError("Migration connection must use autocommit")
    pending=files()
    with conn.transaction():
        conn.execute("SELECT pg_advisory_xact_lock(70126006)")
        schema=conn.execute("SELECT to_regnamespace('career')").fetchone()[0]
        registered=conn.execute("SELECT to_regclass('career.migration_registry')").fetchone()[0]
        if schema is not None and registered is None:
            raise ValueError("Existing unregistered schema; do not adopt or overwrite")
        recorded=[]
        if registered is not None:
            recorded=conn.execute("SELECT version,filename,sha256 FROM career.migration_registry ORDER BY version").fetchall()
            if len(recorded)>len(pending) or recorded!=[x[:3] for x in pending[:len(recorded)]]:
                raise ValueError("Migration history/checksum mismatch")
            versions=conn.execute("SELECT version FROM career.schema_version ORDER BY version").fetchall()
            if versions!=[(x[0],) for x in recorded]: raise ValueError("Schema version mismatch")
        applied=[]
        for version,name,digest,sql in pending[len(recorded):]:
            conn.execute(sql,prepare=False)
            if version==1:
                conn.execute("""CREATE TABLE career.migration_registry(
                  version integer PRIMARY KEY, filename text NOT NULL, sha256 text NOT NULL,
                  applied_at timestamptz NOT NULL DEFAULT now())""")
                conn.execute("REVOKE ALL ON career.migration_registry FROM PUBLIC,career_app")
            conn.execute("INSERT INTO career.migration_registry(version,filename,sha256) VALUES(%s,%s,%s)",(version,name,digest))
            applied.append(version)
        return applied
