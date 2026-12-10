"""Authored comparison and timing, not independent evaluation or capacity proof."""
import json,time
from statistics import mean
from app import intelligence as ai,learned_match
from scripts.w03_evaluate import PROFILES,JOBS

def evaluate():
    results=[]
    started=time.perf_counter()
    learned_match.model()
    training_seconds=time.perf_counter()-started
    for name,skills,role,relevant in PROFILES:
        p=ai.profile_data(skills,role)
        rows=[]
        for ident,title,categories in JOBS:
            job=ai.job_data(title,categories=categories,geo="conflict" if ident=="blocked" else "compatible")
            rows.append((ident,ai.match(p,job),learned_match.match(p,job)))
        def ranked(index):
            return sorted(rows,key=lambda row:(bool(row[index]["conflicts"]),row[index]["score"] is None,-(row[index]["score"] or 0),row[0]))
        a,b=ranked(1),ranked(2)
        results.append({"profile":name,"rule_p5":sum(x[0] in relevant for x in a[:5])/5,
                        "learned_p5":sum(x[0] in relevant for x in b[:5])/5,
                        "learned_conflicts_top10":sum(bool(x[2]["conflicts"]) for x in b[:10])})
    p=ai.profile_data(skills="python,sql",roles="Data analyst")
    cases=[ai.job_data(title,categories=categories) for _,title,categories in JOBS]
    start=time.perf_counter()
    for i in range(1000): learned_match.match(p,cases[i%len(cases)])
    return {"method":"authored, non-independent, synthetic",
            "pairs":len(PROFILES)*len(JOBS),"rule_p5":mean(r["rule_p5"] for r in results),
            "learned_p5":mean(r["learned_p5"] for r in results),
            "learned_conflicts_top10":sum(r["learned_conflicts_top10"] for r in results),
            "training_seconds":round(training_seconds,4),"1000_matches_seconds":round(time.perf_counter()-start,4),
            "profiles":results}

if __name__=="__main__":
    result=evaluate()
    print(json.dumps(result,indent=2))
    if result["learned_conflicts_top10"]: raise SystemExit("Known conflicts ranked too high")
