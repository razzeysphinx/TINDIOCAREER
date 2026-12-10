"""Small authored synthetic benchmark. Not independent or representative of hiring outcomes."""
from app import intelligence as a
from app.core import skills_in

# Relevant job IDs are authored per profile, independently listed below; this
# intentionally tests related titles, sparse categories and hard conflicts.
PROFILES=[
("automation","python, n8n, zapier, api, automation","Automation specialist",{"integration","workflow","rpa","backend"}),
("data","sql, excel, power bi, tableau, data analysis","Data analyst",{"reporting","bi","analytics","finance_analyst"}),
("support","customer support, crm, hubspot, communication","Customer service representative",{"success","helpdesk","support","sales"}),
("admin","calendar management, email management, google sheets, data entry","Virtual assistant",{"executive","office","operations","data_entry"}),
("creative","video editing, premiere pro, capcut, canva","Video editor",{"motion","producer","graphic","content"}),
("finance","bookkeeping, quickbooks, accounts payable, excel","Bookkeeper",{"payable","accountant","payroll","finance_analyst"}),
]
JOBS=[
("integration","Integration engineer","api, automation"),("workflow","Workflow specialist","n8n, automation"),("rpa","RPA developer","automation"),("backend","Backend engineer","python, api"),
("reporting","Reporting analyst","excel, sql"),("bi","BI analyst","power bi"),("analytics","Analytics specialist","tableau, sql"),("finance_analyst","Financial analyst","excel, financial analysis"),
("success","Customer success manager","crm, customer success"),("helpdesk","Help desk specialist","technical support"),("support","Support agent","customer support"),("sales","Sales development representative","hubspot, crm"),
("executive","Executive assistant","calendar management"),("office","Office coordinator","administrative support"),("operations","Operations assistant","google sheets"),("data_entry","Data entry specialist","data entry"),
("motion","Motion designer","motion graphics, premiere pro"),("producer","Video producer","video production"),("graphic","Graphic designer","canva, photoshop"),("content","Content creator","video editing"),
("payable","Accounts payable specialist","accounts payable, quickbooks"),("accountant","Accountant","accounting"),("payroll","Payroll specialist","payroll, excel"),
("devops","Cloud engineer","aws, kubernetes"),("recruit","Recruiter","recruitment"),("designer","UX researcher","figma, user research"),("manager","Scrum master","scrum, jira"),
("blocked","Automation engineer","automation, python, n8n, api"), # known geographic conflict
]
def evaluate():
    summary=[]
    for name,skills,role,relevant in PROFILES:
        p=a.profile_data(skills,role)
        legacy=set(skills_in(skills))
        pairs=[]
        for id,title,categories in JOBS:
            job=a.job_data(title,categories=categories,geo="conflict" if id=="blocked" else "compatible")
            m=a.match(p,job)
            tokens=set(skills_in(categories))
            baseline=len(legacy&tokens)/len(tokens) if tokens else 0
            pairs.append((id,baseline,m))
        old=sorted(pairs,key=lambda t:(-t[1],t[0]))
        new=sorted(pairs,key=lambda t:(bool(t[2]["conflicts"]),t[2]["score"] is None,-(t[2]["score"] or 0),t[0]))
        def precision(items,k): return sum(x[0] in relevant for x in items[:k])/k
        summary.append(dict(profile=name,pairs=len(pairs),baseline_p5=precision(old,5),local_p5=precision(new,5),
                            baseline_p10=precision(old,10),local_p10=precision(new,10),
                            conflicts_in_top10=sum(bool(x[2]["conflicts"]) for x in new[:10])))
    return summary
if __name__=="__main__":
    import json
    results=evaluate()
    print(json.dumps(results,indent=2))
    for key in ("baseline_p5","local_p5","baseline_p10","local_p10"):
        print(key,round(sum(r[key] for r in results)/len(results),4))
    print("Total pairs",sum(r["pairs"] for r in results))
    print("Known conflicts in top 10",sum(r["conflicts_in_top10"] for r in results))
