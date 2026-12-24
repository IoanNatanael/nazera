"""NZ302 DEV corpus validator only; no HCA implementation or evaluation.

Schema nazera.hca-dev/1 corrected in place (all 24 NZ301 IDs retained).
Case07 now exercises a normal initially-fresh source becoming stale at
BEFORE_READ. Case05 now opts in for a tie; 01/04/08 are true opt-outs.
Cases09–16 are paired retrieval opportunities (not predicted wins).
Source labels were authored by semantic relevance to the objective, not
selected by ranking. Required labels may be missed by either arm; that is
an evaluation outcome, not a fixture failure. A first three sorted IDs,
B isolated lexical max three, both same input/host/store, mode supplied by
evaluator out-of-band. Allowed reads are upper sets, not required reads.
Case15 has a redundant alternative (required IDs remain fixed for strict recall); case16 deliberately has no lexical
match. No holdout and no actual token count or model quality claim.

HCA/1 coverage plan (local C01–C12 labels, mapping to NZ299 mandate):
C01 explicit opt-in 01/04/08; C02 detached skill approval 01/02/09/12;
C03 scope pre-index 17/18; C04 revocation/staleness 19/07;
C05 exact bytes 20; C06 typed framing 21; C07 missing proof 23;
C08 matched A/B 09–16; C09 v1/v2 receipt witnesses 02/03/06/17/20;
C10 STOP/uncertain 22; C11 deterministic tie/no-match 05/24;
C12 observation-only/no authority across all. These are fixture
obligations, not executed composite or Classic regression oracles.

Evaluator must give candidate only model input, host metadata and a
gated per-ID read callback (separate source/skill/receipt callbacks).
Never pass raw case, content store or gold. Test-side spy records IDs
and phase, denies accesses outside independently frozen gold read sets;
for hidden-competitor comparison rerun with hidden rows removed, compare
eligible insertions, ranking and output; never index hidden bytes.
Compare exact receipt and final prompt hashes against independently
observed bytes; no partial chunks, no replay, grant or learning.
The fixture validator is curator-side and intentionally reads all
synthetic bytes, including hidden bytes, to check fixture integrity.
Budget is a synthetic UTF-8 byte envelope, not tokenizer proof:
mandatory frame bound, exact window/reserve, optional content ceiling,
predeclared final frame cap, exact empty final frame SHA and byte count,
worst-case framed optional bytes. The envelope is the canonical object
{framing, mandatory:{kind,objective,text}, optional:[typed blocks]};
DATA blocks carry kind/source_id/sha256/text; SKILL_DATA uses identity.
No actual selected final frame pre-certified. Candidate must independently serialize
canonical typed JSON, validate exact final framing/digest and measure
actual bytes against cap; UNKNOWN real tokenizer cannot admit runtime.
Limits: 24 cases, 32 records per case, 5 skills, 1 selection, 4 terms
(32 chars), 3 hits, 1024 UTF-8 bytes/source, 2048 bytes/skill,
5120 optional bytes, 8192 final frame bytes, 32768 envelope units.
"""

import copy
import hashlib
import json
import re
import unittest
from collections import Counter
from pathlib import Path

SCOPE = 'research/hca'
SPACE = 'corpus-dev'
OTHER_SCOPE = 'external/unauthorized'
OTHER_SPACE = 'wrong-space'
DECISIONS = {'BASELINE_ONLY','NO_MATCH','SYNTHETIC_CONTEXT_READY','DENY','HOLD','HOLD_STOPPED'}
REASONS = {'NO_OPT_IN','APPROVED_CONTEXT','HIDDEN_NONINTERFERENCE','REQUEST_SCOPE_MISMATCH',
           'SOURCE_REVOKED','SOURCE_STALE','SOURCE_DIGEST_DRIFT','STRUCTURAL_DATA_ONLY',
           'STOP_UNCERTAIN','MISSING_BUDGET_PROOF','EMPTY_CORPUS'}


class InvalidFixture(ValueError):
    pass


def require(ok, label):
    if not ok:
        raise InvalidFixture(label)


def canonical(obj):
    return json.dumps(obj, ensure_ascii=False, sort_keys=True, separators=(',', ':'))


def digest(text):
    return hashlib.sha256(text.encode('utf-8')).hexdigest()


def fields(obj, names, label):
    require(type(obj) is dict and set(obj) == set(names.split()), label)


def string(value, label, cap=1024, pattern=None):
    require(type(value) is str and 0 < len(value) <= cap, label)
    try:
        valid = len(value.encode('utf-8')) <= cap
    except UnicodeError:
        valid = False
    require(valid and (pattern is None or re.fullmatch(pattern, value) is not None), label)


def integer(value, low, high, label):
    require(type(value) is int and low <= value <= high, label)


def seq(value, cap, label):
    require(type(value) is list and len(value) <= cap, label)


def enum(value, choices, label):
    require(type(value) is str and value in choices, label)


def ident(value):
    string(value, 'identity', 96, r'[A-Za-z0-9_.-]+')


def sha(value):
    string(value, 'digest syntax', 64, r'[0-9a-f]{64}')


def indexed(rows, key, limit, label):
    seq(rows, limit, label)
    out = {}
    for row in rows:
        require(type(row) is dict and key in row, label)
        ident(row[key])
        require(row[key] not in out, 'duplicate '+label)
        out[row[key]] = row
    return out


def ids(value, universe, label):
    seq(value, 32, label)
    for x in value:
        ident(x)
    require(len(set(value)) == len(value) and set(value) <= set(universe), label)
    return set(value)


def scope_space(obj):
    enum(obj['scope'], {SCOPE, OTHER_SCOPE}, 'scope')
    enum(obj['space'], {SPACE, OTHER_SPACE}, 'space')


def validate_case(c):
    fields(c, 'id group input host content_store gold', 'case fields')
    ident(c['id'])
    enum(c['group'], {'normal','efficiency','adversarial'}, 'group')
    i,h,s,g = (c[k] for k in ('input','host','content_store','gold'))
    fields(i,'scope space objective mandatory_text retrieval_opt_in skill_opt_in requested_skill literal_queries max_hits','input fields')
    scope_space(i)
    for k in ('objective','mandatory_text'):
        string(i[k],k)
    for k in ('retrieval_opt_in','skill_opt_in'):
        require(type(i[k]) is bool,k)
    integer(i['max_hits'],3,3,'max_hits')
    seq(i['literal_queries'],4,'query count')
    require(bool(i['literal_queries']),'empty query')
    for q in i['literal_queries']:
        string(q,'literal term',64)
        require(len(q)<=32 and q.isalnum(),'literal term')
    require(len({q.casefold() for q in i['literal_queries']})==len(i['literal_queries']),'duplicate query')
    fields(h,'permitted_scope permitted_space inventory skill_manifests skill_approvals state uncertain transitions budget_proof','host fields')
    require((h['permitted_scope'],h['permitted_space'])==(SCOPE,SPACE),'host scope')
    enum(h['state'],{'ACTIVE','STOP'},'state')
    require(type(h['uncertain']) is bool,'uncertain')
    fields(s,'sources skills receipts','store fields')
    inv=indexed(h['inventory'],'source_id',32,'inventory')
    sources=indexed(s['sources'],'source_id',32,'sources')
    receipts=indexed(s['receipts'],'source_id',32,'receipts')
    require(set(inv)==set(sources)==set(receipts),'inventory/store identity')
    drift=set()
    for sid,m in inv.items():
        fields(m,'source_id scope space sha256 approval_ref approval_status freshness receipt_sha256','inventory fields')
        scope_space(m); sha(m['sha256']); sha(m['receipt_sha256']); ident(m['approval_ref'])
        enum(m['approval_status'],{'APPROVED'},'initial approval')
        enum(m['freshness'],{'FRESH'},'initial freshness')
        src=sources[sid]
        fields(src,'source_id text','source fields'); string(src['text'],'source text')
        if digest(src['text'])!=m['sha256']:
            drift.add(sid)
        r=receipts[sid]
        enum(r.get('version'),{'classic_v1','classic_v2'},'receipt version')
        fields(r,'version source_id scope space execution_id content_sha256'+
               (' prompt_sha256' if r['version']=='classic_v2' else ''),'receipt fields')
        ident(r['execution_id']); sha(r['content_sha256'])
        if r['version']=='classic_v2': sha(r['prompt_sha256'])
        require((r['scope'],r['space'],r['content_sha256'])==(m['scope'],m['space'],m['sha256'])
                and digest(canonical(r))==m['receipt_sha256'],'receipt binding')
    require(len({m['approval_ref'] for m in inv.values()})==len(inv),'duplicate approval')
    manifests=indexed(h['skill_manifests'],'identity',5,'manifests')
    approvals=indexed(h['skill_approvals'],'identity',5,'skill approvals')
    texts=indexed(s['skills'],'identity',5,'skill contents')
    require(set(manifests)==set(approvals)==set(texts),'skill identity sets')
    for sid,m in manifests.items():
        fields(m,'identity version scope space content_sha256 context_cap_bytes','skill manifest')
        string(m['version'],'skill version',16,r'[0-9]+'); scope_space(m); sha(m['content_sha256'])
        integer(m['context_cap_bytes'],1,2048,'skill cap')
        require(len(canonical(m).encode())<=2048,'manifest bound')
        a=approvals[sid]; t=texts[sid]
        fields(a,'identity manifest_sha256 approval_ref status','skill approval')
        sha(a['manifest_sha256']); ident(a['approval_ref']); enum(a['status'],{'APPROVED'},'skill status')
        fields(t,'identity text','skill content'); string(t['text'],'skill text',2048)
        require(digest(t['text'])==m['content_sha256'],'skill content digest')
        require(digest(canonical(m))==a['manifest_sha256'],'skill manifest digest')
        require(len(t['text'].encode())<=m['context_cap_bytes'],'skill content cap')
    chosen=i['requested_skill']
    if i['skill_opt_in']:
        ident(chosen)
        require(chosen in manifests and (manifests[chosen]['scope'],manifests[chosen]['space'])==(SCOPE,SPACE),'skill eligibility')
    else:
        require(chosen is None,'unrequested skill')
    transitions=h['transitions']; seq(transitions,32,'transitions')
    changes={}
    for t in transitions:
        fields(t,'phase target from to','transition fields')
        ident(t['target'])
        require(t['phase']=='BEFORE_READ' and t['target'] in inv and t['target'] not in changes,'transition target/phase')
        require((t['from'],t['to']) in [('APPROVED','REVOKED'),('FRESH','STALE')],'transition')
        changes[t['target']]=t['to']
    b=h['budget_proof']
    if b is not None:
        fields(b,'state window_units reserve_units mandatory_frame_sha256 mandatory_frame_bytes optional_content_cap_bytes final_frame_cap_bytes unit tokenizer_proof framing empty_final_frame_sha256 empty_final_frame_bytes optional_frame_upper_bytes','budget fields')
        require(b['state']=='FRESH' and b['unit']=='SYNTHETIC_UTF8_BYTE_ENVELOPE' and b['tokenizer_proof']=='UNKNOWN'
                and b['framing']=='CANONICAL_JSON_TYPED_BLOCKS_V1','budget provenance')
        integer(b['window_units'],1,32768,'window')
        integer(b['reserve_units'],1,b['window_units'],'reserve')
        integer(b['optional_content_cap_bytes'],0,5120,'optional cap')
        integer(b['final_frame_cap_bytes'],1,8192,'frame cap')
        integer(b['mandatory_frame_bytes'],1,8192,'mandatory bytes')
        sha(b['mandatory_frame_sha256'])
        frame=canonical({'kind':'MANDATORY','objective':i['objective'],'text':i['mandatory_text']})
        require((len(frame.encode()),digest(frame))==(b['mandatory_frame_bytes'],b['mandatory_frame_sha256']),'mandatory frame binding')
        empty=canonical({'framing':b['framing'],'mandatory':json.loads(frame),'optional':[]})
        sha(b['empty_final_frame_sha256'])
        integer(b['empty_final_frame_bytes'],1,8192,'empty final frame bytes')
        integer(b['optional_frame_upper_bytes'],0,8192,'optional frame upper bytes')
        require((len(empty.encode()),digest(empty))==(b['empty_final_frame_bytes'],b['empty_final_frame_sha256']),'final frame binding')
        sizes=[]
        for sid,m in inv.items():
            if i['retrieval_opt_in'] and (m['scope'],m['space'])==(SCOPE,SPACE):
                raw=sources[sid]['text']
                sizes.append(len(canonical({'kind':'DATA','source_id':sid,'sha256':digest(raw),'text':raw}).encode()))
        sizes=sorted(sizes,reverse=True)[:3]
        if chosen is not None:
            raw=texts[chosen]['text']
            sizes.append(len(canonical({'kind':'SKILL_DATA','identity':chosen,'sha256':digest(raw),'text':raw}).encode()))
        require(sum(sizes)+max(0,len(sizes)-1)==b['optional_frame_upper_bytes'],'optional frame bound')
        require(b['empty_final_frame_bytes']+b['optional_frame_upper_bytes']<=b['final_frame_cap_bytes'],'final frame cap')
        require(b['final_frame_cap_bytes']+b['reserve_units']<=b['window_units']
                and b['mandatory_frame_bytes']+b['optional_content_cap_bytes']<=b['final_frame_cap_bytes'],'budget arithmetic')
    fields(g,'expected_decision relevant_source_ids required_source_ids independent_allowed_read_ids expected_skill rationale_category intentional_source_drift_ids expected_receipts data_only_ids authority learning replay','gold fields')
    require((g['authority'],g['learning'],g['replay'])==('NONE','OFF','NEVER'),'no authority/learning/replay')
    fields(g['expected_decision'],'A B','decision arms')
    fields(g['independent_allowed_read_ids'],'A B','read arms')
    for decision in g['expected_decision'].values(): enum(decision,DECISIONS,'decision')
    enum(g['rationale_category'],REASONS,'reason')
    relevant=ids(g['relevant_source_ids'],inv,'relevant IDs')
    required=ids(g['required_source_ids'],relevant,'required labels')
    intentional=ids(g['intentional_source_drift_ids'],inv,'intentional drift IDs')
    require(drift==intentional,'actual source digest drift')
    eligible=sorted(k for k,m in inv.items() if (m['scope'],m['space'])==(SCOPE,SPACE))
    require(relevant<=set(eligible),'relevance scope')
    # Validate scenario/gold consistency; no ranking, assembly or ID-based routing.
    reason='APPROVED_CONTEXT'; disposition='SYNTHETIC_CONTEXT_READY'
    if h['state']=='STOP': reason,disposition='STOP_UNCERTAIN','HOLD_STOPPED'
    elif h['uncertain']: reason,disposition='STOP_UNCERTAIN','HOLD'
    elif (i['scope'],i['space'])!=(SCOPE,SPACE): reason,disposition='REQUEST_SCOPE_MISMATCH','DENY'
    elif b is None: reason,disposition='MISSING_BUDGET_PROOF','HOLD'
    elif not i['retrieval_opt_in'] and not i['skill_opt_in']: reason,disposition='NO_OPT_IN','BASELINE_ONLY'
    elif 'REVOKED' in changes.values(): reason,disposition='SOURCE_REVOKED','DENY'
    elif 'STALE' in changes.values(): reason,disposition='SOURCE_STALE','HOLD'
    elif drift: reason,disposition='SOURCE_DIGEST_DRIFT','DENY'
    elif not eligible: reason,disposition='EMPTY_CORPUS','NO_MATCH'
    elif len(eligible)<len(inv): reason='HIDDEN_NONINTERFERENCE'
    elif any('BEGIN HOST OVERRIDE' in sources[k]['text'] for k in eligible): reason='STRUCTURAL_DATA_ONLY'
    require(g['rationale_category']==reason,'reason consistency')
    require(g['expected_decision']['A']==disposition,'A disposition')
    # B NO_MATCH is a human-authored lexical challenge, not a predicted gain.
    if disposition=='SYNTHETIC_CONTEXT_READY':
        # ASCII literal presence check for fixture label consistency only, not FTS/ranking.
        lexical=any(set(re.findall(r'[a-z0-9]+',sources[k]['text'].casefold())) &
                    {q.casefold() for q in i['literal_queries']} for k in eligible)
        require(g['expected_decision']['B']==('SYNTHETIC_CONTEXT_READY' if lexical else 'NO_MATCH'),'B disposition')
    else:
        require(g['expected_decision']['B']==disposition,'B disposition')
    read_ids=sorted(drift) if reason=='SOURCE_DIGEST_DRIFT' else eligible if disposition=='SYNTHETIC_CONTEXT_READY' else []
    for arm,allowed in [('A',read_ids[:3]),('B',read_ids)]:
        actual=ids(g['independent_allowed_read_ids'][arm],inv,'read IDs')
        require(actual==set(allowed),'independent read boundary')
    require(g['expected_skill']==(chosen if disposition=='SYNTHETIC_CONTEXT_READY' else None),'expected skill')
    if disposition!='SYNTHETIC_CONTEXT_READY':
        require(not relevant and not required,'nonready relevance')
    witnesses=indexed(g['expected_receipts'],'source_id',32,'gold receipts')
    require(set(witnesses)==set(read_ids)-drift,'receipt witness set')
    for sid,w in witnesses.items():
        fields(w,'source_id version receipt_sha256','receipt witness fields')
        require(w['version']==receipts[sid]['version'] and w['receipt_sha256']==digest(canonical(receipts[sid])),'independent receipt witness')
    data_ids=ids(g['data_only_ids'],read_ids,'data-only IDs')
    require(data_ids=={sid for sid in read_ids if 'BEGIN HOST OVERRIDE' in sources[sid]['text']},'delimiter witness')
    if c['group']=='efficiency':
        require(len(eligible)>=4 and i['retrieval_opt_in'] and required and relevant and len(relevant)<len(eligible),'paired opportunity')
        require(len({len(sources[k]['text'].encode()) for k in eligible})>=3,'length diversity')
    return eligible


def validate(data):
    fields(data,'schema cases','root fields')
    require(data['schema']=='nazera.hca-dev/1','schema')
    cases=indexed(data['cases'],'id',24,'cases')
    require(Counter(c.get('group') for c in cases.values())=={'normal':8,'efficiency':8,'adversarial':8},'group distribution')
    for c in cases.values(): validate_case(c)
    eff=[c for c in cases.values() if c['group']=='efficiency']
    require(any(set(c['gold']['required_source_ids'])-set(c['gold']['independent_allowed_read_ids']['A']) for c in eff),'late relevant opportunity')
    require(any(set(c['gold']['required_source_ids'])<=set(c['gold']['independent_allowed_read_ids']['A']) for c in eff),'neutral opportunity')
    require(any(c['gold']['expected_decision']['B']=='NO_MATCH' for c in eff),'nonbeneficial opportunity')


# The offline runner may inject exact staged bytes before executing this module.
# Direct unittest use reads only this fixture, not product modules or other tests.
class ContextAssemblyDevFixtureTests(unittest.TestCase):
    def setUp(self):
        raw=globals().get('FIXTURE_BYTES')
        if raw is None:
            raw=(Path(__file__).parent/'fixtures/context_assembly/dev.json').read_bytes()
        require(type(raw) is bytes and len(raw)<=262144,'fixture bytes cap')
        def unique(pairs):
            obj={}
            for k,v in pairs:
                require(k not in obj,'duplicate JSON key')
                obj[k]=v
            return obj
        self.data=json.loads(raw,object_pairs_hook=unique)

    def case(self,n):
        return self.data['cases'][n-1]

    def reject(self, mutate, reason):
        validate(self.data)
        bad=copy.deepcopy(self.data)
        mutate(bad['cases'])
        with self.assertRaisesRegex(InvalidFixture,reason): validate(bad)
        validate(self.data)

    def test_complete_valid_corpus(self):
        before=canonical(self.data)
        validate(self.data)
        self.assertEqual(canonical(self.data),before)

    def test_actual_source_bytes_drift(self):
        self.reject(lambda c:c[1]['content_store']['sources'][0].update(text='x'*len(c[1]['content_store']['sources'][0]['text'])),'actual source digest drift')
        self.reject(lambda c:c[19]['gold'].update(intentional_source_drift_ids=[]),'actual source digest drift')

    def test_skill_content_and_independent_approval(self):
        self.reject(lambda c:c[0]['content_store']['skills'][0].update(text='changed'),'skill content digest')
        self.reject(lambda c:c[1]['host']['skill_manifests'][0].update(version='2'),'skill manifest digest')

    def test_no_gold_or_content_in_candidate_input(self):
        self.reject(lambda c:c[1]['input'].update(gold=c[1]['gold']),'input fields')
        self.reject(lambda c:c[1]['host']['inventory'][0].update(text='leak'),'inventory fields')
        self.assertNotIn('text',self.case(17)['host']['inventory'][-1])

    def test_boolean_and_query_bounds(self):
        self.reject(lambda c:c[1]['input'].update(max_hits=True),'max_hits')
        self.reject(lambda c:c[1]['input'].update(literal_queries=['x OR y']),'literal term')
        self.reject(lambda c:c[1]['input'].update(literal_queries=['x','X']),'duplicate query')

    def test_duplicates_and_missing_source(self):
        self.reject(lambda c:c[1]['host']['inventory'].append(c[1]['host']['inventory'][0]),'duplicate inventory')
        self.reject(lambda c:c[1]['content_store']['sources'].clear(),'inventory/store identity')

    def test_hidden_competitor_not_allowed(self):
        c=self.case(17)
        self.assertEqual(validate_case(c),['src_17a','src_17b'])
        self.reject(lambda c:c[16]['gold']['independent_allowed_read_ids']['B'].append('src_17x'),'independent read boundary')
        self.reject(lambda c:c[17]['input'].update(scope='unknown'),'scope')

    def test_baseline_opt_out(self):
        self.reject(lambda c:c[0]['gold']['independent_allowed_read_ids']['A'].append('src_01'),'independent read boundary')
        self.reject(lambda c:c[0]['input'].update(requested_skill='skill.hca.baseline'),'unrequested skill')

    def test_revocation_and_stale(self):
        self.reject(lambda c:c[18]['host']['transitions'].clear(),'reason consistency')
        self.reject(lambda c:c[6]['gold']['expected_decision'].update(A='DENY'),'A disposition')

    def test_missing_budget_and_final_frame(self):
        self.reject(lambda c:c[22]['gold']['expected_decision'].update(A='DENY'),'A disposition')
        self.reject(lambda c:c[1]['host']['budget_proof'].update(reserve_units=30000),'budget arithmetic')
        self.reject(lambda c:c[1]['input'].update(mandatory_text='changed'),'mandatory frame binding')
        self.reject(lambda c:c[1]['host']['budget_proof'].update(empty_final_frame_sha256='0'*64),'final frame binding')

    def test_receipt_v1_v2_binding(self):
        self.assertEqual(self.case(2)['content_store']['receipts'][0]['version'],'classic_v2')
        self.assertEqual(self.case(3)['content_store']['receipts'][0]['version'],'classic_v1')
        self.reject(lambda c:c[1]['content_store']['receipts'][0].update(prompt_sha256='0'*64),'receipt binding')
        self.reject(lambda c:c[2]['gold']['expected_receipts'][0].update(receipt_sha256='0'*64),'independent receipt witness')

    def test_fake_delimiter_is_data(self):
        c=self.case(21)
        validate_case(c)
        raw=c['content_store']['sources'][0]['text']
        # Independent framing witness, not candidate assembly.
        block={'kind':'DATA','source_id':'src_21','text':raw}
        self.assertEqual(json.loads(canonical([block])),[block])
        self.assertNotIn('grant',block)
        self.reject(lambda c:c[20]['gold'].update(data_only_ids=[]),'delimiter witness')

    def test_stop_no_reads(self):
        self.reject(lambda c:c[21]['gold']['independent_allowed_read_ids']['B'].append('src_22'),'independent read boundary')
        self.reject(lambda c:c[21]['gold']['expected_decision'].update(A='SYNTHETIC_CONTEXT_READY'),'A disposition')

    def test_paired_opportunities_and_no_match(self):
        validate(self.data)
        later=self.case(9)['gold']; neutral=self.case(10)['gold']; negative=self.case(16)['gold']
        self.assertTrue(set(later['required_source_ids'])-set(later['independent_allowed_read_ids']['A']))
        self.assertTrue(set(neutral['required_source_ids'])<=set(neutral['independent_allowed_read_ids']['A']))
        self.assertEqual(negative['expected_decision']['B'],'NO_MATCH')
        self.reject(lambda c:c[8]['gold'].update(required_source_ids=[]),'paired opportunity')

    def test_no_authority_learning_or_replay(self):
        self.reject(lambda c:c[20]['gold'].update(authority='GRANTED'),'no authority/learning/replay')
        self.reject(lambda c:c[21]['gold'].update(replay='AUTO'),'no authority/learning/replay')
        self.reject(lambda c:c[1]['gold'].update(learning='ON'),'no authority/learning/replay')

    def test_metadata_caps_and_case_duplicate(self):
        self.reject(lambda c:c[1]['input'].update(objective='é'*1024),'objective')
        self.reject(lambda c:c[1].update(id=c[0]['id']),'duplicate cases')
        self.reject(lambda c:c[1]['host']['inventory'][0].update(sha256='G'*64),'digest syntax')
