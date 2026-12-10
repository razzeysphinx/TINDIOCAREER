"""Versioned encrypted local user-data backup and isolated restore.

No live provider payloads are retained. Source policy is disabled in the copy;
quota and suspension state are preserved. Never overwrite a database.
"""
import os
import sqlite3
from contextlib import closing
from pathlib import Path
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.kdf.scrypt import Scrypt
from cryptography.exceptions import InvalidTag

MAGIC=b"TCBACKUP\x01"
MAX_DB=64*1024*1024
HEADER_LEN=len(MAGIC)+16+12
REQUIRED={"profile","jobs"}

def _key(password,salt):
    if not isinstance(password,str) or not 20<=len(password)<=1024:
        raise ValueError("Use a backup passphrase of 20–1024 characters.")
    return Scrypt(salt=salt,length=32,n=2**17,r=8,p=1).derive(password.encode("utf-8"))

def _tables(db):
    return {r[0] for r in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}

def _validate(db):
    if not REQUIRED.issubset(_tables(db)):
        raise ValueError("Not a recognized Tindio Career database.")
    if db.execute("PRAGMA integrity_check").fetchall()!=[("ok",)]:
        raise ValueError("Database integrity check failed.")
    if db.execute("PRAGMA foreign_key_check").fetchone():
        raise ValueError("Database foreign key check failed.")

def _sanitize(db):
    tables=_tables(db)
    db.execute("PRAGMA secure_delete=ON")
    with db:
        for table in ("discovery_jobs","discovery_cache"):
            if table in tables: db.execute("DELETE FROM "+table)
        if "live_policy" in tables: db.execute("UPDATE live_policy SET enabled=0")
        if "discovery_state" in tables:
            db.execute("UPDATE discovery_state SET lease_until=0,lease_id=NULL")
    db.execute("VACUUM")
    _validate(db)

def _exclusive_write(path,data):
    path=Path(path)
    # O_EXCL also refuses an existing symlink. Do not write over originals.
    fd=os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
    try:
        with os.fdopen(fd,"wb") as handle:
            handle.write(data); handle.flush(); os.fsync(handle.fileno())
    except BaseException:
        path.unlink(missing_ok=True)
        raise

def create_backup(source,destination,password):
    source=Path(source).resolve(strict=True)
    if not source.is_file(): raise ValueError("Source must be an existing SQLite database.")
    if Path(destination).exists(): raise FileExistsError("Destination already exists.")
    with closing(sqlite3.connect(source.as_uri()+"?mode=ro",uri=True,timeout=5)) as src, closing(sqlite3.connect(":memory:")) as copy:
        src.execute("PRAGMA trusted_schema=OFF")
        copy.execute("PRAGMA trusted_schema=OFF")
        if src.execute("PRAGMA page_count").fetchone()[0]*src.execute("PRAGMA page_size").fetchone()[0]>MAX_DB:
            raise ValueError("Database exceeds local backup size limit.")
        _validate(src)
        src.backup(copy)
        _sanitize(copy)
        raw=copy.serialize()
        if len(raw)>MAX_DB: raise ValueError("Database exceeds local backup size limit.")
    salt=os.urandom(16); nonce=os.urandom(12); header=MAGIC+salt+nonce
    encrypted=header+AESGCM(_key(password,salt)).encrypt(nonce,raw,header)
    _exclusive_write(destination,encrypted)

def restore_backup(source,destination,password):
    source=Path(source)
    if Path(destination).exists(): raise FileExistsError("Destination already exists.")
    with source.open("rb") as handle:
        encrypted=handle.read(MAX_DB+HEADER_LEN+17)
    if len(encrypted)>MAX_DB+HEADER_LEN+16 or len(encrypted)<=HEADER_LEN+16 or not encrypted.startswith(MAGIC):
        raise ValueError("Invalid backup format or size.")
    salt=encrypted[len(MAGIC):len(MAGIC)+16]
    nonce=encrypted[len(MAGIC)+16:HEADER_LEN]
    try:
        raw=AESGCM(_key(password,salt)).decrypt(nonce,encrypted[HEADER_LEN:],encrypted[:HEADER_LEN])
    except InvalidTag as exc: raise ValueError("Backup authentication failed.") from exc
    with closing(sqlite3.connect(":memory:")) as copy:
        copy.deserialize(raw)
        copy.execute("PRAGMA trusted_schema=OFF")
        _validate(copy)
        tables=_tables(copy)
        if "live_policy" in tables and copy.execute("SELECT 1 FROM live_policy WHERE enabled!=0").fetchone():
            raise ValueError("Backup unexpectedly enables live source access.")
        for table in ("discovery_jobs","discovery_cache"):
            if table in tables and copy.execute("SELECT 1 FROM "+table).fetchone():
                raise ValueError("Backup unexpectedly contains provider cache.")
    _exclusive_write(destination,raw)
