"""Exercise the actual bridge against temporary desk and mission ledgers."""
import json
import unittest
from concurrent.futures import ThreadPoolExecutor
from nexus_conversations import Desk
from nexus_rotation import VERSION
import test_recovery_0911 as base

ROOT = 'https://chatgpt.com/g/g-p-' + '1'*32 + '-nazera'
ROLE = 'WORKER_GPT_I'
OLD = ROOT+'/c/original'
NEW = ROOT+'/c/replacement'


class RotationTests(unittest.TestCase):
    add = base.RecoveryTests.add
    poll = base.RecoveryTests.poll
    post = base.RecoveryTests.post

    def setUp(self):
        base.RecoveryTests.setUp(self)
        self.desk.register(ROLE,OLD)
        self.data = dict(role=ROLE, conversation_url=OLD, bridge_version=VERSION, limit='MAX_CONVERSATION_LENGTH')

    def begin(self,**changes):
        return self.post('/api/chat/limit_reached',{**self.data,**changes})

    def context(self,r,page=None,stage='context',**changes):
        return self.post('/api/chat/rotation_context',dict(r,protocol=2,binding=r['rotation_id'],
                         page_url=page or r['project_url'],stage=stage,**changes))

    def claim(self, r):
        self.context(r,stage='prepared')
        return self.post('/api/chat/rotation_intent',dict(r,protocol=2,binding=r['rotation_id'],
                         page_url=r['project_url'],stage='arm',action_id=r['rotation_id']))

    def complete(self,r,p,**changes):
        payload=dict(r,protocol=2,binding=r['rotation_id'],new_url=NEW,user_msg_id='U1',
                     msg_id='A1',reply=p['ack'],prompt=p['prompt'])
        return self.post('/api/chat/rotate_new',{**payload,**changes})

    def observe(self,r,p):
        return self.context(r,NEW,'submitted',user_msg_id='U1',prompt=p['prompt'])

    def test_f02_open_authority_rechecks_current_control_without_binding_or_mutation(self):
        r=self.begin()['rotation']
        def check(**changes):
            return self.post('/api/chat/rotation_context',{**dict(r,protocol=2,binding=r['rotation_id'],
                             page_url=OLD,stage='open_authority'),**changes})
        self.assertTrue(check()['allowed'])
        saved=self.store.get_setting('chat_handover:'+ROLE)
        self.ap.enabled=False
        self.assertFalse(check()['allowed'])
        self.ap.enabled=True
        for status in ('STOP','PAUSE'):
            self.store.set_setting('coordinator_last_receipt',json.dumps({'control_status':status}))
            self.assertFalse(check()['allowed'])
        self.store.set_setting('coordinator_last_receipt',json.dumps({'control_status':'CONTINUE'}))
        self.assertTrue(check()['allowed'])
        for changes in (dict(binding='wrong'),dict(page_url=NEW),dict(project_url='wrong'),
                        dict(role='SECURITY'),dict(rotation_id='ROT-x'),dict(protocol=1)):
            self.assertFalse(check(**changes)['ok'])
        self.assertEqual(self.store.get_setting('chat_handover:'+ROLE),saved)
        self.desk.register(ROLE,ROOT+'/c/manual')
        self.assertFalse(check()['ok'])

    def test_f02_coordinator_directive_rechecks_open_and_send_context(self):
        old=ROOT+'/c/coord'
        self.desk.register('COORDONATOR',old)
        r=self.begin(role='COORDONATOR',conversation_url=old)['rotation']
        self.assertTrue(self.context(r,old,'open_authority')['allowed'])
        permit=self.claim(r)
        self.assertTrue(permit['granted'])
        self.store.set_setting('coordinator_communication_directive',json.dumps({'mode':'WAIT_FOR_REPORT'}))
        self.assertFalse(self.context(r,old,'open_authority')['allowed'])
        self.assertFalse(self.context(r)['allowed'])
        self.assertFalse(self.claim(r)['ok'])
        self.store.set_setting('coordinator_communication_directive',json.dumps({'mode':'NORMAL'}))
        fresh=self.context(r)
        self.assertTrue(fresh['allowed'])
        self.assertEqual(fresh['action_id'],permit['action_id'])
        self.assertFalse(fresh['sent'])
        self.assertEqual(self.desk.mapping()['COORDONATOR'],old)

    def test_durable_rotation_timeout_restart_disarm_and_fence(self):
        from nexus_guard_r1 import DomainGuard
        r = self.begin()['rotation']
        self.assertTrue(self.claim(r)['granted'])
        key = 'chat_handover:'+ROLE
        saved = json.loads(self.store.get_setting(key))
        state = json.loads(self.store.get_setting('guard_r1:D1'))
        state['busy_until'] = 1
        self.store.set_setting('guard_r1:D1', json.dumps(state))
        self.bridge.guard = DomainGuard(self.store)
        self.assertFalse(self.context(r, stage='disarm')['ok'])
        self.assertTrue(self.claim(r)['granted'])
        self.assertEqual(json.loads(self.store.get_setting(key))['intent'], saved['intent'])
        self.assertTrue(self.context(r, stage='action_fenced')['ok'])
        self.bridge.guard = DomainGuard(self.store)
        self.assertFalse(self.claim(r)['ok'])
        self.assertEqual(json.loads(self.store.get_setting(key))['intent'], saved['intent'])

    def test_crash_between_guard_and_intent_is_not_new_authority(self):
        r = self.begin()['rotation']
        self.assertTrue(self.context(r, stage='prepared')['ok'])
        key = 'chat_handover:'+ROLE
        before = self.store.get_setting(key)
        self.assertTrue(self.claim(r)['granted'])
        self.store.set_setting(key, before)  # simulate crash gap
        self.assertFalse(self.claim(r)['ok'])

    def test_idle_identity_role_snapshot_ack_dedup_and_restart(self):
        self.add('M-093')
        self.store.mark_dispatched('M-093')
        self.store.record_result('M-093','Do not upload the private result')
        r=self.begin()['rotation']
        self.assertEqual(self.begin()['rotation'],r)
        self.assertEqual(self.poll(OLD)['action'],'rotation_pending')
        self.assertEqual(self.desk.mapping()[ROLE],OLD)
        self.assertTrue(self.ap.enabled)
        self.assertEqual(r['project_url'],ROOT+'/project')
        with ThreadPoolExecutor(max_workers=2) as pool:
            responses=list(pool.map(self.claim,[r,r]))
        self.assertTrue(all(p['granted'] for p in responses))
        # Same server reservation is recoverable; actual one-shot click is
        # separately fenced by the bound extension background state.
        self.assertEqual(len({p['action_id'] for p in responses}),1)
        self.assertFalse(responses[0]['sent'])
        p=responses[0]
        self.assertIn('M-093',p['prompt'])
        self.assertIn('Implementator tehnic principal',p['prompt'])
        self.assertNotIn('private result',p['prompt'])
        self.assertNotIn('Review M-093',p['prompt'])
        self.assertFalse(self.complete(r,p)['ok'])
        self.assertTrue(self.observe(r,p)['sent'])
        for change in (dict(new_url=OLD),dict(new_url=NEW.replace('1'*32,'2'*32)),dict(new_url='https://chatgpt.com/c/new'),
                       dict(msg_id=''),dict(reply='ok'),dict(prompt='wrong'),dict(role='SECURITY'),dict(rotation_id='ROT-x')):
            self.assertFalse(self.complete(r,p,**change)['ok'])
            self.assertEqual(self.desk.mapping()[ROLE],OLD)
        self.assertTrue(self.complete(r,p)['ok'])
        self.assertTrue(self.complete(r,p)['deduplicated'])
        self.assertFalse(self.begin()['ok'])
        self.assertEqual(self.store.get('M-093')['state'],'RESULT_READY')
        self.assertIsNone(self.poll(OLD)['role'])
        self.assertEqual(self.poll(NEW)['role'],ROLE)
        self.assertEqual(sum(e['event']=='CHAT_ROTATED' for e in self.store.list_events()),1)
        other=Desk(self.root/'desk')
        self.addCleanup(other.close)
        self.assertEqual(other.mapping()[ROLE],NEW)
        self.assertEqual(other.db.execute('pragma quick_check').fetchone()[0],'ok')
        self.assertEqual(self.store.db.execute('pragma quick_check').fetchone()[0],'ok')

    def test_mapping_recovery_title_independent_and_pause(self):
        r=self.begin()['rotation']
        self.assertTrue(self.context(r,stage='prepared')['ok'])
        self.ap.enabled=False
        self.assertFalse(self.claim(r)['ok'])
        self.ap.enabled=True
        p=self.claim(r)
        self.assertTrue(p['granted'])
        self.assertTrue(self.observe(r,p)['sent'])
        self.assertFalse(self.context(r,NEW,'submitted',user_msg_id='U2',prompt=p['prompt'])['ok'])
        self.ap.enabled=False
        self.assertFalse(self.complete(r,p)['ok'])
        self.ap.enabled=True
        from unittest.mock import patch
        # Simulate crash after CAS, before final ledger bookkeeping.
        register=self.desk.register
        def interrupted(*args,**kwargs):
            register(*args,**kwargs)
            raise ValueError('fixture interrupted after CAS')
        with patch.object(self.desk,'register',side_effect=interrupted):
            self.assertFalse(self.complete(r,p)['ok'])
        self.assertEqual(self.desk.mapping()[ROLE],NEW)
        self.assertEqual(self.poll(NEW)['action'],'rotation_pending')
        self.assertTrue(self.complete(r,p)['ok'])
        self.assertFalse(self.complete(r,p,msg_id='wrong')['ok'])
        state=self.context(r,NEW)
        self.assertTrue(state['done'])
        self.assertEqual(state['rename_status'],'PENDING')
        self.assertTrue(self.context(r,NEW,'rename_attempt')['granted'])
        self.assertFalse(self.context(r,NEW,'rename_attempt')['granted'])
        self.assertTrue(self.context(r,NEW,'rename_pending')['ok'])
        self.assertEqual(self.poll(NEW)['role'],ROLE)
        self.assertFalse(self.context(r,NEW,'title_verified',title='SECURITY')['ok'])
        self.assertTrue(self.context(r,NEW,'title_verified',title=ROLE)['ok'])
        self.assertEqual(self.context(r,NEW)['rename_status'],'VERIFIED')
        saved=json.loads(self.store.get_setting('chat_handover:'+ROLE))
        self.assertEqual(saved['old_url'],OLD)
        self.assertEqual(saved['new_url'],NEW)
        self.assertEqual(sum(e['event']=='CHAT_ROTATED' for e in self.store.list_events()),1)

    def test_conflict_stop_off_and_unsupported_source(self):
        for change in (dict(role='CODEX_1'),dict(role='SECURITY'),dict(conversation_url=self.coord),
                       dict(conversation_url=OLD+'x'),dict(limit='RATE_LIMIT'),dict(bridge_version='0.9.22.2')):
            self.assertFalse(self.begin(**change)['ok'])
        self.ap.enabled=False
        self.assertFalse(self.begin()['ok'])
        self.ap.enabled=True
        r=self.begin()['rotation']
        self.ap.enabled=False
        self.assertFalse(self.claim(r)['ok'])
        self.ap.enabled=True
        p=self.claim(r)
        self.assertTrue(self.observe(r,p)['ok'])
        self.desk.register('SECURITY',NEW)
        self.assertFalse(self.complete(r,p)['ok'])
        self.desk.register(ROLE,ROOT+'/c/manual')
        self.assertFalse(self.complete(r,p,new_url=ROOT+'/c/new2')['ok'])
        self.assertEqual(self.desk.mapping()[ROLE],ROOT+'/c/manual')

    def test_unattempted_job_moves_once_and_other_roles_continue(self):
        self.add('M-1')
        self.add('M-2','SECURITY')
        self.desk.register('SECURITY',ROOT+'/c/security')
        sent=self.poll(OLD,protocol='0912')
        r=self.begin()['rotation']
        self.assertEqual(self.poll(ROOT+'/c/security',protocol='0912')['mission_id'],'M-2')
        oldpermit=self.post('/api/autopilot/send_intent',dict(delivery_id=sent['attempt_id'],mission_id='M-1',conversation_url=OLD))
        self.assertFalse(oldpermit['ok'])
        p=self.claim(r)
        self.assertTrue(self.observe(r,p)['ok'])
        self.assertTrue(self.complete(r,p)['ok'])
        claimed=self.poll(NEW,protocol='0912',recover_active=1)
        self.assertEqual(claimed['attempt_id'],sent['attempt_id'])
        self.assertFalse(claimed['recovery_only'])
        self.assertEqual(self.store.get('M-1')['attempts'],1)
        permit=self.post('/api/autopilot/send_intent',dict(delivery_id=sent['attempt_id'],mission_id='M-1',conversation_url=NEW))
        self.assertTrue(permit['granted'])

    def test_uncertain_job_never_replays(self):
        self.add('M-1')
        sent=self.poll(OLD,protocol='0912')
        self.store.claim_send_intent(sent['attempt_id'],OLD)
        r=self.begin()['rotation']
        p=self.claim(r)
        self.assertTrue(self.observe(r,p)['ok'])
        self.assertTrue(self.complete(r,p)['ok'])
        self.assertEqual(self.store.get('M-1')['state'],'UNCERTAIN')
        self.assertEqual(self.poll(NEW,protocol='0912',recover_active=1)['action'],'idle')
        self.assertEqual(self.store.get('M-1')['attempts'],1)

    def test_coordinator_limit_does_not_transfer_an_old_report_or_accept_its_identity_as_an_order(self):
        self.desk.register('COORDONATOR',ROOT+'/c/coord')
        self.add('M-1')
        self.store.mark_dispatched('M-1')
        self.store.record_result('M-1','result')
        self.ap.step_once()
        rid=self.ap.pending_report['id']
        self.store.claim_send_intent(rid,ROOT+'/c/coord')
        r=self.begin(role='COORDONATOR',conversation_url=ROOT+'/c/coord')['rotation']
        self.assertIsNone(self.ap.pending_report)
        p=self.claim(r)
        self.assertTrue(self.observe(r,p)['ok'])
        self.assertTrue(self.complete(r,p)['ok'])
        self.assertEqual(self.poll(NEW)['action'],'watch_coordinator')
        self.assertTrue(self.store.get_setting('deferred_report:'+rid))
        self.assertFalse(self.store.get_setting('report_reply:'+rid))
        self.assertEqual(self.store.get('M-1')['state'],'RESULT_READY')
        self.assertTrue(self.ap.enabled)
