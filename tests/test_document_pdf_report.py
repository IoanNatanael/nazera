"""Synthetic document rendering; no real report, files or transport."""
from dataclasses import replace
from hashlib import sha256
from io import BytesIO
import unittest
import os
import sys
import builtins
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
import document_pdf_report as d

def sample(long=False):
    sections=(d.Section("Rezumat",("Măsurători sintetice: ă â î ș ț Ă Â Î Ș Ț. <script>literal & text</script>.","Nicio valoare nu reprezintă un test fizic.")),)
    rows=(d.Metric("Tensiune","12,0","V"),d.Metric("Curent","0,100","A"))
    if long:
        sections+=(d.Section("Metodă și observații",tuple(("Text sintetic verificabil. "*48)+f" Rândul {i}." for i in range(7))),)
        rows+=tuple(d.Metric(f"Mărime sintetică {i}","1234567890"*7,"unitate explicită") for i in range(45))
    return d.Report("Analiză tehnică","Raport exclusiv sintetic",sections,rows,
                    "Exemplu sintetic, fără sursă externă.",("Nu se deduce autonomia.","Limitare: nu există date reale."))

class PdfTests(unittest.TestCase):
    def reader(self,result):
        try:from pypdf import PdfReader
        except ImportError:self.skipTest("pypdf optional test dependency unavailable")
        self.assertIs(type(result),d.PdfResult)
        return PdfReader(BytesIO(result.pdf),strict=True)
    def test_00_ambient_code_refused_before_any_renderer_import(self):
        self.assertNotIn("reportlab",sys.modules)
        sentinel="NZ795_AMBIENT_EXECUTED"
        payload=f"import builtins; builtins.{sentinel}=True\n"
        with TemporaryDirectory(dir="/tmp") as directory,patch.dict(os.environ,{"HOME":directory}):
            home=Path(directory)
            for name in (".reportlab_settings",".reportlab_mods"):
                target=home/name;target.write_text(payload)
                self.assertEqual(d.build_pdf(sample()),d.Refused("HOST"))
                self.assertNotIn("reportlab",sys.modules)
                self.assertFalse(hasattr(builtins,sentinel));target.unlink()
            for name in ("reportlab_settings.py","reportlab_mods.py"):
                target=home/name;target.write_text(payload)
                old=sys.path[:]
                try:
                    sys.path.append(directory)
                    self.assertEqual(d.build_pdf(sample()),d.Refused("HOST"))
                    # Independently exercise spec detection, with only this
                    # disposable path temporarily accepted by the unit oracle.
                    with patch.object(d,"_CLEAN_PATH",tuple(sys.path)):
                        self.assertEqual(d.build_pdf(sample()),d.Refused("HOST"))
                finally:sys.path[:]=old
                self.assertNotIn("reportlab",sys.modules)
                self.assertFalse(hasattr(builtins,sentinel));target.unlink()
            alias=home/"aliased-home"
            target=home/"real-home";target.mkdir(mode=0o700)
            alias.symlink_to(target,target_is_directory=True)
            with patch.dict(os.environ,{"HOME":str(alias)}):
                self.assertEqual(d.build_pdf(sample()),d.Refused("HOST"))
                self.assertNotIn("reportlab",sys.modules)
            with patch.dict(os.environ,{"RL_pageCompression":"0"}):
                self.assertEqual(d.build_pdf(sample()),d.Refused("HOST"))
                self.assertNotIn("reportlab",sys.modules)
        with patch.dict(sys.modules,{"reportlab":object()}):
            self.assertEqual(d.build_pdf(sample()),d.Refused("HOST"))
        self.assertNotIn("reportlab",sys.modules)
        self.assertIs(type(d.build_pdf(sample())),d.PdfResult)

    def test_exact_diacritics_literal_text_and_invariant_bytes(self):
        report=sample();result=d.build_pdf(report)
        reader=self.reader(result);self.assertEqual(result,d.build_pdf(report))
        self.assertEqual(result.sha256,sha256(result.pdf).hexdigest())
        text=reader.pages[0].extract_text()
        self.assertIn("ă â î ș ț Ă Â Î Ș Ț",text)
        self.assertIn("<script>literal & text</script>",text)
        self.assertIn("Ipoteze și limitări",text);self.assertIn("Pagina 1",text)
        self.assertIn("12,0",text);self.assertIn("V",text)
    def test_multipage_headers_units_and_complete_rows(self):
        result=d.build_pdf(sample(True));reader=self.reader(result)
        self.assertGreater(result.pages,2);self.assertEqual(result.pages,len(reader.pages))
        self.assertLessEqual(result.pages,d.MAX_PAGES)
        full=""
        for i,page in enumerate(reader.pages,1):
            t=page.extract_text();full+=t
            self.assertIn("NAZERA  /  RAPORT TEHNIC",t)
            self.assertIn(f"Pagina {i}",t)
            self.assertAlmostEqual(float(page.mediabox.width),595.28,places=1)
            self.assertAlmostEqual(float(page.mediabox.height),841.89,places=1)
        for i in range(45):self.assertIn(f"Mărime sintetică {i}",full)
        self.assertIn("Sursă",full);self.assertIn("Nu se deduce autonomia.",full)
    def test_structural_no_active_objects_and_bounded_output(self):
        result=d.build_pdf(sample(True));reader=self.reader(result)
        self.assertLessEqual(len(result.pdf),d.MAX_PDF_BYTES)
        forbidden={"/AA","/OpenAction","/AcroForm","/Names","/JavaScript",
                   "/JS","/URI","/Launch","/EmbeddedFiles","/Annots","/RichMedia"}
        from pypdf.generic import DictionaryObject,ArrayObject,IndirectObject
        seen=set()
        def visit(obj):
            if isinstance(obj,IndirectObject):
                key=(obj.idnum,obj.generation)
                if key in seen:return
                seen.add(key);visit(obj.get_object())
            elif isinstance(obj,DictionaryObject):
                self.assertFalse(forbidden.intersection(obj.keys()))
                for value in obj.values():visit(value)
            elif isinstance(obj,ArrayObject):
                for value in obj:visit(value)
        visit(reader.trailer)
    def test_malformed_refuses_before_renderer(self):
        r=sample()
        cases=(None,replace(r,title=""),replace(r,title="bad\x00"),
               replace(r,title="bad\u202e"),replace(r,title="x"*121),
               replace(r,source_note="https://invalid.example"),
               replace(r,sections=[]),replace(r,metrics=(d.Metric("A","1",""),)),
               replace(r,assumptions=()),replace(r,sections=(d.Section("A",("x"*1801,)),)),
               replace(r,sections=(d.Section("A",("x"*1600,)*11),)))
        with patch.object(d,"_renderer") as renderer:
            for case in cases:self.assertIs(type(d.build_pdf(case)),d.Refused)
            renderer.assert_not_called()
    def test_dependency_font_glyph_and_output_limits_fail_closed(self):
        self.assertIs(type(d.build_pdf(sample())),d.PdfResult)
        import reportlab
        with patch.object(reportlab,"Version","0"):
            self.assertEqual(d.build_pdf(sample()),d.Refused("DEPENDENCY"))
        with patch.object(d,"_FONTS",None),patch.object(d,"_FONT_FILES",
                (("NAZERAD1Fake","/nonexistent/nazera.ttf","0"*64),)):
            self.assertEqual(d.build_pdf(sample()),d.Refused("FONT"))
        self.assertEqual(d.build_pdf(replace(sample(),title="Unsupported 🦄")),d.Refused("GLYPH"))
        with patch.object(d,"MAX_PAGES",1):
            self.assertEqual(d.build_pdf(sample(True)),d.Refused("LIMIT"))
        with patch.object(d,"MAX_PDF_BYTES",1):
            self.assertEqual(d.build_pdf(sample()),d.Refused("LIMIT"))
