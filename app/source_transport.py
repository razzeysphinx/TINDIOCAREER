"""Wall-clock bound for configured source requests, without secret arguments."""
import json,os,subprocess,sys
from . import discovery as d

def bounded(path,params,*,run=subprocess.run):
    env={k:v for k,v in os.environ.items() if k in ("SYSTEMROOT","WINDIR","PATH","LANG","LC_ALL","HIMALAYAS_API_KEY")}
    env["PYTHONNOUSERSITE"]="1"
    try:
        r=run([sys.executable,"-m","app.source_transport_worker"],input=json.dumps({"path":path,"params":params}).encode(),
          stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,env=env,timeout=20,check=True)
        if len(r.stdout)>3*d.MAX_BODY: raise ValueError()
        value=json.loads(r.stdout)
        if not isinstance(value,list) or len(value)!=3 or type(value[0]) is not int: raise ValueError()
        return tuple(value)
    except (OSError,subprocess.SubprocessError,ValueError): raise d.Deferred("Bounded source transport failed") from None
