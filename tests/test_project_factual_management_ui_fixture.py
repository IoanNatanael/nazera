"""Actual protected NZ658 console adapter and socketless Node roundtrip."""
from contextlib import closing,contextmanager
from dataclasses import replace
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import subprocess
import shutil
import queue
import threading

from tools.operator_rehearsal.controlled_memory_preview import MemoryConsole,NOTE,CORRECTION
from tools.operator_rehearsal.controlled_project_preview import _session
import project_factual_management_ui_fixture as ui

ROOT=Path(__file__).resolve().parents[1]
NODE=shutil.which('node')


class Tests(unittest.TestCase):
    def setUp(self):
        stack=__import__('contextlib').ExitStack();self.addCleanup(stack.close)
        self.preview=stack.enter_context(_session())
        temp=stack.enter_context(tempfile.TemporaryDirectory(dir='/tmp'))
        self.console=stack.enter_context(closing(MemoryConsole(self.preview,Path(temp)/'facts.sqlite')))
        self.binding=ui.bind(self.console,'c'*32)
        self.state=ui.Authority(self.binding,self.preview.read,self.preview.p,self.preview.c,0,'c'*32,True,False,True,None)

    def project(self):
        return ui.selected_memory(self.binding,lambda:self.state)

    def payload(self,operation='CORRECT'):
        selected=self.project()['selection'];r=selected['record']
        return dict(status='MEMORY_CHANGE_CONFIRMATION_REQUIRED',operational_authority=False,operation=operation,
                    project=selected['project'],conversation=selected['conversation'],generation=selected['generation'],
                    session=selected['session'],source=r['source'],revision=r['revision'],original=r['value'],
                    proposed=CORRECTION if operation=='CORRECT' else '')

    def confirm(self,payload,intent=None,observer=None):
        intent=ui.Intent(self.binding,ui.parse_request(payload),True) if intent is None else intent
        state=replace(self.state,intent=intent)
        return ui.confirm_change(self.binding,payload,intent,observer or (lambda:state))

    def test_exact_correction_then_logical_forget_real_readback_and_history_unchanged(self):
        before=self.preview.history();p=self.payload();self.assertEqual(self.project()['selection']['record']['value'],NOTE)
        intent=ui.Intent(self.binding,ui.parse_request(p),True)
        self.assertEqual(self.confirm(p,intent)['status'],'SAVED_VERIFIED')
        self.assertEqual(self.confirm(p,intent)['status'],'HOLD')
        self.assertEqual(self.project()['selection']['record']['value'],CORRECTION)
        self.assertEqual(self.confirm(self.payload('FORGET'))['status'],'SAVED_VERIFIED')
        r=self.project()['selection']['record'];self.assertEqual((r['status'],r['revision'],r['value']),('deleted',3,''))
        self.assertEqual(self.preview.history(),before)

    def test_wrong_payload_and_missing_consent_refused(self):
        p=self.payload()
        for change in ({'proposed':'arbitrary text'},{'revision':2},{'source':'d'*32},{'project':'d'*32},
                       {'session':'d'*32},{'generation':1},{'operational_authority':True}):
            self.assertEqual(self.confirm({**p,**change})['status'],'HOLD')
        intent=ui.Intent(self.binding,ui.parse_request(p),False)
        self.assertEqual(self.confirm(p,intent)['status'],'HOLD')
        self.assertIn(NOTE,self.console.inspect())

    def test_scope_and_stop_controls_refuse(self):
        p=self.payload()
        for change in ({'visible':False},{'stop':True},{'enabled':False},{'generation':1},{'owner':object()}):
            intent=ui.Intent(self.binding,ui.parse_request(p),True)
            state=replace(self.state,intent=intent,**change)
            self.assertEqual(self.confirm(p,intent,lambda:state)['status'],'HOLD')
        self.console.switch()
        self.assertEqual(self.project()['status'],'HOLD')
        self.state=replace(self.state,project=self.preview.p,conversation=self.preview.c,generation=self.console.generation)
        self.assertFalse(self.project()['selection']['record']['canForget'])
        self.assertEqual(self.confirm(p)['status'],'HOLD')

    def test_postcommit_stop_uncertain_no_replay(self):
        p=self.payload();intent=ui.Intent(self.binding,ui.parse_request(p),True)
        actual=self.console.store.put
        def put(*a,**kw):
            result=actual(*a,**kw);self.preview.stop();return result
        with patch.object(self.console.store,'put',side_effect=put) as writer:
            self.assertEqual(self.confirm(p,intent)['status'],'UNCERTAIN')
            self.assertEqual(self.confirm(p,intent)['status'],'HOLD')
            self.assertEqual(writer.call_count,1)
        self.assertEqual(self.project()['status'],'HOLD')

    @unittest.skipUnless(NODE,'local Node required')
    def test_actual_controller_roundtrip_via_socketless_stdio(self):
        script=r"""
const {create}=require('./static/memory_management_fixture_ui.js');
const readline=require('node:readline'),assert=require('node:assert/strict');
const rl=readline.createInterface({input:process.stdin,crlfDelay:Infinity});
(async()=>{
 const lines=rl[Symbol.asyncIterator]();
 let s=JSON.parse((await lines.next()).value).selection;
 const c=create({observe:()=>s,confirmChange:async p=>{
  console.log(JSON.stringify(p));
  const reply=JSON.parse((await lines.next()).value);
  s=reply.selected.selection;return reply.result;
 }});
 c.propose('CORRECT');
 const v=await c.confirm();assert.equal(v.status,'SAVED_VERIFIED');
 assert.equal(v.record.value,'mașină albastră cu jante argintii');
 console.log(JSON.stringify({status:v.status,record:v.record,operational_authority:v.operational_authority}));rl.close();
})().catch(e=>{console.error(String(e));process.exitCode=1;rl.close()});
"""
        proc=subprocess.Popen([NODE,'-e',script],cwd=ROOT,stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE,encoding='utf-8')
        def clean():
            if proc.poll() is None:proc.kill()
            proc.communicate(timeout=5)
        self.addCleanup(clean)
        q=queue.Queue()
        def read():
            for line in proc.stdout:q.put(line)
        th=threading.Thread(target=read,daemon=True);th.start()
        def send(obj):
            proc.stdin.write(json.dumps(obj,ensure_ascii=True)+'\n');proc.stdin.flush()
        send(self.project());payload=json.loads(q.get(timeout=5))
        self.assertEqual(payload,self.payload())
        self.assertIn(NOTE,self.console.inspect())
        result=self.confirm(payload)
        send({'selected':self.project(),'result':result})
        final=json.loads(q.get(timeout=5))
        self.assertEqual(final['status'],'SAVED_VERIFIED');self.assertEqual(final['record']['value'],CORRECTION)
        self.assertEqual(proc.wait(timeout=5),0);th.join(timeout=5);self.assertEqual(proc.stderr.read(),'')


if __name__=='__main__':unittest.main()
