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
