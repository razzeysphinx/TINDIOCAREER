"""Dedicated process for bounded fixed-host Himalayas requests."""
import json,os,sys
from .discovery import http_candidate

def main():
    try:
        raw=sys.stdin.buffer.read(4097)
        if len(raw)>4096: return 1
        data=json.loads(raw)
        if set(data)!={"path","params"}: return 1
        response=http_candidate(data["path"],data["params"],api_key=os.getenv("HIMALAYAS_API_KEY"))
        sys.stdout.write(json.dumps(response,separators=(",",":"),ensure_ascii=False))
        return 0
    except Exception: return 1
if __name__=="__main__": raise SystemExit(main())
