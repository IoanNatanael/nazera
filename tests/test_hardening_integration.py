"""NZ172. Offline Linux discovery with tests/ on sys.path, isolated RSA_DATA."""
import importlib
import json
import threading
import time
import unittest
from unittest.mock import Mock, patch

import execution_authority as auth
import safe_artifacts as safe
import security_control as sc
import test_artifact_provenance as autonomous
import test_classic_artifact_provenance as classic
import test_operator_pairing as pairing
import test_secure_http_common_completeness as http

# ClassicProvenance normally suppresses STOP for its synthetic fixture.
real_stop = auth.is_stopped


class HardeningIntegration(unittest.TestCase):
    def fixture(self, case):
        obj = case()
        self.addCleanup(obj.doCleanups)
        obj.setUp()
        return obj

    def test_int01_paired_projection(self):
        p = self.fixture(pairing.Pairing)
        p.paired()
        c = self.fixture(classic.ClassicProvenance)
        task = c.m['tasks'][0]
        c.select(task, c.leaf(task))
        path = '/api/missions/' + c.mid

        def get(token,target=path):
            wire = p.wire(b'', method=b'GET', path=target.encode(), token=token.encode())
            return p.handler(wire)[1].split(b'\r\n\r\n', 1)

        with patch.object(p.app, 'e', c.e):
            head, body = get(pairing.SESSION)
            self.assertIn(b'200 OK', head)
            view = json.loads(body)
            self.assertEqual(view, c.e.public_mission(c.e.get(c.mid), include_artifacts=True))
            handle=view['tasks'][0]['artifact']
            self.assertEqual(view['tasks'][0]['provenance'],'CONFIRMED')
            self.assertRegex(handle,r'^artifact-v1-[0-9a-f]{64}$')
            self.assertEqual(view['artifacts'].count(handle),1)
            self.assertEqual(view['artifact_names'][handle],'result.md')
            for private in (task['artifact'],task['classic_attempt'],task['classic_execution']):
                self.assertNotIn(private.encode(),body)
            download=path+'/files/'+handle
            # The existing export policy is a separate boundary; use its
            # synthetic permit fixture, while exercising real HTTP/auth.
            with patch.object(p.app.export_guard,'downloadable',create=True,return_value=True):
                head,raw=get(pairing.SESSION,download)
                self.assertIn(b'200 OK',head)
                self.assertIn(b'filename="result.md"',head)
                self.assertEqual(raw,b'selected output')
                p.paired(pairing.OTHER, pairing.NEW)
                head,raw=get(pairing.SESSION,download)
                self.assertIn(b'403',head)
                self.assertNotIn(b'selected output',raw)
                self.assertEqual(get(pairing.NEW,download)[1],b'selected output')
            # Keep original detail rotation/denial/equality assertions.
            head, body = get(pairing.SESSION)
            self.assertIn(b'403', head)
            self.assertNotIn(c.mid.encode(), body)
            self.assertEqual(json.loads(get(pairing.NEW)[1]), view)

    def test_int03_stop_before_dispatch(self):
        c = self.fixture(classic.ClassicProvenance)
        effect = Mock(return_value='forbidden')
        with patch.object(auth, '_STOP', threading.Event()), patch.object(auth, 'is_stopped', real_stop):
            auth.request_emergency_stop()
            with self.assertRaisesRegex(sc.SecurityDenied, 'emergency_stop'):
                c.leaf(c.m['tasks'][0], callback=effect)
        effect.assert_not_called()
        # result_binding is installed only on first leaf admission. Prove zero
        # reservations without selecting a column that need not exist yet.
        with c.e.conn() as db:
            self.assertEqual(db.execute('SELECT COUNT(*) FROM executions WHERE mission=?',(c.mid,)).fetchone()[0],0)

    def test_int04_stop_in_callback(self):
        c = self.fixture(classic.ClassicProvenance)
        task = c.m['tasks'][0]
        pending = []

        def admitted():
            pending.extend(auth.control().emergency_stop())
            return 'possible effect'

        effect = Mock(side_effect=admitted)
        with self.assertRaises(auth.UncertainExecution):
            c.leaf(task, callback=effect)
        rows = c._nz130_execution_rows()
        self.assertEqual(pending, list(rows))
        self.assertEqual([row[1] for row in rows.values()], ['uncertain'])
        with self.assertRaises(sc.SecurityDenied):
            auth.control().classic_result_receipt(c.mid, task, pending[0], selected=False)
        with self.assertRaises(sc.SecurityDenied):
            c.leaf(task, callback=effect)
        effect.assert_called_once()
        self.assertEqual(c._nz130_execution_rows(), rows)

    def test_int05_binding_limits(self):
        c = self.fixture(classic.ClassicProvenance)
        a, b = c.m['tasks']
        c.select(a, c.leaf(a))
        b.update(deps=['a'])
        c.e.save(c.m)
        prompt, binding = c._nz132_prepare(b)
        self.assertTrue(binding['sources'])
        planning = dict(c.m, status='planning', advisor=True, advisor_consent=binding)
        self.assertIsNotNone(c.e._advisor_binding(planning))
        self.assertFalse(c.e._advisor_allowed(planning, planning))
        blocked = Mock(return_value='forbidden')
        research = c.replace_task('b', 'research', deps=['a'])
        query, witness = c._nz132_prepare(research)
        prior = c._nz130_execution_rows()
        with self.assertRaises(sc.SecurityDenied):
            auth.classic_call(c.mid, 'research', {'query': 'synthetic', 'prompt': query},
                              blocked, route='crossref', task=('b', research['classic_attempt']),
                              source_binding=witness)
        self.assertEqual(c._nz130_execution_rows(), prior)
        c.m['tasks'][1] = b
        c.e.save(c.m)
        self.assertEqual(c._nz132_prepare(b), (prompt, binding))

        failures = []

        def truncated():
            raw, _ = http.raw_response(http.cl(http.BODY, len(http.BODY) + 1))
            with http.net._BoundedResponse(raw, time.monotonic() + 10) as response:
                try:
                    return json.load(response)
                except sc.SecurityDenied as exc:
                    failures.append(str(exc))
                    raise

        before = c._nz130_execution_rows()
        with self.assertRaises(auth.UncertainExecution):
            c._nz132_invoke(b, prompt, binding, truncated)
        rows = c._nz130_execution_rows()
        self.assertEqual([rows[k][1] for k in rows.keys() - before.keys()], ['uncertain'])
        self.assertEqual(failures, ['response_truncated'])
        c._nz132_new_attempt(b)
        prompt, binding = c._nz132_prepare(b)
        auth.control().revoke_mission(c.mid)
        with self.assertRaises(sc.SecurityDenied):
            c._nz132_invoke(b, prompt, binding, blocked)
        blocked.assert_not_called()
        self.assertEqual(c._nz130_execution_rows(), rows)

    def both(self):
        c = self.fixture(classic.ClassicProvenance)
        task = c.m['tasks'][0]
        leaf = c.leaf(task)
        c.select(task, leaf)
        c.m['status'] = 'interrupted'
        c.e.save(c.m)
        h = autonomous.ProvenanceTests()
        h.ae = importlib.import_module('autonomous_engine')
        h.tools = h.ae.tools
        m = h.ae.create('synthetic autonomous', limits=dict(tool=24, steps=40, local=20, seconds=3600),
                        public_network=True, lab=True)
        h.mid = m['id']
        h.root = h.ae.workspace(h.mid)
        h.ae.claim(h.mid)
        ident, execution, _, _ = h.perform()
        return c, task, leaf, h, ident, execution

    def test_int06_one_anchor_two_namespaces(self):
        c, task, leaf, h, ident, execution = self.both()
        with c.e.conn() as db:
            rows = db.execute('SELECT id,mission FROM executions WHERE id IN (?,?)',
                              (leaf.execution_id, execution))
            self.assertEqual(dict(rows), {leaf.execution_id: c.mid, execution: h.mid})
        ledger = auth.control()
        self.assertTrue(ledger.anchored)
        self.assertEqual(ledger.classic_result_receipt(c.mid, task, leaf.execution_id)['version'], 'classic_v1')
        self.assertEqual(ledger.result_receipt(h.mid, execution, ident, 'evidence')['terminal_state'], 'succeeded')
        with self.assertRaises(sc.SecurityDenied):
            ledger.classic_result_receipt(c.mid, task, execution)
        with self.assertRaises(sc.SecurityDenied):
            ledger.result_receipt(h.mid, leaf.execution_id, ident, 'evidence')

    def test_int07_hold_after_reload(self):
        c = self.fixture(classic.ClassicProvenance)
        _, b = c._operator()
        c.select(b, c._nz132_invoke(b, *c._nz132_prepare(b), lambda: 'derived'))
        self.check_hold(c, False)
        c.doCleanups()
        review = self.fixture(classic.ClassicProvenance)
        review._v_run(child=True)
        self.check_hold(review, True)

    def check_hold(self, obj, review):
        before = obj._nz130_execution_rows()
        view = obj.e.public_mission(obj.e.get(obj.mid), include_artifacts=True)
        self.assertEqual(view['aggregate_provenance'], 'HOLD')
        self.assertIsNone(view['final_artifact'])
        if review:
            self.assertEqual(view['tasks'][2]['status'], 'pending')
            self.assertEqual(len(before), 2)
        else:
            self.assertEqual(view['tasks'][0]['provenance'], 'INPUT_ONLY')
        self.assertEqual(obj._nz130_execution_rows(), before)

    def test_int08_shared_reader_capture(self):
        c, task, leaf, h, ident, execution = self.both()
        name = h.item()['files'][-1]['path']
        for root, path, read in (
            (c.root, leaf.path, lambda: c.e.read_artifact(c.mid, leaf.path)),
            (h.root, name, lambda: h.ae.download(h.mid, name)),
        ):
            with self.subTest(path=path):
                data = (root / path).read_bytes()
                with patch.object(safe, 'open_source', wraps=safe.open_source) as opened, \
                        patch.object(safe, 'read_snapshot', wraps=safe.read_snapshot) as snapshots:
                    self.assertEqual(read(), data)
                    opened.assert_any_call(root, path)
                    stat = (root / path).stat()
                    self.assertIn((stat.st_dev, stat.st_ino), [
                        call.kwargs.get('identity') for call in snapshots.call_args_list
                        if call.args[:2] == (root, path)])
                with patch.object(safe, 'open_source', side_effect=OSError('reader refused')) as refused:
                    c.deny(read)
                    self.assertTrue(refused.called)
                self.assertEqual(read(), data)
        self.assertEqual(c.receipt(task, leaf)['version'], 'classic_v1')
        self.assertEqual(auth.control().result_receipt(h.mid, execution, ident, 'evidence')['terminal_state'],
                         'succeeded')
