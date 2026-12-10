"""CI-only inventory of tracked release paths; no external connections.

Compile every tracked Python file; enumerate modules, test files and migrations;
reject obvious committed private database/credential artifacts. This is not a
secret scanner or manual proof that every line is secure.
"""
import ast,json,re,subprocess
from pathlib import Path

def main():
    paths=subprocess.check_output(["git","ls-files","-z"]).decode().split("\0")
    paths=[Path(p) for p in paths if p]
    counts={"python":0,"tests":0,"routes":0,"migrations":0,"workflows":0}
    findings=[]
    for p in paths:
        if p.name!=".env.example" and (p.name==".env" or p.name.startswith(".env.") or p.suffix in (".sqlite3",".db",".tcbackup",".pem",".key",".pfx",".p12")):
            findings.append("Unexpected private artifact: "+str(p))
        if p.suffix==".py":
            counts["python"]+=1
            counts["tests"]+=int(p.parts[0]=="tests")
            source=p.read_text(encoding="utf-8")
            tree=ast.parse(source,filename=str(p))
            compile(tree,str(p),"exec")
            for n in ast.walk(tree):
                if isinstance(n,ast.FunctionDef) or isinstance(n,ast.AsyncFunctionDef):
                    counts["routes"]+=sum(isinstance(d,ast.Call) and isinstance(d.func,ast.Attribute) and d.func.attr in ("get","post","put","delete","patch") for d in n.decorator_list)
                if isinstance(n,ast.Call) and any(k.arg=="shell" and isinstance(k.value,ast.Constant) and k.value.value is True for k in n.keywords):
                    findings.append(f"Shell invocation: {p}:{n.lineno}")
        if str(p).startswith("db/postgres/") and p.suffix==".sql": counts["migrations"]+=1
        if str(p).startswith(".github/workflows/"): counts["workflows"]+=1
    report={"tracked_files":len(paths),"counts":counts,"blocking_findings":findings,"scope":"tracked paths and syntax; not a comprehensive secret or security audit"}
    print(json.dumps(report,indent=2))
    if findings: raise SystemExit(1)
if __name__=="__main__": main()
