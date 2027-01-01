"""Local vector memory. Explicit ingestion; no cloud by default. Separate embedding spaces."""
import json, math, hashlib, sqlite3, time, re
from contextlib import contextmanager
from urllib.request import Request
from secure_http import urlopen
import storage_paths
MODEL='embeddinggemma'
PROJECT_SCOPE_PREFIX='project:v1:'

def _deny_project_scope(scope):
    if ((isinstance(scope,str) and str.startswith(scope,PROJECT_SCOPE_PREFIX))
            or (type(scope) in (bytes,bytearray,memoryview) and bytes(scope[:11])==PROJECT_SCOPE_PREFIX.encode('ascii'))):
        raise ValueError('Reserved project scope')

# The SQL exclusion also covers callers that supply a non-string SQLite
# parameter; the legacy namespace must not see or delete reserved rows.
_LEGACY_SCOPE_SQL="(scope IS NULL OR substr(CAST(scope AS BLOB),1,11)<>CAST(? AS BLOB))"

def dot_product(a,b):
    return sum(x*y for x,y in zip(a,b))


def root():
    p = storage_paths.user_data_root() / 'semantic'
    p.mkdir(parents=True, exist_ok=True)
    return p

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
    import execution_authority as authority
    active=authority.tool_sink('memory','local',{'texts':texts})
    req=Request('http://127.0.0.1:11434/api/embed',data=json.dumps({'model':MODEL,'input':texts,'truncate':False}).encode(),headers={'Content-Type':'application/json'})
    def unique(pairs):
        obj=dict(pairs)
        if len(obj)!=len(pairs):raise ValueError('Embedding response invalid')
        return obj
    def invalid_constant(_):raise ValueError('Embedding response invalid')
    with urlopen(req,timeout=min(120,active.seconds)) as r:
        if r.status!=200:raise ValueError('Embedding response invalid')
        try:obj=json.loads(r.read().decode('utf-8'),object_pairs_hook=unique,parse_constant=invalid_constant)
        except (ValueError,RecursionError):raise ValueError('Embedding response invalid') from None
    # Ollama may echo the bare request name or its canonical default tag.
    # This is a protocol check, NOT a proof of loaded model/digest identity.
    if (type(obj) is not dict or obj.get('model') not in (MODEL,MODEL+':latest')
            or 'error' in obj):raise ValueError('Embedding response invalid')
    vs=obj.get('embeddings')
    if type(vs) is not list or not vs or len(vs)!=len(texts):raise ValueError('Număr de vectori invalid')
    dimension=None
    # Validate the entire batch before the guarded leaf can report delivery.
    # Leave existing normalization/storage behavior and embedding spaces intact.
    for v in vs:
        try:validated=vector(v)
        except (ValueError,OverflowError):raise ValueError('Vector invalid') from None
        if dimension is not None and dimension!=len(validated):raise ValueError('Dimensiuni vectori incompatibile')
        dimension=len(validated)
    return vs

def add(source,text,scope='global',embed=embed_local,space='ollama:embeddinggemma',*,authorized=False):
    _deny_project_scope(scope)
    if embed is not embed_local:
        return _add_impl(source,text,scope,embed,space)
    if authorized is not True:raise PermissionError('Ingestion requires explicit operator authorization')
    if not isinstance(text,str) or not text.strip() or len(text)>200000:raise ValueError('Text 1–200000 caractere')
    import execution_authority as authority
    calls=((len(text)+1399)//1400+7)//8
    with authority.operator_session({'memory'},{'local'},calls,calls) as session:
        def guarded(batch):
            return authority.operator_leaf(session,'memory',{'texts':batch},lambda:embed_local(batch),route='local')
        return _add_impl(source,text,scope,guarded,space,session=session)

def _add_impl(source,text,scope,embed,space,session=None):
    if not isinstance(text,str) or not text.strip() or len(text)>200000:raise ValueError('Text 1–200000 caractere')
    if not isinstance(source,str) or not source.strip() or len(source)>500 or not isinstance(scope,str) or not re.fullmatch(r'global|[a-f0-9]{12}',scope):raise ValueError('Sursă sau scope invalid')
    from export_guard import checked_record
    checked_record({'source':source,'text':text,'scope':scope,'space':space})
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
    def persist():
        checked_record(records)
        with db() as c:
            c.execute('BEGIN IMMEDIATE')
            c.execute('DELETE FROM chunks WHERE source=? AND scope=? AND space=?',(source,scope,space))
            c.executemany('INSERT OR REPLACE INTO chunks VALUES (?,?,?,?,?,?,?)',records)
    if session is None:persist()  # trusted injected fixture embedder only
    else:
        import execution_authority as authority
        authority.operator_mutation(session,persist)
    return {'chunks':len(chunks),'space':space,'source':source}

def search(query,scope='global',k=5,embed=embed_local,space='ollama:embeddinggemma'):
    _deny_project_scope(scope)
    if not isinstance(query,str) or not query.strip() or len(query)>8000 or type(k) is not int or not 1<=k<=20:raise ValueError('Interogare invalidă')
    with db() as c:rows=c.execute('SELECT id,source,content,vector FROM chunks WHERE space=? AND scope=? AND '+_LEGACY_SCOPE_SQL,(space,scope,PROJECT_SCOPE_PREFIX)).fetchall()
    if not rows:return []
    q=vector(embed([query])[0]);hits=[]
    for ident,source,text,v in rows:
        v=json.loads(v)
        if len(v)!=len(q):continue
        hits.append({'id':ident,'source':source,'text':text,'score':dot_product(q,v),'space':space})
    return sorted(hits,key=lambda x:-x['score'])[:k]

def status():
    with db() as c:rows=c.execute('SELECT space,scope,COUNT(*) FROM chunks WHERE '+_LEGACY_SCOPE_SQL+' GROUP BY space,scope',(PROJECT_SCOPE_PREFIX,)).fetchall()
    return {'path':str(root()),'indexes':[{'space':s,'scope':p,'chunks':n} for s,p,n in rows],'local_model':MODEL}

def delete(source,scope='global'):
    _deny_project_scope(scope)
    import execution_authority as authority
    def persist():
        with db() as c:return c.execute('DELETE FROM chunks WHERE source=? AND scope=? AND '+_LEGACY_SCOPE_SQL,(source,scope,PROJECT_SCOPE_PREFIX)).rowcount
    return authority.operator_configuration(persist)
