"""One fixed inert bibliography recipe, not a network/search authority."""
import hashlib
import json
import stat
from pathlib import Path
from project_mission_research_schema import INPUT_PINS

RECIPE='RESEARCH_BIBLIOGRAPHY_V1'
PINS=INPUT_PINS
SUMMARY='Offline bibliography: two supplied identities; UNVERIFIED_METADATA; no live retrieval.'
KIND='INERT_SYNTHETIC_CROSSREF_SHAPED_FIXTURE'
OBSERVATION='Public title/DOI/year independently checked on publisher pages 2026-12-28; supplied record, not checked live in this fixture.'
PROVENANCE=(
 ("The Power Curve Working Group's assessment of wind turbine power performance prediction methods",'10.5194/wes-5-199-2020','https://doi.org/10.5194/wes-5-199-2020',2020,'journal-article','https://wes.copernicus.org/articles/5/199/2020/wes-5-199-2020.html'),
 ('Wind turbine power production and annual energy production depend on atmospheric stability and turbulence','10.5194/wes-1-221-2016','https://doi.org/10.5194/wes-1-221-2016',2016,'journal-article','https://wes.copernicus.org/articles/1/221/2016/'))
FIELDS=('title','doi','url','year','type')
FILES={
 'fixture-response.json':(599,'3eade0e0637a899de7aed0cffbcff14488c7570b6c3f4e2264de30383076bf8b'),
 'sources.json':(705,'c303fa790ef762624e55e15f52a9e410f5dd00eb60a3e6928fa33ccf51a4a31b'),
 'report.md':(1282,'569587315f5a18e4807707b65964c11b82b48e057fe4fed5c66d60f9fee261aa'),
 'verification.json':(1515,'28663df32e2114abc89b787b67f4e1e4a01b15111d8d70cff2f0b878d5331ad8'),
 'action.json':(185,'1a3f60ed12e7960db5cffc5678ef963cb3b042efedffd9d6e6287dcffc2d7c5b'),
 'result.txt':(86,'7c2fe3eed335b65ff492de6abb3dd707c65fa36c72fe48d2d381887f92f766e5')}

def need(ok):
    if not ok:raise ValueError('Research fixture proof mismatch')

def canonical(v):
    return json.dumps(v,ensure_ascii=True,allow_nan=False,sort_keys=True,separators=(',',':')).encode('ascii')

def identity(raw):return len(raw),hashlib.sha256(raw).hexdigest()

def exact(raw,pin):
    need(type(raw) is bytes and identity(raw)==pin)
    return raw

def provenance_valid(p):
    need(type(p) is tuple and len(p)==2 and all(type(row) is tuple and len(row)==6 and
        all(type(v) is (int if i==3 else str) for i,v in enumerate(row)) for row in p)
        and p==PROVENANCE and len(canonical(p))<=2048)

def source_identities():
    root=Path(__file__).absolute().parent
    out=[]
    for name in (*[r[0] for r in PINS],'research_tools.py','autonomous_engine.py'):
        p=root/name;info=p.lstat()
        need(p.resolve(strict=True)==p and stat.S_ISREG(info.st_mode) and info.st_nlink==1 and not info.st_mode&0o222)
        out.append((info.st_dev,info.st_ino,info.st_size,info.st_mtime_ns,info.st_ctime_ns))
    return tuple(out)

def _json(raw):
    def pairs(xs):
        result={}
        for k,v in xs:
            need(k not in result);result[k]=v
        return result
    def bad(_):raise ValueError('Research fixture proof mismatch')
    return json.loads(raw.decode('utf-8','strict'),object_pairs_hook=pairs,parse_constant=bad)

def reviewed_files(pins,provenance):
    need(type(pins) is tuple and pins==PINS)
    provenance_valid(provenance)
    import safe_artifacts as safe
    root=Path(__file__).absolute().parent
    before=source_identities()
    safe.read_snapshot(root,'research_tools.py',11895,size=11895,digest='73fb0a293203922a611a8fbe2ac35561316c84bac5a9c2b45a677ba1c13e2ca5')
    raw,record=(safe.read_snapshot(root,name,length,size=length,digest=sha)
                for name,length,sha in PINS)
    old=_json(record)
    expected=[dict(zip((*FIELDS,'publisher_url'),r,strict=True)) for r in provenance]
    need(type(old) is dict and type(old.get('records')) is list and canonical(old['records'])==canonical(expected)
         and old.get('publisher_identity_observation')=='Public title/DOI/year independently checked by coordinator 2026-12-28; supplied metadata, not a live Crossref result'
         and old.get('fixture_response_sha256')==identity(raw)[1] and old.get('live_crossref') is False
         and old.get('full_text_accessed') is False and old.get('scientific_validation')=='UNCONFIRMED'
         and source_identities()==before)
    return raw

def _envelope(raw):
    import research_tools as rt
    need(type(raw) is bytes and 0<len(raw)<=4096)
    data=rt._metadata_json(raw)
    expected={'status':'ok','message-type':'work-list','message':{'items':[
        {'title':[r[0]],'DOI':r[1],'URL':r[2],'published':{'date-parts':[[r[3]]]},'type':r[4]}
        for r in PROVENANCE]}}
    need(canonical(data)==canonical(expected))

def verify_pure(pins,provenance,*,_run):
    import execution_authority as authority
    from project_mission_execution import ResearchRun
    need(type(_run) is ResearchRun)
    active=authority.recheck(_run=_run)
    need(active._selected_run is _run and active.execution_id==_run.eid and active.action=='research_publish_v1')
    import research_tools as rt
    import autonomous_engine as ae
    ids=source_identities();raw=reviewed_files(pins,provenance);_envelope(raw)
    root=Path(__file__).absolute().parent
    need(Path(rt.__file__).absolute()==root/'research_tools.py' and Path(ae.__file__).absolute()==root/'autonomous_engine.py')
    authority.recheck(_run=_run)
    records=rt._metadata_records(raw) # sole actual metadata projection
    need(type(records) is list and len(records)==2)
    for result,expected in zip(records,provenance,strict=True):
        need(type(result) is dict and set(result)==set(FIELDS) and
             all(type(result[k]) is (int if k=='year' else str) for k in FIELDS) and
             tuple(result[k] for k in FIELDS)==expected[:5])
    authority.recheck(_run=_run)
    source=canonical({'evidence_status':'UNVERIFIED_METADATA','records':records,'response_kind':KIND,
        'response_sha256':identity(raw)[1],'schema_version':'research_bibliography_fixture_v1'})+b'\n'
    literal=ae._report_source_literal
    lines=['# Bibliografie offline sintetica','',
           'Two supplied publisher identities; bibliographic comparison only.',
           'Evidence: UNVERIFIED_METADATA. Publisher identity: PREVIOUSLY_REVIEWED_SUPPLIED_RECORD.',
           'Response: '+KIND+'; no live retrieval.',
           'Fixture SHA-256: '+identity(raw)[1],'Sources SHA-256: '+identity(source)[1],'',
           '## Catalog surse - UNVERIFIED_METADATA']
    for r in records:
        lines.append('- Titlu: '+literal(r['title'])+' | DOI declarat: '+literal(r['doi'])+' | An: '+literal(r['year'])+
            ' | Tip: '+literal(r['type'])+' | URL text inert: '+literal(r['url'],url=True))
    lines.extend(['','## Limite','No full text accessed; scientific validation UNCONFIRMED.',
                  'The bibliography does not verify the numerical engineering example.',
                  'No model, provider or network was used; not a literature search or a scientific conclusion.'])
    report=('\n'.join(lines)+'\n').encode('ascii')
    actual={'fixture-response.json':raw,'sources.json':source,'report.md':report}
    verification=canonical({'evidence_status':'UNVERIFIED_METADATA',
        'files':{name:{'bytes':identity(v)[0],'sha256':identity(v)[1]} for name,v in actual.items()},
        'full_text_accessed':False,'live_crossref':False,'operational_authority':False,
        'publisher_identity_observation':OBSERVATION,'publisher_identity_status':'PREVIOUSLY_REVIEWED_SUPPLIED_RECORD',
        'publisher_records':[dict(r,publisher_url=p[5]) for r,p in zip(records,provenance,strict=True)],
        'records_count':len(records),'schema':'research_bibliography_verification_v1',
        'scientific_validation':'UNCONFIRMED','scope':'SYNTHETIC_OFFLINE_FIXTURE','source_response_kind':KIND})+b'\n'
    actual.update({'verification.json':verification,'result.txt':SUMMARY.encode('ascii')})
    for name,value in actual.items():exact(value,FILES[name])
    need(source_identities()==ids and reviewed_files(pins,provenance)==raw)
    authority.recheck(_run=_run)
    return tuple(actual.items())
