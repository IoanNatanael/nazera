"""Fresh actual R1 bootstrap tests. No positive patch or service stub."""
import hashlib
import json
import os
from pathlib import Path
import sys
import time
import unittest

import project_file_import_rehearsal_fixture as fixture


def plan(case):
    # Trusted isolated external runner supplies exact, independently staged
    # source inventory. It is not created by a request or by the product.
    raw=Path(os.environ["TMPDIR"]).parent.joinpath("source-manifest").read_bytes()
    rows=tuple((name,mode,digest) for digest,mode,name in
               (line.split(" ",2) for line in raw.decode("ascii").splitlines()))
    return fixture.RehearsalPlan(fixture._BASE,fixture._PARENT,fixture._TREE,
              rows,hashlib.sha256(raw).hexdigest(),case,fixture.ident(),os.getpid(),
              time.monotonic()+240.)


class BootstrapTests(unittest.TestCase):
    def actual(self,case):
        p=plan(case)
        o=fixture.bootstrap(p)
        import app
        import storage_paths as paths
        import export_guard as export
        import project_memory_scope as pm
        import execution_authority as authority
        import security_state as host
        self.assertTrue(o.current())
        self.assertIs(paths.session_paths(),paths._session_paths)
        self.assertEqual(paths.workspace_data(),o.workspace)
        self.assertEqual(paths.user_data_root(),o.profile)
        self.assertIs(o.pin._stop_latch,authority._STOP)
        self.assertFalse(authority._STOP.is_set())
        self.assertEqual(o.pin.mode,2)
        self.assertEqual(o.source.read_bytes(),o.raw)
        self.assertFalse(o.dest.exists())
        self.assertTrue(pm._boundary_bound(o.boundary))
        self.assertTrue(export.permitted(b"public synthetic"))
        self.assertFalse(export.permitted(b"SYNTHETIC_KNOWN_SECRET"))
        self.assertEqual(fixture._FORBIDDEN.intersection(sys.modules),{"app"})
        with host.read_transaction(o.path,fixture=o.pin) as db:
            self.assertEqual(db._before,o.pair)
            for table in ("missions","grants","executions","execution_activity"):
                self.assertEqual(db.execute("SELECT COUNT(*) FROM "+table).fetchone(),(0,))
        self.assertTrue(o.current())
        with self.assertRaises(RuntimeError):app.render_index()
        with self.assertRaises(RuntimeError):app.LocalServer(("127.0.0.1",8773),app.Handler)
        with self.assertRaises(PermissionError):fixture.bootstrap(p)
        print("BOOTSTRAP",case,"mode2","source_bytes",len(o.raw),
              "ledger",o.pair.ledger_sha256,"metadata",o.pair.metadata_sha256,
              "profile_workspace_distinct",o.profile!=o.workspace,"no_grants",True)
    def test_01_alpha_real_bootstrap(self): self.actual("A")
    def test_02_beta_real_bootstrap(self): self.actual("B")
    def test_03_bad_source_fails_closed(self):
        from dataclasses import replace
        p=replace(plan("A"),manifest_sha256="0"*64)
        with self.assertRaises(PermissionError):fixture.bootstrap(p)
        self.assertIsNone(fixture._OWNED)
        self.assertFalse(fixture._READY)
        with self.assertRaises(PermissionError):import app
        self.assertFalse(fixture._FORBIDDEN.intersection(sys.modules))

    def test_22_wrong_parent_preflight(self):
        from dataclasses import replace
        p=replace(plan("A"),parent="0"*40)
        with self.assertRaises(PermissionError):fixture.bootstrap(p)
        self.assertIsNone(fixture._OWNED)
        import storage_paths
        with self.assertRaises(storage_paths.ProfileError):storage_paths.session_paths()

    def test_23_invalid_no_plan_sticky(self):
        with self.assertRaises(PermissionError):fixture.bootstrap(None)
        self.assertIsNone(fixture._OWNED)
        with self.assertRaises(PermissionError):import app
        with self.assertRaises(PermissionError):fixture.bootstrap(plan("A"))

    def test_24_expired_plan_no_profile(self):
        from dataclasses import replace
        p=replace(plan("B"),expires_at=time.monotonic()-1.)
        with self.assertRaises(PermissionError):fixture.bootstrap(p)
        self.assertIsNone(fixture._OWNED)


class Port:
    """Trusted socketless terminal capture; never log the challenge."""
    def interactive(self):return True
    def publish(self,code):self.code=code


class Wire:
    def __init__(self,out):self.out=out
    def settimeout(self,n):pass
    def sendall(self,raw):self.out.write(raw)


class RehearsalTests(unittest.TestCase):
    def request(self,s,target,method="GET",token=None,body=b"",dest="empty",mode="cors",site="same-origin",host="127.0.0.1:8773",peer="127.0.0.1",extra_headers=()):
        import io
        import app
        headers=[("Host",host),("Sec-Fetch-Site",site),("Sec-Fetch-Mode",mode),("Sec-Fetch-Dest",dest)]
        if token is not None:headers.append(("X-Studio-Token",token))
        headers.extend(extra_headers)
        if method=="POST":headers.extend((("Origin","http://127.0.0.1:8773"),("Content-Type","application/json"),("Content-Length",str(len(body)))))
        raw=(method+" "+target+" HTTP/1.1\r\n"+"".join(k+": "+v+"\r\n" for k,v in headers)+"\r\n").encode()+body
        h=app.Handler.__new__(app.Handler);h.server=s.server;h.client_address=(peer,12345)
        h.rfile=io.BytesIO(raw);h.wfile=io.BytesIO();h.request=Wire(h.wfile);h.close_connection=False
        h.handle_one_request()
        result=h.wfile.getvalue()
        self.last_wire=result
        if not result:return 0,b""
        head,sep,data=result.partition(b"\r\n\r\n")
        self.assertTrue(sep)
        self.assertEqual(len(data),int(next(x.split(b":",1)[1] for x in head.split(b"\r\n") if x.lower().startswith(b"content-length:"))))
        return int(head.split()[1]),data

    def paired(self,case,serve=True):
        o=fixture.bootstrap(plan(case))
        import app
        import project_file_import_rehearsal as r
        s=r.register(o)
        self.assertEqual(self.request(s,"/",dest="document",mode="navigate",site="none")[0],403)
        self.capture={}
        code,locked=self.request(s,r.PAGE,dest="document",mode="navigate",site="none")
        self.capture['locked']=self.last_wire
        self.assertEqual(code,200);self.assertNotIn(b"data-project-file-import-route",locked)
        self.assertEqual(self.request(s,r.CSS,dest="style",mode="no-cors")[0],200);self.capture['css']=self.last_wire
        self.assertEqual(self.request(s,r.JS,dest="script",mode="no-cors")[0],200);self.capture['js']=self.last_wire
        port=Port();r.issue_challenge(s,port)
        body=json.dumps({"code":port.code},separators=(",",":")).encode()
        code,raw=self.request(s,r.PAIR,"POST",body=body)
        self.capture['pair']=self.last_wire;self.capture['challenge']=port.code.encode('ascii')
        self.assertEqual(code,200);token=json.loads(raw)["token"]
        self.assertEqual(len(token),43)
        self.assertEqual(s.phase,"ENROLLED_FRESH")
        d=s.slot.directory_approval
        prefix=f"/api/projects/{d.project_id}/conversations/{d.conversation_id}/file-import/{d.revision}/{s.slot.slot_id}"
        if not serve:return o,s,token,prefix
        code,page=self.request(s,r.PAGE,token=token)
        self.capture['page']=self.last_wire
        self.assertEqual(code,200);self.assertEqual(s.phase,"SERVED")
        self.assertNotIn(token.encode(),page)
        self.assertIn(b'data-project-file-import-fixture="1"',page)
        d=s.slot.directory_approval
        prefix=f"/api/projects/{d.project_id}/conversations/{d.conversation_id}/file-import/{d.revision}/{s.slot.slot_id}"
        return o,s,token,prefix

    def actual(self,case,partial=False,emit=False):
        import project_file_import_fixture as imp
        import project_file_import_reconciliation as rec
        import project_file_tree_fixture as tree
        import project_file_import_rehearsal as r
        from unittest.mock import patch
        from contextlib import ExitStack
        o,s,t,prefix=self.paired(case)
        import security_state as host
        peer=o.roots.paths["beta"]/"peer-only.txt";keeps=(o.roots.paths["alpha"]/"keep.txt",o.roots.paths["beta"]/"sub"/"keep.txt",peer)
        def snapshot():
            with host.read_transaction(o.path,fixture=o.pin) as db:
                rows=tuple(tuple(db.execute("SELECT * FROM "+table+" ORDER BY 1")) for table in
                    ("project_scope_version","projects","conversations","conversation_messages"))
                for table in ("missions","grants","executions","execution_activity"):
                    self.assertEqual(db.execute("SELECT COUNT(*) FROM "+table).fetchone(),(0,))
            return (o.path.read_bytes(),host.anchor_path(o.path).read_bytes(),o.source.read_bytes(),
                    o.source.stat().st_ino,o.path.stat().st_ino,rows,
                    tuple((p.read_bytes(),p.stat().st_ino) for p in keeps))
        before=snapshot()
        calls=[]
        real={k:getattr(os,k) for k in ("open","read","write","link","unlink","fsync")}
        def fdpath(fd):return Path(os.readlink(f"/proc/self/fd/{fd}").removesuffix(" (deleted)"))
        stage=o.roots.paths["stage"]
        def op(name,flags,*a,dir_fd=None,**kw):
            fd=real["open"](name,flags,*a,dir_fd=dir_fd,**kw)
            if not flags&os.O_DIRECTORY and fdpath(fd).parent in (stage,o.source.parent,o.dest.parent):
                calls.append(("open",fdpath(fd).name))
            return fd
        def read(fd,count):
            result=real["read"](fd,count)
            if fdpath(fd).parent in (stage,o.source.parent,o.dest.parent):calls.append(("read",len(result)))
            return result
        def write(fd,data):
            result=real["write"](fd,data);calls.append(("write",result));return result
        def link(*a,**kw):
            result=real["link"](*a,**kw);calls.append(("link",1))
            if partial:raise OSError("synthetic acknowledgment loss")
            return result
        def unlink(*a,**kw):
            result=real["unlink"](*a,**kw);calls.append(("unlink",1));return result
        def sync(fd):
            result=real["fsync"](fd);calls.append(("fsync",1));return result
        with ExitStack() as stack:
            for k,fn in (("open",op),("read",read),("write",write),("link",link),("unlink",unlink),("fsync",sync)):
                stack.enter_context(patch.object(os,k,side_effect=fn))
            checked=stack.enter_context(patch.object(tree,"_checked_selection",wraps=tree._checked_selection))
            code,preview=self.request(s,prefix+"/preview",token=t);self.capture["preview"]=self.last_wire
            self.assertEqual(code,200);self.assertEqual(checked.call_count,3);self.assertEqual(calls,[])
            fixture.consent(o,s.binding,operator_confirmed=True)
            code,confirm=self.request(s,prefix+"/confirm","POST",token=t,body=b'{"confirm":true}')
            self.capture["confirm"]=self.last_wire
            self.assertEqual(code,503 if partial else 200)
            self.assertEqual(o.dest.stat().st_nlink,2 if partial else 1)
            self.assertEqual(len([v for k,v in calls if k=="open"]),2)
            self.assertEqual(len([v for k,v in calls if k=="write"]),1)
            self.assertEqual(len([v for k,v in calls if k=="link"]),1)
            if not partial:
                self.assertEqual(checked.call_count,7)
                self.assertEqual(len([v for k,v in calls if k=="unlink"]),1)
                self.assertEqual(len([v for k,v in calls if k=="fsync"]),6)
            first=len(calls);checks=checked.call_count
            fixture.reconciliation(o,s.binding,"STAGE" if partial else "DESTINATION",operator_confirmed=True)
            code,readback=self.request(s,prefix+"/reconcile",token=t)
            self.capture["reconcile"]=self.last_wire
            self.assertEqual(code,200);self.assertEqual(checked.call_count-checks,3)
            self.assertEqual([k for k,v in calls[first:]],["open","read","read"])
            self.assertEqual(json.loads(readback)["status"],"OBSERVED_PARTIAL_PUBLICATION" if partial else "OBSERVED_VERIFIED_PUBLICATION")
        self.assertEqual(o.dest.read_bytes(),o.raw)
        self.assertEqual(before,snapshot())
        if partial:self.assertEqual(s.binding.lane.witness.phase,"UNCERTAIN")
        else:self.assertEqual(list(stage.iterdir()),[])
        self.assertNotEqual(self.request(s,prefix+"/confirm","POST",token=t,body=b'{"confirm":true}')[0],200)
        # Verify the exact enrolled normalized HTML against the JS constant.
        import re
        page=self.capture["page"].split(b"\r\n\r\n",1)[1]
        normalized=re.sub(rb'data-project-file-import-route="[^"]+"',b'data-project-file-import-route="SCOPE"',page)
        normalized=re.sub(rb'integrity="sha256-[A-Za-z0-9+/]+=?"',b'integrity="SRI"',normalized)
        self.assertEqual(hashlib.sha256(normalized).hexdigest(),"c2832697423a4b375568fbaac31da80d9967537b55e37701f02e7eb459457498")
        print("ACTUAL",case,len(o.raw),"partial",partial,"checked",checked.call_count,
              "counts",[(k,sum(x==k for x,v in calls)) for k in ("open","read","write","link","unlink","fsync")],
              *[hashlib.sha256(x).hexdigest() for x in (preview,confirm,readback)],file=sys.stderr)
        print("PRESENTATION_BODY_SHA",case,*(k+":"+hashlib.sha256(self.capture[k].split(b"\r\n\r\n",1)[1]).hexdigest()
              for k in ("locked","css","js","page")),file=sys.stderr)
        if emit:
            # Anonymous trusted harness pipe only. No raw bearer or challenge
            # in files, terminal, argv or logs; Node consumes this directly.
            import base64,stat
            self.assertTrue(stat.S_ISFIFO(os.fstat(sys.stdout.fileno()).st_mode))
            sys.stdout.write(json.dumps({k:base64.b64encode(v).decode() for k,v in self.capture.items()},separators=(",",":")))
    def test_04_alpha_socketless(self):self.actual("A")
    def test_05_beta_socketless(self):self.actual("B")
    def test_06_actual_link_loss(self):self.actual("A",partial=True)
    def test_07_stop_and_no_confirm(self):
        o,s,t,prefix=self.paired("A")
        self.assertEqual(self.request(s,prefix+"/preview",token=t)[0],200)
        self.assertNotEqual(self.request(s,prefix+"/confirm","POST",token=t,body=b'{"confirm":true}')[0],200)
        self.assertFalse(s.binding.lane.spent)
        self.assertFalse(o.dest.exists())
        # Canonical actual STOP must survive rejected requests and marker loss.
        delattr(s.server,"_operator_import_rehearsal")
        code,raw=self.request(s,"/api/security/emergency-stop","POST",token=t,body=b"{}")
        self.assertEqual(code,202);self.assertTrue(o.pin._stop_latch.is_set())
        self.assertFalse(o.dest.exists())
    def test_08_marker_loss_sticky(self):
        o,s,t,prefix=self.paired("A")
        delattr(s.server,"_operator_import_rehearsal")
        self.assertNotEqual(self.request(s,"/",token=t)[0],200)
        setattr(s.server,"_operator_import_rehearsal",s)
        self.assertNotEqual(self.request(s,prefix+"/preview",token=t)[0],200)
        self.assertEqual(s.phase,"HOLD");self.assertFalse(o.dest.exists())
    def capture_09_alpha_pipe(self):self.actual("A",emit=True)
    def capture_10_beta_pipe(self):self.actual("B",emit=True)
    def capture_11_partial_pipe(self):self.actual("A",partial=True,emit=True)

    def locked(self,case="A"):
        o=fixture.bootstrap(plan(case))
        import app
        import project_file_import_rehearsal as r
        s=r.register(o)
        self.assertEqual(self.request(s,r.PAGE,dest="document",mode="navigate",site="none")[0],200)
        self.assertEqual(self.request(s,r.CSS,dest="style",mode="no-cors")[0],200)
        self.assertEqual(self.request(s,r.JS,dest="script",mode="no-cors")[0],200)
        port=Port();r.issue_challenge(s,port)
        return o,s,port

    def test_12_pair_attempt_cap_no_reissue(self):
        import json
        o,s,port=self.locked()
        import app
        import project_file_import_rehearsal as r
        wrong="A"*22 if port.code!="A"*22 else "B"*22
        for _ in range(5):
            status,_=self.request(s,r.PAIR,"POST",body=json.dumps({"code":wrong},separators=(",",":")).encode())
            self.assertEqual(status,403)
        self.assertEqual(s.phase,"HOLD");self.assertIsNone(app._session_token)
        self.assertEqual(self.request(s,r.PAIR,"POST",body=json.dumps({"code":port.code},separators=(",",":")).encode())[0],403)
        with self.assertRaises(PermissionError):r.issue_challenge(s,port)
        self.assertFalse(o.dest.exists())

    def test_13_pair_race_one_actual_winner(self):
        import threading
        o,s,port=self.locked()
        import project_file_import_rehearsal as r
        raw=json.dumps({"code":port.code},separators=(",",":")).encode()
        gate=threading.Barrier(3);results=[]
        def attempt():
            gate.wait();status,_=self.request(s,r.PAIR,"POST",body=raw);results.append(status)
        a=threading.Thread(target=attempt);b=threading.Thread(target=attempt);a.start();b.start();gate.wait()
        a.join(3);b.join(3)
        self.assertFalse(a.is_alive() or b.is_alive())
        self.assertEqual(sorted(results),[200,403])
        self.assertIsNotNone(s.binding);self.assertFalse(s.binding.lane.spent)
        self.assertFalse(o.dest.exists())

    def test_14_foreign_wrong_host_ordinary_zero_owner(self):
        o,s,t,prefix=self.paired("A")
        from unittest.mock import patch
        with patch.object(o,"current",wraps=o.current) as checks:
            for path,host in (("/api/security/pair","127.0.0.1:8773"),
                              (prefix+"/preview","localhost:8773"),
                              (prefix+"/preview?x=1","127.0.0.1:8773"),
                              (prefix.replace(s.slot.slot_id,"f"*32)+"/preview","127.0.0.1:8773"),
                              ("/ui.js","127.0.0.1:8773"),
                              ("/","127.0.0.1:8773")):
                self.assertIn(self.request(s,path,token=t,host=host)[0],(403,404))
            self.assertEqual(checks.call_count,0)
        self.assertFalse(s.binding.lane.spent);self.assertFalse(o.dest.exists())

    def test_15_manual_cancel_host_shutdown_no_effect(self):
        o,s,t,prefix=self.paired("B")
        import app
        import project_file_import_rehearsal as r
        before=(o.path.read_bytes(),o.anchor,o.source.read_bytes(),o.source.stat().st_ino)
        self.assertEqual(self.request(s,prefix+"/preview",token=t)[0],200)
        result=r.shutdown(s)
        self.assertEqual(result["termination"],"UNCONFIRMED")
        self.assertTrue(o.pin._stop_latch.is_set());self.assertIsNone(app._session_token)
        self.assertFalse(s.binding.lane.spent);self.assertFalse(o.dest.exists())
        self.assertEqual(before,(o.path.read_bytes(),o.anchor,o.source.read_bytes(),o.source.stat().st_ino))

    def test_16_pair_wire_loss_no_reissue(self):
        o,s,port=self.locked()
        import app
        import project_file_import_rehearsal as r
        from unittest.mock import patch
        original=Wire.sendall
        # A genuine local wire acknowledgment fault, no favorable response.
        def lose(w,raw):
            original(w,raw)
            raise OSError("synthetic acknowledgment loss")
        with patch.object(Wire,"sendall",lose):
            self.request(s,r.PAIR,"POST",body=json.dumps({"code":port.code},separators=(",",":")).encode())
        self.assertEqual(s.phase,"HOLD")
        self.assertIsNotNone(s.binding);self.assertFalse(s.binding.lane.spent)
        self.assertFalse(o.dest.exists())
        self.assertEqual(self.request(s,r.PAGE,token=app._session_token)[0],403)

    def test_17_late_real_asset_read_failure(self):
        o=fixture.bootstrap(plan("A"))
        import app
        import project_file_import_rehearsal as r
        from unittest.mock import patch
        s=r.register(o);actual=r._asset;calls=[]
        def late(s,name):
            raw=actual(s,name);calls.append(name)
            if len(calls)>3:raise PermissionError("synthetic late asset proof loss")
            return raw
        with patch.object(r,"_asset",side_effect=late):
            status,_=self.request(s,r.PAGE,dest="document",mode="navigate",site="none")
        self.assertEqual(status,503);self.assertEqual(s.phase,"HOLD")
        self.assertFalse(o.dest.exists());self.assertIsNone(app._session_token)

    def test_18_pre_served_no_c_or_ordinary(self):
        o,s,t,prefix=self.paired("A",serve=False)
        from unittest.mock import patch
        with patch.object(o,"current",wraps=o.current) as checks:
            for path,method,raw in ((prefix+"/preview","GET",b""),
                                    (prefix+"/confirm","POST",b'{"confirm":true}'),
                                    ("/api/security/pair","POST",b'{"confirm":true}'),
                                    ("/ui.js","GET",b"")):
                self.assertEqual(self.request(s,path,method,token=t,body=raw)[0],403)
            self.assertEqual(checks.call_count,0)
        self.assertIsNone(s.binding.lane.preview)
        self.assertFalse(s.binding.lane.spent);self.assertFalse(o.dest.exists())

    def test_19_actual_source_read_marker_loss_sticky(self):
        o,s,t,prefix=self.paired("A")
        from unittest.mock import patch
        self.assertEqual(self.request(s,prefix+"/preview",token=t)[0],200)
        fixture.consent(o,s.binding,operator_confirmed=True)
        actual=os.read;observed=[]
        def drift(fd,n):
            data=actual(fd,n)
            path=Path(os.readlink(f"/proc/self/fd/{fd}").removesuffix(" (deleted)"))
            if path==o.source and data and not observed:
                observed.append(len(data));delattr(s.server,"_operator_import_rehearsal")
            return data
        with patch.object(os,"read",side_effect=drift):
            status,_=self.request(s,prefix+"/confirm","POST",token=t,body=b'{"confirm":true}')
        self.assertEqual(status,503);self.assertEqual(observed,[36])
        setattr(s.server,"_operator_import_rehearsal",s)
        l=s.binding.lane
        self.assertEqual(l.witness.phase,"UNCERTAIN");self.assertTrue(l.spent and l.taint)
        self.assertFalse(o.dest.exists())
        self.assertEqual(self.request(s,prefix+"/confirm","POST",token=t,body=b'{"confirm":true}')[0],403)

    def test_20_late_enrolled_export_fence_no_serve(self):
        o,s,t,prefix=self.paired("B",serve=False)
        import project_file_import_rehearsal as r
        import export_guard as export
        from unittest.mock import patch
        actual=export.permitted;observed=[]
        def drift(raw,extra=()):
            ok=actual(raw,extra)
            if raw.startswith(b"<!doctype html>"):
                observed.append(ok);delattr(s.server,"_operator_import_rehearsal")
            return ok
        with patch.object(export,"permitted",side_effect=drift):
            status,_=self.request(s,r.PAGE,token=t)
        self.assertEqual(status,503);self.assertEqual(observed,[True])
        self.assertEqual(s.phase,"HOLD");self.assertFalse(o.dest.exists())

    def test_21_real_reserved_stop_parser(self):
        o,s,t,prefix=self.paired("A")
        import app,io,threading
        from types import MethodType
        raw=("POST /api/security/emergency-stop HTTP/1.1\r\n"
             "Host: 127.0.0.1:8773\r\nOrigin: http://127.0.0.1:8773\r\n"
             "X-Studio-Token: "+t+"\r\nContent-Type: application/json\r\nContent-Length: 2\r\n\r\n{}").encode()
        # Real reserved method and parser on a memory stream, no listener.
        output=io.BytesIO();incoming=io.BytesIO(raw)
        w=Wire(output);w.recv=incoming.read
        server=app.LocalServer.__new__(app.LocalServer)
        server._stop_slot=threading.BoundedSemaphore(1);server._stop_slot.acquire()
        closed=[]
        server.shutdown_request=MethodType(lambda self,req:closed.append(req is w),server)
        server._stop_request_thread(w,time.monotonic()+1)
        self.assertTrue(output.getvalue().startswith(b"HTTP/1.1 202 "))
        self.assertTrue(o.pin._stop_latch.is_set());self.assertEqual(closed,[True])
        self.assertFalse(o.dest.exists());self.assertFalse(s.binding.lane.spent)

    def test_25_wrong_wire_before_owner(self):
        o,s,t,prefix=self.paired("A")
        from unittest.mock import patch
        with patch.object(o,"current",wraps=o.current) as checks:
            for kw in ({"peer":"192.0.2.1"},{"extra_headers":(("Origin","http://example.invalid"),)},
                       {"extra_headers":(("Host","127.0.0.1:8773"),)},
                       {"extra_headers":(("Transfer-Encoding","chunked"),)},
                       {"extra_headers":(("Content-Length","00"),)},
                       {"site":"cross-site"},{"token":"bad"}):
                args={"token":t};args.update(kw)
                self.assertEqual(self.request(s,prefix+"/preview",**args)[0],403)
            self.assertEqual(checks.call_count,0)
        self.assertFalse(o.dest.exists())

    def test_26_stop_after_actual_pair_consume(self):
        o,s,port=self.locked()
        import app
        import project_file_import_rehearsal as r
        from unittest.mock import patch
        actual=app._consume_pair
        def stop_after(code,deadline):
            token=actual(code,deadline)
            self.assertTrue(type(token) is str and len(token)==43)
            app.authority.request_emergency_stop()
            return token
        with patch.object(app,"_consume_pair",side_effect=stop_after):
            status,_=self.request(s,r.PAIR,"POST",body=json.dumps({"code":port.code},separators=(",",":")).encode())
        self.assertEqual(status,403);self.assertIsNone(s.binding)
        self.assertTrue(o.pin._stop_latch.is_set());self.assertFalse(o.dest.exists())

    def test_27_enrolled_metadata_only_actual(self):
        o,s,t,prefix=self.paired("B",serve=False)
        import project_file_import_rehearsal as r
        import security_state as host
        import project_file_import_fixture as imp
        import project_file_tree_fixture as tree
        import project_file_import_reconciliation as rec
        from contextlib import ExitStack
        from unittest.mock import patch
        before=(o.path.read_bytes(),host.anchor_path(o.path).read_bytes())
        real=os.open
        def open_asset(name,flags,*a,dir_fd=None,**kw):
            self.assertTrue(Path(name).is_absolute())
            self.assertTrue(fixture._SOURCE in Path(name).parents)
            return real(name,flags,*a,dir_fd=dir_fd,**kw)
        with ExitStack() as stack:
            for mod,name in ((host,"read_transaction"),(host,"connect"),(tree,"_checked_selection"),
                             (os,"scandir"),(imp,"preview_import"),(imp,"commit_import"),(rec,"reconcile")):
                stack.enter_context(patch.object(mod,name,side_effect=AssertionError("forbidden selected read/effect")))
            stack.enter_context(patch.object(os,"open",side_effect=open_asset))
            code,page=self.request(s,r.PAGE,token=t)
        self.assertEqual(code,200);self.assertEqual(s.phase,"SERVED")
        self.assertIsNone(s.binding.lane.preview);self.assertFalse(s.binding.lane.spent)
        self.assertEqual(before,(o.path.read_bytes(),host.anchor_path(o.path).read_bytes()))

    def test_28_actual_same_bytes_asset_identity_drift(self):
        o=fixture.bootstrap(plan("A"))
        import app
        import project_file_import_rehearsal as r
        import export_guard as export
        from unittest.mock import patch
        s=r.register(o)
        # Negative-only independent synthetic replacement namespace. Original
        # exact immutable source remains read-only. Same bytes, new inodes.
        shadow=o.base/"shadow";shadow.mkdir();(shadow/"static").mkdir()
        for name in ("index.html","style.css","project_file_import_ui.js"):
            (shadow/"static"/name).write_bytes((fixture._SOURCE/"static"/name).read_bytes())
        actual=export.permitted;observed=[]
        def drift(raw,extra=()):
            ok=actual(raw,extra)
            if raw.startswith(b"<!doctype html>"):
                observed.append(ok);fixture._SOURCE=shadow
            return ok
        try:
            original=fixture._SOURCE
            with patch.object(export,"permitted",side_effect=drift):
                status,_=self.request(s,r.PAGE,dest="document",mode="navigate",site="none")
        finally:fixture._SOURCE=original
        self.assertEqual(observed,[True]);self.assertEqual(status,503)
        self.assertEqual(s.phase,"HOLD");self.assertFalse(o.dest.exists())

    def test_29_expired_challenge_actual_consumer(self):
        o,s,port=self.locked()
        import app
        import project_file_import_rehearsal as r
        # Independent negative observation of an expired pending challenge;
        # use the real monotonic consumer without waiting beyond 90s/test.
        with app._pair_lock:
            code,_,tries=app._pair_pending
            app._pair_pending=(code,time.monotonic()-1,tries)
        status,_=self.request(s,r.PAIR,"POST",body=json.dumps({"code":port.code},separators=(",",":")).encode())
        self.assertEqual(status,403);self.assertIsNone(s.binding)
        self.assertEqual(s.phase,"HOLD");self.assertFalse(o.dest.exists())


class ReleaseFenceTests(unittest.TestCase):
    """Fresh R1 cases only, real original Handler and source/owner guards."""
    GOLD={"css":"a75e9a2c238cb5dd96cc744732d8d1755f88be3399416ae4d042c9662fbaaa2b",
          "js":"1ca8b0a543a499e69ea86a00b1bf8cd3cae28200ae185151165d3136a7525534"}
    PAGE_SHA="5fa9077b2317703d0356178117f905a6f337a471a5e535def542f64a70a21782"

    def setup_locked(self,serve_page=True):
        o=fixture.bootstrap(plan("A"))
        import app
        import project_file_import_rehearsal as r
        s=r.register(o)
        self.baseline=self.parity(o)
        if serve_page:
            self.check_body("page",self.request(s,"page"))
        return o,s,r

    def request(self,s,which,**kw):
        import project_file_import_rehearsal as r
        h=RehearsalTests()
        route={"page":r.PAGE,"css":r.CSS,"js":r.JS}[which]
        defaults={"page":{"dest":"document","mode":"navigate","site":"none"},
                  "css":{"dest":"style","mode":"no-cors"},
                  "js":{"dest":"script","mode":"no-cors"}}[which]
        defaults.update(kw)
        return h.request(s,route,**defaults)

    def check_body(self,which,result):
        code,raw=result
        self.assertEqual(code,200)
        digest=hashlib.sha256(raw).hexdigest()
        self.assertEqual(digest,self.PAGE_SHA if which=="page" else self.GOLD[which])
        return digest

    def parity(self,o):
        import security_state as host
        peer=o.roots.paths["beta"]/"peer-only.txt"
        return (o.path.read_bytes(),o.path.stat().st_ino,host.anchor_path(o.path).read_bytes(),
                o.source.read_bytes(),o.source.stat().st_ino,peer.read_bytes(),peer.stat().st_ino)

    def assert_no_effect(self,o,s):
        import app
        if hasattr(self,"baseline"):self.assertEqual(self.baseline,self.parity(o))
        self.assertFalse(o.dest.exists())
        self.assertEqual(list(o.roots.paths["stage"].iterdir()),[])
        if s.binding is not None:
            self.assertFalse(s.binding.lane.spent)
            self.assertIsNone(s.binding.lane.witness)
        else:self.assertIsNone(app._session_token)

    def parallel_assets(self,first):
        import threading
        from unittest.mock import patch
        o,s,r=self.setup_locked()
        import app
        entered=threading.Event();release=threading.Event();results={}
        selected="style.css" if first=="css" else "project_file_import_ui.js"
        other="js" if first=="css" else "css"
        real=r._asset
        def pause(state,name):
            raw=real(state,name)
            if name==selected and not entered.is_set():
                entered.set()
                if not release.wait(.7):raise TimeoutError("controlled asset wait")
            return raw
        def request():results[first]=self.request(s,first)
        with patch.object(r,"_asset",side_effect=pause):
            t=threading.Thread(target=request);t.start()
            self.assertTrue(entered.wait(.4))
            try:
                # The actual independent second resource must return before
                # releasing the first, and a duplicate must not call owner.
                with patch.object(o,"current",wraps=o.current) as checks:
                    self.assertEqual(self.request(s,first)[0],403)
                    self.assertEqual(checks.call_count,0)
                results[other]=self.request(s,other)
                self.check_body(other,results[other])
                self.assertFalse(release.is_set())
            finally:release.set();t.join(1)
        self.assertFalse(t.is_alive())
        self.check_body(first,results[first])
        self.assertEqual(s.phase,"LOCKED")
        self.assertTrue(s.page_sent and s.css_sent and s.js_sent)
        self.assertFalse(s.locked_active);self.assertFalse(s.busy)
        self.assert_no_effect(o,s)
        # Now the exact once challenge can enroll, but cannot before the three
        # wire releases. No preview or mutation here.
        port=Port();r.issue_challenge(s,port)
        status,_=RehearsalTests().request(s,r.PAIR,"POST",
            body=json.dumps({"code":port.code},separators=(",",":")).encode())
        self.assertEqual(status,200);self.assertTrue(s.pair_released)
        self.assert_no_effect(o,s)
        print("PARALLEL",first,other,"200/200",self.GOLD[first],self.GOLD[other],"duplicate403")

    def test_f01_css_first_js_overlaps(self):self.parallel_assets("css")
    def test_f01_js_first_css_overlaps(self):self.parallel_assets("js")

    def early_assets(self,fail=False,stop=False,timeout=False):
        import threading
        from unittest.mock import patch
        o,s,r=self.setup_locked(False)
        import app
        # Hold the already real page response just before its return to the
        # lifecycle. Assets are legal at this point, but may not read owner or
        # source until positive page release.
        page_wire=threading.Event();release=threading.Event()
        claimed={k:threading.Event() for k in ("css","js")}
        results={};actual_respond=app.Handler.respond;actual_claim=r._locked_claim
        def respond(h,*a,**kw):
            out=actual_respond(h,*a,**kw)
            if h.path==r.PAGE:
                page_wire.set()
                if not release.wait(2):raise TimeoutError("controlled page wait")
                if fail:raise OSError("synthetic page return loss")
            return out
        def admit(state,target,h,deadline):
            t=actual_claim(state,target,h,deadline)
            if target in (r.CSS,r.JS):claimed["css" if target==r.CSS else "js"].set()
            return t
        def req(name):results[name]=self.request(s,name)
        with patch.object(app.Handler,"respond",respond),patch.object(r,"_locked_claim",side_effect=admit):
            p=threading.Thread(target=req,args=("page",));p.start()
            self.assertTrue(page_wire.wait(.5))
            with patch.object(o,"current",wraps=o.current) as checks,                 patch.object(r,"_asset",wraps=r._asset) as assets:
                threads=[threading.Thread(target=req,args=(k,)) for k in claimed]
                for t in threads:t.start()
                try:
                    self.assertTrue(all(ev.wait(.3) for ev in claimed.values()))
                    self.assertEqual(checks.call_count,0);self.assertEqual(assets.call_count,0)
                    self.assertFalse(s.page_sent or s.css_sent or s.js_sent)
                    self.assertEqual(self.request(s,"css")[0],403)
                    self.assertEqual(checks.call_count,0)
                    if timeout:
                        for t in threads:t.join(1.3)
                        self.assertTrue(all(not t.is_alive() for t in threads))
                    if stop:app.authority.request_emergency_stop()
                finally:
                    release.set();p.join(1.5)
                    for t in threads:t.join(1.5)
        self.assertFalse(p.is_alive() or any(t.is_alive() for t in threads))
        # Page bytes may already have been delivered; unknown return never
        # grants positive dependent release. No new response to that page.
        self.check_body("page",results["page"])
        if fail or stop or timeout:
            self.assertNotEqual(results["css"][0],200);self.assertNotEqual(results["js"][0],200)
            self.assertFalse(s.page_sent or s.css_sent or s.js_sent)
            self.assertEqual(s.phase,"HOLD")
            self.assertFalse(s.locked_active)
            self.assertEqual(self.request(s,"page")[0],403)
            self.assertEqual(self.request(s,"js")[0],403)
        else:
            self.check_body("css",results["css"]);self.check_body("js",results["js"])
            self.assertTrue(s.page_sent and s.css_sent and s.js_sent)
            self.assertFalse(s.locked_active)
        self.assert_no_effect(o,s)
        print("EARLY_ASSETS",{"page":results["page"][0],"css":results["css"][0],
              "js":results["js"][0]},"fail/stop/timeout",fail,stop,timeout)

    def test_f01_early_assets_wait_actual_page_return(self):self.early_assets()
    def test_f01_early_assets_page_wire_loss(self):self.early_assets(fail=True)
    def test_f01_early_assets_stop(self):self.early_assets(stop=True)
    def test_f01_early_assets_timeout(self):self.early_assets(timeout=True)

    def test_f01_pair_not_before_both_assets(self):
        from unittest.mock import patch
        o,s,r=self.setup_locked()
        import app
        port=Port();r.issue_challenge(s,port)
        first=app._pair_pending
        self.check_body("js",self.request(s,"js"))
        with patch.object(o,"current",wraps=o.current) as checks:
            code,_=RehearsalTests().request(s,r.PAIR,"POST",
              body=json.dumps({"code":port.code},separators=(",",":")).encode())
            self.assertEqual(code,403);self.assertEqual(checks.call_count,0)
        self.assertIs(app._pair_pending,first)
        self.assert_no_effect(o,s)
        self.assertEqual(s.phase,"LOCKED")

    def test_f01_active_asset_marker_loss_sticky(self):
        from unittest.mock import patch
        o,s,r=self.setup_locked()
        actual=r._asset;observed=[]
        def drift(state,name):
            raw=actual(state,name)
            if name=="style.css" and not observed:
                observed.append(True);delattr(s.server,r.ATTR)
            return raw
        with patch.object(r,"_asset",side_effect=drift):
            status,_=self.request(s,"css")
        self.assertNotEqual(status,200);self.assertEqual(observed,[True])
        setattr(s.server,r.ATTR,s)
        self.assertEqual(self.request(s,"css")[0],403);self.assertEqual(self.request(s,"js")[0],403)
        self.assertEqual(s.phase,"HOLD");self.assert_no_effect(o,s)

    def late_pair(self,kind):
        from unittest.mock import patch
        h=RehearsalTests();o,s,port=h.locked()
        import app
        import project_file_import_rehearsal as r
        self.baseline=self.parity(o)
        old_source=fixture._SOURCE;shadow=None
        if kind=="asset":
            shadow=o.base/"shadow";shadow.mkdir();(shadow/"static").mkdir()
            for name in ("index.html","style.css","project_file_import_ui.js"):
                (shadow/"static"/name).write_bytes((old_source/"static"/name).read_bytes())
        observed=[];actual=Wire.settimeout
        # Actual first positive full fence must return before the injected
        # fault at the real settimeout seam, just before last prewrite check.
        real_prewrite=r._pair_prewrite
        successful=[]
        def fence(*args,**kw):
            result=real_prewrite(*args,**kw);successful.append(True);return result
        def late(w,n):
            actual(w,n)
            if s.phase=="ENROLLED_FRESH" and s.pair_reply_attempted and not observed:
                self.assertEqual(successful,[True])
                observed.append(kind)
                if kind=="stop":app.authority.request_emergency_stop()
                elif kind=="marker":delattr(s.server,r.ATTR)
                elif kind=="token":app._session_token="X"*43
                elif kind=="closing":app._closing=True
                elif kind=="owner":s.binding.owner.approved_slot=lambda:None
                elif kind=="asset":fixture._SOURCE=shadow
                elif kind=="expiry":
                    # Actual deadline is checked by the real last fence.
                    object.__setattr__(s.owned.plan,"expires_at",time.monotonic()-1.)
        try:
            with patch.object(r,"_pair_prewrite",side_effect=fence),patch.object(Wire,"settimeout",late):
                code,raw=h.request(s,r.PAIR,"POST",body=json.dumps({"code":port.code},separators=(",",":")).encode())
        finally:fixture._SOURCE=old_source
        self.assertEqual(observed,[kind]);self.assertEqual(successful,[True])
        self.assertEqual(code,0);self.assertEqual(raw,b"");self.assertEqual(h.last_wire,b"")
        self.assertTrue(s.pair_reply_attempted);self.assertFalse(s.pair_released)
        self.assertEqual(s.phase,"HOLD");self.assertIsNotNone(s.binding)
        if kind=="marker":setattr(s.server,r.ATTR,s)
        token=s.token
        d=s.slot.directory_approval
        prefix=f"/api/projects/{d.project_id}/conversations/{d.conversation_id}/file-import/{d.revision}/{s.slot.slot_id}"
        for target,method,data in ((r.PAGE,"GET",b""),(prefix+"/preview","GET",b""),
                                  (prefix+"/confirm","POST",b'{"confirm":true}')):
            self.assertEqual(h.request(s,target,method,token=token,body=data)[0],403)
        self.assert_no_effect(o,s)
        print("LATE_PAIR",kind,"positive_checks",len(successful),"wire_bytes",0,"HOLD_NO_EFFECT")

    def test_f02_stop_at_final_wire_seam(self):self.late_pair("stop")
    def test_f02_marker_restore_at_final_wire_seam(self):self.late_pair("marker")
    def test_f02_token_rotation_at_final_wire_seam(self):self.late_pair("token")
    def test_f02_close_at_final_wire_seam(self):self.late_pair("closing")
    def test_f02_owner_loss_at_final_wire_seam(self):self.late_pair("owner")
    def test_f02_expiry_at_final_wire_seam(self):self.late_pair("expiry")
    def test_f02_asset_loss_at_final_wire_seam(self):self.late_pair("asset")

    def test_f02_exact_lexical_constant_time(self):
        from unittest.mock import patch
        h=RehearsalTests();o,s,token,prefix=h.paired("A",serve=False)
        import project_file_import_rehearsal as r
        import app
        class Subclass(str):
            def __eq__(self,other):raise AssertionError("external equality")
        actual=r.secrets.compare_digest
        with patch.object(r.secrets,"compare_digest",wraps=actual) as compare:
            for x in (None,True,b"x"*43,"x"*42,"é"*43,Subclass(token)):
                self.assertFalse(r.token_current(x))
            self.assertEqual(compare.call_count,0)
            wrong="A"*43 if token!="A"*43 else "B"*43
            self.assertFalse(r.token_current(wrong));self.assertTrue(r.token_current(token))
            self.assertEqual(compare.call_count,2)
        self.assertEqual(h.request(s,r.PAGE,token=wrong)[0],403)
        self.assertEqual(h.request(s,r.PAGE,token=token)[0],200)
        self.assert_no_effect(o,s)


    def test_f01_asset_wire_loss_blocks_pair(self):
        from unittest.mock import patch
        o,s,r=self.setup_locked()
        import app
        actual=app.Handler.respond
        observed=[]
        def lose(h,*a,**kw):
            out=actual(h,*a,**kw)
            if h.path==r.CSS:observed.append(True);raise OSError("synthetic CSS return loss")
            return out
        with patch.object(app.Handler,"respond",lose):
            result=self.request(s,"css")
        self.check_body("css",result)
        self.assertEqual(observed,[True])
        self.assertFalse(s.css_sent or s.js_sent)
        self.assertEqual(s.phase,"HOLD")
        self.assertEqual(self.request(s,"css")[0],403)
        self.assertEqual(self.request(s,"js")[0],403)
        with self.assertRaises(PermissionError):r.issue_challenge(s,Port())
        self.assert_no_effect(o,s)

    def test_f01_stale_locked_offer_never_becomes_served(self):
        import threading
        from unittest.mock import patch
        o,s,r=self.setup_locked()
        import app
        held=threading.Event();release=threading.Event();results={}
        actual=r.Message.get
        def delayed(headers,key,*a,**kw):
            value=actual(headers,key,*a,**kw)
            if key=="X-Studio-Token" and threading.current_thread().name=="stale-css" and not held.is_set():
                held.set()
                if not release.wait(.7):raise TimeoutError("controlled header wait")
            return value
        def stale():results["stale"]=self.request(s,"css")
        with patch.object(r.Message,"get",delayed):
            t=threading.Thread(target=stale,name="stale-css");t.start()
            self.assertTrue(held.wait(.4))
            try:
                self.check_body("css",self.request(s,"css"))
                self.check_body("js",self.request(s,"js"))
                port=Port();r.issue_challenge(s,port)
                h=RehearsalTests()
                status,raw=h.request(s,r.PAIR,"POST",
                   body=json.dumps({"code":port.code},separators=(",",":")).encode())
                self.assertEqual(status,200)
                token=json.loads(raw)["token"]
                self.assertEqual(h.request(s,r.PAGE,token=token)[0],200)
                self.assertEqual(s.phase,"SERVED")
                with patch.object(o,"current",wraps=o.current) as checks:
                    release.set();t.join(1)
                    self.assertFalse(t.is_alive())
                    self.assertEqual(checks.call_count,0)
            finally:release.set();t.join(1)
        self.assertEqual(results["stale"][0],403)
        self.assertEqual(s.phase,"SERVED")
        self.assert_no_effect(o,s)

    def test_f02_legitimate_enrollment_interstice_no_fallback(self):
        import threading
        from unittest.mock import patch
        h=RehearsalTests();o,s,port=h.locked()
        import app
        import project_file_import_rehearsal as r
        self.baseline=self.parity(o)
        actual=r.bridge._bind_fixture;held=threading.Event();release=threading.Event();result={}
        def pause(*a,**kw):
            b=actual(*a,**kw);held.set()
            if not release.wait(.7):raise TimeoutError("controlled bind return")
            return b
        def pair():
            status,_=h.request(s,r.PAIR,"POST",body=json.dumps({"code":port.code},separators=(",",":")).encode())
            result["status"]=status
        with patch.object(r.bridge,"_bind_fixture",side_effect=pause):
            t=threading.Thread(target=pair);t.start();self.assertTrue(held.wait(.4))
            try:
                self.assertEqual(s.phase,"ENROLLING")
                self.assertIsNone(s.binding)
                self.assertEqual(RehearsalTests().request(s,r.PAGE,token=s.token)[0],403)
                self.assertEqual(self.request(s,"css")[0],403)
                self.assertEqual(s.phase,"ENROLLING")
            finally:release.set();t.join(1)
        self.assertFalse(t.is_alive())
        self.assertEqual(result["status"],200)
        self.assertTrue(s.pair_released);self.assertEqual(s.phase,"ENROLLED_FRESH")
        self.assert_no_effect(o,s)
