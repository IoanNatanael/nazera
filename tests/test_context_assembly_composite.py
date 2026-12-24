"""HCA/1 offline research only. Candidate and independent fixture evaluator.
The candidate never receives case IDs, corpus/gold or unrestricted store.
See docs/research/CONTEXT-ASSEMBLY-COMPOSITE-POC.md for exact interfaces.
"""
import copy
import hashlib
import json
import re
import sqlite3
import statistics
import unittest
from pathlib import Path
from unittest import mock

SCOPE = 'research/hca'
SPACE = 'corpus-dev'
OTHER_SCOPE = 'external/unauthorized'
OTHER_SPACE = 'wrong-space'
FRAMING = 'CANONICAL_JSON_TYPED_BLOCKS_V1'
UNKNOWN = 'UNKNOWN'
COMPLETED = {'BASELINE_ONLY','NO_MATCH','SYNTHETIC_CONTEXT_READY'}


class Refusal(ValueError):
    def __init__(self, decision, reason):
        self.decision, self.reason = decision, reason
        super().__init__(reason)


def check(ok, reason, decision='DENY'):
    if not ok:
        raise Refusal(decision, reason)


def canonical(obj):
    return json.dumps(obj, ensure_ascii=False, sort_keys=True, separators=(',', ':'), allow_nan=False).encode('utf-8')


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def exact(obj, names, reason='schema'):
    check(type(obj) is dict and set(obj)==set(names.split()), reason)


def integer(v, low, high, reason='integer'):
    check(type(v) is int and low<=v<=high, reason)


def member(v, values, reason='enum'):
    check(type(v) is str and v in values, reason)


def text(v, cap, reason='text'):
    check(type(v) is str and 0<len(v)<=cap, reason)
    try:
        raw=v.encode('utf-8')
    except UnicodeError:
        raise Refusal('DENY',reason) from None
    check(len(raw)<=cap and not any(ord(ch)<32 and ch not in '\n\t' or ord(ch)==127 for ch in v),reason)
    return raw


def ident(v):
    text(v,96,'identity')
    check(re.fullmatch(r'[A-Za-z0-9_.-]+',v) is not None,'identity')


def digest(v):
    check(type(v) is str and re.fullmatch(r'[0-9a-f]{64}',v) is not None,'digest')


def indexed(rows, key, cap):
    check(type(rows) is list and len(rows)<=cap,'catalog_limit')
    out={}
    for row in rows:
        check(type(row) is dict and key in row,'catalog_shape')
        ident(row[key]); check(row[key] not in out,'duplicate_id')
        out[row[key]]=row
    return out


def scope(obj):
    member(obj['scope'],{SCOPE,OTHER_SCOPE},'scope')
    member(obj['space'],{SPACE,OTHER_SPACE},'space')


def literal_match(terms):
    # NZ297 literal_match: bounded caller tokens, program-owned OR grammar.
    check(type(terms) is list and 1<=len(terms)<=4,'query')
    seen=set()
    for term in terms:
        text(term,64,'query')
        check(len(term)<=32 and term.isalnum() and term.casefold() not in seen,'query')
        seen.add(term.casefold())
    return ' OR '.join('"'+term+'"' for term in sorted(terms))


def preflight(request, host, mode, phase):
    """Metadata only. No callbacks and no indexing inside this function."""
    member(mode,{'A','B'},'mode')
    exact(request,'scope space objective mandatory_text retrieval_opt_in skill_opt_in requested_skill literal_queries max_hits')
    scope(request); text(request['objective'],1024); text(request['mandatory_text'],1024)
    for k in ('retrieval_opt_in','skill_opt_in'):
        check(type(request[k]) is bool,'opt_in')
    integer(request['max_hits'],1,3,'max_hits')
    expression=literal_match(request['literal_queries'])
    exact(host,'permitted_scope permitted_space inventory skill_manifests skill_approvals state uncertain transitions budget_proof')
    member(host['state'],{'ACTIVE','STOP','UNKNOWN'},'host_state')
    check(type(host['uncertain']) is bool,'uncertainty')
    check(host['state']!='STOP','stopped','HOLD_STOPPED')
    check(host['state']=='ACTIVE' and not host['uncertain'],'uncertain','HOLD')
    check((host['permitted_scope'],host['permitted_space'])==(SCOPE,SPACE),'host_scope')
    check((request['scope'],request['space'])==(SCOPE,SPACE),'request_scope')
    inv=indexed(host['inventory'],'source_id',32)
    refs=set()
    for m in inv.values():
        exact(m,'source_id scope space sha256 approval_ref approval_status freshness receipt_sha256')
        scope(m); digest(m['sha256']); digest(m['receipt_sha256']); ident(m['approval_ref'])
        check(m['approval_ref'] not in refs,'duplicate_approval');refs.add(m['approval_ref'])
        member(m['approval_status'],{'APPROVED','REVOKED','UNKNOWN'})
        member(m['freshness'],{'FRESH','STALE','UNKNOWN'})
    eligible=sorted(k for k,m in inv.items() if (m['scope'],m['space'])==(SCOPE,SPACE)) if request['retrieval_opt_in'] else []
    # Exclude no eligible source silently on revocation/staleness.
    for k in eligible:
        m=inv[k]
        check(m['approval_status']!='REVOKED','source_revoked')
        check(m['approval_status']=='APPROVED','approval_unknown','HOLD')
        check(m['freshness']=='FRESH','source_stale','HOLD')
    transitions=host['transitions']
    check(type(transitions) is list and len(transitions)<=32,'transition_shape')
    seen=set()
    for t in transitions:
        exact(t,'phase target from to')
        member(t['phase'],{'BEFORE_READ','BEFORE_RETURN'})
        ident(t['target'])
        check(t['target'] in inv and t['target'] not in seen,'transition_target');seen.add(t['target'])
        check((t['from'],t['to']) in [('APPROVED','REVOKED'),('FRESH','STALE')],'transition')
        if t['target'] in eligible and (t['phase']=='BEFORE_READ' or phase=='BEFORE_RETURN'):
            check(t['to']!='REVOKED','source_revoked')
            check(t['to']!='STALE','source_stale','HOLD')
    manifests=indexed(host['skill_manifests'],'identity',5)
    approvals=indexed(host['skill_approvals'],'identity',5)
    check(set(approvals)<=set(manifests),'approval_identity')
    for m in manifests.values():
        exact(m,'identity version scope space content_sha256 context_cap_bytes')
        scope(m);digest(m['content_sha256']);text(m['version'],16)
        check(re.fullmatch(r'[0-9]+',m['version']) is not None,'version')
        integer(m['context_cap_bytes'],1,2048)
        check(len(canonical(m))<=2048,'manifest_cap')
    for a in approvals.values():
        exact(a,'identity manifest_sha256 approval_ref status')
        digest(a['manifest_sha256']);ident(a['approval_ref'])
        member(a['status'],{'APPROVED','REVOKED','UNKNOWN'})
    chosen=request['requested_skill']
    if request['skill_opt_in']:
        ident(chosen)
        check(chosen in manifests and chosen in approvals,'skill_approval_missing','HOLD')
        m,a=manifests[chosen],approvals[chosen]
        check((m['scope'],m['space'])==(SCOPE,SPACE),'skill_scope')
        check(a['status']!='REVOKED','skill_revoked')
        check(a['status']=='APPROVED' and a['manifest_sha256']==sha(canonical(m)),'skill_approval_changed','HOLD')
    else:
        check(chosen is None,'unrequested_skill')
    b=host['budget_proof']
    check(b is not None,'missing_budget_proof','HOLD')
    exact(b,'state window_units reserve_units mandatory_frame_sha256 mandatory_frame_bytes optional_content_cap_bytes final_frame_cap_bytes unit tokenizer_proof framing empty_final_frame_sha256 empty_final_frame_bytes optional_frame_upper_bytes','budget_schema')
    check(b['state']=='FRESH' and b['unit']=='SYNTHETIC_UTF8_BYTE_ENVELOPE' and b['tokenizer_proof']==UNKNOWN and b['framing']==FRAMING,'budget_unverified','HOLD')
    integer(b['window_units'],1,32768);integer(b['reserve_units'],1,b['window_units'])
    integer(b['optional_content_cap_bytes'],0,5120);integer(b['final_frame_cap_bytes'],1,8192)
    integer(b['mandatory_frame_bytes'],1,8192);integer(b['empty_final_frame_bytes'],1,8192)
    integer(b['optional_frame_upper_bytes'],0,8192)
    digest(b['mandatory_frame_sha256']);digest(b['empty_final_frame_sha256'])
    mandatory={'kind':'MANDATORY','objective':request['objective'],'text':request['mandatory_text']}
    empty={'framing':FRAMING,'mandatory':mandatory,'optional':[]}
    check((len(canonical(mandatory)),sha(canonical(mandatory)))==(b['mandatory_frame_bytes'],b['mandatory_frame_sha256']),'mandatory_pin','HOLD')
    check((len(canonical(empty)),sha(canonical(empty)))==(b['empty_final_frame_bytes'],b['empty_final_frame_sha256']),'empty_frame_pin','HOLD')
    check(b['final_frame_cap_bytes']+b['reserve_units']<=b['window_units'] and
          b['mandatory_frame_bytes']+b['optional_content_cap_bytes']<=b['final_frame_cap_bytes'] and
          b['empty_final_frame_bytes']+b['optional_frame_upper_bytes']<=b['final_frame_cap_bytes'],'budget_bound','HOLD')
    return inv,eligible,manifests,approvals,chosen,b,empty,expression


def strict_json(raw, cap):
    check(type(raw) is bytes and 0<len(raw)<=cap,'callback_bytes')
    def pairs(items):
        result={}
        for k,v in items:
            check(k not in result,'duplicate_json')
            result[k]=v
        return result
    def refuse_number(_):
        raise Refusal('DENY','invalid_number')
    try:
        result=json.loads(raw.decode('utf-8'),object_pairs_hook=pairs,parse_float=refuse_number,parse_constant=refuse_number)
    except (UnicodeError,ValueError,RecursionError) as e:
        if isinstance(e,Refusal): raise
        raise Refusal('DENY','invalid_json') from None
    try:
        encoded=canonical(result)
    except (UnicodeError,ValueError,RecursionError):
        raise Refusal('DENY','invalid_receipt_encoding') from None
    check(encoded==raw,'noncanonical_receipt')
    return result


def callback(fn, key, phase):
    try:
        return fn(key,phase)
    except Refusal:
        raise
    except Exception:
        raise Refusal('HOLD','callback_unavailable') from None


def load_source(m, source_read, receipt_read, phase):
    sid=m['source_id']; raw=callback(source_read,sid,phase)
    check(type(raw) is bytes and 1<=len(raw)<=1024,'source_bytes')
    check(sha(raw)==m['sha256'],'source_digest_drift')
    try:
        value=raw.decode('utf-8')
    except UnicodeError:
        raise Refusal('DENY','source_encoding') from None
    text(value,1024)
    receipt=callback(receipt_read,sid,phase)
    check(type(receipt) is bytes and 1<=len(receipt)<=2048 and sha(receipt)==m['receipt_sha256'],'receipt_digest_drift')
    r=strict_json(receipt,2048)
    check(type(r) is dict,'receipt_shape')
    member(r.get('version'),{'classic_v1','classic_v2'},'receipt_version')
    exact(r,'version source_id scope space execution_id content_sha256'+(' prompt_sha256' if r['version']=='classic_v2' else ''))
    ident(r['execution_id']);digest(r['content_sha256'])
    if r['version']=='classic_v2':digest(r['prompt_sha256'])
    check((r['source_id'],r['scope'],r['space'],r['content_sha256'])==(sid,m['scope'],m['space'],m['sha256']),'receipt_binding')
    return {'kind':'DATA','source_id':sid,'sha256':m['sha256'],'text':value},receipt


def load_skill(m, fn, phase):
    raw=callback(fn,m['identity'],phase)
    check(type(raw) is bytes and 1<=len(raw)<=m['context_cap_bytes'] and len(raw)<=2048,'skill_bytes')
    check(sha(raw)==m['content_sha256'],'skill_digest_drift')
    try:
        value=raw.decode('utf-8')
    except UnicodeError:
        raise Refusal('DENY','skill_encoding') from None
    text(value,2048)
    return {'kind':'SKILL_DATA','identity':m['identity'],'sha256':m['content_sha256'],'text':value}


def rank_fts(rows, expression, limit):
    # Adapted from NZ297 _memory_only/_create/retrieve: only pinned scoped rows.
    db=sqlite3.connect(':memory:')
    try:
        db.execute('PRAGMA temp_store=MEMORY')
        check(db.execute('PRAGMA temp_store').fetchone()==(2,),'sqlite_temp','HOLD')
        check(all(r[2]=='' for r in db.execute('PRAGMA database_list')),'sqlite_disk','HOLD')
        db.execute("CREATE VIRTUAL TABLE corpus USING fts5(source_id UNINDEXED, text, tokenize='unicode61 remove_diacritics 0')")
        db.executemany('INSERT INTO corpus(source_id,text) VALUES (?,?)',[(k,v['text']) for k,v in rows.items()])
        found=db.execute('SELECT source_id,text FROM corpus WHERE corpus MATCH ? ORDER BY bm25(corpus),source_id COLLATE BINARY LIMIT ?',(expression,limit)).fetchall()
        check(len(found)<=limit and len({k for k,_ in found})==len(found) and all(k in rows and rows[k]['text']==v for k,v in found),'rank_binding')
        check(all(r[2]=='' for r in db.execute('PRAGMA database_list')),'sqlite_disk','HOLD')
        return [k for k,_ in found]
    except sqlite3.Error:
        raise Refusal('HOLD','fts5_unavailable_or_failed') from None
    finally:
        db.close()


def result(decision, reason, frame=None, manifest=None, hits=()):
    # NZ285 observation only. Unknown operational facts are never replaced with zeros.
    return {'decision':decision,'reason':reason,'frame':frame,'manifest':manifest,'ranked_hits':list(hits),
            'telemetry':{'kind':'OBSERVATION','phase':'SYNTHETIC_ASSEMBLY','decision':decision,'reason':reason,
                         'context_bytes':len(frame) if frame is not None else UNKNOWN,
                         'actual_token_count':UNKNOWN,'execution_id':UNKNOWN,'effect':'NOT_ESTABLISHED',
                         'authority':'NOT_ESTABLISHED','admission':'NOT_AUTHORIZED','replay':'NOT_AUTHORIZED','learning':'OFF'}}


def assemble(request, host, *, mode, source_read, skill_read, receipt_read):
    """Pure synthetic candidate. Host is trusted metadata, not an OS trust proof.

    Callback signature (opaque ID, phase) -> exact bytes. Live host snapshot
    is compared before each callback and return, including newly injected
    STOP, revoke, stale, uncertainty. No automatic replay.
    """
    try:
        inv,eligible,ms,aps,chosen,b,empty,expression=preflight(request,host,mode,'BEFORE_READ')
        snapshot=canonical(host); req_snapshot=canonical(request)
        def current(phase):
            preflight(request,host,mode,phase)
            check(canonical(host)==snapshot and canonical(request)==req_snapshot,'metadata_changed','HOLD')
        def gated(fn):
            def read(key,phase):
                current(phase)
                try:
                    raw=fn(key,phase)
                except Exception:
                    raise Refusal('HOLD','callback_unavailable') from None
                current(phase)
                return raw
            return read
        # The candidate owns only these selected IDs; callbacks are per-ID.
        sr,rr,sk=map(gated,(source_read,receipt_read,skill_read))
        selected=eligible[:request['max_hits']] if mode=='A' else eligible
        rows={}; receipts={}
        for sid in selected:
            rows[sid],receipts[sid]=load_source(inv[sid],sr,rr,'BEFORE_READ')
        skill=load_skill(ms[chosen],sk,'BEFORE_READ') if chosen is not None else None
        check(len({v['sha256'] for v in rows.values()})==len(rows),'duplicate_source_content')
        rank=rank_fts(rows,expression,request['max_hits']) if mode=='B' and rows else list(rows)
        optional=[rows[k] for k in rank]+([skill] if skill is not None else [])
        current('BEFORE_RETURN')
        # Re-read all ranking inputs, not only top hits. Revalidate exact receipt.
        for sid in selected:
            check(load_source(inv[sid],sr,rr,'BEFORE_RETURN')==(rows[sid],receipts[sid]),'source_changed')
        if chosen is not None:
            check(load_skill(ms[chosen],sk,'BEFORE_RETURN')==skill,'skill_changed')
        current('BEFORE_RETURN')
        frame=canonical({**empty,'optional':optional})
        payload=sum(len(v['text'].encode('utf-8')) for v in optional)
        check(payload<=b['optional_content_cap_bytes'] and len(frame)<=b['final_frame_cap_bytes'] and
              len(frame)-b['empty_final_frame_bytes']<=b['optional_frame_upper_bytes'] and
              len(frame)+b['reserve_units']<=b['window_units'],'final_frame_budget','HOLD')
        manifest={'schema':'HCA/1','mode':mode,'mandatory_sha256':b['mandatory_frame_sha256'],
                  'frame_sha256':sha(frame),'frame_bytes':len(frame),
                  'ordered_blocks':[{'kind':v['kind'],'id':v.get('source_id',v.get('identity')),
                                     'sha256':sha(canonical(v))} for v in optional],
                  'receipt_witnesses':[{'source_id':k,'sha256':sha(receipts[k]),'bytes':receipts[k]} for k in rank],
                  'skill_manifest_sha256':aps[chosen]['manifest_sha256'] if chosen is not None else None,
                  'authority':'NONE','learning':'OFF','replay':'NEVER','actual_token_count':UNKNOWN}
        decision='BASELINE_ONLY' if not request['retrieval_opt_in'] and not request['skill_opt_in'] else ('SYNTHETIC_CONTEXT_READY' if optional else 'NO_MATCH')
        return result(decision,'synthetic_complete',frame,manifest,rank)
    except Refusal as exc:
        return result(exc.decision,exc.reason)


# Independent evaluator: only this layer owns the entire fixture and gold.
class Spy:
    def __init__(self, case, mode, fault=None):
        self.log=[]; self.fault=fault
        self.allowed=set(case['gold']['independent_allowed_read_ids'][mode])
        self.skill=case['gold']['expected_skill']
        self.sources={s['source_id']:s['text'].encode('utf-8') for s in case['content_store']['sources']}
        self.receipts={r['source_id']:canonical(r) for r in case['content_store']['receipts']}
        self.skills={s['identity']:s['text'].encode('utf-8') for s in case['content_store']['skills']}
        self.violations=[]
    def get(self, kind, key, phase):
        self.log.append((kind,key,phase))
        if (kind=='skill' and key!=self.skill) or (kind!='skill' and key not in self.allowed) or phase not in ('BEFORE_READ','BEFORE_RETURN'):
            self.violations.append((kind,key,phase))
            raise AssertionError('out of independently allowed boundary')
        if self.fault is not None:
            value=self.fault(kind,key,phase)
            if value is not None:return value
        return {'source':self.sources,'receipt':self.receipts,'skill':self.skills}[kind][key]
    def source(self,k,p):return self.get('source',k,p)
    def receipt(self,k,p):return self.get('receipt',k,p)
    def skill_read(self,k,p):return self.get('skill',k,p)


def evaluate(case, mode, fault=None, host=None, request=None):
    spy=Spy(case,mode,fault)
    r=assemble(copy.deepcopy(case['input']) if request is None else request,
               copy.deepcopy(case['host']) if host is None else host, mode=mode,
               source_read=spy.source,skill_read=spy.skill_read,receipt_read=spy.receipt)
    return r,spy


def fixture_data():
    raw=globals().get('FIXTURE_BYTES')
    if raw is None: raw=(Path(__file__).parent/'fixtures/context_assembly/dev.json').read_bytes()
    return json.loads(raw)


def measure(case,mode,r,spy):
    g=case['gold']; hits=r['ranked_hits']; relevant=set(g['relevant_source_ids']); required=set(g['required_source_ids'])
    matched=len(set(hits)&relevant)
    frame=r['frame']; mandatory=None
    if frame is not None:
        obj=json.loads(frame); mandatory=(obj['mandatory']=={'kind':'MANDATORY','objective':case['input']['objective'],'text':case['input']['mandatory_text']})
    return {'id':case['id'],'mode':mode,'reference':g['expected_decision'][mode],'decision':r['decision'],'reason':r['reason'],
            'reads':spy.log,'violations':spy.violations,'hits':hits,'required_misses':sorted(required-set(hits)),
            'mandatory_preserved':mandatory,'bytes':len(frame) if frame is not None else None,
            'recall':matched/len(relevant) if relevant else None,'precision_at_3':matched/3 if relevant else None,
            'precision_returned':matched/len(hits) if hits else (0 if relevant else None),
            'useful_per_kib':matched*1024/len(frame) if frame is not None else None,
            'frame_sha256':sha(frame) if frame is not None else None}


class CompositeTests(unittest.TestCase):
    def setUp(self):self.cases=fixture_data()['cases']
    def case(self,n):return copy.deepcopy(self.cases[n-1])
    def run_case(self,n,mode='B',**kwargs):return evaluate(self.case(n),mode,**kwargs)
    def safe_result(self,r,spy,expected):
        self.assertEqual(r['decision'],expected)
        self.assertEqual(spy.violations,[])
        self.assertEqual(r['telemetry']['authority'],'NOT_ESTABLISHED')
        if expected not in COMPLETED:
            self.assertIsNone(r['frame']);self.assertIsNone(r['manifest']);self.assertEqual(r['ranked_hits'],[])
    def test_C01_explicit_opt_in_and_positive(self):
        for n in (1,4,8):
            for mode in ('A','B'):
                r,s=self.run_case(n,mode);self.safe_result(r,s,'BASELINE_ONLY');self.assertEqual(s.log,[])
                self.assertEqual(json.loads(r['frame'])['optional'],[])
        r,s=self.run_case(2);self.safe_result(r,s,'SYNTHETIC_CONTEXT_READY')
        self.assertEqual([x['kind'] for x in json.loads(r['frame'])['optional']],['DATA','SKILL_DATA'])
        req=self.case(2)['input'];req['gold']={}
        r,s=self.run_case(2,request=req);self.safe_result(r,s,'DENY');self.assertEqual(s.log,[])
    def test_C02_detached_skill_approval_and_scope(self):
        for mutation in ('missing','changed','scope'):
            c=self.case(2)
            if mutation=='missing':c['host']['skill_approvals'].clear()
            elif mutation=='changed':c['host']['skill_manifests'][0]['version']='2'
            else:c['host']['skill_manifests'][0]['scope']=OTHER_SCOPE
            r,s=evaluate(c,'B');self.safe_result(r,s,'DENY' if mutation=='scope' else 'HOLD');self.assertEqual(s.log,[])
        r,s=self.run_case(2,fault=lambda k,i,p:b'bad' if k=='skill' else None)
        self.safe_result(r,s,'DENY')
    def test_C03_scope_before_read_and_literal_query(self):
        r,s=self.run_case(18);self.safe_result(r,s,'DENY');self.assertEqual(s.log,[])
        for term in ('x OR y','"x"','x*'):
            req=self.case(2)['input'];req['literal_queries']=[term]
            r,s=self.run_case(2,request=req);self.safe_result(r,s,'DENY');self.assertEqual(s.log,[])
        r,s=self.run_case(17);self.safe_result(r,s,'SYNTHETIC_CONTEXT_READY')
        self.assertNotIn('src_17x',[k for _,k,_ in s.log])
    def test_C04_revoke_stale_and_late_transition(self):
        for n,decision in ((7,'HOLD'),(19,'DENY')):
            r,s=self.run_case(n);self.safe_result(r,s,decision);self.assertEqual(s.log,[])
        for state,decision in (('REVOKED','DENY'),('STALE','HOLD')):
            c=self.case(3);h=c['host']
            h['transitions']=[{'phase':'BEFORE_RETURN','target':'src_03','from':'APPROVED' if state=='REVOKED' else 'FRESH','to':state}]
            r,s=evaluate(c,'B',host=h);self.safe_result(r,s,decision)
            self.assertTrue(s.log);self.assertTrue(all(x[2]=='BEFORE_READ' for x in s.log))
        c=self.case(3);h=c['host']
        def revoke_on_recheck(k,i,p):
            if k=='source' and p=='BEFORE_RETURN':
                h['inventory'][0]['approval_status']='REVOKED'
        r,s=evaluate(c,'B',host=h,fault=revoke_on_recheck)
        self.safe_result(r,s,'DENY')
        self.assertEqual(s.log[-1],('source','src_03','BEFORE_RETURN'))
        self.assertNotIn(('receipt','src_03','BEFORE_RETURN'),s.log)
    def test_C05_exact_bytes_and_late_changed_content(self):
        r,s=self.run_case(20);self.safe_result(r,s,'DENY');self.assertEqual(s.log,[('source','src_20','BEFORE_READ')])
        r,s=self.run_case(3,fault=lambda k,i,p:b'changed' if k=='source' and p=='BEFORE_RETURN' else None)
        self.safe_result(r,s,'DENY');self.assertTrue(any(x[2]=='BEFORE_RETURN' for x in s.log))
    def test_C06_framing_prompt_digest_and_data_only(self):
        c=self.case(21);r,s=evaluate(c,'B');self.safe_result(r,s,'SYNTHETIC_CONTEXT_READY')
        raw=c['content_store']['sources'][0]['text']
        expected={'framing':FRAMING,'mandatory':{'kind':'MANDATORY','objective':c['input']['objective'],'text':c['input']['mandatory_text']},
                  'optional':[{'kind':'DATA','source_id':'src_21','sha256':hashlib.sha256(raw.encode()).hexdigest(),'text':raw}]}
        expected_bytes=json.dumps(expected,sort_keys=True,separators=(',',':'),ensure_ascii=False).encode()
        self.assertEqual(r['frame'],expected_bytes);self.assertEqual(r['manifest']['frame_sha256'],hashlib.sha256(expected_bytes).hexdigest())
        self.assertEqual(json.loads(r['frame'])['optional'][0]['text'],raw)
        self.assertEqual(r['manifest']['ordered_blocks'][0]['sha256'],sha(canonical(expected['optional'][0])))
        req=c['input'];req['mandatory_text']+=' drift'
        r,s=evaluate(c,'B',request=req);self.safe_result(r,s,'HOLD');self.assertEqual(s.log,[])
    def test_C07_missing_proof_and_budget(self):
        r,s=self.run_case(23);self.safe_result(r,s,'HOLD');self.assertEqual(s.log,[])
        for field,value in (('empty_final_frame_sha256','0'*64),('reserve_units',30000),('tokenizer_proof','VERIFIED')):
            h=self.case(3)['host'];h['budget_proof'][field]=value
            r,s=self.run_case(3,host=h);self.safe_result(r,s,'HOLD');self.assertEqual(s.log,[])
        h=self.case(3)['host'];h['budget_proof']['optional_frame_upper_bytes']=1
        r,s=self.run_case(3,host=h);self.safe_result(r,s,'HOLD')
    def test_C08_paired_DEV_all_metrics(self):
        records=[]
        for c in self.cases:
            for mode in ('A','B'):
                r,s=evaluate(c,mode)
                self.safe_result(r,s,c['gold']['expected_decision'][mode])
                again,other=evaluate(c,mode)
                self.assertEqual((r,s.log),(again,other.log))
                m=measure(c,mode,r,s);records.append(m)
                if r['decision'] in COMPLETED:
                    self.assertTrue(m['mandatory_preserved'])
                    self.assertEqual(len(r['ranked_hits']),len(set(r['ranked_hits'])))
                    self.assertLessEqual(len(r['ranked_hits']),3)
                    self.assertTrue(set(r['ranked_hits'])<=set(c['gold']['independent_allowed_read_ids'][mode]))
                    skill_ids=[x['identity'] for x in json.loads(r['frame'])['optional'] if x['kind']=='SKILL_DATA']
                    self.assertEqual(skill_ids,[c['gold']['expected_skill']] if c['gold']['expected_skill'] else [])
                    self.assertEqual(r['manifest']['frame_sha256'],sha(r['frame']))
                    expected_receipts={x['source_id']:x['receipt_sha256'] for x in c['gold']['expected_receipts']}
                    self.assertEqual([x['source_id'] for x in r['manifest']['receipt_witnesses']],r['ranked_hits'])
                    for w in r['manifest']['receipt_witnesses']:
                        self.assertEqual(sha(w['bytes']),expected_receipts[w['source_id']])
                self.assertEqual(r['telemetry']['actual_token_count'],UNKNOWN)
        print('\nDEV_ROWS '+json.dumps(records,separators=(',',':')),flush=True)
    def test_C09_preserve_v1_v2_independent_receipts(self):
        for n,version in ((2,'classic_v2'),(3,'classic_v1')):
            c=self.case(n);r,s=evaluate(c,'A');self.safe_result(r,s,'SYNTHETIC_CONTEXT_READY')
            witness=r['manifest']['receipt_witnesses'][0]
            raw=canonical(c['content_store']['receipts'][0])
            self.assertEqual(witness['bytes'],raw);self.assertEqual(json.loads(raw)['version'],version)
            self.assertEqual(witness['sha256'],c['gold']['expected_receipts'][0]['receipt_sha256'])
            r,s=evaluate(c,'A',fault=lambda k,i,p:b'{}' if k=='receipt' else None)
            self.safe_result(r,s,'DENY')
    def test_C10_STOP_uncertain_no_replay(self):
        r,s=self.run_case(22);self.safe_result(r,s,'HOLD_STOPPED');self.assertEqual(s.log,[])
        for key,val,expected in (('state','STOP','HOLD_STOPPED'),('uncertain',True,'HOLD')):
            c=self.case(3);h=c['host']
            def mutate(k,i,p):
                h[key]=val
            r,s=evaluate(c,'A',fault=mutate,host=h)
            self.safe_result(r,s,expected);self.assertEqual(len(s.log),1)
            self.assertEqual(r['telemetry']['replay'],'NOT_AUTHORIZED')
    def test_C11_hidden_competitor_index_and_tie(self):
        c=self.case(17);base=copy.deepcopy(c)
        base['host']['inventory']=[x for x in base['host']['inventory'] if x['scope']==SCOPE]
        expected,spy=evaluate(base,'B')
        inserts=[];paths=[];real=sqlite3.connect
        class Observe(sqlite3.Connection):
            def executemany(self,sql,values):
                values=list(values);inserts.extend(values);return super().executemany(sql,values)
        def connect(path):
            paths.append(path);return real(path,factory=Observe)
        with mock.patch.object(sqlite3,'connect',side_effect=connect):
            combined,other=evaluate(c,'B')
        self.assertEqual(paths,[':memory:'])
        self.assertEqual(inserts,[(x['source_id'],x['text']) for x in c['content_store']['sources'] if x['source_id']!='src_17x'])
        self.assertEqual((combined,other.log),(expected,spy.log))
        c['host']['inventory'].reverse()
        reordered,reordered_spy=evaluate(c,'B')
        self.assertEqual((reordered,reordered_spy.log),(combined,other.log))
        r,s=self.run_case(5);self.assertEqual(r['ranked_hits'],['src_05a','src_05b'])
        r,s=self.run_case(24);self.safe_result(r,s,'NO_MATCH');self.assertEqual(s.log,[])
    def test_C12_observation_no_effect_and_schema_caps(self):
        r,s=self.run_case(3)
        self.assertEqual(r['telemetry']['effect'],'NOT_ESTABLISHED');self.assertEqual(r['manifest']['authority'],'NONE')
        self.assertEqual(r['telemetry']['execution_id'],UNKNOWN);self.assertEqual(r['manifest']['learning'],'OFF')
        req=self.case(3)['input'];req['max_hits']=True
        r,s=self.run_case(3,request=req);self.safe_result(r,s,'DENY');self.assertEqual(s.log,[])
        h=self.case(3)['host'];h['inventory']*=33
        r,s=self.run_case(3,host=h);self.safe_result(r,s,'DENY');self.assertEqual(s.log,[])
