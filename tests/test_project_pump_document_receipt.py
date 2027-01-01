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
