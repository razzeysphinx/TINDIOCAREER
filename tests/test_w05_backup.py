from contextlib import closing
import sqlite3
import pytest
from app import backup, core, intelligence, workspace, live, discovery

PASSWORD="synthetic recovery passphrase for test only"

def test_encrypted_backup_and_isolated_recovery(tmp_path):
    source=tmp_path/"source.sqlite3"; encrypted=tmp_path/"snapshot.tcbackup"; restored=tmp_path/"restored.sqlite3"
    with closing(core.connect(source)) as db:
        intelligence.save_profile(db,intelligence.profile_data("python,sql","Analyst","3"))
        ident=intelligence.save_snapshot(db,"Synthetic snapshot")
        core.add_job(db,"Synthetic analyst","Example","Remote","https://example.test/role","sql")
        app_id=workspace.save_manual(db,1)
        workspace.update_application(db,app_id,status="Applied",confirm_applied=True,notes="Synthetic private note")
        workspace.save_draft(db,application_id=app_id,kind="user-document",title="Synthetic notes",content="Synthetic document")
        live.enable(db,accepted=True)
        job=discovery.demo_transport("/jobs/api/search",{"page":1})[2]["jobs"][0]
        live.sync(db,request=lambda *_:(200,None,{"jobs":[job]}))
        assert db.execute("SELECT count(*) FROM discovery_jobs WHERE mode='live'").fetchone()[0]==1
        used=db.execute("SELECT requests FROM discovery_state WHERE mode='live'").fetchone()[0]
        backup.create_backup(source,encrypted,PASSWORD)
        assert db.execute("SELECT enabled FROM live_policy").fetchone()[0]==1
        assert db.execute("SELECT count(*) FROM discovery_jobs WHERE mode='live'").fetchone()[0]==1
    assert b"Synthetic private note" not in encrypted.read_bytes()
    assert b"SQLite format 3" not in encrypted.read_bytes()
    backup.restore_backup(encrypted,restored,PASSWORD)
    with closing(core.connect(restored)) as db:
        assert intelligence.read_profile(db)["skills"]==["python","sql"]
        assert intelligence.get_snapshot(db,ident)[0]["name"]=="Synthetic snapshot"
        assert workspace.get_application(db,app_id)["notes"]=="Synthetic private note"
        assert workspace.drafts(db,app_id)[0]["content"]=="Synthetic document"
        assert db.execute("SELECT enabled FROM live_policy").fetchone()[0]==0
        assert db.execute("SELECT count(*) FROM discovery_jobs").fetchone()[0]==0
        assert db.execute("SELECT requests FROM discovery_state WHERE mode='live'").fetchone()[0]==used
    assert job["guid"].encode() not in restored.read_bytes()
    with pytest.raises(FileExistsError): backup.restore_backup(encrypted,source,PASSWORD)
    with pytest.raises(FileExistsError): backup.create_backup(source,encrypted,PASSWORD)

def test_wrong_passphrase_tamper_and_missing_source(tmp_path):
    source=tmp_path/"source.sqlite3"; enc=tmp_path/"test.tcbackup"; out=tmp_path/"new.sqlite3"
    with closing(core.connect(source)): pass
    backup.create_backup(source,enc,PASSWORD)
    with pytest.raises(ValueError,match="authentication failed"): backup.restore_backup(enc,out,"wrong synthetic recovery passphrase")
    assert not out.exists()
    data=enc.read_bytes(); enc.write_bytes(data[:-1]+bytes([data[-1]^1]))
    with pytest.raises(ValueError,match="authentication failed"): backup.restore_backup(enc,out,PASSWORD)
    assert not out.exists()
    with pytest.raises(FileNotFoundError): backup.create_backup(tmp_path/"missing.sqlite3",tmp_path/"new.tcbackup",PASSWORD)


def test_backup_includes_committed_wal_data(tmp_path):
    source=tmp_path/"wal.sqlite3"; encrypted=tmp_path/"wal.tcbackup"; restored=tmp_path/"wal-recovered.sqlite3"
    with closing(core.connect(source)) as db:
        assert db.execute("PRAGMA journal_mode=WAL").fetchone()[0]=="wal"
        core.add_job(db,"WAL committed record","Example","Remote","https://example.test/wal","sql")
        backup.create_backup(source,encrypted,PASSWORD)
        backup.restore_backup(encrypted,restored,PASSWORD)
        with closing(core.connect(restored)) as recovered:
            assert recovered.execute("SELECT title FROM jobs").fetchone()[0]=="WAL committed record"
