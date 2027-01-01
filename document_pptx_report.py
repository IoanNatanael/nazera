"""Bounded editable scientific deck; optional qualified local chart raster only."""
from dataclasses import dataclass
from hashlib import sha256
from io import BytesIO
from textwrap import wrap
from xml.sax.saxutils import escape
from zipfile import ZipFile, ZipInfo, ZIP_STORED
from document_pdf_report import _validate, _Refusal, Refused as ChartRefused
import document_png_chart as png
import struct
import zlib

MAX_SLIDES=20
MAX_PPTX_BYTES=512*1024
MAX_PPTX_CHART_BYTES=MAX_PPTX_BYTES+3*png.MAX_PNG_BYTES
W,H=12192000,6858000
P='http://schemas.openxmlformats.org/presentationml/2006/main'
A='http://schemas.openxmlformats.org/drawingml/2006/main'
R='http://schemas.openxmlformats.org/officeDocument/2006/relationships'
PR='http://schemas.openxmlformats.org/package/2006/relationships'
CT='http://schemas.openxmlformats.org/package/2006/content-types'
D='<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
NS=f'xmlns:p="{P}" xmlns:a="{A}" xmlns:r="{R}"'
INK='25374A'; ACCENT='006B73'; MUTED='566B7B'; LIGHT='EDF4F5'

@dataclass(frozen=True,slots=True)
class PptxResult:
    pptx:bytes
    slides:int
    sha256:str

@dataclass(frozen=True,slots=True)
class Refused:
    reason:str


# Fixed qualified glyph repertoire. On the inspected Arial-compatible
# Liberation Sans regular/bold fonts maximum advance is 1.0152 em; reserve
# 1.15 em for every glyph (including overhang/margin), no runtime font parser.
_GLYPHS=frozenset(chr(i) for i in range(32,127))|frozenset('ĂÂÎȘȚăâîșțŞŢşţ°±×÷−≤≥≈µμΩρΔΣπ²³·…–—')
_GLYPH_WIDTH_PERCENT=115
_EMU_PER_POINT=12700


def _line_budget(cx,size,margin=0):
    return (cx-2*margin)*100//(size*_EMU_PER_POINT*_GLYPH_WIDTH_PERCENT)


def _lines(text,cx,size,maxlines,margin=0):
    if any(c not in _GLYPHS for c in text):raise _Refusal('GLYPH')
    width=_line_budget(cx,size,margin)
    if width<1:raise _Refusal('GEOMETRY')
    lines=wrap(text,width=width,expand_tabs=False,replace_whitespace=False,
               drop_whitespace=False,break_long_words=True,break_on_hyphens=False)
    if not lines or len(lines)>maxlines or ''.join(lines)!=text:raise _Refusal('SLIDE_TEXT_LIMIT')
    return lines


def _pt(text,size,color,bold=False):
    return ('<a:p><a:pPr marL="0" marR="0" indent="0">'
            '<a:lnSpc><a:spcPct val="110000"/></a:lnSpc>'
            '<a:spcBef><a:spcPts val="0"/></a:spcBef><a:spcAft><a:spcPts val="0"/></a:spcAft>'
            '<a:buNone/></a:pPr><a:r>'
            f'<a:rPr lang="ro-RO" sz="{size*100}" b="{int(bold)}"><a:solidFill><a:srgbClr val="{color}"/></a:solidFill><a:latin typeface="Arial"/></a:rPr>'
            f'<a:t xml:space="preserve">{escape(text)}</a:t></a:r></a:p>')


def _rect(x,y,cx,cy):
    if not (0<=x<W and 0<=y<H and 0<cx<=W-x and 0<cy<=H-y):raise _Refusal('GEOMETRY')
    return f'<a:off x="{x}" y="{y}"/><a:ext cx="{cx}" cy="{cy}"/>'


def _shape(i,x,y,cx,cy,lines,size,color=INK,bold=False,fill=None):
    if any(len(line)>_line_budget(cx,size) or any(c not in _GLYPHS for c in line) for line in lines):raise _Refusal('GEOMETRY')
    return (f'<p:sp><p:nvSpPr><p:cNvPr id="{i}" name="Shape {i}"/><p:cNvSpPr txBox="1"/><p:nvPr/></p:nvSpPr>'
            f'<p:spPr><a:xfrm>{_rect(x,y,cx,cy)}</a:xfrm><a:prstGeom prst="rect"><a:avLst/></a:prstGeom>'
            +(f'<a:solidFill><a:srgbClr val="{fill}"/></a:solidFill>' if fill else '<a:noFill/>')+
            '<a:ln><a:noFill/></a:ln></p:spPr><p:txBody><a:bodyPr wrap="none" lIns="0" tIns="0" rIns="0" bIns="0"><a:noAutofit/></a:bodyPr><a:lstStyle/>'
            +''.join(_pt(t,size,color,bold) for t in lines)+'</p:txBody></p:sp>')


def _sp_tree(shapes=''):
    return ('<p:spTree><p:nvGrpSpPr><p:cNvPr id="1" name=""/><p:cNvGrpSpPr/><p:nvPr/></p:nvGrpSpPr>'
            '<p:grpSpPr><a:xfrm><a:off x="0" y="0"/><a:ext cx="0" cy="0"/><a:chOff x="0" y="0"/><a:chExt cx="0" cy="0"/></a:xfrm></p:grpSpPr>'+shapes+'</p:spTree>')


def _slide(shapes):
    return D+f'<p:sld {NS}><p:cSld><p:bg><p:bgPr><a:solidFill><a:srgbClr val="FFFFFF"/></a:solidFill><a:effectLst/></p:bgPr></p:bg>'+_sp_tree(shapes)+'</p:cSld><p:clrMapOvr><a:masterClrMapping/></p:clrMapOvr></p:sld>'


def _frame(title,n):
    # Fixed title area and footer; no dynamic identity/author/branding.
    return (_shape(2,500000,310000,11192000,100000,_lines(' ',11192000,12,1),12,fill=ACCENT)
            +_shape(3,650000,620000,10900000,1050000,_lines(title,10900000,26,2),26,INK,True)
            +_shape(4,650000,6410000,10900000,250000,[str(n)],12,MUTED))


def _body_slide(title,blocks,n):
    shapes=_frame(title,n); y=1780000
    for i,lines in enumerate(blocks,5):
        height=len(lines)*330000+60000
        if y+height>6220000:raise _Refusal('GEOMETRY')
        shapes+=_shape(i,750000,y,10600000,height,lines,20)
        y+=height+120000
    return _slide(shapes)


def _append(slides,slide):
    if len(slides)>=MAX_SLIDES:raise _Refusal('SLIDE_LIMIT')
    slides.append(slide)


def _text_pages(title,strings,slides):
    blocks=[];used=0
    for text in strings:
        lines=_lines(text,10600000,20,6)
        cost=len(lines)+1
        if used+cost>10 and blocks:
            _append(slides,_body_slide(title,blocks,len(slides)+1));blocks=[];used=0
        blocks.append(lines);used+=cost
    if blocks:_append(slides,_body_slide(title,blocks,len(slides)+1))


def _cell(lines,header=False,alternate=False):
    fill=ACCENT if header else LIGHT if alternate else 'FFFFFF'
    color='FFFFFF' if header else INK
    return ('<a:tc><a:txBody><a:bodyPr wrap="none" lIns="0" tIns="0" rIns="0" bIns="0"><a:noAutofit/></a:bodyPr><a:lstStyle/>'
            +''.join(_pt(t,16,color,header) for t in lines)+
            f'</a:txBody><a:tcPr marL="100000" marR="100000" marT="65000" marB="65000" anchor="ctr"><a:solidFill><a:srgbClr val="{fill}"/></a:solidFill></a:tcPr></a:tc>')


def _table(metrics):
    widths=(5000000,3600000,2400000);rh=690000
    rows=[(['Mărime'],['Valoare'],['Unitate'])]
    rows.extend(tuple(_lines(v,w,16,2,100000) for v,w in zip((m.label,m.value,m.unit),widths)) for m in metrics)
    table=('<a:tbl><a:tblPr firstRow="1" bandRow="1"/><a:tblGrid>'+''.join(f'<a:gridCol w="{w}"/>' for w in widths)+'</a:tblGrid>')
    for i,row in enumerate(rows):table+=f'<a:tr h="{rh}">'+''.join(_cell(t,i==0,i%2==1) for t in row)+'</a:tr>'
    table+='</a:tbl>'
    return ('<p:graphicFrame><p:nvGraphicFramePr><p:cNvPr id="5" name="Metrics table"/><p:cNvGraphicFramePr/><p:nvPr/></p:nvGraphicFramePr>'
            f'<p:xfrm>{_rect(600000,1800000,sum(widths),rh*len(rows))}</p:xfrm><a:graphic><a:graphicData uri="http://schemas.openxmlformats.org/drawingml/2006/table">'+table+'</a:graphicData></a:graphic></p:graphicFrame>')


def _slides(data):
    title=_shape(2,850000,1000000,10400000,2300000,_lines(data.title,10400000,32,4),32,INK,True)
    subtitle=_shape(3,850000,3650000,10400000,2200000,_lines(data.subtitle,10400000,20,5),20,MUTED)
    slides=[_slide(_shape(4,850000,650000,10400000,120000,[' '],12,fill=ACCENT)+title+subtitle)]
    for s in data.sections:_text_pages(s.heading,s.paragraphs,slides)
    for i in range(0,len(data.metrics),5):_append(slides,_slide(_frame('Mărimi și valori',len(slides)+1)+_table(data.metrics[i:i+5])))
    _text_pages('Ipoteze și limitări',data.assumptions,slides)
    _text_pages('Sursă',(data.source_note,),slides)
    if len(slides)>MAX_SLIDES:raise _Refusal('SLIDE_LIMIT')
    return slides


def _generated_png(result):
    # The only producer is the existing qualified renderer, which itself
    # verifies RGB pixels. Recheck its exact bounded envelope and digest here;
    # no external image decoder, user-provided bytes or metadata is accepted.
    if type(result) is ChartRefused:raise _Refusal('CHART_HOLD')
    if (type(result) is not png.PngResult or type(result.width) is not int or result.width!=1400
            or type(result.height) is not int or result.height!=900 or type(result.png) is not bytes
            or not 1<=len(result.png)<=png.MAX_PNG_BYTES or type(result.sha256) is not str
            or sha256(result.png).hexdigest()!=result.sha256):raise _Refusal('CHART_FORMAT')
    raw=result.png;offset=8
    if raw[:8]!=b'\x89PNG\r\n\x1a\n':raise _Refusal('CHART_FORMAT')
    for kind in (b'IHDR',b'IDAT',b'IEND'):
        if offset+12>len(raw):raise _Refusal('CHART_FORMAT')
        size=struct.unpack_from('>I',raw,offset)[0];end=offset+12+size
        if end>len(raw) or raw[offset+4:offset+8]!=kind:raise _Refusal('CHART_FORMAT')
        payload=raw[offset+8:end-4]
        if (struct.unpack_from('>I',raw,end-4)[0]!=(zlib.crc32(kind+payload)&0xffffffff)
                or (kind==b'IHDR' and payload!=struct.pack('>IIBBBBB',1400,900,8,2,0,0,0))
                or (kind==b'IDAT' and not payload) or (kind==b'IEND' and payload)):
            raise _Refusal('CHART_FORMAT')
        if kind==b'IDAT':compressed=payload
        offset=end
    if offset!=len(raw):raise _Refusal('CHART_FORMAT')
    # The renderer emits exactly 900 unfiltered RGB scanlines and zlib level 9.
    # Check its bounded stream independently before publishing the OOXML part;
    # never pass attacker-sized decompression or use an external image decoder.
    stride=1400*3+1;expected=900*stride
    try:
        stream=zlib.decompressobj();rows=stream.decompress(compressed,expected+1)
        if (len(rows)!=expected or not stream.eof or stream.unconsumed_tail
                or stream.unused_data or any(rows[::stride])
                or zlib.compress(rows,9)!=compressed):raise _Refusal('CHART_FORMAT')
    except zlib.error:raise _Refusal('CHART_FORMAT') from None
    return raw


def _chart_slide(n):
    # Exact 14:9 image ratio, centered with generous margins and footer.
    cx,cy=9240000,5940000;x=(W-cx)//2;y=250000
    pic=('<p:pic><p:nvPicPr><p:cNvPr id="2" name="Generated raster chart"/>'
         '<p:cNvPicPr><a:picLocks noChangeAspect="1"/></p:cNvPicPr><p:nvPr/></p:nvPicPr>'
         '<p:blipFill><a:blip r:embed="rId2"/><a:stretch><a:fillRect/></a:stretch></p:blipFill>'
         f'<p:spPr><a:xfrm>{_rect(x,y,cx,cy)}</a:xfrm><a:prstGeom prst="rect"><a:avLst/></a:prstGeom></p:spPr></p:pic>')
    # Raster already contains its title/axes/legend; never double-title it.
    caption=_shape(3,650000,6410000,10900000,250000,[f'{n}  ·  Grafic raster static; datele nu sunt editabile.'],12,MUTED)
    return _slide(pic+caption)


def _rels(items):
    return D+f'<Relationships xmlns="{PR}">'+''.join(f'<Relationship Id="rId{i}" Type="{R}/{kind}" Target="{target}"/>' for i,kind,target in items)+'</Relationships>'


def _theme():
    colors=dict(dk1=INK,lt1='FFFFFF',dk2=MUTED,lt2=LIGHT,accent1=ACCENT,accent2='3F7291',accent3='787D84',accent4='805B49',accent5='537864',accent6='736389',hlink='006B73',folHlink='566B7B')
    fill='<a:solidFill><a:schemeClr val="phClr"/></a:solidFill>'
    line='<a:ln w="12700" cap="flat" cmpd="sng" algn="ctr">'+fill+'<a:prstDash val="solid"/></a:ln>'
    font='<a:latin typeface="Arial"/><a:ea typeface=""/><a:cs typeface=""/>'
    return (D+f'<a:theme xmlns:a="{A}" name="Neutral"><a:themeElements><a:clrScheme name="Neutral">'
            +''.join(f'<a:{k}><a:srgbClr val="{v}"/></a:{k}>' for k,v in colors.items())+'</a:clrScheme>'
            +f'<a:fontScheme name="Arial"><a:majorFont>{font}</a:majorFont><a:minorFont>{font}</a:minorFont></a:fontScheme>'
            +f'<a:fmtScheme name="Neutral"><a:fillStyleLst>{fill*3}</a:fillStyleLst><a:lnStyleLst>{line*3}</a:lnStyleLst>'
            +'<a:effectStyleLst>'+'<a:effectStyle><a:effectLst/></a:effectStyle>'*3+'</a:effectStyleLst>'
            +f'<a:bgFillStyleLst>{fill*3}</a:bgFillStyleLst></a:fmtScheme></a:themeElements></a:theme>')


def _parts(slides,images=()):
    base='application/vnd.openxmlformats-officedocument.presentationml.'
    types={'ppt/presentation.xml':base+'presentation.main+xml','ppt/slideMasters/slideMaster1.xml':base+'slideMaster+xml','ppt/slideLayouts/slideLayout1.xml':base+'slideLayout+xml','ppt/theme/theme1.xml':'application/vnd.openxmlformats-officedocument.theme+xml'}
    for i in range(1,len(slides)+1):types[f'ppt/slides/slide{i}.xml']=base+'slide+xml'
    content=D+f'<Types xmlns="{CT}"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Default Extension="xml" ContentType="application/xml"/>'+''.join(f'<Override PartName="/{k}" ContentType="{v}"/>' for k,v in types.items())+'</Types>'
    if images:content=content.replace('</Types>','<Default Extension="png" ContentType="image/png"/></Types>')
    cmap='<p:clrMap accent1="accent1" accent2="accent2" accent3="accent3" accent4="accent4" accent5="accent5" accent6="accent6" bg1="lt1" bg2="lt2" folHlink="folHlink" hlink="hlink" tx1="dk1" tx2="dk2"/>'
    master=D+f'<p:sldMaster {NS}><p:cSld>'+_sp_tree()+'</p:cSld>'+cmap+'<p:sldLayoutIdLst><p:sldLayoutId id="2147483649" r:id="rId1"/></p:sldLayoutIdLst><p:txStyles><p:titleStyle/><p:bodyStyle/><p:otherStyle/></p:txStyles></p:sldMaster>'
    layout=D+f'<p:sldLayout {NS} type="blank" preserve="1"><p:cSld name="Blank">'+_sp_tree()+'</p:cSld><p:clrMapOvr><a:masterClrMapping/></p:clrMapOvr></p:sldLayout>'
    pres=D+f'<p:presentation {NS}><p:sldMasterIdLst><p:sldMasterId id="2147483648" r:id="rId1"/></p:sldMasterIdLst><p:sldIdLst>'+''.join(f'<p:sldId id="{255+i}" r:id="rId{i+1}"/>' for i in range(1,len(slides)+1))+f'</p:sldIdLst><p:sldSz cx="{W}" cy="{H}" type="screen16x9"/><p:notesSz cx="6858000" cy="9144000"/></p:presentation>'
    parts={'[Content_Types].xml':content,'_rels/.rels':_rels([(1,'officeDocument','ppt/presentation.xml')]),'ppt/presentation.xml':pres,'ppt/_rels/presentation.xml.rels':_rels([(1,'slideMaster','slideMasters/slideMaster1.xml')]+[(i+1,'slide',f'slides/slide{i}.xml') for i in range(1,len(slides)+1)]),'ppt/slideMasters/slideMaster1.xml':master,'ppt/slideMasters/_rels/slideMaster1.xml.rels':_rels([(1,'slideLayout','../slideLayouts/slideLayout1.xml'),(2,'theme','../theme/theme1.xml')]),'ppt/slideLayouts/slideLayout1.xml':layout,'ppt/slideLayouts/_rels/slideLayout1.xml.rels':_rels([(1,'slideMaster','../slideMasters/slideMaster1.xml')]),'ppt/theme/theme1.xml':_theme()}
    for i,slide in enumerate(slides,1):
        rels=[(1,'slideLayout','../slideLayouts/slideLayout1.xml')]
        chart=i-(len(slides)-len(images))
        if chart>0:rels.append((2,'image',f'../media/chart{chart}.png'))
        parts[f'ppt/slides/slide{i}.xml']=slide;parts[f'ppt/slides/_rels/slide{i}.xml.rels']=_rels(rels)
    for i,raw in enumerate(images,1):parts[f'ppt/media/chart{i}.png']=raw
    return parts


def build_pptx(data,*,charts=()):
    try:
        _validate(data,charts);slides=_slides(data)
        if len(slides)+len(charts)>MAX_SLIDES:raise _Refusal('SLIDE_LIMIT')
        images=tuple(_generated_png(png.build_png(chart)) for chart in charts)
        for raw in images:_append(slides,_chart_slide(len(slides)+1))
        parts=_parts(slides,images)
        output=BytesIO()
        with ZipFile(output,'w',compression=ZIP_STORED) as z:
            for name,text in parts.items():
                raw=text if type(text) is bytes else text.encode('utf-8');info=ZipInfo(name,(1980,1,1,0,0,0));info.compress_type=ZIP_STORED
                z.writestr(info,raw)
        raw=output.getvalue()
        if len(raw)>(MAX_PPTX_CHART_BYTES if images else MAX_PPTX_BYTES):raise _Refusal('LIMIT')
        return PptxResult(raw,len(slides),sha256(raw).hexdigest())
    except _Refusal as exc:return Refused(str(exc))
