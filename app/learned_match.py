"""Small local TF-IDF/SVD semantic experiment; no CV or provider data used to fit.

Training text is the authored role/skill dictionary, not an independent corpus.
The learned signal is optional and does not override hard conflicts or establish
qualifications. No model downloads, external services, or stored user vectors.
"""
from functools import lru_cache
from collections import Counter
import math,re
from . import intelligence as ai

VERSION="authored-role-lsa-v1"
DIMENSIONS=12

def tokens(text):
    return re.findall(r"[a-z0-9][a-z0-9+#.]*",text.casefold())

@lru_cache(maxsize=1)
def model():
    import numpy as np
    docs=[" ".join([title,*skills]) for titles,skills in ai.CONCEPTS.values() for title in titles]
    counts=[Counter(tokens(d)) for d in docs]
    vocab={t:i for i,t in enumerate(sorted({t for d in counts for t in d}))}
    df=Counter(t for d in counts for t in d)
    idf=np.array([math.log((1+len(docs))/(1+df[t]))+1 for t in vocab])
    matrix=np.zeros((len(docs),len(vocab)))
    for i,d in enumerate(counts):
        for t,n in d.items(): matrix[i,vocab[t]]=1+math.log(n)
    matrix*=idf
    matrix/=np.maximum(np.linalg.norm(matrix,axis=1,keepdims=True),1e-12)
    _,_,vt=np.linalg.svd(matrix,full_matrices=False)
    return vocab,idf,vt[:DIMENSIONS]

def vector(text):
    import numpy as np
    vocab,idf,basis=model()
    counts=Counter(tokens(text))
    v=np.zeros(len(vocab))
    for t,n in counts.items():
        if t in vocab: v[vocab[t]]=1+math.log(n)
    v*=idf
    norm=np.linalg.norm(v)
    if norm<1e-12: return None
    z=basis@(v/norm)
    norm=np.linalg.norm(z)
    return z/norm if norm>1e-12 else None

def match(profile,job):
    base=ai.match(profile,job)
    # Do not use an embedding to turn missing evidence into a scored match.
    a=vector(" ".join(profile["skills"]+profile["roles"]+profile["target_roles"]))
    b=vector(" ".join([job["title"],*job["required"],*job["preferred"],*job["categories"]]))
    semantic=None if a is None or b is None else round(100*max(0,min(1,float(a@b))))
    score=base["score"]
    if score is not None and semantic is not None: score=round(.8*score+.2*semantic)
    if base["conflicts"]: tier="conflict"
    elif score is None: tier="insufficient"
    elif score>=70: tier="high relevance — review eligibility"
    elif score>=35: tier="explore"
    else: tier="lower relevance"
    return {**base,"score":score,"tier":tier,"rule_score":base["score"],"semantic_score":semantic,"version":VERSION}
