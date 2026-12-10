"""Offline imports from explicitly authorized user-supplied files/text.

No network requests. Employer board API shapes are supported only as input
formats, not permission to collect or redistribute from those boards.
Rows are historical tracking records, never a guarantee of open vacancies.
"""
import csv,io,json
from .core import canonical_url
from .postgres_workspace import clean_text

FORMATS=("csv","greenhouse","lever","ashby")
MAX=100
MAX_BYTES=220000

def parse(source,raw,*,company="",board="",permission="",accepted=False):
    if source not in FORMATS or not accepted: raise ValueError("Explicit rights to import and retain these records are required.")
    clean_text(permission,300,True); clean_text(board,200)
    if not isinstance(raw,str) or len(raw.encode("utf-8"))>MAX_BYTES: raise ValueError("Import exceeds size limit.")
    if source!="csv":
        company=clean_text(company,200,True); board=clean_text(board,200,True)
    try:
        if source=="csv":
            reader=csv.DictReader(io.StringIO(raw),strict=True)
            cols=reader.fieldnames
            if not cols or len(cols)!=len(set(cols)) or not {"title","company","url"}<=set(cols) or set(cols)-{"title","company","url","location","skills"}:
                raise ValueError("Use title,company,url and optional location,skills CSV columns.")
            entries=list(reader)
            if any(None in x or any(v is None for v in x.values()) for x in entries): raise ValueError("Malformed CSV row.")
        else:
            obj=json.loads(raw)
            if source=="lever": entries=obj
            else: entries=obj.get("jobs") if isinstance(obj,dict) else None
        if not isinstance(entries,list) or not 1<=len(entries)<=MAX: raise ValueError("Import 1–100 records.")
        out=[]; seen=set()
        for x in entries:
            if not isinstance(x,dict): raise ValueError("Invalid record.")
            if source=="csv":
                title,employer,url,location,skills=x["title"],x["company"],x["url"],x.get("location",""),x.get("skills","")
            elif source=="greenhouse":
                title,employer,url,location,skills=x["title"],company,x["absolute_url"],(x.get("location") or {}).get("name",""),""
            elif source=="lever":
                title,employer,url,location,skills=x["text"],company,x["hostedUrl"],(x.get("categories") or {}).get("location",""),""
            else:
                if x.get("isListed") is not True: continue
                title,employer,url,location,skills=x["title"],company,x["jobUrl"],x.get("location",""),""
            row=dict(title=clean_text(title,200,True),company=clean_text(employer,200,True),
                url=canonical_url(clean_text(url,4096,True)),location=clean_text(location or "",300),skills=clean_text(skills or "",3000))
            if row["url"] not in seen: out.append(row); seen.add(row["url"])
        if not out: raise ValueError("No listed records to import.")
        return out
    except (KeyError,AttributeError,TypeError,csv.Error,json.JSONDecodeError) as exc:
        raise ValueError("Unsupported or malformed authorized import.") from exc

def save(repo,source,raw,*,company="",board="",permission="",accepted=False):
    rows=parse(source,raw,company=company,board=board,permission=permission,accepted=accepted)
    for row in rows:
        repo.add_manual_job(**row)
        ident=repo.conn.execute("SELECT id FROM career.manual_jobs WHERE user_id=%s AND url=%s",(repo.user_id,row["url"])).fetchone()[0]
        repo.conn.execute("""INSERT INTO career.manual_import_provenance(user_id,manual_job_id,source,board,permission_ref)
          VALUES(%s,%s,%s,%s,%s) ON CONFLICT(user_id,manual_job_id) DO NOTHING""",(repo.user_id,ident,source,board.strip(),permission.strip()))
    return len(rows)
