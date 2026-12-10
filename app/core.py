"""Local MVP: explicit skill review, safe manual imports and deterministic ranking."""
import re, sqlite3, io, zipfile
from pathlib import Path
from urllib.parse import urlsplit, urlunsplit
from pypdf import PdfReader
from docx import Document

SKILLS = ('python','javascript','typescript','react','next.js','node.js','sql','postgresql','excel','google sheets','customer service','project management','sales','copywriting','seo','figma','canva','automation','n8n','zapier','fastapi','docker','github','data analysis','virtual assistant','bookkeeping','video editing','api','communication')
STATUSES = ('Saved','Interested','Preparing application','Applied','Under review','Interview scheduled','Assessment','Final interview','Offer received','Accepted','Rejected','Withdrawn','Archived')
MAX_BYTES = 5*1024*1024

def extract_text(name, data):
    if not data or len(data)>MAX_BYTES: raise ValueError('Choose a nonempty file up to 5 MB.')
    ext=Path(name).suffix.lower()
    if ext=='.txt': text=data.decode('utf-8-sig')
    elif ext=='.pdf':
        if not data.startswith(b'%PDF-'): raise ValueError('Invalid PDF.')
        pdf=PdfReader(io.BytesIO(data))
        if pdf.is_encrypted or len(pdf.pages)>30: raise ValueError('Use an unlocked PDF of up to 30 pages.')
        text='\n'.join(p.extract_text() or '' for p in pdf.pages)
    elif ext=='.docx':
        with zipfile.ZipFile(io.BytesIO(data)) as z:
            if sum(x.file_size for x in z.infolist())>20*1024*1024 or len(z.infolist())>500: raise ValueError('Document exceeds extraction limits.')
        doc=Document(io.BytesIO(data))
        blocks=[p.text for p in doc.paragraphs]
        for table in doc.tables:
            for row in table.rows:
                blocks.extend(cell.text for cell in row.cells)
        text='\n'.join(blocks)
    else: raise ValueError('Use PDF, DOCX or TXT.')
    if not text.strip(): raise ValueError('No text extracted. Scanned documents require OCR, not yet supported.')
    return text[:100000]

def skills_in(text, vocabulary=SKILLS):
    return sorted({s.lower() for s in vocabulary if re.search(r'(?<![\w])'+re.escape(s)+r'(?![\w])',text,re.I)})

def split_skills(text):
    return sorted({s.strip().lower()[:80] for s in text.split(',') if s.strip()})[:100]

def canonical_url(value):
    if not isinstance(value,str) or not 1<=len(value)<=4096 or any(c.isspace() or ord(c)<32 or ord(c)==127 or c=="\\" for c in value):
        raise ValueError('Use a valid HTTPS job link.')
    u=urlsplit(value)
    if u.scheme!='https' or not u.hostname or u.username is not None or u.password is not None or u.port==0:
        raise ValueError('Use a valid HTTPS job link.')
    return urlunsplit(('https',u.netloc.lower(),u.path or '/',u.query,''))

def rank(profile, required):
    a,b=set(profile),set(required)
    return {'score':round(100*len(a&b)/len(b)) if b else None,'matched':sorted(a&b),'gaps':sorted(b-a)}

def connect(path):
    db=sqlite3.connect(path); db.row_factory=sqlite3.Row
    db.executescript('''CREATE TABLE IF NOT EXISTS profile (id INTEGER PRIMARY KEY CHECK(id=1), skills TEXT NOT NULL);
    CREATE TABLE IF NOT EXISTS jobs (id INTEGER PRIMARY KEY, title TEXT NOT NULL, company TEXT NOT NULL, location TEXT NOT NULL, url TEXT NOT NULL UNIQUE, skills TEXT NOT NULL, status TEXT NOT NULL DEFAULT 'Saved', source TEXT NOT NULL DEFAULT 'manual', created TEXT DEFAULT CURRENT_TIMESTAMP);''')
    return db

def add_job(db,title,company,location,url,skills):
    if not title.strip() or not company.strip(): raise ValueError('Title and company are required.')
    db.execute('INSERT INTO jobs(title,company,location,url,skills) VALUES(?,?,?,?,?) ON CONFLICT(url) DO NOTHING',(title.strip()[:200],company.strip()[:200],location.strip()[:200],canonical_url(url),','.join(split_skills(skills))))
    db.commit()
