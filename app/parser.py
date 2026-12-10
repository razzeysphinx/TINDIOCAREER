"""Use a separate bounded parser process and do not pass application credentials."""
import os
import subprocess
import sys
from threading import BoundedSemaphore
from pathlib import Path
from .core import MAX_BYTES

_SLOTS=BoundedSemaphore(2)

def parse_document(name,data):
    if not _SLOTS.acquire(blocking=False):
        raise ValueError("Document processor busy; try again later.")
    try: return _parse_document(name,data)
    finally: _SLOTS.release()

def _parse_document(name,data):
    suffix=Path(name).suffix.lower()
    if suffix not in (".txt",".pdf",".docx") or not data or len(data)>MAX_BYTES:
        raise ValueError("Choose a supported document up to 5 MiB.")
    # Only platform runtime essentials; never inherit provider/DB secrets.
    allowed={"SYSTEMROOT","WINDIR","TEMP","TMP","TMPDIR","LANG","LC_ALL","PATH"}
    env={k:v for k,v in os.environ.items() if k.upper() in allowed}
    env["PYTHONNOUSERSITE"]="1"
    try:
        result=subprocess.run([sys.executable,"-m","app.parser_worker",suffix],
            input=data,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,env=env,
            cwd=str(Path(__file__).resolve().parent.parent),timeout=10,check=True)
        if not result.stdout or len(result.stdout)>400000: raise ValueError("Extraction output invalid.")
        return result.stdout.decode("utf-8")
    except (subprocess.SubprocessError,OSError,UnicodeError) as exc:
        raise ValueError("Document could not be safely processed.") from exc
