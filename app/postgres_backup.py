"""Encrypted, tenant-only logical recovery. No source cache or credentials.

Restore into an isolated, preprovisioned empty account with the same UUID.
This is not a physical cluster backup, PITR, or an identity-provider backup.
"""
import os,json
from datetime import datetime,date,timezone
from decimal import Decimal
from uuid import UUID
from pathlib import Path
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.exceptions import InvalidTag
from .backup import _key,_exclusive_write,MAX_DB
from .migration_rehearsal import COLUMNS,manifest,_read_target,_json_default,transfer_prepared
from .postgres_preview import tenant_transaction
from .postgres_workspace import validate_profile

MAGIC=b"TCPGBACKUP\x01"
HEADER=len(MAGIC)+16+12
IDS={"id","saved_id","manual_job_id","application_id"}
DATES={"day","applied_date","follow_up_date","due_date"}
TIMES={"created_at","updated_at"}
AMOUNTS={"offered_salary","min_salary"}

def capture(conn,owner):
    owner=UUID(str(owner))
    with tenant_transaction(conn,owner):
        # Single consistent snapshot across all tables. SET before any reads.
        # tenant_transaction performs set_config first, so use one SQL statement
        # instead of changing isolation after the transaction has started.
        from psycopg import sql
        chunks=[]; params=[]
        for table,columns in COLUMNS.items():
            select=sql.SQL(",").join(sql.Identifier(x) for x in columns)
            chunks.append(sql.SQL("{} , (SELECT coalesce(jsonb_agg(to_jsonb(r)),'[]'::jsonb) FROM (SELECT {} FROM career.{} WHERE user_id=%s) r)").format(sql.Literal(table),select,sql.Identifier(table)))
            params.append(owner)
        # Check owner and data in same snapshot; JSON numeric values are decoded
        # with Decimal below so money never passes through a float.
        query=sql.SQL("SELECT EXISTS(SELECT 1 FROM career.accounts WHERE id=%s), jsonb_build_object({})::text").format(sql.SQL(",").join(chunks))
        exists,raw=conn.execute(query,[owner,*params]).fetchone()
        if not exists: raise ValueError("Backup owner unavailable")
    if len(raw.encode())>MAX_DB: raise ValueError("Workspace backup exceeds size limit")
    obj=json.loads(raw,parse_float=Decimal)
    rows=_decode(obj,objects=True)
    return rows

def _convert(column,value):
    if value is None: return None
    if column in IDS: return UUID(str(value))
    if column in DATES: return date.fromisoformat(value)
    if column in TIMES:
        value=datetime.fromisoformat(value)
        if value.tzinfo is None: raise ValueError("Missing timestamp offset")
        return value.astimezone(timezone.utc)
    if column in AMOUNTS:
        n=Decimal(str(value))
        if not n.is_finite() or not 0<=n<=10**12 or n!=n.quantize(Decimal(".01")):
            raise ValueError("Invalid money in backup")
        return n.quantize(Decimal(".01"))
    if column=="payload":
        if not isinstance(value,dict): raise ValueError("Invalid backup payload")
        # JSON numbers in profile and settings use ordinary JSON semantics;
        # salary precision is handled separately in typed numeric columns.
        return json.loads(json.dumps(value,default=lambda n:float(n) if isinstance(n,Decimal) else _json_default(n),allow_nan=False))
    return value

def _decode(obj,*,objects=False):
    if not isinstance(obj,dict) or set(obj)!=set(COLUMNS): raise ValueError("Backup schema mismatch")
    rows={}
    for table,columns in COLUMNS.items():
        if not isinstance(obj[table],list): raise ValueError("Invalid backup rows")
        values=[]
        for row in obj[table]:
            if objects:
                if not isinstance(row,dict) or set(row)!=set(columns): raise ValueError("Invalid backup columns")
                row=[row[c] for c in columns]
            if not isinstance(row,list) or len(row)!=len(columns): raise ValueError("Invalid backup row width")
            converted=tuple(_convert(c,v) for c,v in zip(columns,row))
            if table in ("profiles","profile_snapshots"):
                validate_profile(converted[columns.index("payload")])
            values.append(converted)
        rows[table]=values
    return rows

def create(conn,owner,destination,password):
    owner=UUID(str(owner))
    rows=capture(conn,owner)
    raw=json.dumps({"format":1,"owner":str(owner),"rows":rows,"manifest":manifest(rows)},ensure_ascii=False,default=_json_default,allow_nan=False,separators=(",",":")).encode()
    if len(raw)>MAX_DB: raise ValueError("Workspace backup exceeds size limit")
    salt=os.urandom(16); nonce=os.urandom(12); header=MAGIC+salt+nonce
    _exclusive_write(destination,header+AESGCM(_key(password,salt)).encrypt(nonce,raw,header))
    return manifest(rows)

def inspect(source,password,owner):
    owner=UUID(str(owner))
    with Path(source).open("rb") as fh: enc=fh.read(MAX_DB+HEADER+17)
    if len(enc)>MAX_DB+HEADER+16 or len(enc)<=HEADER+16 or not enc.startswith(MAGIC):
        raise ValueError("Invalid PostgreSQL backup")
    try:
        raw=AESGCM(_key(password,enc[len(MAGIC):len(MAGIC)+16])).decrypt(enc[len(MAGIC)+16:HEADER],enc[HEADER:],enc[:HEADER])
    except InvalidTag: raise ValueError("Backup authentication failed") from None
    obj=json.loads(raw)
    if not isinstance(obj,dict) or set(obj)!={"format","owner","rows","manifest"} or obj["format"]!=1 or obj["owner"]!=str(owner):
        raise ValueError("Backup format or owner mismatch")
    rows=_decode(obj["rows"])
    if manifest(rows)!=obj["manifest"]: raise ValueError("Backup reconciliation mismatch")
    return rows

def restore(conn,source,password,owner):
    rows=inspect(source,password,owner)
    return transfer_prepared(conn,owner,rows)
