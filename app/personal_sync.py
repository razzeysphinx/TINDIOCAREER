"""Explicit, limited local refresh. No daemon, no profile data sent to provider."""
import time
from . import discovery as d,live,intelligence as ai

def refresh(db,*,request=live.transport,now=time.time,sleep=time.sleep):
    # One generic PH search, then at most three detail checks selected locally.
    # Reuse cached search; never send a CV, profile keywords or personal query.
    result=live.sync(db,"",1,request=request,now=now,sleep=sleep)
    candidates=d.list_jobs(db,mode="live",now=now)
    profile=ai.read_profile(db)
    ranked=ai.rank_listings(profile,candidates)
    checked=0
    for job,match in ranked:
        if checked>=3: break
        if match["conflicts"]: continue
        if int(now())-900<job.get("detail_checked",0)<=int(now()): continue
        checked+=1
        try:
            live.recheck(db,job["guid"],request=request,now=now,sleep=sleep)
        except d.DiscoveryError:
            # Do not show unverified results or retry a blocked request.
            return {"search":result["outcome"],"detail_attempts":checked,"outcome":"detail deferred"}
    return {"search":result["outcome"],"detail_attempts":checked,"outcome":"refreshed"}
