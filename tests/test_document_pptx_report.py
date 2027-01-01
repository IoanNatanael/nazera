"""Synthetic pure OOXML, independent editable package parser and strict negative cases."""
from dataclasses import replace
from hashlib import sha256
from io import BytesIO
from unittest import TestCase
from unittest.mock import patch
from xml.etree import ElementTree as ET
from zipfile import ZipFile
import posixpath
import document_pdf_report as d
import document_pptx_report as p


def sample():
    return d.Report('Analiză tehnică','Exemplu sintetic de prezentare',
        (d.Section('Rezumat',('Date sintetice: ă â î ș ț. <script>literal & text</script>.','Nicio măsurare fizică.')),
         d.Section('Metodă',('Ipoteze explicite; rezultate demonstrative.',))),
        (d.Metric('Tensiune','12,0','V'),d.Metric('Curent','0,100','A')),
        'Sursă sintetică, fără date reale.',('Nu se deduce autonomia.','Nu se validează hardware fizic.'))


class PptxTests(TestCase):
    def test_independent_parser_editable_native_table_and_text(self):
        from pptx import Presentation
        r=p.build_pptx(sample());self.assertIs(type(r),p.PptxResult)
        self.assertEqual(r,p.build_pptx(sample()));self.assertEqual(r.sha256,sha256(r.pptx).hexdigest())
        deck=Presentation(BytesIO(r.pptx));self.assertEqual(len(deck.slides),6)
        self.assertEqual((deck.slide_width,deck.slide_height),(12192000,6858000))
        shapes=[s for slide in deck.slides for s in slide.shapes]
        text=''.join(s.text.replace('\n','') for s in shapes if s.has_text_frame)
        self.assertIn('ă â î ș ț. <script>literal & text</script>.',text)
        self.assertIn('Sursă sintetică, fără date reale.',text)
        self.assertIn('Nu se deduce autonomia.',text)
        tables=[s.table for s in shapes if s.has_table];self.assertEqual(len(tables),1)
        t=tables[0];self.assertEqual(t.cell(1,0).text,'Tensiune');self.assertEqual(t.cell(2,1).text,'0,100')
        t.cell(1,1).text='13,0';title=next(s for s in shapes if s.has_text_frame and s.text=='Analiză tehnică');title.text='Titlu editat'
        out=BytesIO();deck.save(out);again=Presentation(BytesIO(out.getvalue()))
        self.assertEqual(again.slides[0].shapes[1].text,'Titlu editat')
        self.assertEqual(next(s.table for slide in again.slides for s in slide.shapes if s.has_table).cell(1,1).text,'13,0')

    def test_exact_internal_package_relationships_and_no_active_parts(self):
        r=p.build_pptx(sample());self.assertLessEqual(len(r.pptx),p.MAX_PPTX_BYTES)
        with ZipFile(BytesIO(r.pptx)) as z:
            names=z.namelist();self.assertEqual(len(names),len(set(names)));self.assertIsNone(z.testzip())
            self.assertEqual(len(names),9+2*r.slides)
            for name in names:
                self.assertNotIn('..',name.split('/'));self.assertFalse(name.startswith('/'))
                self.assertFalse(any(n in name.lower() for n in ('vba','activex','embedding','media','notes','custom','chart')))
                root=ET.fromstring(z.read(name))
                for item in root.iter():
                    local=item.tag.rsplit('}',1)[-1]
                    self.assertNotIn(local,('hlinkClick','hlinkMouseOver','oleObj','video','audio','control','action'))
                    if local=='Relationship':
                        self.assertNotIn('TargetMode',item.attrib)
                        target=item.get('Target');self.assertNotIn(':',target)
                        base='' if name=='_rels/.rels' else name.split('/_rels/')[0]
                        self.assertIn(posixpath.normpath(posixpath.join(base,target)),names)
                    if local in ('off','ext'):
                        for value in item.attrib.values():self.assertGreaterEqual(int(value),0)

    def test_metric_pagination_and_no_silent_truncation(self):
        from pptx import Presentation
        rows=tuple(d.Metric(f'Mărime {i}',str(i),'V') for i in range(13))
        out=p.build_pptx(replace(sample(),metrics=rows));self.assertIs(type(out),p.PptxResult)
        deck=Presentation(BytesIO(out.pptx));tables=[s.table for slide in deck.slides for s in slide.shapes if s.has_table]
        self.assertEqual(len(tables),3)
        actual=[(t.cell(i,0).text,t.cell(i,1).text,t.cell(i,2).text) for t in tables for i in range(1,len(t.rows))]
        self.assertEqual(actual,[(m.label,m.value,m.unit) for m in rows])

    def test_invalid_or_overlong_data_refused_before_packaging(self):
        r=sample()
        for data in (None,replace(r,title=''),replace(r,title='\u202e bad'),replace(r,source_note='https://invalid.example'),
                     replace(r,title='W'*120),replace(r,sections=(d.Section('A',('x'*300,)),)),
                     replace(r,metrics=(d.Metric('X'*80,'1','V'),)),replace(r,assumptions=('x'*300,)),
                     replace(r,title='Unsupported 🦄'),replace(r,sections=[])):
            with self.subTest(data_type=type(data)),patch.object(p,'_parts',side_effect=AssertionError('package must not be built')):
                self.assertIs(type(p.build_pptx(data)),p.Refused)
        with patch.object(p,'MAX_SLIDES',2):self.assertEqual(p.build_pptx(r),p.Refused('SLIDE_LIMIT'))
        with patch.object(p,'MAX_PPTX_BYTES',1):self.assertEqual(p.build_pptx(r),p.Refused('LIMIT'))

    def test_pure_generator_no_resource_or_process_calls(self):
        with patch('builtins.open',side_effect=AssertionError('file forbidden')),patch('os.open',side_effect=AssertionError('file forbidden')),\
             patch('socket.socket',side_effect=AssertionError('network forbidden')),patch('subprocess.Popen',side_effect=AssertionError('process forbidden')):
            self.assertIs(type(p.build_pptx(sample())),p.PptxResult)

    def test_adversarial_glyph_width_and_dense_editable_text(self):
        from pptx import Presentation
        r=sample()
        for glyph in ('Ǳ','Ѿ'):
            self.assertEqual(p.build_pptx(replace(r,sections=(d.Section('Rezumat',(glyph*42,)),))),p.Refused('GLYPH'))
        dense='@'*42+'W'*42+' ăâîșț ° ± × ÷ ≤ ≥ ≈ µ μ Ω ρ Δ Σ π ² ³'
        data=replace(r,sections=(d.Section('Rezumat',(dense,)),),metrics=(d.Metric('W'*30,'@'*25,'Ω'*15),))
        out=p.build_pptx(data);self.assertIs(type(out),p.PptxResult)
        deck=Presentation(BytesIO(out.pptx));body=next(s for slide in deck.slides for s in slide.shapes if s.has_text_frame and s.text.replace('\n','')==dense)
        self.assertEqual(body.text.replace('\n',''),dense)
        self.assertGreater(len(body.text_frame.paragraphs),1)
        for para in body.text_frame.paragraphs:
            self.assertLessEqual(len(para.text)*20*12700*115,body.width*100)
        table=next(s.table for slide in deck.slides for s in slide.shapes if s.has_table)
        for i,value in enumerate(('W'*30,'@'*25,'Ω'*15)):
            cell=table.cell(1,i);self.assertEqual(cell.text.replace('\n',''),value)
            for para in cell.text_frame.paragraphs:
                self.assertLessEqual(len(para.text)*16*12700*115,(table.columns[i].width-200000)*100)


class ChartSlides(TestCase):
    def test_actual_qualified_charts_internal_images_and_native_editability(self):
        import sys
        from test_document_pdf_chart import chart
        from document_png_chart import build_png, PngResult
        c=chart()
        with patch.object(sys,'path',list(d._CLEAN_PATH)):
            image=build_png(c);self.assertIs(type(image),PngResult)
            result=p.build_pptx(sample(),charts=(c,c));self.assertIs(type(result),p.PptxResult)
            self.assertEqual(result,p.build_pptx(sample(),charts=(c,c)))
        self.assertEqual(result.slides,8)
        with ZipFile(BytesIO(result.pptx)) as z:
            media=[name for name in z.namelist() if '/media/' in name]
            self.assertEqual(media,['ppt/media/chart1.png','ppt/media/chart2.png'])
            for i,name in enumerate(media,1):
                self.assertEqual(z.read(name),image.png)
                slide=6+i;rels=ET.fromstring(z.read(f'ppt/slides/_rels/slide{slide}.xml.rels'))
                self.assertEqual([x.get('Target') for x in rels],['../slideLayouts/slideLayout1.xml',f'../media/chart{i}.png'])
                self.assertTrue(all('TargetMode' not in x.attrib for x in rels))
                xml=ET.fromstring(z.read(f'ppt/slides/slide{slide}.xml'));self.assertEqual(len(xml.findall('.//{'+p.P+'}pic')),1)
                self.assertNotIn(c.title,z.read(f'ppt/slides/slide{slide}.xml').decode())
        from pptx import Presentation
        deck=Presentation(BytesIO(result.pptx));self.assertEqual(len(deck.slides),8)
        for slide in list(deck.slides)[-2:]:
            pic=slide.shapes[0];self.assertEqual((pic.width,pic.height),(9240000,5940000))
            self.assertEqual(pic.image.blob,image.png);self.assertEqual(pic.width*900,pic.height*1400)
            self.assertIn('raster static',slide.shapes[1].text)
        table=next(s.table for slide in deck.slides for s in slide.shapes if s.has_table)
        table.cell(1,1).text='13,0';out=BytesIO();deck.save(out)
        again=Presentation(BytesIO(out.getvalue()));self.assertEqual(next(s.table for slide in again.slides for s in slide.shapes if s.has_table).cell(1,1).text,'13,0')

    def test_default_exact_bytes_and_chart_refusals(self):
        import sys
        from test_document_pdf_chart import chart
        c=chart();self.assertEqual(p.build_pptx(sample()).sha256,'f4db551381436c2c8f7b2f284cd40c0f239994638561fdd6fc18478f4705f520')
        self.assertEqual(p.build_pptx(sample(),charts=()),p.build_pptx(sample()))
        with patch.object(p.png,'build_png',side_effect=AssertionError('invalid before render')):
            for bad in ([c],(c,c,c,c),(None,), (replace(c,title='https://invalid.example'),)):
                self.assertIs(type(p.build_pptx(sample(),charts=bad)),p.Refused)
            with patch.object(p,'MAX_SLIDES',6):self.assertEqual(p.build_pptx(sample(),charts=(c,)),p.Refused('SLIDE_LIMIT'))
        # Unqualified ambient path refused by existing host; no fallback.
        self.assertNotEqual(tuple(sys.path),d._CLEAN_PATH)
        self.assertEqual(p.build_pptx(sample(),charts=(c,)),p.Refused('CHART_HOLD'))

    def test_malformed_renderer_output_not_packaged(self):
        from test_document_pdf_chart import chart
        from document_png_chart import PngResult
        import struct,zlib
        def chunk(kind,payload):return struct.pack('>I',len(payload))+kind+payload+struct.pack('>I',zlib.crc32(kind+payload)&0xffffffff)
        header=chunk(b'IHDR',struct.pack('>IIBBBBB',1400,900,8,2,0,0,0))
        invalid=b'\x89PNG\r\n\x1a\n'+header+chunk(b'tEXt',b'unsafe')+chunk(b'IDAT',b'x')+chunk(b'IEND',b'')
        for value in (b'raw',PngResult(invalid,1400,900,sha256(invalid).hexdigest()),
                      PngResult(invalid,1400,900,'0'*64),PngResult(invalid,1,1,sha256(invalid).hexdigest())):
            with patch.object(p.png,'build_png',return_value=value),patch.object(p,'_parts',side_effect=AssertionError('no package')):
                self.assertEqual(p.build_pptx(sample(),charts=(chart(),)),p.Refused('CHART_FORMAT'))

    def test_crc_valid_malformed_or_noncanonical_idat_refused(self):
        from test_document_pdf_chart import chart
        from document_png_chart import PngResult
        import struct,zlib
        def chunk(kind,payload):return struct.pack('>I',len(payload))+kind+payload+struct.pack('>I',zlib.crc32(kind+payload)&0xffffffff)
        header=chunk(b'IHDR',struct.pack('>IIBBBBB',1400,900,8,2,0,0,0));end=chunk(b'IEND',b'')
        size=900*(1400*3+1);rows=bytes(size);valid=zlib.compress(rows,9)
        streams=(b'not a zlib stream',zlib.compress(rows+b'\0',9),zlib.compress(rows[:-1],9),
                 valid+b'trailing',valid[:-1],valid+valid,zlib.compress(b'\1'+rows[1:],9),zlib.compress(rows,1))
        for stream in streams:
            raw=b'\x89PNG\r\n\x1a\n'+header+chunk(b'IDAT',stream)+end
            value=PngResult(raw,1400,900,sha256(raw).hexdigest())
            with self.subTest(stream_length=len(stream)),patch.object(p.png,'build_png',return_value=value),patch.object(p,'_parts',side_effect=AssertionError('no package')):
                self.assertEqual(p.build_pptx(sample(),charts=(chart(),)),p.Refused('CHART_FORMAT'))
