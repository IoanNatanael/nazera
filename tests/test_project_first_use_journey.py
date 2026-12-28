"""One real socketless protected fixture first-use journey, not a live launch.

The existing registration fixture supplies the sole bounded pin, fixed finite
verifier, independently observed approval and latched STOP. All operations
after trusted peer setup cross actual Handler and existing endpoint adapters.
"""
from contextlib import ExitStack
import json
import unittest
from unittest.mock import patch

import test_project_fixture_register_http as registration
from test_project_metadata_bounds import oracle
from project_scope import Store
from project_native_transaction_owner import ProtectedFixtureStore
import project_read_only_http as read_http
import project_fixture_register_http as register
import project_fixture_create_conversation_http as create
import project_fixture_append_note_http as append
import project_fixture_draft_http as draft
import security_state as host
import execution_authority as authority

BASE="/api/projects"
PROJECT="Same name"  # existing peer has the same display name, different root
FIRST="Plan atelier"
SECOND="Jurnal calcul"
DRAFT_A="Schiță locală: verifică ipotezele."
NOTE="Notă locală: am verificat ipotezele."
DRAFT_B="Schiță separată: verifică unitățile."
PEER_NOTE="Notă sintetică independentă."
PEER_DRAFT="Draft sintetic independent."


def path(p,c=None):
    value=BASE+"/"+p+"/conversations"
    return value if c is None else value+"/"+c


def summary(p,c,name,revision):
    return {"id":c,"project_id":p,"name":name,"revision":revision}


class FirstUseJourney(unittest.TestCase):
    wire=registration.RegistrationTests.wire
    response=registration.RegistrationTests.response
    get=registration.RegistrationTests.get
    snapshot=registration.RegistrationTests.snapshot
    bind=registration.RegistrationTests.bind

    def setUp(self):
        registration.RegistrationTests.setUp(self)
        self.bind()
        # Pre-existing peer setup is trusted fixture preparation only.
        peers=self.f.rows()[1]
        self.peer=next(row[0] for row in peers if row[3]=="alpha")
        self.peer_chat=self.store.create_conversation(self.peer,FIRST).id
        self.store.append_message(self.peer,self.peer_chat,0,PEER_NOTE)
        self.store.save_draft(self.peer,self.peer_chat,1,PEER_DRAFT)
        self.expected=[list(rows) for rows in self.f.rows()]
        self.initial_pair=self.f.pair()
        self.previous_pair=self.initial_pair
        self.checkpoint("peer fixture",False)

    def wire_post(self,target,value):
        body=json.dumps(value,ensure_ascii=False,allow_nan=False).encode("utf-8")
        headers=b"Content-Type: application/json\r\nContent-Length: "+str(len(body)).encode()+b"\r\n"
        status,_,raw=self.response(target,method=b"POST",body=body,extra=headers)
        return status,json.loads(raw)

    def expect(self,label,actual,status,body=None):
        self.assertEqual(actual[0],status,label)
        if body is not None:self.assertEqual(actual[1],body,label)
        print("HTTP",label,status,flush=True)
        return actual[1]

    def checkpoint(self,label,changed):
        # Independent exact ordered SQL rows and independent canonical framing
        # oracle from NZ411, within actual protected anchor-validated read.
        snap=self.snapshot()
        expected=tuple(tuple(sorted(rows)) for rows in self.expected)
        self.assertEqual(tuple(tuple(sorted(rows)) for rows in snap[2]),expected,label)
        self.assertEqual(snap[1].ledger_sha256,self.initial_pair.ledger_sha256,label)
        self.assertEqual(host._decode_anchor(snap[0]),snap[1],label)
        with host.read_transaction(self.f.path,fixture=self.f.pin,reference=snap[1],
                                   require_reference=True) as db:
            observed=oracle(db)
            self.assertEqual(db._before,snap[1],label)
            self.assertEqual(observed[-1],snap[1].metadata_sha256,label)
            self.assertEqual(observed[2],tuple(len(rows) for rows in self.expected[1:]),label)
        self.assertEqual(self.f.marker.read_bytes(),snap[0],label)
        if changed:self.assertNotEqual(snap[1].metadata_sha256,self.previous_pair.metadata_sha256,label)
        else:self.assertEqual(snap[1],self.previous_pair,label)
        self.previous_pair=snap[1]
        print("STATE",label,"counts",observed[2],"ledger",snap[1].ledger_sha256,
              "metadata",snap[1].metadata_sha256,"anchor_parity",True,flush=True)
        return snap

    def new_chat(self,p,name,label):
        data=self.expect(label,self.wire_post(path(p),{"name":name}),201)
        row=data["conversation"];cid=row["id"]
        self.assertRegex(cid,r"^[a-f0-9]{32}$")
        self.assertEqual(data,{"conversation":summary(p,cid,name,0)})
        self.assertFalse(any(x[0]==cid for x in self.expected[2]))
        self.expected[2].append((cid,p,name,name.casefold(),0,""))
        self.checkpoint(label,True)
        return cid

    def update_expected(self,c,revision,text):
        index=next(i for i,row in enumerate(self.expected[2]) if row[0]==c)
        self.expected[2][index]=(*self.expected[2][index][:4],revision,text)

    def draft_read(self,p,c,name,revision,text,label):
        self.expect(label,self.get(path(p,c)+"/draft"),200,
                    {"conversation":summary(p,c,name,revision),"draft":text})

    def history(self,p,c,name,revision,messages,label):
        self.expect(label,self.get(path(p,c)),200,
                    {"conversation":summary(p,c,name,revision),"messages":messages})

    def save(self,p,c,revision,text,label):
        self.expect(label,self.wire_post(path(p,c)+"/draft",{"expected_revision":revision,"text":text}),
                    200,{"conversation":{"id":c,"project_id":p,"revision":revision+1}})
        self.update_expected(c,revision+1,text)
        self.checkpoint(label,True)

    def test_first_use_and_resume(self):
        assert self.f.pin._stop_latch is authority._STOP
        self.assertFalse(authority._STOP.is_set())
        self.assertEqual(self.f.pin.mode,2)
        reads=self.root_reads
        self.expect("registration slot",self.get(register.SLOT_PATH),200,
                    {"slots":[{"slot":registration.SLOT,"label":register.LABEL}]})
        self.assertEqual(self.root_reads,reads)
        slot_before=self.checkpoint("slot read only",False)
        created=self.expect("register project",self.wire_post(BASE,{"name":PROJECT,"slot":registration.SLOT}),200)
        p=created["project"]["id"]
        self.assertRegex(p,r"^[a-f0-9]{32}$")
        self.assertNotEqual(p,self.peer)
        self.assertEqual(created,{"project":{"id":p,"name":PROJECT,"root_status":"VERIFIED"}})
        proof=self.r.proof
        self.expected[1].append((p,PROJECT,proof.canonical_path,proof.canonical_key,proof.object_identity))
        self.checkpoint("registered new root",True)
        inventory=self.expect("inventory",self.get(BASE),200)
        self.assertEqual(set(inventory),{"projects"})
        self.assertEqual({x["id"] for x in inventory["projects"] if x["name"]==PROJECT},{p,self.peer})
        self.expect("exact new project detail",self.get(BASE+"/"+p),200,created)
        self.expect("new project empty",self.get(path(p)),200,{"conversations":[]})
        self.assertEqual(self.checkpoint("empty readback",False)[2][2:],slot_before[2][2:])
        # Independent bindings, same actual protected read binding. None
        # creates a grant or authorizes another root.
        self.server._project_create_conversation_fixture=create._bind_fixture(self.read)
        self.server._project_append_note_fixture=append._bind_fixture(self.read)
        self.server._project_draft_fixture=draft._bind_fixture(self.read)
        c1=self.new_chat(p,FIRST,"create first conversation")
        c2=self.new_chat(p,SECOND,"create second conversation")
        self.assertNotEqual(c1,c2)
        self.expect("two exact conversations",self.get(path(p)),200,
                    {"conversations":sorted([summary(p,c1,FIRST,0),summary(p,c2,SECOND,0)],key=lambda x:x["id"])})
        self.save(p,c1,0,DRAFT_A,"save first draft rev1")
        self.draft_read(p,c1,FIRST,1,DRAFT_A,"read first draft rev1")
        self.history(p,c1,FIRST,1,[],"first history omits draft")
        self.expect("append local note rev2",self.wire_post(path(p,c1)+"/messages",
                    {"expected_revision":1,"text":NOTE}),201,
                    {"conversation":summary(p,c1,FIRST,2),"message":{"seq":1}})
        self.update_expected(c1,2,"")
        self.expected[3].append((p,c1,1,NOTE))
        self.checkpoint("note and cleared draft",True)
        self.draft_read(p,c1,FIRST,2,"","first draft cleared")
        self.history(p,c1,FIRST,2,[{"seq":1,"text":NOTE}],"first note exact")
        self.draft_read(p,c2,SECOND,0,"","second draft initially empty")
        self.history(p,c2,SECOND,0,[],"second history initially empty")
        self.save(p,c2,0,DRAFT_B,"save separate second draft rev1")
        self.draft_read(p,c2,SECOND,1,DRAFT_B,"read second draft rev1")
        self.history(p,c2,SECOND,1,[],"second draft not history")

        # Call-through spies only: original behavior intact, no substituted
        # outcomes. Foreign pairs must fail before scope, draft or history.
        before=self.checkpoint("before negative accesses",False)
        reads=self.root_reads
        with ExitStack() as stack:
            spies=[stack.enter_context(patch.object(Store,k,autospec=True,side_effect=getattr(Store,k)))
                   for k in ("_scope","_view","_messages")]
            for pp,cc in ((p,self.peer_chat),(self.peer,c1)):
                for suffix in ("","/draft"):
                    self.expect("foreign selected GET"+suffix,self.get(path(pp,cc)+suffix),404,{"error":"NOT_FOUND"})
                for suffix in ("/draft","/messages"):
                    self.expect("foreign CAS"+suffix,self.wire_post(path(pp,cc)+suffix,
                                {"expected_revision":0,"text":"foreign attempt"}),404,{"error":"NOT_FOUND"})
            for spy in spies:spy.assert_not_called()
        self.assertEqual(self.root_reads,reads)
        self.assertEqual(self.checkpoint("foreign parity",False),before)
        with patch.object(Store,"_view",autospec=True,side_effect=Store._view) as view:
            for suffix in ("/draft","/messages"):
                self.expect("stale CAS"+suffix,self.wire_post(path(p,c1)+suffix,
                            {"expected_revision":1,"text":"stale attempt"}),409,{"error":"CONFLICT"})
            view.assert_not_called()
        self.assertEqual(self.checkpoint("stale CAS parity",False),before)
        self.expect("spent slot empty",self.get(register.SLOT_PATH),200,{"slots":[]})
        self.expect("spent registration denied",self.wire_post(BASE,{"name":PROJECT,"slot":registration.SLOT}),
                    409,{"error":"CONFLICT"})
        self.assertEqual(self.checkpoint("spent slot parity",False),before)
        spent=self.owner._spent
        self.assertIsNotNone(spent)
        self.history(self.peer,self.peer_chat,FIRST,2,[{"seq":1,"text":PEER_NOTE}],"peer history unchanged")
        self.draft_read(self.peer,self.peer_chat,FIRST,2,PEER_DRAFT,"peer draft unchanged")

        # Retire old registration and mutation bindings, not the protected pin.
        # The original owner/claim is never recreated or reset.
        for attr in ("_project_register_fixture","_project_create_conversation_fixture","_project_append_note_fixture",
                     "_project_draft_fixture","_project_read_only_fixture"):
            delattr(self.server,attr)
        old=self.store
        fresh=ProtectedFixtureStore(self.f.pin,old._verifier,old._exclusions)
        self.assertIsNot(fresh,old)
        self.assertIs(fresh._lease.integrity,old._lease.integrity)
        self.assertIs(fresh._verifier,old._verifier)
        self.assertIs(fresh._exclusions,old._exclusions)
        new_read=read_http._bind_fixture(fresh)
        self.assertIsNot(new_read,self.read)
        self.server._project_read_only_fixture=new_read
        self.server._project_draft_fixture=draft._bind_fixture(new_read)
        self.expect("reopened project detail",self.get(BASE+"/"+p),200,created)
        self.expect("reopened conversation list",self.get(path(p)),200,
                    {"conversations":sorted([summary(p,c1,FIRST,2),summary(p,c2,SECOND,1)],key=lambda x:x["id"])})
        self.history(p,c1,FIRST,2,[{"seq":1,"text":NOTE}],"reopened first history rev2")
        self.draft_read(p,c1,FIRST,2,"","reopened first draft empty")
        self.history(p,c2,SECOND,1,[],"reopened second history empty")
        self.draft_read(p,c2,SECOND,1,DRAFT_B,"reopened second draft rev1")
        self.history(self.peer,self.peer_chat,FIRST,2,[{"seq":1,"text":PEER_NOTE}],"reopened peer history")
        self.draft_read(self.peer,self.peer_chat,FIRST,2,PEER_DRAFT,"reopened peer draft")
        self.expect("retired registration unavailable",self.get(register.SLOT_PATH),403,{"error":"HOLD_DENIED"})
        self.assertIs(self.owner._spent,spent)
        self.assertEqual(self.checkpoint("fresh Store reopen parity",False),before)

        # Real original fixture STOP latch, not a new switch or a native claim.
        # The fresh independently bound draft endpoint has actual current CAS
        # authority until STOP; verify no Store writer is invoked afterward.
        self.assertIs(authority._STOP,self.f.latch)
        self.f.latch.set()
        with patch.object(Store,"save_draft",autospec=True,side_effect=Store.save_draft) as writer:
            self.expect("STOP draft write denied",self.wire_post(path(p,c2)+"/draft",
                        {"expected_revision":1,"text":"must not persist"}),503,{"error":"HOLD_DENIED"})
            writer.assert_not_called()
        self.assertTrue(authority._STOP.is_set())
        self.assertTrue(self.f.pin.metadata_stop_observed())
        self.assertEqual(self.checkpoint("STOP final parity",False),before)
        print("JOURNEY VERIFIED C1 revision=2 messages=1 draft=empty; C2 revision=1 messages=0 draft=exact; peer unchanged; STOP latched; no restart",flush=True)


if __name__=="__main__":
    unittest.main()
