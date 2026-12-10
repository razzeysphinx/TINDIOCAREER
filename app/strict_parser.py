"""Fail-closed configured Linux document processing.

Bubblewrap mounts only runtime directories and the two parser source files.
ClamAV uses locally maintained signatures. No network or inherited credentials.
No fallback to the ordinary subprocess parser in configured mode.
"""
import os,sys,subprocess,time
from pathlib import Path
from threading import BoundedSemaphore
from .core import MAX_BYTES

SLOTS=BoundedSemaphore(2)
BWRAP=Path("/usr/bin/bwrap")
CLAM=Path("/usr/bin/clamscan")
SIGNATURES=Path("/var/lib/clamav")

def sandbox_command(program,*,scanner=False):
    if not sys.platform.startswith("linux") or not BWRAP.is_file():
        raise ValueError("Configured document sandbox unavailable.")
    args=[str(BWRAP),"--unshare-all","--unshare-user","--disable-userns","--die-with-parent","--new-session","--clearenv","--cap-drop","ALL"]
    for path in ("/usr","/lib","/lib64","/bin","/sbin"):
        if Path(path).exists(): args.extend(["--ro-bind",path,path])
    # Standard venv/runtime under a dedicated operator-controlled prefix only.
    for prefix in {sys.base_prefix,sys.prefix}:
        p=Path(prefix).resolve()
        if p==Path("/usr") or p.is_relative_to("/usr"): continue
        if not p.is_relative_to("/opt/tindiocareer-runtime"):
            raise ValueError("Configured parser requires dedicated runtime under /usr or /opt/tindiocareer-runtime.")
        args.extend(["--ro-bind",str(p),str(p)])
    args.extend(["--proc","/proc","--dev","/dev","--size","67108864","--tmpfs","/tmp","--dir","/work","--chdir","/work","--setenv","HOME","/tmp","--setenv","PYTHONNOUSERSITE","1","--setenv","PYTHONDONTWRITEBYTECODE","1"])
    if scanner:
        if not CLAM.is_file() or not SIGNATURES.is_dir(): raise ValueError("Malware scanner unavailable.")
        signatures=list(SIGNATURES.glob("daily.c[lv]d"))
        if not signatures or not 0<=time.time()-max(p.stat().st_mtime for p in signatures)<=48*3600:
            raise ValueError("Malware signatures missing or stale.")
        args.extend(["--ro-bind",str(SIGNATURES),str(SIGNATURES)])
    else:
        source=Path(__file__).resolve().parent
        args.extend(["--dir","/work/app"])
        for name in ("core.py","parser_worker.py"):
            args.extend(["--ro-bind",str(source/name),"/work/app/"+name])
    return args+["--",*program]

def parse_strict(name,data,*,run=subprocess.run):
    suffix=Path(name).suffix.lower()
    if suffix not in (".txt",".pdf",".docx") or not data or len(data)>MAX_BYTES:
        raise ValueError("Choose a supported document up to 5 MiB.")
    if not SLOTS.acquire(blocking=False): raise ValueError("Document processor busy.")
    try:
        scan=sandbox_command([str(CLAM),"--database="+str(SIGNATURES),"--no-summary","--max-filesize=5M","--max-scansize=32M","--alert-exceeds-max=yes","-"],scanner=True)
        result=run(scan,input=data,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,env={},timeout=30,check=False)
        if result.returncode!=0: raise ValueError("Document scan rejected or unavailable.")
        cmd=sandbox_command([sys.executable,"-m","app.parser_worker",suffix])
        result=run(cmd,input=data,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,env={},timeout=10,check=True)
        if not result.stdout or len(result.stdout)>400000: raise ValueError("Invalid document extraction.")
        return result.stdout.decode("utf-8")
    except (OSError,subprocess.SubprocessError,UnicodeError):
        raise ValueError("Configured document processing failed.") from None
    finally: SLOTS.release()
