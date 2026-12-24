"""NZ-108 isolated ledger, real authority/adapters, mock socket and HTTP handler only."""
import ast
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager, closing
from copy import deepcopy
from email.message import Message
from io import BytesIO
import importlib.util
import json
from pathlib import Path
import tempfile
import time
from types import ModuleType, SimpleNamespace
import sys
import unittest
from unittest.mock import Mock, patch
from urllib.parse import urlsplit
from urllib.request import Request

import security_control as sc
import security_state
import execution_authority as auth
import secure_http as net
import storage_paths
from identity import USER_AGENT

ROOT=Path(__file__).resolve().parents[1]
MID="a"*12
AUTO="b"*32
QUERY="energie eoliană + măsurări"
HEADERS={"User-Agent":f"{USER_AGENT} (local research)"}

class DisclosureTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.path=Path(self.temp.name)/"studio.sqlite"
        self.now=time.time()
        with closing(security_state.connect(self.path)) as db:
            db.execute("BEGIN IMMEDIATE")
            sc.SecurityControl.in_transaction(db,install=True,clock=lambda:self.now)
            db.commit()
        self.ledger=sc.SecurityControl(self.path,anchored=True,clock=lambda:self.now)
        for mission in (MID,AUTO):
            self.ledger.register_grant(sc.MissionGrant(mission,frozenset({"research","calculate","data"}),
              frozenset({"crossref","nasa_power"}),30,0,0,120,self.now+1000,
              frozenset({"PUBLIC","LOCAL"})))
        self.ledger.acquire_activity(MID,"classic")
        # patch lifetimes are per method (no actual host storage or network).
        p=patch.object(auth,"control",return_value=self.ledger);p.start();self.addCleanup(p.stop)
        p=patch.object(auth,"is_stopped",return_value=False);p.start();self.addCleanup(p.stop)
        # Recheck now opens the real lineage reader in addition to the ledger
        # object. Both must identify this exact private, anchored studio.sqlite.
        p=patch.object(storage_paths,"workspace_data",return_value=self.path.parent)
        p.start();self.addCleanup(p.stop)
        self.assertIs(auth.storage_paths,storage_paths)
        self.assertEqual(auth.storage_paths.workspace_data()/"studio.sqlite",self.path)
        with security_state.read_transaction(self.path) as db:
            self.assertTrue(db._checked and db._before)
            self.assertEqual(db.host_path,self.path)
        self.guard=ModuleType("export_guard")
        self.guard.permitted=Mock(return_value=True)
        self.guard.checked_text=lambda x:x
        self.guard.diagnostic=str
        self.guard.register_secret=lambda x:None
        self.safe=ModuleType("safe_artifacts")
        self.safe.write_text=Mock()
        names=("engine","autonomous_engine","engineering_execution","intelligence_lab",
               "external_providers","capacity","tool_ecosystem","specialist_tools","semantic_memory","data_engine",
               "autonomous_tools","evidence_integrity","experience_errors","experience_journal")
        modules={n:ModuleType(n) for n in names}
        modules["export_guard"]=self.guard
        modules["safe_artifacts"]=self.safe
        modules["autonomous_tools"].CAPABILITIES=("research",)
        modules["evidence_integrity"].evidence_dependencies=Mock()
        modules["evidence_integrity"].export_evidence=Mock()
        p=patch.dict(sys.modules,modules);p.start();self.addCleanup(p.stop)
        self.engine=modules["engine"]
        self.engine.conn=self.conn
        # H04-10 calls the original legacy authority entry. Load the exact
        # production lineage functions, not a favorable stub or real provider.
        path=ROOT/"engine.py"
        tree=ast.parse(path.read_bytes(),filename=str(path))
        names={"_revision_edge","_revision_plan"}
        functions=[n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name in names]
        self.assertEqual({n.name for n in functions},names)
        self.engine.SecurityDenied=sc.SecurityDenied
        exec(compile(ast.Module(body=functions,type_ignores=[]),str(path),"exec"),self.engine.__dict__)
        # Negative control: the same real function rejects an orphan rather
        # than returning None for every input. The DB/anchor are real.
        with security_state.read_transaction(self.path) as db:
            ledger=sc.SecurityControl.in_transaction(db)
            with self.assertRaisesRegex(sc.SecurityDenied,"^classic_revision_orphan$"):
                self.engine._revision_edge(ledger,{"id":MID,"revision_id":"fixture orphan"})
        self.opener=Mock()
        p=patch.object(net,"_build_opener",return_value=self.opener);p.start();self.addCleanup(p.stop)
        for target in ('socket.create_connection','socket.getaddrinfo'):
            p=patch(target,side_effect=AssertionError('real networking forbidden'))
            mock=p.start();self.addCleanup(p.stop);self.addCleanup(mock.assert_not_called)
        self.sock=Mock()
        self.sock.gettimeout.return_value=1
        self.opener.open.side_effect=self.fake_open

    @contextmanager
    def conn(self):
        with closing(security_state.connect(self.path)) as db:
            with db:yield db

    def load(self,name):
        spec=importlib.util.spec_from_file_location(name,ROOT/(name+".py"))
        mod=importlib.util.module_from_spec(spec);sys.modules[name]=mod
        spec.loader.exec_module(mod)
        return mod

    def fake_open(self,request,timeout):
        # Serialize with actual HTTPConnection.request but no connect/DNS/TLS.
        url=urlsplit(request.full_url)
        c=net._HTTPS(url.hostname)
        c.sock=self.sock;c._metadata=False
        c.request("GET",url.path+"?"+url.query,headers={**dict(request.header_items()),"Connection":"close"})
        raw=BytesIO(b'{"message":{"items":[{"title":["fixture"],"DOI":"synthetic"}]}}')
        return SimpleNamespace(read1=raw.read,close=lambda:None)

    def req(self,mission=MID,query=QUERY,classification="LOCAL",nested=False,seconds=10):
        args={"kind":"research","args":{"query":query},"evidence":[]} if nested else {"query":query}
        return sc.ExecutionRequest.create(mission,"research",args,destination="crossref",data_class=classification,seconds=seconds)

    def count(self):
        with closing(security_state.connect(self.path)) as db:
            return db.execute("SELECT COUNT(*) FROM executions").fetchone()[0]

    def approve(self,mission=MID,query=QUERY):
        return auth.approve_crossref(mission,query)

    def admitted(self,req=None):
        req=req or self.req()
        lease=self.ledger.reserve(req);self.ledger.dispatch(lease,req)
        return lease,auth.scope(req.mission_id,lease.execution_id,"research","crossref",req.seconds,args=json.loads(req.arguments))

    def test_nz112_r01_c1_controls_and_exact_legitimate_unicode(self):
        for codepoint in (0x80, 0x85, 0x9f):
            query="legitimate"+chr(codepoint)+"query"
            with self.subTest(codepoint=codepoint):
                with self.assertRaises(sc.SecurityDenied):
                    sc.crossref_wire(query)
                with self.assertRaises(sc.SecurityDenied):
                    self.approve(query=query)
        from urllib.parse import parse_qs
        from hashlib import sha256
        query="energie eoliană + Ελληνικά 漢字"
        url,line,qhash,whash=sc.crossref_wire(query)
        self.assertEqual(parse_qs(urlsplit(url).query)["query.bibliographic"],[query])
        self.assertEqual(qhash,sha256(query.encode("utf-8")).hexdigest())
        self.assertEqual(whash,sha256(line).hexdigest())
        receipt=self.approve(query=query)
        self.assertEqual((receipt["query_sha256"],receipt["wire_sha256"]),(qhash,whash))
        self.assertEqual(self.count(),0)
        self.opener.open.assert_not_called();self.sock.sendall.assert_not_called()

    def test_h04_01_route_and_public_network_alone_zero_reservations(self):
        with self.assertRaises(sc.SecurityDenied):self.ledger.reserve(self.req())
        self.assertEqual(self.count(),0)
        self.opener.open.assert_not_called();self.sock.sendall.assert_not_called()

    def test_h04_02_public_agent_cannot_authorize(self):
        req=self.req(classification="PUBLIC",nested=True)
        self.assertEqual(self.ledger.authorize(req).verdict,"DENY")
        with self.assertRaises(sc.SecurityDenied):self.ledger.reserve(req)
        self.assertEqual(self.count(),0)

    def test_h04_03_local_general_and_agent_receipt_denied(self):
        req=sc.ExecutionRequest.create(MID,"research",{"query":QUERY,"confirmed":True,"approval_id":"fake"},
              destination="crossref",data_class="LOCAL")
        with self.assertRaises(sc.SecurityDenied):self.ledger.reserve(req)
        self.assertEqual(self.count(),0)

    def test_h04_04_cross_mission_and_query_mismatch(self):
        self.approve()
        for req in (self.req(AUTO),self.req(query=QUERY+"!")):
            with self.assertRaises(sc.SecurityDenied):self.ledger.reserve(req)
        self.assertEqual(self.count(),0)

    def test_h04_05_sink_url_and_actual_wire_mismatch(self):
        self.approve()
        lease,scope=self.admitted()
        with scope:
            with self.assertRaises(sc.SecurityDenied):auth.tool_sink("research","crossref",{"query":QUERY+"!"})
            auth.tool_sink("research","crossref",{"query":QUERY})
            url,line,_,_=sc.crossref_wire(QUERY)
            with self.assertRaises(sc.SecurityDenied):net.urlopen(Request(url+"&extra=1",headers=HEADERS))
            with self.assertRaises(sc.SecurityDenied):net.urlopen(Request(url,data=b"extra",headers=HEADERS,method="GET"))
            conn=net._HTTPS("api.crossref.org");conn.sock=self.sock;conn._metadata=False
            with self.assertRaises(sc.SecurityDenied):conn.send(line.replace(b"GET",b"POST",1)+b"\r\n")
        self.opener.open.assert_not_called();self.sock.sendall.assert_not_called()

    def test_h04_06_expiry_after_sink_before_transport(self):
        approval=self.approve()
        self.now=approval["deadline"]-2
        lease,scope=self.admitted()
        with scope:
            auth.tool_sink("research","crossref",{"query":QUERY})
            self.now=approval["deadline"]
            with self.assertRaises(sc.SecurityDenied):
                net.urlopen(Request(sc.crossref_wire(QUERY)[0],headers=HEADERS))
        self.opener.open.assert_not_called();self.sock.sendall.assert_not_called()

    def test_h04_07_revocation_after_admission_before_send(self):
        self.approve()
        lease,scope=self.admitted()
        with scope:
            auth.tool_sink("research","crossref",{"query":QUERY})
            request=Request(sc.crossref_wire(QUERY)[0],headers=HEADERS)
            net._admit(request)
            self.ledger.revoke_mission(MID)
            with self.assertRaises(sc.SecurityDenied):self.fake_open(request,1)
        self.sock.sendall.assert_not_called()

    def test_h04_08_single_reservation_race_and_no_reapproval(self):
        self.approve()
        def reserve(_):
            try:return self.ledger.reserve(self.req()).execution_id
            except sc.SecurityDenied:return None
        with ThreadPoolExecutor(max_workers=2) as pool:
            got=list(pool.map(reserve,range(2)))
        self.assertEqual(sum(x is not None for x in got),1)
        self.assertEqual(self.count(),1)
        with self.assertRaises(sc.SecurityDenied):self.approve()
        with self.assertRaises(sc.SecurityDenied):self.ledger.reserve(self.req())

    def test_h04_09_exact_one_http_get_and_transport_replay(self):
        receipt=self.approve()
        lease,scope=self.admitted()
        research=self.load("research_tools")
        with scope:
            self.assertIn("fixture",research.literature(QUERY,Path(self.temp.name)))
            with self.assertRaises(sc.SecurityDenied):net.urlopen(Request(receipt["url"],headers=HEADERS))
        self.opener.open.assert_called_once();self.sock.sendall.assert_called_once()
        data=self.sock.sendall.call_args.args[0]
        self.assertTrue(data.startswith(sc.crossref_wire(QUERY)[1]))
        self.assertEqual(receipt["wire_sha256"],sc.crossref_wire(QUERY)[3])
        with closing(security_state.connect(self.path)) as db:
            row=json.loads(db.execute("SELECT crossref_approvals FROM grants WHERE mission=?",(MID,)).fetchone()[0])[0]
            self.assertIs(row["consumed"],True)
            self.assertEqual(row["execution_id"],lease.execution_id)

    def test_h04_10_classic_and_autonomous_admit_and_other_route(self):
        self.approve()
        with self.conn() as db:
            db.execute("CREATE TABLE missions(id TEXT PRIMARY KEY,payload TEXT NOT NULL)")
            db.execute("INSERT INTO missions VALUES(?,?)",(MID,json.dumps(
                {"id":MID,"status":"running","security_granted":True,"security_deadline":self.now+1000})))
        research=self.load("research_tools")
        result=auth.classic_call(MID,"research",{"query":QUERY},
            lambda:research.literature(QUERY,Path(self.temp.name)),route="crossref")
        self.assertIn("fixture",result)
        self.ledger.release_activity(MID);self.ledger.acquire_activity(AUTO,"autonomous")
        auto=self.load("autonomous_engine")
        # Same action projection and fingerprint as the actual H07 fixture.
        from hashlib import sha256
        action={"kind":"research","args":{"query":"second exact"},"evidence":[],"route":None,"reason":"fixture"}
        action["fingerprint"]=sha256(auto.dump({k:action[k] for k in ("kind","args","evidence")}).encode()).hexdigest()
        auto.db=self.conn
        m={"schema":1,"id":AUTO,"status":"running","pause_requested":False,"security_granted":True,
           "deadline":self.now+1000,"inflight":{"phase":"action","id":"c"*32,
           "action":{k:action[k] for k in ("kind","route","evidence","fingerprint")},
           "security_action_binding":auto._action_binding(action)}}
        with self.conn() as db:
            db.execute("CREATE TABLE agent_missions(id TEXT PRIMARY KEY,payload TEXT NOT NULL)")
            db.execute("INSERT INTO agent_missions VALUES(?,?)",(AUTO,json.dumps(m)))
        with self.assertRaises(sc.SecurityDenied):auto.admit_action(AUTO,action)
        self.approve(AUTO,"second exact")
        m=auto.admit_action(AUTO,action)
        f=m["inflight"]
        with auth.scope(AUTO,f["security_execution"],"research","crossref",f["security_seconds"],args=action):
            self.assertIn("fixture",research.literature("second exact",Path(self.temp.name)))
        self.assertEqual(self.sock.sendall.call_count,2)
        req=sc.ExecutionRequest.create(AUTO,"data",{"test":"other"},destination="nasa_power",data_class="LOCAL")
        other=self.ledger.reserve(req);self.ledger.dispatch(other,req)

    def test_h04_11_authenticated_endpoint_exact_text_and_ui(self):
        # App import with no real provider or credential modules.
        app=self.load("app")
        # Reuse the pairing fixture values; actual issue/consume and token check.
        from test_operator_pairing import CODE,SESSION
        with patch.object(app.secrets,"token_urlsafe",side_effect=[CODE,SESSION]):
            self.assertEqual(app._issue_pair(),CODE)
            self.assertEqual(app._consume_pair(CODE,app.time.monotonic()+1),SESSION)
        def post(body,token):
            raw=json.dumps(body).encode()
            handler=app.Handler.__new__(app.Handler)
            handler.command="POST";handler.path="/api/security/crossref-approve"
            handler.requestline="POST /api/security/crossref-approve HTTP/1.1"
            handler.headers=Message()
            handler.headers["Host"]=f"127.0.0.1:{app.PORT}"
            handler.headers["X-Studio-Token"]=token
            handler.headers["Content-Type"]="application/json"
            handler.headers["Content-Length"]=str(len(raw))
            handler.rfile=BytesIO(raw);handler.respond=Mock()
            handler.do_POST();return handler.respond.call_args.args
        body={"mission":MID,"query":QUERY}
        self.assertEqual(post(body,"invalid")[0],403)
        self.assertEqual(post(dict(body,confirmed=True),SESSION)[0],400)
        self.assertEqual(post(dict(body,query="x"*501),SESSION)[0],400)
        status,receipt=post(body,SESSION)
        self.assertEqual(status,201)
        self.assertEqual((receipt["mission"],receipt["query"],receipt["destination"]),(MID,QUERY,"crossref"))
        self.assertEqual(self.count(),0)
        self.opener.open.assert_not_called()
        html=(ROOT/"static/index.html").read_text(encoding="utf-8")
        js=(ROOT/"static/ui.js").read_text(encoding="utf-8")
        self.assertIn("Interogare exactă către Crossref",html)
        self.assertIn("window.confirm('Misiune: '+mission",js)
        self.assertIn("api('/api/security/crossref-approve',{mission,query})",js)

    def test_legacy_grant_schema_upgrade_is_anchored_and_fail_closed(self):
        directory=Path(self.temp.name)/"legacy";directory.mkdir()
        path=directory/"studio.sqlite"
        old=sc._SCHEMA.replace(",\n    crossref_approvals TEXT NOT NULL DEFAULT '[]'","")
        self.assertNotEqual(old,sc._SCHEMA)
        with closing(security_state.connect(path)) as db:
            db.execute("BEGIN IMMEDIATE")
            for stmt in old.split(";"):
                if stmt.strip():db.execute(stmt)
            db.execute("INSERT INTO control VALUES(1,?,0)",(sc.POLICY.identity,))
            db.commit()
        ledger=sc.SecurityControl(path,clock=lambda:self.now,anchored=True)
        ledger.register_grant(sc.MissionGrant(MID,frozenset({"research"}),frozenset({"crossref"}),
            10,0,0,120,self.now+1000,frozenset({"LOCAL"})))
        with self.assertRaises(sc.SecurityDenied):ledger.reserve(self.req())
        ledger.approve_crossref(MID,QUERY)
        reopened=sc.SecurityControl(path,clock=lambda:self.now,anchored=True)
        lease=reopened.reserve(self.req())
        self.assertTrue(lease.execution_id)
        with self.assertRaises(sc.SecurityDenied):reopened.reserve(self.req())
