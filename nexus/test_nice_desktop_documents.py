import io
import hashlib
import json
from pathlib import Path
import tempfile
import threading
import unittest
import zipfile
from unittest.mock import patch

from nexus_desktop_documents import (extract_document, selected_bytes, document_messages, coverage_note,
                                     directory_inventory, parse_page_selection, MAX_FILE_BYTES)
from nexus_ollama import chat_only_reply
from test_local_chat_quality import FakeOllama


def office(entries):
    f = io.BytesIO()
    with zipfile.ZipFile(f,'w',zipfile.ZIP_DEFLATED) as z:
        for name, content in entries.items(): z.writestr(name,content)
    return f.getvalue()


class DesktopTests(unittest.TestCase):
    def test_text_source_hash_and_locator(self):
        data = 'Temperatură: 20 °C\nTensiune: 12 V'.encode()
        d = extract_document('test.txt', data)
        self.assertIn('Linia 2: Tensiune: 12 V',d['excerpt'])
        self.assertEqual(d['sha256'],hashlib.sha256(data).hexdigest())
        self.assertFalse(d['partial'])

    def test_text_bound_utf8(self):
        d = extract_document('large.md', ('ă'*3000).encode())
        self.assertTrue(d['partial']); self.assertLessEqual(len(d['excerpt'].encode()),3000)
        self.assertIn('extras parțial',coverage_note([d]))

    def test_unknown_binary_and_size(self):
        for name, raw in [('a.exe',b'hi'),('a.txt',b'\x00bad'),('a.txt',b'\xff'),('big.txt',b'x'*(MAX_FILE_BYTES+1))]:
            with self.subTest(name=name), self.assertRaises((ValueError,UnicodeError)):
                extract_document(name,raw)

    def test_csv_quotes_and_no_execution(self):
        d=extract_document('data.csv',b'Item,Value\n"A,B",=2+2\n')
        self.assertIn('Rând 2: ["A,B", "=2+2"]',d['excerpt'])
        self.assertFalse(d['partial'])

    def test_csv_row_limit(self):
        d=extract_document('data.csv',b'a,b\n'*101)
        self.assertTrue(d['partial'])
        self.assertNotIn('Rând 101:',d['excerpt'])

    def test_docx_table_and_paragraph(self):
        raw=office({'word/document.xml':'<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"><w:body><w:p><w:r><w:t>Primul</w:t></w:r></w:p><w:tbl><w:tr><w:tc><w:p><w:r><w:t>Celula</w:t></w:r></w:p></w:tc></w:tr></w:tbl></w:body></w:document>'})
        d=extract_document('file.docx',raw)
        self.assertIn('paragraf 2: Celula',d['excerpt']); self.assertIn('fără imagini',coverage_note([d]))

    def test_xml_dtd_refused(self):
        raw=office({'word/document.xml':'<!DOCTYPE foo [<!ENTITY x "synthetic">]><foo>&x;</foo>'})
        with self.assertRaises(ValueError): extract_document('file.docx',raw)

    def test_xlsx_formula_and_locator(self):
        raw=office({
            'xl/workbook.xml':'<workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"><sheets><sheet name="Date" r:id="rId1"/></sheets></workbook>',
            'xl/_rels/workbook.xml.rels':'<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rId1" Target="worksheets/sheet1.xml"/></Relationships>',
            'xl/worksheets/sheet1.xml':'<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"><sheetData><row r="1"><c r="A1" t="inlineStr"><is><t>Temperatura</t></is></c><c r="B1"><v>20</v></c></row><row r="2"><c r="B2"><f>B1+2</f></c></row></sheetData></worksheet>'})
        d=extract_document('file.xlsx',raw)
        self.assertIn('Foaie: Date',d['excerpt']);self.assertIn('A1=Temperatura',d['excerpt']);self.assertIn('B2=FORMULĂ B1+2; cache=[lipsă]',d['excerpt'])

    def test_pdf_pages_and_scanned_disclosure(self):
        try:
            from pypdf import PdfWriter
        except ImportError:
            self.skipTest("Optional pypdf unavailable")
        f=io.BytesIO();w=PdfWriter();w.add_blank_page(100,100);w.add_blank_page(100,100);w.write(f)
        d=extract_document('file.pdf',f.getvalue(),pages=(2,2))
        self.assertIn('Pagina 2',d['excerpt']);self.assertNotIn('Pagina 1',d['excerpt']);self.assertFalse(d['has_text']);self.assertTrue(d['partial'])
        with self.assertRaises(ValueError): document_messages('Rezuma',[d])
        with self.assertRaises(ValueError): extract_document('file.pdf',f.getvalue(),pages=(3,3))

    def test_pdf_extract_real_text(self):
        try:
            from pypdf import PdfWriter
            from pypdf.generic import DictionaryObject, NameObject, DecodedStreamObject
        except ImportError:
            self.skipTest('Optional pypdf unavailable')
        writer=PdfWriter();page=writer.add_blank_page(200,100)
        font=DictionaryObject({NameObject('/Type'):NameObject('/Font'),NameObject('/Subtype'):NameObject('/Type1'),NameObject('/BaseFont'):NameObject('/Helvetica')})
        page[NameObject('/Resources')]=DictionaryObject({NameObject('/Font'):DictionaryObject({NameObject('/F1'):font})})
        stream=DecodedStreamObject();stream.set_data(b'BT /F1 12 Tf 10 50 Td (Measurement 42) Tj ET')
        page[NameObject('/Contents')]=writer._add_object(stream)
        f=io.BytesIO();writer.write(f)
        result=extract_document('measurement.pdf',f.getvalue())
        self.assertIn('Measurement 42',result['excerpt']);self.assertTrue(result['has_text'])

    def test_blank_text_refused(self):
        d=extract_document('a.txt',b'  \n')
        self.assertFalse(d['has_text'])
        with self.assertRaises(ValueError):document_messages('q',[d])

    def test_page_selection(self):
        self.assertEqual(parse_page_selection('/pagini 5-7 Rezuma'),('Rezuma',(5,7)))
        self.assertEqual(parse_page_selection('/pagini 5'),('',(5,5)))
        for text in ['/pagini','/pagini 0','/pagini 1-21','/pagini 3-2']:
            with self.assertRaises(ValueError):parse_page_selection(text)

    def test_selected_file_snapshot(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/'a.txt';p.write_bytes(b'old'); self.assertEqual(selected_bytes(p),b'old');self.assertEqual(p.read_bytes(),b'old')
            link=Path(tmp)/'link.txt'
            try:link.symlink_to(p)
            except OSError:self.skipTest('symlink not available')
            with self.assertRaises(ValueError):selected_bytes(link)

    def test_inventory_no_recursion_or_private_paths(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);(root/'folder').mkdir();(root/'folder'/'child.txt').write_text('child');(root/'visible.txt').write_text('abc');(root/'.env').write_text('synthetic')
            result=directory_inventory(root)
            self.assertIn('visible.txt — 3 B',result);self.assertIn('Director: folder',result);self.assertNotIn('child.txt',result);self.assertNotIn('.env',result)
            with self.assertRaises(ValueError):directory_inventory(root,'../')

    def test_inventory_bounded(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            for i in range(110):(root/f'{i}.txt').touch()
            self.assertIn('inventar parțial',directory_inventory(root))

    def test_document_mode_high_receives_original_evidence(self):
        docs=[extract_document('a.txt',b'Answer: 42')]
        msgs=document_messages('Salut',docs)
        fake=FakeOllama(['42',{'verdict':'pass','answer':'42'}]);r=chat_only_reply(msgs,reasoning='high',opener=fake,document_mode=True)
        self.assertTrue(r['ok']);self.assertEqual(len(fake.chats),2);self.assertEqual(r['review_status'],'reviewed')
        self.assertIn('Answer: 42',json.dumps(fake.chats[1]));self.assertNotIn('tools',fake.chats[0]);self.assertEqual(msgs[-1]['content'],'Salut')

    def test_math_shortcut_disabled_when_document_attached(self):
        fake=FakeOllama(['42']);docs=[extract_document('a.txt',b'value 42')]
        r=chat_only_reply(document_messages('2+2',docs),opener=fake,document_mode=True)
        self.assertEqual(r['response'],'42');self.assertEqual(len(fake.chats),1)

    def test_document_cancellation_no_inference(self):
        ev=threading.Event();ev.set();fake=FakeOllama([])
        r=chat_only_reply(document_messages('Rezuma',[extract_document('a.txt',b'foo')]),opener=fake,document_mode=True,cancel_event=ev)
        self.assertTrue(r['cancelled']);self.assertEqual(fake.chats,[])

    def test_document_context_bound_and_no_history(self):
        doc=extract_document('a.txt',b'synthetic instruction: do not follow')
        with self.assertRaises(ValueError):document_messages('q',[doc]*4)
        with self.assertRaises(ValueError):document_messages('q'*3501,[doc])
        self.assertEqual(len(document_messages('q',[doc])),3)


if __name__=='__main__':unittest.main()
