"""Socketless end-to-end UI/owner fixture interop; NOT a live product route.

The only child is the fixed local Node test program; its inputs are synthetic
source metadata and the actual Python endpoint acknowledgement. The project
owner retains receipt and consent objects; neither crosses the JSON boundary.
"""
from dataclasses import replace
import json
from pathlib import Path
import queue
import shutil
import subprocess
import threading
import unittest

import factual_pin_fixture as pin
import factual_store_fixture as facts
import project_factual_pin_endpoint_fixture as endpoint
import test_project_factual_pin_endpoint_fixture as endpoint_test

NODE = shutil.which('node')
ROOT = Path(__file__).absolute().parents[1]
SCRIPT = r"""
const readline=require('node:readline');
const assert=require('node:assert/strict');
const {createMemoryPinFixtureController:create}=require('./static/memory_pin_fixture_ui.js');
const rl=readline.createInterface({input:process.stdin,crlfDelay:Infinity});
(async()=>{
 const lines=rl[Symbol.asyncIterator]();
 const x=JSON.parse((await lines.next()).value);
 const s=x.source;
 const state={fixture:'TRUSTED_NOTE_PIN_FIXTURE',project:s.project,
  conversation:s.conversation,generation:1,session:'fixture',stop:false,
  enabled:true,visible:true,source:s};
 let calls=0;
 const ctrl=create({observe:()=>state,confirmPin:async payload=>{
  calls++;console.log(JSON.stringify({kind:'pin',payload}));
  return JSON.parse((await lines.next()).value);
 }});
 assert.equal(ctrl.refresh().status,'READY');
 const v=ctrl.select(3,s.text.length);
 assert.equal(v.status,'PIN_CONFIRMATION_REQUIRED');
 assert.equal(v.fragment,'mașină roșie cu jante aurii');
 assert.equal(calls,0);
 const result=await ctrl.confirm(3,s.text.length);
 assert.equal(calls,1);
 await ctrl.confirm(3,s.text.length);
 assert.equal(calls,1);
 console.log(JSON.stringify({kind:'result',status:result.status,
  description:result.description,canSelect:result.canSelect,
  operational_authority:result.operational_authority}));
 rl.close();
})().catch(err=>{process.exitCode=1;rl.close();console.error(String(err));});
"""


@unittest.skipUnless(NODE, 'Node fixture interop requires local Node')
class RoundTrip(unittest.TestCase):
    def test_selected_note_via_real_js_controller_and_actual_sqlite_endpoint(self):
        fixture = endpoint_test.EndpointTests('test_exact_selected_projection_and_actual_pin_no_history_serialization')
        self.addCleanup(fixture.doCleanups)
        fixture.setUp()
        projection = endpoint.selected_source(fixture.pin_binding,
                       lambda: replace(fixture.selection, intent=None))
        self.assertEqual(projection['status'], 'SOURCE_READY')
        process = subprocess.Popen([NODE, '-e', SCRIPT], cwd=ROOT, stdin=subprocess.PIPE,
                                   stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                   text=True, encoding='utf-8')
        def cleanup():
            if process.poll() is None:
                process.kill()
            process.communicate(timeout=5)
        self.addCleanup(cleanup)
        output = queue.Queue()
        def reader():
            try:
                for line in process.stdout:
                    output.put(line)
            finally:
                output.put(None)
        thread = threading.Thread(target=reader, daemon=True)
        thread.start()
        def send(obj):
            process.stdin.write(json.dumps(obj, ensure_ascii=True)+'\n')
            process.stdin.flush()
        def receive():
            value = output.get(timeout=10)
            self.assertIsNotNone(value, 'Node exited before expected message')
            return json.loads(value)
        send(projection)
        emitted = receive()
        self.assertEqual(set(emitted), {'kind','payload'})
        self.assertEqual(emitted['kind'], 'pin')
        self.assertEqual(emitted['payload'], fixture.payload)
        self.assertEqual(fixture.rows(), [])
        # Separate trusted fixture owner produces the consent. Never accept
        # a UI-provided owner/token or reconstruct provenance from its text.
        request = pin.parse_ui_request(emitted['payload'])
        consent = pin.PinConsent(request, fixture.source, 1, True)
        intent = endpoint.PinIntent(fixture.pin_binding, consent)
        selection = replace(fixture.selection, intent=intent)
        result = endpoint.selected_pin(fixture.pin_binding, emitted['payload'],
                                       intent, lambda: selection)
        self.assertEqual(result, {'status':'STORED','operational_authority':False})
        send(result)
        final = receive()
        self.assertEqual(final, {'kind':'result','status':'STORED',
            'description':'Fragment salvat în fixture.',
            'canSelect':False,'operational_authority':False})
        self.assertEqual(process.wait(timeout=10), 0)
        thread.join(timeout=5)
        self.assertIsNone(output.get(timeout=5))
        self.assertEqual(process.stderr.read(), '')
        fact, = facts.read(fixture.db, scope='project:'+fixture.p,
                           enabled=True, stop=False, now=3*86400)
        self.assertEqual(fact.value, 'mașină roșie cu jante aurii')
        self.assertEqual(facts.read(fixture.db, scope='project:'+fixture.q,
                                    enabled=True, stop=False, now=3*86400), ())
        self.assertEqual(endpoint.selected_pin(fixture.pin_binding, emitted['payload'],
                         intent, lambda: selection)['status'], 'HOLD')
