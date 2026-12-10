"""Truthful local application-writing templates; no external AI or auto-submit."""
def _display(value):
    names={"python":"Python","sql":"SQL","api":"API","seo":"SEO","crm":"CRM","javascript":"JavaScript","typescript":"TypeScript","node.js":"Node.js","next.js":"Next.js","n8n":"n8n","ui":"UI","ux":"UX","figma":"Figma","excel":"Excel"}
    return names.get(value.casefold(),value.title())

def generate(profile,*,title,company,achievement="",motivation="",tone="professional"):
    title=title.strip(); company=company.strip(); achievement=achievement.strip(); motivation=motivation.strip()
    if not title or len(title)>200 or not company or len(company)>200: raise ValueError("Enter a job title and company.")
    if len(achievement)>1200 or len(motivation)>1000: raise ValueError("Keep each supporting note under the stated limit.")
    if tone not in ("professional","warm","concise"): raise ValueError("Choose a writing tone.")
    roles=profile.get("roles",[]); skills=profile.get("skills",[]); years=profile.get("years")
    background=[]
    if roles: background.append("My confirmed background includes "+", ".join(_display(x) for x in roles[:3])+".")
    if years is not None: background.append(f"I have confirmed {years:g} years of overall experience.")
    if skills: background.append("My confirmed skills include "+", ".join(_display(x) for x in skills[:8])+".")
    if achievement: background.append("A relevant example I would like to highlight: "+achievement)
    if not background: background.append("I would welcome the opportunity to discuss how my background could support your team.")
    opener={"professional":"I am writing to express my interest in","warm":"I was pleased to find the opportunity for","concise":"I am applying for"}[tone]
    greeting="Hello," if tone=="warm" else "Dear Hiring Team,"
    why=(" "+motivation) if motivation else ""
    cover=f"""{greeting}

{opener} the {title} position at {company}.{why}

{" ".join(background)}

I would appreciate the opportunity to discuss the role and learn more about your team's needs. Thank you for your time and consideration.

Kind regards,
[Your name]"""
    recruiter=f"""Hello [Recruiter name],

I came across the {title} opportunity at {company} and would like to express my interest. {" ".join(background)}

If the position is still open, I would appreciate any information about the next steps.

Thank you,
[Your name]"""
    followup=f"""Subject: Follow-up on {title} application

Hello [Recruiter name],

I hope you are doing well. I would appreciate an update on the {title} opportunity at {company}. [If you have already applied, confirm the submission date and mention it here.] I remain interested in the opportunity and would welcome any information about the next steps.

Thank you for your time.

Kind regards,
[Your name]"""
    skill_prompts="\n".join(f"- Describe a real project using {_display(skill)}. Explain your own contribution and evidence of the result." for skill in skills[:6])
    if not skill_prompts: skill_prompts="- Identify relevant skills you can demonstrate truthfully."
    interview=f"""Interview preparation — {title} at {company}

Research before the interview
- Verify the job requirements on the original posting and the company's official website.
- Identify three questions about the role, team and measures of success.

Practice questions (not predictions of employer questions)
- Tell me about yourself and why this position interests you.
- Describe a challenging task, your actions and the actual outcome.
- How do you prioritize competing tasks?
{skill_prompts}

Prepare STAR examples
Situation: [your real context]
Task: [your responsibility]
Action: [what you personally did]
Result: [actual outcome; quantify only if verified]

Your example to expand: {achievement or "[Add a real example]"}

Questions to ask
- What would success look like in the first 90 days?
- What challenges is the team working on?
- What are the next steps and expected timeline?

Review before use: do not invent experience, credentials, metrics or employer-specific facts."""
    return {"cover-letter":cover,"recruiter-message":recruiter,"follow-up":followup,"interview-prep":interview}
