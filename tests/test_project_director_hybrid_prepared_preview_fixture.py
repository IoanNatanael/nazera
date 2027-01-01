"""Actual NZ721 hybrid preparation -> one-use selected metadata -> Node DOM."""
from dataclasses import fields, replace
import json
from pathlib import Path
import shutil
import subprocess
import unittest
from unittest.mock import patch

import project_director_hybrid_prepared_preview_fixture as view
import project_selected_local_context_request_v2 as request
import test_project_selected_local_hybrid_request as prior
import test_project_local_proof_context_packet as proof_prior


class Owner(view.HybridViewOwner):
    def __init__(self,a):self.a=a;self.scope=a.scope;self.prepared=a.prepared
    def approved_view(self):return self.a
    def observe_scope(self):return replace(self.scope)
    def retained_prepared(self):return self.prepared


class Tests(prior.Tests):
    def make_view(self,owner,args):
        result=self.invoke(owner,args);self.assertIs(type(result),request.PreparedHybridContextRequest)
        s=args[2];turn=owner.a.context_approval.context_approval.turn_id
        scope=view.HybridScope(s.project_id,s.conversation_id,s.revision,7,'e'*32,turn,
            result.request_sha256,result.prompt_sha256,result.source_sha256,True,False,True)
        a=view.HybridViewApproval('fa'*16,owner,owner.a,result,s,args[3],scope,True)
        return Owner(a),a

    def test_exact_metadata_actual_hybrid_analogy_star_proof_and_ready_readback(self):
        with self.fixture() as (owner,args,turn,o,factual,path,*_):
            v,a=self.make_view(owner,args);before=(turn.snap(),o.state(),factual.read_bytes(),path.read_bytes())
            # Direct checks pinpoint independent authority/parity regressions.
            view._observe(v,a);raw,wire=view._verified(a)
            with patch.object(request,'prepare_hybrid_request',side_effect=AssertionError('no replay')),patch.object(request.execution,'run_local_turn') as run:
                result=view.preview(v,a);self.assertEqual(result['status'],'PREPARED_NOT_SENT');p=result['preview']
                self.assertEqual((p['selected_accepted'],p['selected_pending_unconfirmed'],p['semantic_only'],p['no_shared_word_analogies'],p['selected_stars']),(5,1,2,2,1))
                self.assertEqual((p['proof_state'],p['proof_reason'],p['independent_proof_count'],p['proof_metadata_count']),('REUSE_FACT','EXACT_VERIFIED_PROOFS',2,2))
                self.assertEqual((p['input_bytes'],p['context_window'],p['actual_token_count'],p['v3_reservation']), (a.prepared.input_bytes,8192,'UNKNOWN','NOT_RESERVED'))
                self.assertEqual(p['binding_sha256'],view.binding_digest(a.scope));self.assertEqual(p['v1_ready_reference_used'],{'steps':0,'local':0,'cloud':0,'tool':0})
                text=json.dumps(result,ensure_ascii=False)
                for denied in ('request_body','prompt_sha256','source_ref','mașină','evidence-1','account_alias',a.query,a.scope.project,a.scope.conversation,a.scope.session,a.scope.turn,a.prepared.request_sha256):self.assertNotIn(denied,text)
                self.assertEqual(view.preview(v,a),view.hold());run.assert_not_called()
            self.assertEqual((turn.snap(),o.state(),factual.read_bytes(),path.read_bytes()),before)

    def test_actual_proof_recheck_metadata_no_alias_or_billing(self):
        for account,mode,reason in ((proof_prior.OTHER,'reuse','MISSING_OR_INVALID_EVIDENCE'),(proof_prior.ACCOUNT,'expired','EXPIRED_OR_FUTURE_PROOF')):
            with self.subTest(mode=mode),self.fixture(account=account,proof_mode=mode) as (owner,args,*_):
                v,a=self.make_view(owner,args);p=view.preview(v,a)['preview']
                self.assertEqual((p['proof_state'],p['proof_reason'],p['independent_proof_count'],p['proof_metadata_count']),('REVERIFY_SPECIFIC',reason,0,0));self.assertFalse(p['billing_inference'])
                self.assertNotIn(account,json.dumps(p))

    def test_unknown_type_exact_identity_scope_hashes_stop_and_late_drift_hold(self):
        changes=({'generation':8},{'session':'f'*32},{'turn':'f'*32},{'conversation':'f'*32},{'source_sha256':'0'*64},{'stop':True},{'visible':False})
        for change in changes:
            with self.subTest(change=change),self.fixture() as (owner,args,*_):
                v,a=self.make_view(owner,args);v.scope=replace(a.scope,**change)
                self.assertEqual(view.preview(v,a),view.hold());v.scope=a.scope;self.assertEqual(view.preview(v,a),view.hold())
        with self.fixture() as (owner,args,*_):
            v,a=self.make_view(owner,args);v.prepared=replace(a.prepared);self.assertEqual(view.preview(v,a),view.hold())
        with self.fixture() as (owner,args,*_):
            v,a=self.make_view(owner,args);fake=request.PreparedContextRequest(**{f.name:getattr(a.prepared,f.name) for f in fields(request.PreparedContextRequest)})
            bad=replace(a,prepared=fake);self.assertEqual(view.preview(Owner(bad),bad),view.hold())
        with self.fixture() as (owner,args,*_):
            v,a=self.make_view(owner,args);bad=replace(a,prepared=replace(a.prepared,request_body=a.prepared.request_body+b' '))
            self.assertEqual(view.preview(Owner(bad),bad),view.hold())
        with self.fixture() as (owner,args,turn,o,*_):
            v,a=self.make_view(owner,args);o.f.latch.set();self.assertEqual(view.preview(v,a),view.hold())
        with self.fixture() as (owner,args,*_):
            v,a=self.make_view(owner,args);actual=v.observe_scope;count=0
            def observe():
                nonlocal count
                count+=1
                if count==3:v.scope=replace(v.scope,generation=8)
                return actual()
            with patch.object(v,'observe_scope',side_effect=observe):self.assertEqual(view.preview(v,a),view.hold())
            self.assertEqual(count,3)

    def test_final_independent_scope_callback_mutates_fact_or_proof_no_stale_metadata(self):
        from factual_store_fixture import put
        import memory_proof_store_fixture as proofs
        for problem in ('factual','proof','stop','root','approval'):
            with self.subTest(problem=problem),self.fixture() as (owner,args,turn,o,factual,path,evidence,records,*_):
                v,a=self.make_view(owner,args);actual=v.observe_scope;count=0
                def observe():
                    nonlocal count
                    count+=1
                    if count==3:
                        if problem=='factual':
                            db=owner.a.context_approval.context_approval.connection;db.execute('PRAGMA query_only=0')
                            changed=replace(records[1],revision=2,value='mașină albastră')
                            put(db,changed,scope=changed.scope,enabled=True,stop=False);db.execute('PRAGMA query_only=1')
                        elif problem=='proof':
                            db=owner.a.context_approval.connection;db.execute('PRAGMA query_only=0')
                            item=replace(evidence[0],event_id='evidence-3',source='fixture-observation-3',checked=proof_prior.NOW-1,result='CONTRADICTED')
                            db.execute('INSERT INTO proof_events VALUES (?,?,?,?,?,?)',(item.event_id,item.account,item.project,item.proposition,item.source,proofs._encode(item)))
                            db.commit();db.execute('PRAGMA query_only=1')
                        elif problem=='stop':o.f.latch.set()
                        elif problem=='approval':owner.a=replace(owner.a,stop=True)
                        else:o.roots.missing=True
                    return actual()
                with patch.object(v,'observe_scope',side_effect=observe):self.assertEqual(view.preview(v,a),view.hold())
                self.assertEqual(count,3);self.assertEqual(view.preview(v,a),view.hold())

    @unittest.skipUnless(shutil.which('node'),'local Node required')
    def test_actual_projection_into_new_node_dom_and_late_stop_switch_tamper(self):
        with self.fixture() as (owner,args,*_):
            v,a=self.make_view(owner,args);result=view.preview(v,a);self.assertEqual(result['status'],'PREPARED_NOT_SENT')
            payload={'result':result,'scope':{'fixture':view.FIXTURE,'binding_sha256':view.binding_digest(a.scope),'enabled':True,'stop':False,'visible':True}}
            code=r"""
const fs=require('node:fs'),assert=require('node:assert/strict');
const {create,mount}=require('./static/director_hybrid_prepared_preview_fixture_ui.js');
const x=JSON.parse(fs.readFileSync(0,'utf8'));let calls=0;
(async()=>{let scope=x.scope;const c=create({observe:()=>scope,readPreview:binding=>{calls++;assert.deepEqual(binding,{fixture:scope.fixture,binding_sha256:scope.binding_sha256});return x.result;}});
assert.equal(c.refresh().status,'READY');assert.equal(calls,0);const v=await c.read();assert.equal(v.status,'PREPARED_NOT_SENT');assert.equal(v.metadata.selected_accepted,5);assert.equal(v.metadata.proof_state,'REUSE_FACT');
assert.equal(calls,1);await c.read();assert.equal(calls,1);assert(!JSON.stringify(v).includes(scope.binding_sha256));scope={...scope,stop:true};assert.equal(c.refresh().metadata,null);
const doc={createElement(tag){return {tag,textContent:'',children:[],setAttribute(){},append(...x){this.children.push(...x);},replaceChildren(...x){this.children=x;}};}};
const root={ownerDocument:doc,replaceChildren(...x){this.children=x;}};let mountedScope=x.scope;const mounted=mount(root,{observe:()=>mountedScope,readPreview:()=>x.result});await root.children[1].onclick();
const text=root.children[3].children.flatMap(n=>n.children.map(c=>c.textContent)).join(' ');assert.match(text,/Analogii fără cuvinte comune/);assert.match(text,/⭐ Note explicite selectate/);assert.match(text,/REUSE_FACT/);assert.match(text,/NEREZERVATĂ/);assert.match(text,/Tokeni reali Necunoscuți/);assert(!text.includes(x.scope.binding_sha256));mountedScope={...mountedScope,stop:true};mounted.refresh();assert.equal(root.children[3].children.length,0);assert.equal(root.children[1].disabled,true);mounted.dispose();assert.equal(root.children.length,0);
assert(!fs.readFileSync('static/index.html','utf8').includes('director_hybrid_prepared_preview_fixture_ui.js'));
const timeout=create({observe:()=>x.scope,readPreview:()=>new Promise(()=>{}),deadlineMs:5});assert.equal((await timeout.read()).status,'HOLD');assert.equal(timeout.view().canRead,false);
for(const change of [{version:'director_prepared_preview_fixture_v1'},{selected_stars:6},{no_shared_word_analogies:6},{proof_metadata_count:3},{binding_sha256:'0'.repeat(64)},{request_body:'protected'}]){
  const t=create({observe:()=>x.scope,readPreview:()=>({...x.result,preview:{...x.result.preview,...change}})});assert.equal((await t.read()).status,'HOLD');assert.equal(t.view().metadata,null);}
assert.equal((await create({observe:()=>({...x.scope,fixture:'wrong'}),readPreview:()=>{throw Error('must not call')}}).read()).status,'HOLD');
for(const delta of [{stop:true},{binding_sha256:'f'.repeat(64)},{visible:false}]){let now=x.scope,finish;const t=create({observe:()=>now,readPreview:()=>new Promise(resolve=>finish=resolve)});const p=t.read();now={...now,...delta};t.refresh();finish(x.result);assert.equal((await p).metadata,null);now=x.scope;t.refresh();assert.equal(t.view().canRead,false);}
console.log(v.status);})().catch(e=>{console.error(String(e));process.exitCode=1;});
"""
            p=subprocess.run(['node','-e',code],cwd=Path(__file__).resolve().parents[1],input=json.dumps(payload),encoding='utf-8',capture_output=True,timeout=10)
            self.assertEqual((p.returncode,p.stdout.strip(),p.stderr),(0,'PREPARED_NOT_SENT',''))

for name in dir(prior.Tests):
    if name.startswith('test_'):setattr(Tests,name,None)

if __name__=='__main__':unittest.main()
