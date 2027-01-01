"""Actual same-pin selected historical fixture; no route or export of documents."""
from dataclasses import replace
from hashlib import sha256
from io import BytesIO
from unittest.mock import patch
from zipfile import ZipFile
from xml.etree import ElementTree as ET
from http_routes import parse
from test_project_pump_ready_history_http import SamePinHTTPTests
import project_pump_document_receipt as d
import project_pump_ready_history_http as http
import execution_authority as authority

class ReceiptTests(SamePinHTTPTests):
    def cap(self):
        self.bind_result()
        status,_,capture=http.capture(parse("GET",self.result_path()),self.server,self.app._session_token)
        self.assertEqual(status,200)
        return capture,(self.p,self.c,self.mid)

    def test_selected_docx_actual_proof_and_scope(self):
        c,scope=self.cap()
        with patch.object(http,"_proof",wraps=http._proof) as proof:
            result=d.prepare(c,scope,"DOCX","classic",lambda:True)
            self.assertIs(type(result),d.PresentationReceipt)
            self.assertEqual(proof.call_count,2)
        self.assertEqual((result.project_id,result.conversation_id,result.mission_id),scope)
        self.assertEqual(result.artifact_sha256,sha256(result.artifact).hexdigest())
        self.assertFalse(result.export_authority);self.assertFalse(result.operational_authority)
        self.assertFalse(self.guard.downloadable("report.docx",result.artifact))
        with ZipFile(BytesIO(result.artifact)) as z:
            fields=[e.text for e in ET.fromstring(z.read("word/document.xml")).iter(d._W+"t")]
        actual=self.term()
        for value in (str(actual.head_m),str(actual.hydraulic_w),str(actual.shaft_w),"m","W"):
            self.assertIn(value,fields)
        self.assertTrue(any("MODEL_ASSUMPTIONS_NOT_MEASURED" in t for t in fields))
        self.unchanged()

    def test_unknown_foreign_pdf_and_stop_refused(self):
        c,scope=self.cap()
        with patch.object(http,"_proof") as proof:
            for pair,fmt,tpl in (((self.q,self.c,self.mid),"DOCX","classic"),(scope,"PDF","classic"),
                                 (scope,"DOCX","../classic"),(scope,"OTHER","classic")):
                self.assertEqual(d.prepare(c,pair,fmt,tpl,lambda:True),d.HOLD)
            proof.assert_not_called()
        self.assertEqual(d.prepare(c,scope,"DOCX","audit",lambda:False),d.HOLD)
        authority._STOP.set()
        self.assertEqual(d.prepare(c,scope,"DOCX","audit",lambda:True),d.HOLD)

    def test_secret_and_post_render_drift_withholds_receipt(self):
        c,scope=self.cap()
        self.secrets.add("Putere hidraulică")
        with patch.object(d.docx,"build_docx") as render:
            self.assertEqual(d.prepare(c,scope,"DOCX","audit",lambda:True),d.HOLD)
            render.assert_not_called()
        self.secrets.remove("Putere hidraulică")
        actual=d.docx.build_docx
        def drift(*a,**kw):
            value=actual(*a,**kw)
            (self.artifacts/"result.txt").write_bytes(b"synthetic tamper")
            return value
        with patch.object(d.docx,"build_docx",side_effect=drift):
            self.assertEqual(d.prepare(c,scope,"DOCX","audit",lambda:True),d.HOLD)


    def test_tampered_compound_bytes_and_post_scan_secret_hold(self):
        c,scope=self.cap();actual=d.docx.build_docx
        def append_junk(*a,**kw):
            value=actual(*a,**kw);raw=value.docx+b"hidden synthetic trailer"
            return d.docx.DocxResult(raw,sha256(raw).hexdigest())
        with patch.object(d.docx,"build_docx",side_effect=append_junk):
            self.assertEqual(d.prepare(c,scope,"DOCX","audit",lambda:True),d.HOLD)
        def new_secret(*a,**kw):
            value=actual(*a,**kw);self.secrets.add("Pagina ")
            return value
        with patch.object(d.docx,"build_docx",side_effect=new_secret):
            self.assertEqual(d.prepare(c,scope,"DOCX","audit",lambda:True),d.HOLD)
        self.unchanged()


    def test_exact_canonical_local_and_central_header_mutations_hold(self):
        c,scope=self.cap()
        proof,_=http._proof(c,lambda:True)
        data=d._report(proof);preset=d.select_preset("classic")
        pristine=d.docx.build_docx(data,template_id="classic").docx
        self.assertTrue(d._docx_parts(pristine,data,preset))
        central=int.from_bytes(pristine[-6:-2],"little")
        self.assertEqual(pristine[central:central+4],b"PK\x01\x02")
        # Local needed-version/flags/method/time/date/CRC/sizes and
        # central made-by/needed-version/internal attributes.
        offsets=(4,6,8,10,12,14,18,22,central+4,central+6,central+36)
        for offset in offsets:
            with self.subTest(offset=offset):
                changed=bytearray(pristine);changed[offset]^=1
                with self.assertRaises(ValueError):d._docx_parts(bytes(changed),data,preset)
        actual=d.docx.build_docx
        def corrupt(*a,**kw):
            value=actual(*a,**kw)
            changed=bytearray(value.docx);changed[6]^=1;raw=bytes(changed)
            return d.docx.DocxResult(raw,sha256(raw).hexdigest())
        with patch.object(d.docx,"build_docx",side_effect=corrupt):
            self.assertEqual(d.prepare(c,scope,"DOCX","classic",lambda:True),d.HOLD)
        self.unchanged()

    def test_selected_pdf_joint_clean_host_actual_proof(self):
        import sys
        c,scope=self.cap()
        # Explicit trusted fixture bootstrap before removing project paths.
        # This is not a product path mutation or an authority bypass.
        proof,_=http._proof(c,lambda:True)
        old=sys.path[:]
        try:
            sys.path[:]=list(d.pdf._CLEAN_PATH)
            with patch.object(http,"_proof",wraps=http._proof) as observed:
                result=d.prepare(c,scope,"PDF","classic",lambda:True)
                self.assertIs(type(result),d.PresentationReceipt)
                self.assertEqual(observed.call_count,2)
            self.assertEqual(result.format,"PDF")
            self.assertEqual(result.artifact_sha256,sha256(result.artifact).hexdigest())
            self.assertFalse(result.export_authority)
            self.assertFalse(self.guard.downloadable("report.pdf",result.artifact))
            import pypdf
            reader=pypdf.PdfReader(BytesIO(result.artifact),strict=True)
            text=reader.pages[0].extract_text()
            for v in (str(proof.head_m),str(proof.hydraulic_w),str(proof.shaft_w),"MODEL_ASSUMPTIONS_NOT_MEASURED"):
                self.assertIn(v,text)
            actual=d.pdf.build_pdf
            def junk(*a,**kw):
                value=actual(*a,**kw);raw=value.pdf+b"synthetic extra"
                return d.pdf.PdfResult(raw,value.pages,sha256(raw).hexdigest())
            with patch.object(d.pdf,"build_pdf",side_effect=junk):
                self.assertEqual(d.prepare(c,scope,"PDF","classic",lambda:True),d.HOLD)
        finally:sys.path[:]=old
        self.unchanged()

    def test_selected_pdf_late_stop_and_logical_secret_hold(self):
        import sys
        c,scope=self.cap();http._proof(c,lambda:True)
        old=sys.path[:]
        try:
            sys.path[:]=list(d.pdf._CLEAN_PATH)
            self.secrets.add("Putere hidraulică")
            with patch.object(d.pdf,"build_pdf") as renderer:
                self.assertEqual(d.prepare(c,scope,"PDF","audit",lambda:True),d.HOLD)
                renderer.assert_not_called()
            self.secrets.remove("Putere hidraulică")
            result=d.prepare(c,scope,"PDF","audit",lambda:True)
            self.assertIs(type(result),d.PresentationReceipt)
            actual=d.pdf.build_pdf
            def secret(*a,**kw):
                value=actual(*a,**kw);self.secrets.add("Pagina 1");return value
            with patch.object(d.pdf,"build_pdf",side_effect=secret):
                self.assertEqual(d.prepare(c,scope,"PDF","audit",lambda:True),d.HOLD)
            self.secrets.remove("Pagina 1")
            def stop(*a,**kw):
                value=actual(*a,**kw);authority._STOP.set();return value
            with patch.object(d.pdf,"build_pdf",side_effect=stop):
                self.assertEqual(d.prepare(c,scope,"PDF","audit",lambda:True),d.HOLD)
        finally:sys.path[:]=old

    def test_selected_xlsx_actual_numeric_terminal_and_scope(self):
        from fractions import Fraction
        c,scope=self.cap();actual,terminal=http._proof(c,lambda:True)
        with patch.object(http,"_proof",wraps=http._proof) as seen:
            result=d.prepare(c,scope,"XLSX","classic",lambda:True)
            self.assertIs(type(result),d.PresentationReceipt);self.assertEqual(seen.call_count,2)
        self.assertEqual((result.project_id,result.conversation_id,result.mission_id),scope)
        self.assertEqual(result.terminal_sha256,sha256(terminal).hexdigest())
        self.assertEqual(result.artifact_sha256,sha256(result.artifact).hexdigest())
        self.assertFalse(result.export_authority or result.operational_authority)
        self.assertFalse(self.guard.downloadable("report.xlsx",result.artifact))
        with ZipFile(BytesIO(result.artifact)) as z:
            self.assertEqual(tuple(z.namelist()),d._XLSX_NAMES)
            root=ET.fromstring(z.read("xl/worksheets/sheet2.xml"))
            cells={e.get("r"):e for e in root.iter(d._X+"c")}
            for i,(value,unit) in enumerate(zip((actual.head_m,actual.hydraulic_w,actual.shaft_w),("m","W","W"))):
                a,b=chr(65+i*2),chr(66+i*2)
                number,exact=d.xlsx._number(Fraction(str(value)))
                self.assertEqual((cells[a+"3"].get("t"),cells[a+"3"].findtext(d._X+"v")),("n",number))
                self.assertEqual((cells[b+"3"].get("t"),cells[b+"3"].findtext(".//"+d._X+"t")),("inlineStr",exact))
                self.assertEqual(cells[a+"2"].findtext(".//"+d._X+"t"),unit)
                self.assertEqual(cells[b+"2"].findtext(".//"+d._X+"t"),unit)
            self.assertFalse(list(root.iter(d._X+"f")))
            summary=z.read("xl/worksheets/sheet1.xml").decode()
            self.assertIn("MODEL_ASSUMPTIONS_NOT_MEASURED",summary)
        # Independent actual editable workbook reader, no file/export effect.
        import sys
        old=sys.path[:]
        try:
            sys.path.append(str(d.pdf._SITE))
            from openpyxl import load_workbook
            w=load_workbook(BytesIO(result.artifact))
            self.assertEqual(w.sheetnames,["Rezumat","Date"])
            self.assertEqual(w["Date"]["A3"].data_type,"n")
            self.assertEqual(w["Date"]["B3"].data_type,"s")
            w["Date"]["A3"]=7
            self.assertEqual(w["Date"]["A3"].value,7)
        finally:sys.path[:]=old
        self.unchanged()

    def test_selected_pptx_actual_editable_terminal_and_scope(self):
        c,scope=self.cap();actual,terminal=http._proof(c,lambda:True)
        with patch.object(http,"_proof",wraps=http._proof) as seen:
            result=d.prepare(c,scope,"PPTX","classic",lambda:True)
            self.assertIs(type(result),d.PresentationReceipt);self.assertEqual(seen.call_count,2)
        self.assertEqual((result.project_id,result.conversation_id,result.mission_id),scope)
        self.assertEqual(result.terminal_sha256,sha256(terminal).hexdigest())
        self.assertEqual(result.artifact_sha256,sha256(result.artifact).hexdigest())
        self.assertFalse(result.export_authority or result.operational_authority)
        self.assertFalse(self.guard.downloadable("report.pptx",result.artifact))
        with ZipFile(BytesIO(result.artifact)) as z:
            self.assertFalse(any(n.startswith("ppt/media/") for n in z.namelist()))
            root=ET.fromstring(z.read("ppt/slides/slide3.xml"))
            rows=tuple(tuple("".join(t.text or "" for t in cell.iter(d._A+"t")) for cell in row.iter(d._A+"tc"))
                       for row in root.iter(d._A+"tr"))
            self.assertEqual(tuple(r[1:] for r in rows[1:]),tuple(zip(
                map(str,(actual.head_m,actual.hydraulic_w,actual.shaft_w)),("m","W","W"))))
            self.assertIn("MODEL_ASSUMPTIONS_NOT_MEASURED",z.read("ppt/slides/slide2.xml").decode())
        import sys
        old=sys.path[:]
        try:
            sys.path.append(str(d.pdf._SITE))
            from pptx import Presentation
            deck=Presentation(BytesIO(result.artifact))
            self.assertEqual(len(deck.slides),5)
            tables=[s.table for s in deck.slides[2].shapes if s.has_table]
            self.assertEqual(len(tables),1)
            self.assertEqual(tables[0].cell(1,1).text.replace("\n",""),str(actual.head_m))
            tables[0].cell(1,1).text="7"
            self.assertEqual(tables[0].cell(1,1).text,"7")
        finally:sys.path[:]=old
        self.unchanged()

    def test_new_office_unknown_style_foreign_scope_before_proof(self):
        c,scope=self.cap()
        with patch.object(http,"_proof") as proof:
            for fmt in ("XLSX","PPTX"):
                for pair,tpl in ((scope,"audit"),(scope,"../classic"),((self.q,self.c,self.mid),"classic")):
                    self.assertEqual(d.prepare(c,pair,fmt,tpl,lambda:True),d.HOLD)
            proof.assert_not_called()
        for fmt in ("XLSX","PPTX"):
            self.assertEqual(d.prepare(c,scope,fmt,"classic",lambda:False),d.HOLD)
        authority._STOP.set()
        for fmt in ("XLSX","PPTX"):
            self.assertEqual(d.prepare(c,scope,fmt,"classic",lambda:True),d.HOLD)

    def test_new_office_canonical_header_and_trailer_mutations_hold(self):
        c,scope=self.cap();proof,_=http._proof(c,lambda:True);data=d._report(proof)
        workbook=d._workbook(data,proof)
        xl=d.xlsx.build_xlsx(workbook).xlsx;pp=d.pptx.build_pptx(data).pptx
        for pristine,check in ((xl,lambda raw:d._xlsx_parts(raw,workbook)),
                               (pp,lambda raw:d._pptx_parts(raw,data,5))):
            self.assertTrue(check(pristine))
            central=int.from_bytes(pristine[-6:-2],"little")
            for offset in (4,6,8,10,12,14,18,22,central+4,central+6,central+36):
                changed=bytearray(pristine);changed[offset]^=1
                with self.assertRaises(ValueError):check(bytes(changed))
            with self.assertRaises(ValueError):check(pristine+b"synthetic extra")
        for fmt,module,name,field in (("XLSX",d.xlsx,"build_xlsx","xlsx"),("PPTX",d.pptx,"build_pptx","pptx")):
            old=getattr(module,name)
            def corrupt(*a,**kw):
                result=old(*a,**kw);changed=bytearray(getattr(result,field));changed[6]^=1;raw=bytes(changed)
                return replace(result,**{field:raw,"sha256":sha256(raw).hexdigest()})
            with patch.object(module,name,side_effect=corrupt):
                self.assertEqual(d.prepare(c,scope,fmt,"classic",lambda:True),d.HOLD)
        self.unchanged()

    def test_new_office_logical_and_after_generation_secret_hold(self):
        c,scope=self.cap()
        self.secrets.add("Putere hidraulică")
        with patch.object(d.xlsx,"build_xlsx") as xl,patch.object(d.pptx,"build_pptx") as pp:
            for fmt in ("XLSX","PPTX"):
                self.assertEqual(d.prepare(c,scope,fmt,"classic",lambda:True),d.HOLD)
            xl.assert_not_called();pp.assert_not_called()
        self.secrets.remove("Putere hidraulică")
        for fmt,module,name,secret in (("XLSX",d.xlsx,"build_xlsx","Sursă exactă:"),
                                        ("PPTX",d.pptx,"build_pptx","Metrics table")):
            old=getattr(module,name)
            def add(*a,**kw):
                result=old(*a,**kw);self.secrets.add(secret);return result
            with patch.object(module,name,side_effect=add):
                self.assertEqual(d.prepare(c,scope,fmt,"classic",lambda:True),d.HOLD)
            self.secrets.remove(secret)
        self.unchanged()

    def test_new_office_late_stop_and_terminal_drift_hold(self):
        c,scope=self.cap();actual=d.xlsx.build_xlsx
        def drift(*a,**kw):
            value=actual(*a,**kw)
            (self.artifacts/"result.txt").write_bytes(b"synthetic tamper")
            return value
        with patch.object(d.xlsx,"build_xlsx",side_effect=drift):
            self.assertEqual(d.prepare(c,scope,"XLSX","classic",lambda:True),d.HOLD)
        # This capture is now stale; terminal proof still refuses before any
        # presentation, never replay or repair the result.
        with patch.object(d.pptx,"build_pptx") as render:
            self.assertEqual(d.prepare(c,scope,"PPTX","classic",lambda:True),d.HOLD)
            render.assert_not_called()

    def test_selected_pptx_late_stop_after_generation(self):
        c,scope=self.cap();actual=d.pptx.build_pptx
        def stop(*a,**kw):
            value=actual(*a,**kw);authority._STOP.set();return value
        with patch.object(d.pptx,"build_pptx",side_effect=stop):
            self.assertEqual(d.prepare(c,scope,"PPTX","classic",lambda:True),d.HOLD)

    def test_new_office_valid_zip_changed_logical_value_and_hash_hold(self):
        from zipfile import ZipInfo,ZIP_STORED
        c,scope=self.cap();proof,_=http._proof(c,lambda:True);data=d._report(proof)
        for fmt,module,name,field,member,argument in (
            ("XLSX",d.xlsx,"build_xlsx","xlsx","xl/worksheets/sheet1.xml",d._workbook(data,proof)),
            ("PPTX",d.pptx,"build_pptx","pptx","ppt/slides/slide3.xml",data)):
            result=getattr(module,name)(argument);out=BytesIO()
            with ZipFile(BytesIO(getattr(result,field))) as source,ZipFile(out,"w",compression=ZIP_STORED) as target:
                for n in source.namelist():
                    value=source.read(n)
                    if n==member:
                        # Valid XML edit; all structural ZIP checksums
                        # recomputed. Exact generator equality still fails.
                        self.assertIn(b"Putere hidraulic",value)
                        value=value.replace(b"Putere hidraulic",b"Putere hidrauliX",1)
                    info=ZipInfo(n,(1980,1,1,0,0,0));info.compress_type=ZIP_STORED
                    if fmt=="XLSX":info.create_system=3;info.external_attr=0o600<<16
                    target.writestr(info,value)
            raw=out.getvalue()
            with ZipFile(BytesIO(raw)) as z:
                self.assertIsNone(z.testzip())
                self.assertIn(b"Putere hidrauliX",z.read(member))
                ET.fromstring(z.read(member))
            corrupt=replace(result,**{field:raw,"sha256":sha256(raw).hexdigest()})
            with patch.object(module,name,return_value=corrupt) as render:
                self.assertEqual(d.prepare(c,scope,fmt,"classic",lambda:True),d.HOLD)
                render.assert_called_once()
        self.unchanged()

    def test_revalidate_fresh_all_four_formats_same_pin(self):
        import sys
        c,scope=self.cap();http._proof(c,lambda:True)
        for fmt in ('DOCX','XLSX','PPTX','PDF'):
            with self.subTest(fmt=fmt):
                old=sys.path[:]
                try:
                    if fmt=='PDF':sys.path[:]=list(d.pdf._CLEAN_PATH)
                    initial=d.prepare(c,scope,fmt,'classic',lambda:True)
                    self.assertIs(type(initial),d.PresentationReceipt)
                    final=d.revalidate(c,initial,lambda:True)
                    self.assertIs(type(final),d.PresentationReceipt)
                    self.assertIsNot(final,initial);self.assertEqual(d._receipt_fields(final),d._receipt_fields(initial))
                    self.assertFalse(final.export_authority or final.operational_authority)
                    self.assertFalse(self.guard.downloadable('report.'+fmt.lower(),final.artifact))
                finally:sys.path[:]=old
        self.unchanged()

    def test_revalidate_forged_primitives_before_protected_read(self):
        c,scope=self.cap();prior=d.prepare(c,scope,'DOCX','audit',lambda:True)
        self.assertIs(type(prior),d.PresentationReceipt)
        class HostileString(str):
            def __eq__(self,other):raise AssertionError('custom equality')
            def __hash__(self):raise AssertionError('custom hash')
        class HostileBytes(bytes):
            def __eq__(self,other):raise AssertionError('custom equality')
        forged=(None,replace(prior,format=HostileString('DOCX')),replace(prior,artifact=HostileBytes(prior.artifact)),
                replace(prior,version='wrong'),replace(prior,format='OTHER'),replace(prior,template_id='../classic'),
                replace(prior,format='XLSX',template_id='audit'),replace(prior,project_id='a'),
                replace(prior,terminal_sha256='0'*63),replace(prior,bytes_count=True),
                replace(prior,bytes_count=d.docx.MAX_DOCX_BYTES+1),replace(prior,artifact_sha256='0'*64),
                replace(prior,operational_authority=True),replace(prior,export_authority=0),
                replace(prior,artifact=b'x'),replace(prior,project_id=self.q))
        with patch.object(http,'_proof',side_effect=AssertionError('protected proof')) as proof:
            for value in forged:self.assertEqual(d.revalidate(c,value,lambda:True),d.HOLD)
            proof.assert_not_called()
        # Syntactically valid but unrelated terminal/artifact: actual recompute mismatch.
        raw=prior.artifact+b'x'
        self.assertEqual(d.revalidate(c,replace(prior,terminal_sha256='1'*64),lambda:True),d.HOLD)
        self.assertEqual(d.revalidate(c,replace(prior,artifact=raw,bytes_count=len(raw),artifact_sha256=sha256(raw).hexdigest()),lambda:True),d.HOLD)
        self.unchanged()

    def test_revalidate_final_callback_secret_drift_withholds(self):
        c,scope=self.cap();prior=d.prepare(c,scope,'DOCX','classic',lambda:True)
        self.assertIs(type(prior),d.PresentationReceipt);actual=d.prepare;finished=False
        def observe(*args):
            nonlocal finished
            value=actual(*args);finished=True;return value
        def current():
            if finished:self.secrets.add('Pagina ')
            return True
        with patch.object(d,'prepare',side_effect=observe) as prepared:
            self.assertEqual(d.revalidate(c,prior,current),d.HOLD);self.assertEqual(prepared.call_count,2)
        self.unchanged()

    def test_revalidate_final_callback_terminal_drift_and_stop_withhold(self):
        c,scope=self.cap();prior=d.prepare(c,scope,'PPTX','classic',lambda:True)
        self.assertIs(type(prior),d.PresentationReceipt);actual=d.prepare;finished=False
        def observe(*args):
            nonlocal finished
            value=actual(*args);finished=True;return value
        def current():
            if finished:(self.artifacts/'result.txt').write_bytes(b'synthetic late drift')
            return True
        with patch.object(d,'prepare',side_effect=observe):self.assertEqual(d.revalidate(c,prior,current),d.HOLD)
        authority._STOP.set();self.assertEqual(d.revalidate(c,prior,lambda:True),d.HOLD)

    def test_revalidate_final_owner_observation_secret_drift_withholds(self):
        c,scope=self.cap();prior=d.prepare(c,scope,'DOCX','classic',lambda:True)
        self.assertIs(type(prior),d.PresentationReceipt)
        actual=http._proof;observe=self.cr.observe_history;observations=0;proofs=0
        def counted(*args):
            nonlocal proofs
            proofs+=1;return actual(*args)
        def late():
            nonlocal observations
            result=observe()
            if proofs==4:
                self.secrets.add('Pagina ');observations+=1
            return result
        with patch.object(http,'_proof',side_effect=counted),patch.object(self.cr,'observe_history',side_effect=late):
            result=d.revalidate(c,prior,lambda:True)
        self.assertEqual(proofs,4);self.assertGreater(observations,0)
        self.assertEqual(result,d.HOLD)
        self.unchanged()
