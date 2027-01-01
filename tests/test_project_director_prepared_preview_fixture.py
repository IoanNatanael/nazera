"""Actual NZ679 prepared request, one-use scoped metadata view; no send."""
from dataclasses import replace
import json
from pathlib import Path
import shutil
import subprocess
import unittest
from unittest.mock import patch

import project_director_prepared_preview_fixture as view
import project_selected_local_context_request_v2 as request
import test_project_selected_local_context_request_v2 as prior


class Owner(view.ViewOwner):
    def __init__(self,a):
        self.a=a;self.scope=a.scope;self.prepared=a.prepared
    def approved_view(self):return self.a
    def observe_scope(self):return replace(self.scope)
    def retained_prepared(self):return self.prepared


class Tests(prior.Tests):
    # Reuse actual fixture constructor without re-running all inherited tests.
    def make_view(self,owner,args):
        result=self.invoke(owner,args)
        self.assertIs(type(result),request.PreparedContextRequest)
        s=args[2]
        scope=view.Scope(s.project_id,s.conversation_id,s.revision,7,'e'*32,True,False,True)
        a=view.ViewApproval('4'*32,owner,owner.a,result,s,args[3],scope,True)
        return Owner(a),a

    def test_metadata_only_from_real_prepared_ready_no_model(self):
        with self.fixture() as (owner,args,turn,o,factual,path,evidence,wire,body):
            v,a=self.make_view(owner,args)
            before=(turn.snap(),o.state(),factual.read_bytes(),path.read_bytes())
            with patch.object(request,'prepare_request',side_effect=AssertionError('no replay')),patch.object(request.execution,'run_local_turn') as run:
                result=view.preview(v,a)
                self.assertEqual(result['status'],'PREPARED_NOT_SENT')
                preview=result['preview']
                self.assertEqual((preview['input_bytes'],preview['input_limit'],preview['output_limit'],preview['context_window']),
                    (a.prepared.input_bytes,4800,3000,8192))
                self.assertEqual(preview['actual_token_count'],'UNKNOWN')
                raw=json.dumps(result,ensure_ascii=False)
                for denied in ('request_body','prompt_sha256','mașină','proof_advisory','evidence','account_alias'):
                    self.assertNotIn(denied,raw)
                self.assertEqual(preview['used'],{'steps':0,'local':0,'cloud':0,'tool':0})
                self.assertEqual(view.preview(v,a),view.hold());run.assert_not_called()
            self.assertEqual((turn.snap(),o.state(),factual.read_bytes(),path.read_bytes()),before)

    def test_scope_and_stop_before_read_no_replay(self):
        for changed in ({'generation':8},{'session':'f'*32},{'conversation':'f'*32},{'stop':True},{'visible':False}):
            with self.fixture() as (owner,args,*_):
                v,a=self.make_view(owner,args);v.scope=replace(a.scope,**changed)
                self.assertEqual(view.preview(v,a),view.hold())
                v.scope=a.scope;self.assertEqual(view.preview(v,a),view.hold())

    def test_actual_stop_and_forged_prepared_object_hold(self):
        with self.fixture() as (owner,args,turn,o,*_):
            v,a=self.make_view(owner,args);v.prepared=replace(a.prepared)
            self.assertEqual(view.preview(v,a),view.hold())
        with self.fixture() as (owner,args,turn,o,*_):
            v,a=self.make_view(owner,args);o.f.latch.set()
            self.assertEqual(view.preview(v,a),view.hold())

    def test_changed_prepared_body_or_final_scope_drift_hold(self):
        with self.fixture() as (owner,args,*_):
            v,a=self.make_view(owner,args)
            bad=replace(a.prepared,request_body=a.prepared.request_body+b' ')
            a=replace(a,prepared=bad);v=Owner(a)
            self.assertEqual(view.preview(v,a),view.hold())
        with self.fixture() as (owner,args,*_):
            v,a=self.make_view(owner,args);actual=v.observe_scope;count=0
            def observe():
                nonlocal count
                count+=1
                if count==3:v.scope=replace(v.scope,generation=8)
                return actual()
            with patch.object(v,'observe_scope',side_effect=observe):
                self.assertEqual(view.preview(v,a),view.hold())
            self.assertEqual(count,3)

    @unittest.skipUnless(shutil.which('node'),'local Node required')
    def test_actual_projection_into_node_controller(self):
        with self.fixture() as (owner,args,*_):
            v,a=self.make_view(owner,args)
            result=view.preview(v,a);self.assertEqual(result['status'],'PREPARED_NOT_SENT')
            payload={'result':result,'scope':{k:getattr(a.scope,k) for k in ('project','conversation','revision','generation','session','enabled','stop','visible')}}
            code=r"""
const fs=require('node:fs'),assert=require('node:assert/strict');
const {create,mount}=require('./static/director_prepared_preview_fixture_ui.js');
const x=JSON.parse(fs.readFileSync(0,'utf8'));let calls=0;
(async()=>{const c=create({observe:()=>x.scope,readPreview:scope=>{calls++;assert.equal(scope.project,x.scope.project);return x.result;}});
assert.equal(c.refresh().status,'READY');assert.equal(calls,0);
const v=await c.read();assert.equal(v.status,'PREPARED_NOT_SENT');assert.equal(v.metadata.input_bytes,x.result.preview.input_bytes);
assert.equal(calls,1);await c.read();assert.equal(calls,1);
const doc={createElement(tag){return {tag,textContent:'',children:[],setAttribute(){},append(...x){this.children.push(...x);},replaceChildren(...x){this.children=x;}};}};
const root={ownerDocument:doc,replaceChildren(...x){this.children=x;}};
mount(root,{observe:()=>x.scope,readPreview:()=>x.result});await root.children[1].onclick();
const text=root.children[3].children.flatMap(n=>n.children.map(c=>c.textContent)).join(' ');
assert.match(text,/Tokeni reali Necunoscuți/);assert.ok(text.includes(String(x.result.preview.input_bytes)));
assert.match(root.children[2].textContent,/PREPARED_NOT_SENT/);
console.log(v.status);})().catch(e=>{console.error(String(e));process.exitCode=1;});
"""
            p=subprocess.run(['node','-e',code],cwd=Path(__file__).resolve().parents[1],input=json.dumps(payload),
                encoding='utf-8',capture_output=True,timeout=10)
            self.assertEqual((p.returncode,p.stdout.strip(),p.stderr),(0,'PREPARED_NOT_SENT',''))

# Do not duplicate inherited NZ679 test methods in this file's discovery.
for name in dir(prior.Tests):
    if name.startswith('test_'):setattr(Tests,name,None)

if __name__=='__main__':unittest.main()
