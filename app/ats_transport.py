"""Fixed documented GET endpoints. Explicit operator authority is checked upstream."""
import json,re
from urllib.request import Request,build_opener,ProxyHandler
from urllib.error import HTTPError,URLError
from .integration_http import NoRedirect,IntegrationError

ENDPOINTS={
 "greenhouse":"https://boards-api.greenhouse.io/v1/boards/{}/jobs",
 "lever":"https://api.lever.co/v0/postings/{}?mode=json&limit=100",
 "ashby":"https://api.ashbyhq.com/posting-api/job-board/{}",
}
MAX=2*1024*1024

def endpoint(source,board):
    if source not in ENDPOINTS or not isinstance(board,str) or not re.fullmatch("[A-Za-z0-9_-]{1,100}",board):
        raise ValueError("Invalid approved ATS board.")
    return ENDPOINTS[source].format(board)

def request(source,board,*,opener=None):
    url=endpoint(source,board)
    req=Request(url,headers={"Accept":"application/json","User-Agent":"TindioCareer/0.3 (authorized employer board)"},method="GET")
    try:
        with (opener or build_opener(ProxyHandler({}),NoRedirect())).open(req,timeout=8) as response:
            if response.status!=200: return response.status,response.headers.get("Retry-After"),None
            if response.headers.get_content_type()!="application/json": raise IntegrationError("Unexpected response type")
            body=response.read(MAX+1)
            if len(body)>MAX: raise IntegrationError("ATS response too large")
            return 200,None,json.loads(body)
    except HTTPError as exc:
        try: return exc.code,exc.headers.get("Retry-After"),None
        finally: exc.close()
    except (URLError,OSError,ValueError): raise IntegrationError("ATS request failed") from None

if __name__=="__main__":
    import sys
    try:
        x=json.loads(sys.stdin.buffer.read(1024))
        if set(x)!={"source","board"}: raise ValueError()
        print(json.dumps(request(x["source"],x["board"]),ensure_ascii=False,separators=(",",":")))
    except Exception: raise SystemExit(1)
