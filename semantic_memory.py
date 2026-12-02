"""Local vector memory. Explicit ingestion; no cloud by default. Separate embedding spaces."""
import json, math, hashlib, sqlite3, time, os, re
from pathlib import Path
from contextlib import contextmanager
from urllib.request import Request, urlopen
import storage_paths
MODEL='embeddinggemma'

def root():
    p=(Path(os.environ['LOCALAPPDATA'])/'ResearchStudioAI' if os.name=='nt' and not os.getenv('RSA_DATA') else storage_paths.workspace_data())/'semantic';p.mkdir(parents=True,exist_ok=True);return p

@contextmanager
def db():
    c=sqlite3.connect(root()/'memory.sqlite',timeout=30)
    c.execute('CREATE TABLE IF NOT EXISTS chunks (id TEXT, space TEXT, source TEXT, scope TEXT, content TEXT, vector TEXT, ts REAL, PRIMARY KEY(id,space))')
    try:
        with c:yield c
    finally:c.close()

def vector(v):
    if not isinstance(v,list) or not 1<=len(v)<=8192 or any(type(x) not in (int,float) or not math.isfinite(x) for x in v):raise ValueError('Vector invalid')
    norm=math.sqrt(sum(x*x for x in v))
    if not norm or not math.isfinite(norm):raise ValueError('Vector nul sau invalid')
    return [x/norm for x in v]

def embed_local(texts):
    req=Request('http://127.0.0.1:11434/api/embed',data=json.dumps({'model':MODEL,'input':texts,'truncate':False}).encode(),headers={'Content-Type':'application/json'})
    with urlopen(req,timeout=120) as r:obj=json.load(r)
    return obj['embeddings']

def add(source,text,scope='global',embed=embed_local,space='ollama:embeddinggemma'):
    if not isinstance(text,str) or not text.strip() or len(text)>200000:raise ValueError('Text 1–200000 caractere')
    if not isinstance(source,str) or not source.strip() or len(source)>500 or not isinstance(scope,str) or not re.fullmatch(r'global|[a-f0-9]{12}',scope):raise ValueError('Sursă sau scope invalid')
    chunks=[text[i:i+1600] for i in range(0,len(text),1400)]
    records=[];dimension=None
    for i in range(0,len(chunks),8):
        batch=chunks[i:i+8];vs=embed(batch)
        if len(vs)!=len(batch):raise ValueError('Număr de vectori invalid')
        for t,v in zip(batch,vs):
            v=vector(v)
            if dimension is not None and dimension!=len(v):raise ValueError('Dimensiuni vectori incompatibile')
            dimension=len(v);ident=hashlib.sha256((scope+'\0'+source+'\0'+t).encode()).hexdigest()
            records.append((ident,space,source,scope,t,json.dumps(v),time.time()))
    with db() as c:
        c.execute('BEGIN IMMEDIATE')
        c.execute('DELETE FROM chunks WHERE source=? AND scope=? AND space=?',(source,scope,space))
        c.executemany('INSERT OR REPLACE INTO chunks VALUES (?,?,?,?,?,?,?)',records)
    return {'chunks':len(chunks),'space':space,'source':source}

def search(query,scope='global',k=5,embed=embed_local,space='ollama:embeddinggemma'):
    if not isinstance(query,str) or not query.strip() or len(query)>8000 or type(k) is not int or not 1<=k<=20:raise ValueError('Interogare invalidă')
    with db() as c:rows=c.execute('SELECT id,source,content,vector FROM chunks WHERE space=? AND scope=?',(space,scope)).fetchall()
    if not rows:return []
    q=vector(embed([query])[0]);hits=[]
    for ident,source,text,v in rows:
        v=json.loads(v)
        if len(v)!=len(q):continue
        hits.append({'id':ident,'source':source,'text':text,'score':sum(a*b for a,b in zip(q,v)),'space':space})
    return sorted(hits,key=lambda x:-x['score'])[:k]

def status():
    with db() as c:rows=c.execute('SELECT space,scope,COUNT(*) FROM chunks GROUP BY space,scope').fetchall()
    return {'path':str(root()),'indexes':[{'space':s,'scope':p,'chunks':n} for s,p,n in rows],'local_model':MODEL}

def delete(source,scope='global'):
    with db() as c:return c.execute('DELETE FROM chunks WHERE source=? AND scope=?',(source,scope)).rowcount
