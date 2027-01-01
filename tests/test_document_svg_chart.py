"""Pure SVG structural and numeric regression, no renderer dependency."""
from dataclasses import replace
from decimal import localcontext, ROUND_UP
from fractions import Fraction as F
from hashlib import sha256
import re
import unittest
from unittest.mock import patch
from xml.etree import ElementTree as ET
import document_pdf_report as d
import document_svg_chart as s
from test_document_pdf_chart import chart
from test_document_png_chart import dense_chart
NS='{http://www.w3.org/2000/svg}'
class SvgTests(unittest.TestCase):
    def root(self,c):
        r=s.build_svg(c);self.assertIs(type(r),s.SvgResult)
        self.assertEqual((r.width,r.height),(1400,900));self.assertTrue(0<len(r.svg)<=s.MAX_SVG_BYTES)
        self.assertEqual(r.sha256,sha256(r.svg).hexdigest());root=ET.fromstring(r.svg)
        self.assertEqual(root.tag,NS+'svg');self.assertEqual(root.attrib,{'width':'1400','height':'900','viewBox':'0 0 1400 900','{http://www.w3.org/XML/1998/namespace}space':'preserve'})
        schema={'path':{'d','fill','stroke','stroke-width','stroke-linejoin','stroke-linecap'},'line':{'x1','y1','x2','y2','stroke','stroke-width'},'text':{'x','y','font-family','font-size','font-weight','text-anchor','fill'}}
        for e in root:
            tag=e.tag.removeprefix(NS);self.assertIn(tag,schema);self.assertLessEqual(set(e.attrib),schema[tag]);self.assertEqual(len(e),0)
            self.assertNotIn('url(',str(e.attrib).lower())
            if tag=='text':self.assertEqual(e.attrib['font-family'],'sans-serif')
        for bad in (b'<!DOCTYPE',b'<!ENTITY',b'<?',b'href=',b'url(',b'<script',b'<style',b'<image',b'<foreignObject',b'<metadata'):self.assertNotIn(bad,r.svg)
        return r,root
    def series(self,root):return [e for e in root.findall(NS+'path') if e.attrib.get('fill')=='none']
    def nodes(self,e):
        raw=e.attrib['d'];nodes=re.findall(r'([ML])([0-9.]+) ([0-9.]+)',raw)
        self.assertEqual(raw,' '.join(''.join(n[:2])+' '+n[2] for n in nodes));self.assertEqual([x[0] for x in nodes],['M']+['L']*(len(nodes)-1))
        return [(F(x),F(y)) for _,x,y in nodes]
    def test_exact_bytes_structure_and_ticks(self):
        r,root=self.root(chart());self.assertEqual(r,s.build_svg(chart()))
        labels=[e.text for e in root.findall(NS+'text')]
        for v in ('Evoluție sintetică','X: Timp observat (s)','Y: Energie (Wh)','Calcul integral','Diferență contor','0.35','0.7','1.4'):self.assertIn(v,labels)
        self.assertEqual(root[0].attrib,{'d':'M0 0H1400V900H0Z','fill':'#ffffff'})
    def test_dense_every_point_exact_geometry(self):
        for c in (chart(),dense_chart()):
            _,root=self.root(c);paths=self.series(root);allpts=[p for series in c.series for p in series.points]
            xmin,xmax=min(p.x for p in allpts),max(p.x for p in allpts);ymin,ymax=min(p.y for p in allpts),max(p.y for p in allpts)
            nodes=[p for path in paths for p in self.nodes(path)];left,right=min(x for x,y in nodes),max(x for x,y in nodes);top,bottom=min(y for x,y in nodes),max(y for x,y in nodes)
            self.assertEqual(len(paths),len(c.series));self.assertEqual(len(nodes),len(allpts))
            for series,path in zip(c.series,paths):
                xy=self.nodes(path);self.assertEqual(len(xy),len(series.points))
                for (x,y),p in zip(xy,series.points):
                    ex=left+F(p.x-xmin,xmax-xmin)*(right-left);ey=bottom-F(p.y-ymin,ymax-ymin)*(bottom-top)
                    self.assertLessEqual(abs(x-ex),F(1,2*10**6));self.assertLessEqual(abs(y-ey),F(1,2*10**6))
    def test_flat_negative_narrow_decimal_context(self):
        c=chart();flat=replace(c,series=(d.ChartSeries('Zero',(d.ChartPoint(-3,F(-1,3)),d.ChartPoint(0,F(-1,3)))),))
        narrow=replace(c,series=(d.ChartSeries('Exact',(d.ChartPoint(F(10**18,10**9),F(1,10**33)),d.ChartPoint(F(10**18+1,10**9),F(2,10**33)))),))
        for value in (flat,narrow):
            r,root=self.root(value);labels=[e.text for e in root.findall(NS+'text')];self.assertTrue(any(t.startswith('~') for t in labels))
            self.assertTrue(all('/' not in t for t in labels if t.startswith('~')))
            with localcontext() as ctx:
                ctx.prec=1;ctx.rounding=ROUND_UP;ctx.Emax=2;ctx.Emin=-2;self.assertEqual(r,s.build_svg(value))
        self.assertEqual(s._tick(F(7,20)),'0.35');self.assertEqual(s._tick(F(1,3)),'~0.333333333')
        self.assertEqual(len({y for x,y in self.nodes(self.series(self.root(flat)[1])[0])}),1)
    def test_literal_escape_glyph(self):
        c=replace(chart(),title='</text><script onload="x">&  ăîΩ');r,root=self.root(c)
        self.assertIn(c.title,''.join(e.text for e in root.findall(NS+'text')));self.assertIn(b'&lt;/text&gt;',r.svg);self.assertIn(b'&amp;',r.svg)
        self.assertFalse(any('onload' in e.attrib for e in root.iter()));self.assertIs(type(s.build_svg(replace(c,title='ǱѾ'))),d.Refused)
    def test_invalid_refused_before_geometry(self):
        c=chart();a=c.series[0];bad=(None,replace(c,title='www.invalid'),replace(c,title='x\ud800'),replace(c,title='x\u202e'),replace(c,series=(replace(a,points=(d.ChartPoint(True,0),d.ChartPoint(1,2))),)),replace(c,series=(replace(a,points=(d.ChartPoint(0,0),d.ChartPoint(1,float('nan')))),)),replace(c,series=(replace(a,points=(d.ChartPoint(0,0),d.ChartPoint(0,2))),)),replace(c,series=(replace(a,points=tuple(d.ChartPoint(i,0) for i in range(513))),)))
        with patch.object(d,'_chart_geometry') as geometry:
            for value in bad:self.assertIs(type(s.build_svg(value)),d.Refused)
            geometry.assert_not_called()
    def test_maximum_text_never_truncated(self):
        c=replace(chart(),title='W'*90,x_label='@'*60,x_unit='W'*20,y_label='@'*60,y_unit='Ω'*20,series=(replace(chart().series[0],label='@'*80),replace(chart().series[1],label='W'*80)))
        result=s.build_svg(c)
        if type(result) is d.Refused:self.assertEqual(result.reason,'LAYOUT')
        else:
            _,root=self.root(c);texts=''.join(e.text for e in root.findall(NS+'text'))
            for label in (c.title,c.x_label,c.x_unit,c.y_label,c.y_unit,*[a.label for a in c.series]):self.assertIn(label,texts)

    def test_word_wrap_preserves_spaces_and_whole_tokens(self):
        title='Evoluție sintetică a parametrului monitorizat'
        self.assertEqual(s._wrap(title,34,1300),('Evoluție sintetică a ','parametrului monitorizat'))
        for value in (title,'  două  cuvinte  ','W'*90,'a  '+'@'*48+'  z','Limite exacte X: 0 .. 320001234567/10000000; Y: 0 .. 11234567/8932.'):
            rows=s._wrap(value,34,1300)
            self.assertEqual(''.join(rows),value);self.assertTrue(all(0<len(row)<=31 for row in rows))
        _,root=self.root(replace(chart(),title=title))
        self.assertEqual([e.text for e in root.findall(NS+'text') if e.attrib['font-size']=='34'],list(s._wrap(title,34,1300)))

    def test_fractional_extent_five_distinct_labels_and_geometry(self):
        for end in (F(320001234567,10**7),F(3200001,101),F(3333333,103)):
            c=d.LineChart('Evoluție sintetică a parametrului monitorizat','Timp','s','Energie','Wh',(d.ChartSeries('Calcul',(d.ChartPoint(0,0),d.ChartPoint(end/3,F(1,3)),d.ChartPoint(end,F(11234567,8932)))),))
            r,root=self.root(c);texts=root.findall(NS+'text');axis_y=max(F(e.attrib['y']) for e in texts if e.attrib['font-size']=='16')
            labels=[e.text for e in texts if e.attrib['font-size']=='16' and F(e.attrib['y'])==axis_y]
            self.assertEqual(len(labels),5);self.assertEqual(len({s._label_value(label) for label in labels}),5)
            self.assertTrue(any(label.startswith('~') for label in labels));self.assertIn(str(end),''.join(e.text for e in texts))
            nodes=self.nodes(self.series(root)[0]);self.assertEqual(len(nodes),3)
            self.assertLessEqual(abs(nodes[1][0]-(nodes[0][0]+(nodes[2][0]-nodes[0][0])/3)),F(1,2*10**6))
            self.assertEqual(r,s.build_svg(c))
        narrow=s._x_ticks(F(10**18,10**9),F(10**18+1,10**9),236,1350)
        self.assertEqual(len(narrow),1)
        self.assertEqual(s._label_value('1'),s._label_value('~1'))
