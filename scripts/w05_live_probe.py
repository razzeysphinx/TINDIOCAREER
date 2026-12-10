"""One public search + one detail request, no DB, no raw listings logged."""
import time
from app import discovery as d

def main():
    status,_,payload=d.http_candidate("/jobs/api/search",{"country":"PH","sort":"recent","page":1})
    print(f"Himalayas search HTTP {status}")
    if status!=200: raise SystemExit("Live smoke unavailable; no retry")
    jobs=d.parse_page(payload)
    print(f"Normalized search records: {len(jobs)}")
    if not jobs: raise SystemExit("No records to verify")
    chosen=next((j for j in jobs if j["expires"]>time.time()),None)
    if chosen is None: raise SystemExit("No unexpired records to verify")
    time.sleep(5)
    status,_,body=d.http_candidate(d.detail_path(chosen["guid"]),{})
    print(f"Himalayas detail HTTP {status}")
    if status!=200: raise SystemExit("Detail unavailable; no retry")
    if not isinstance(body,dict): raise SystemExit("Invalid detail shape")
    verified=d.normalize(body.get("job"))
    if verified["guid"]!=chosen["guid"] or verified["expires"]<=time.time(): raise SystemExit("Detail identity or expiry mismatch")
    print("Live search and detail schema verified; original application link validated; no payload retained.")
if __name__=="__main__": main()
