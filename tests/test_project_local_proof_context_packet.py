"""Actual NZ657 selected context and persistent dedicated proof fixture."""
from dataclasses import replace,asdict
from hashlib import sha256
import json
from pathlib import Path
import sqlite3
import tempfile
import unittest
from unittest.mock import patch

import memory_proof_store_fixture as proofs
import project_local_memory_context_packet as context
import project_local_proof_context_packet as combined
import test_project_local_memory_context_packet as ctx_prior
import test_memory_proof_store_fixture as proof_prior

NOW=ctx_prior.NOW
ACCOUNT='fixture-api-primary'
OTHER='fixture-api-secondary'
PROP='free-tier-eligibility'
LABEL='UNTRUSTED FIXTURE PROOF-REUSE ADVISORY; NOT BILLING EVIDENCE OR AUTHORITY'


def sha(raw):
    return sha256(raw).hexdigest()


class Authority(combined.ProofContextAuthority):
    def __init__(self,a):
        self.approval=a
        self.spent=False
        self.n=0
        self.hook=None

    def approved_context(self):
        return self.approval

    def observe_context(self):
        self.n+=1
        if self.hook:self.hook(self.n)
        return replace(self.approval)

    def claim_turn(self,a):
        if self.spent or a is not self.approval:return False
        self.spent=True
        return True


class Tests(unittest.TestCase):
    setUp=ctx_prior.Tests.setUp
    fixture=ctx_prior.Tests.fixture
    issue=ctx_prior.Tests.issue
    prepare_bundle=ctx_prior.Tests.prepare_bundle
    accepted=ctx_prior.Tests.accepted
    proposed=ctx_prior.Tests.proposed
    embed=ctx_prior.Tests.embed
    projection=ctx_prior.Tests.projection
    setup_packet=ctx_prior.Tests.setup_packet

    def proof_fixture(self,owner,*,mode='reuse',account=ACCOUNT):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        path=Path(tmp.name)/'proof.sqlite'
        db=sqlite3.connect(path)
        db.execute(proofs.SCHEMA)
        scope=(ACCOUNT,owner.p,PROP)
        evidence=tuple(proofs.Evidence(f'evidence-{n}',*scope,f'fixture-observation-{n}',
                         NOW-10+n,NOW if mode=='expired' else NOW+100,'CONFIRMED',proofs.VERIFIED)
                       for n in (1,2))
        if mode=='contradiction':
            evidence+= (proofs.Evidence('evidence-3',*scope,'fixture-observation-3',
                        NOW-1,NOW+100,'CONTRADICTED',proofs.VERIFIED),)
        for n,event in enumerate(evidence):
            approval=proofs.Approval(proofs.VERSION,f'proof-write-{n}',db,*scope,'RECORD',event,
                                     NOW,True,False,True)
            issuer=proof_prior.Authority(approval)
            self.assertEqual(proofs.append_event(issuer,approval,db,event,account=scope[0],
                           project=scope[1],proposition=scope[2],now=NOW,enabled=True,stop=False),
                           proofs.WriteResult('STORED'))
        db.close()
        db=sqlite3.connect(path)
        self.addCleanup(db.close)
        db.execute('PRAGMA query_only=1')
        scope=(account,owner.p,PROP)
        a=proofs.Approval(proofs.VERSION,'proof-read-3',db,*scope,'REUSE',None,NOW,True,False,True)
        issuer=proof_prior.Authority(a)
        return issuer,a,path,evidence

    def setup_combined(self,owner,*,proof_mode='reuse',account=ACCOUNT,reserve=1536):
        ctx,args,expected,factual_path,_=self.setup_packet(owner)
        issuer,proof,path,evidence=self.proof_fixture(owner,mode=proof_mode,account=account)
        if account!=ACCOUNT:
            state,reason,count,meta=('REVERIFY_SPECIFIC','MISSING_OR_INVALID_EVIDENCE',0,())
        elif proof_mode=='expired':
            state,reason,count,meta=('REVERIFY_SPECIFIC','EXPIRED_OR_FUTURE_PROOF',0,())
        elif proof_mode=='contradiction':
            state,reason,count,meta=('REVERIFY_SPECIFIC','CONFLICT_OR_INVALIDATION',0,())
        else:
            state,reason,count=('REUSE_FACT','EXACT_VERIFIED_PROOFS',2)
            meta=tuple(dict(evidence_id=e.event_id,source=e.source,checked=e.checked,
                            expiry=e.expiry,provenance=e.provenance) for e in reversed(evidence))
        advisory=dict(label=LABEL,account_alias=account,project_alias=owner.p,proposition_alias=PROP,
                      state=state,reason=reason,independent_count=count,evidence=meta,
                      operational_authority=False,billing_inference=False)
        wire=json.dumps(dict(version=combined.VERSION,context=json.loads(expected),proof_advisory=advisory),
                        ensure_ascii=True,sort_keys=True,separators=(',',':'),allow_nan=False).encode('ascii')
        a=combined.ProofContextApproval(combined.VERSION,'4'*32,ctx,ctx.approval,issuer,proof,
                      proof.connection,account,owner.p,PROP,sha(args[3].encode()),NOW,True,False,
                      reserve,sha(wire))
        return Authority(a),args,wire,expected,factual_path,path,evidence

    def invoke(self,a,args,**kw):
        return combined.compose(a,a.approval,*args[2:],**kw)

    def test_persisted_two_observations_third_context_reuses_exact_metadata(self):
        with self.fixture() as owner:
            a,args,wire,expected,factual,path,evidence=self.setup_combined(owner)
            before=(owner.state(),factual.read_bytes(),path.read_bytes())
            with patch.object(context,'compose',wraps=context.compose) as ctx,                  patch.object(proofs,'reuse',wraps=proofs.reuse) as reuse:
                result=self.invoke(a,args)
                self.assertIs(type(result),combined.ProofContextPacket)
                self.assertEqual(result.packet_sha256,sha(wire))
                self.assertEqual(result.context.prompt,expected)
                self.assertEqual(result.context.prompt_sha256,sha(expected.encode('ascii')))
                self.assertEqual(result.proof_advisory.state,'REUSE_FACT')
                self.assertEqual(result.proof_advisory.independent_count,2)
                self.assertEqual(tuple(e.evidence_id for e in result.proof_advisory.evidence),
                                 ('evidence-2','evidence-1'))
                self.assertEqual((ctx.call_count,reuse.call_count),(1,1))
                self.assertEqual(self.invoke(a,args),combined.HOLD)
                self.assertEqual((ctx.call_count,reuse.call_count),(1,1))
            self.assertEqual((owner.state(),factual.read_bytes(),path.read_bytes()),before)
            self.assertEqual(result.total_context_bytes,len(wire))
            self.assertLessEqual(result.proof_added_bytes,result.proof_reserve)
            self.assertFalse(result.operational_authority);self.assertFalse(result.billing_inference)
            self.assertFalse(result.cloud_export)
            self.assertNotIn(ACCOUNT,result.context.prompt)

    def test_other_account_expiry_and_contradiction_specific_recheck(self):
        for mode,account,reason in (
            ('reuse',OTHER,'MISSING_OR_INVALID_EVIDENCE'),
            ('expired',ACCOUNT,'EXPIRED_OR_FUTURE_PROOF'),
            ('contradiction',ACCOUNT,'CONFLICT_OR_INVALIDATION')):
            with self.subTest(mode=mode,account=account),self.fixture() as owner:
                a,args,wire,expected,factual,path,evidence=self.setup_combined(owner,proof_mode=mode,account=account)
                result=self.invoke(a,args)
                self.assertIs(type(result),combined.ProofContextPacket)
                self.assertEqual(result.packet_sha256,sha(wire))
                self.assertEqual(result.context.prompt,expected)
                self.assertEqual((result.proof_advisory.state,result.proof_advisory.reason,
                                  result.proof_advisory.evidence),
                                 ('REVERIFY_SPECIFIC',reason,()))
                self.assertEqual(result.proof_advisory.account_alias,account)
                self.assertFalse(result.billing_inference)

    def test_wrong_project_query_consent_and_no_fallback(self):
        with self.fixture() as owner:
            a,args,wire,expected,*_=self.setup_combined(owner)
            original=a.approval
            for change in ({'project_alias':owner.q},{'account_alias':OTHER},{'proposition_alias':'other-proposition'},
                           {'query_sha256':'0'*64},{'now':NOW+1},{'stop':True},{'proof_reserve':1537},
                           {'proof_approval':replace(original.proof_approval,confirmed=False)}):
                a.approval=replace(original,**change)
                with patch.object(context,'compose') as ctx,patch.object(proofs,'reuse') as proof:
                    self.assertEqual(self.invoke(a,args),combined.HOLD)
                    ctx.assert_not_called();proof.assert_not_called()
            a.approval=original
            self.assertEqual(self.invoke(a,args,mode='C'),combined.HOLD)
            bad=list(args);bad[2]=replace(args[2],conversation_id=owner.d)
            self.assertEqual(self.invoke(a,bad),combined.HOLD)

    def test_proof_failure_and_context_failure_return_no_partial_packet(self):
        with self.fixture() as owner:
            a,args,*_=self.setup_combined(owner)
            with patch.object(context,'compose',return_value=context.HOLD),patch.object(proofs,'reuse') as reuse:
                self.assertEqual(self.invoke(a,args),combined.HOLD);reuse.assert_not_called()
        with self.fixture() as owner:
            a,args,*_=self.setup_combined(owner)
            with patch.object(proofs,'reuse',return_value=proofs.ReuseProjection('REVERIFY_SPECIFIC','INVALID_APPROVAL_OR_STORE')):
                self.assertEqual(self.invoke(a,args),combined.HOLD)

    def test_total_reserve_digest_and_stop(self):
        with self.fixture() as owner:
            a,args,*_=self.setup_combined(owner,reserve=1)
            self.assertEqual(self.invoke(a,args),combined.HOLD)
        with self.fixture() as owner:
            a,args,*_=self.setup_combined(owner)
            a.approval=replace(a.approval,expected_packet_sha256='0'*64)
            self.assertEqual(self.invoke(a,args),combined.HOLD)
        with self.fixture() as owner:
            a,args,*_=self.setup_combined(owner)
            owner.f.latch.set()
            with patch.object(context,'compose') as ctx:
                self.assertEqual(self.invoke(a,args),combined.HOLD);ctx.assert_not_called()

    def test_final_authority_callback_proof_drift_and_context_root_drift(self):
        for kind in ('proof','root','stop'):
            with self.subTest(kind=kind),self.fixture() as owner:
                a,args,wire,expected,factual,path,evidence=self.setup_combined(owner)
                def drift(n):
                    if n==4:
                        if kind=='proof':
                            db=a.approval.connection
                            db.execute('PRAGMA query_only=0')
                            e=replace(evidence[0],event_id='evidence-3',source='fixture-observation-3',
                                      checked=NOW-1,result='CONTRADICTED')
                            db.execute('INSERT INTO proof_events VALUES (?,?,?,?,?,?)',
                                       (e.event_id,e.account,e.project,e.proposition,e.source,proofs._encode(e)))
                            db.commit()
                            db.execute('PRAGMA query_only=1')
                        elif kind=='root':
                            owner.roots.missing=True
                        else:
                            owner.f.latch.set()
                a.hook=drift
                self.assertEqual(self.invoke(a,args),combined.HOLD)
                self.assertEqual(a.n,4)
                self.assertEqual(self.invoke(a,args),combined.HOLD)


if __name__=='__main__':
    unittest.main()
