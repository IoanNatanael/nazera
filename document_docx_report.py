"""Bounded editable OOXML report; optional fixed qualified local chart renderer."""
from dataclasses import dataclass
from hashlib import sha256
from io import BytesIO
from xml.sax.saxutils import escape
from zipfile import ZipFile, ZipInfo, ZIP_STORED
from document_pdf_report import Report, _validate, _Refusal
from document_report_templates import select_preset
from document_pptx_report import _generated_png
import document_png_chart as png

MAX_DOCX_BYTES=512*1024
MAX_DOCX_CHART_BYTES=MAX_DOCX_BYTES+3*png.MAX_PNG_BYTES
_WP="http://schemas.openxmlformats.org/drawingml/2006/wordprocessingDrawing"
_A="http://schemas.openxmlformats.org/drawingml/2006/main"
_PIC="http://schemas.openxmlformats.org/drawingml/2006/picture"
_W="http://schemas.openxmlformats.org/wordprocessingml/2006/main"
_R="http://schemas.openxmlformats.org/officeDocument/2006/relationships"
_PR="http://schemas.openxmlformats.org/package/2006/relationships"
_CT="http://schemas.openxmlformats.org/package/2006/content-types"
_DECL='<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'


@dataclass(frozen=True,slots=True)
class DocxResult:
    docx: bytes
    sha256: str


@dataclass(frozen=True,slots=True)
class Refused:
    reason: str


def _p(text,style="Normal",*,keep=False):
    # Dynamic data is exclusively escaped text, never an attribute, XML
    # fragment, relationship, filename, field instruction or style selector.
    return (f'<w:p><w:pPr><w:pStyle w:val="{style}"/>'
            +("<w:keepNext/>" if keep else "")+'</w:pPr><w:r>'
            f'<w:t xml:space="preserve">{escape(text)}</w:t></w:r></w:p>')


def _tc(text,width,header=False,alternate=False,preset=None):
    color="17364B" if header else ("F0F5F6" if alternate else "FFFFFF")
    if preset is not None:color=preset.table if header else (preset.alternate if alternate else "FFFFFF")
    return (f'<w:tc><w:tcPr><w:tcW w:w="{width}" w:type="dxa"/>'
            f'<w:shd w:val="clear" w:color="auto" w:fill="{color}"/>'
            '<w:vAlign w:val="top"/></w:tcPr>'
            +_p(text,"TableHead" if header else "TableBody",keep=header)+'</w:tc>')


def _table(metrics,preset=None):
    widths=(4140,3500,1998)
    border="D9E1E5" if preset is None else preset.rule
    borders="".join(f'<w:{e} w:val="single" w:sz="4" w:color="{border}"/>'
                    for e in ("top","left","bottom","right","insideH","insideV"))
    margins="".join(f'<w:{e} w:w="100" w:type="dxa"/>' for e in ("top","left","bottom","right"))
    rows=['<w:tbl><w:tblPr><w:tblW w:w="9638" w:type="dxa"/>'
          f'<w:tblBorders>{borders}</w:tblBorders><w:tblLayout w:type="fixed"/><w:tblCellMar>{margins}</w:tblCellMar></w:tblPr>'
          '<w:tblGrid>'+''.join(f'<w:gridCol w:w="{w}"/>' for w in widths)+'</w:tblGrid>']
    rows.append('<w:tr><w:trPr><w:cantSplit/><w:tblHeader/></w:trPr>'
                +''.join(_tc(t,w,True,preset=preset) for t,w in zip(("Mărime","Valoare","Unitate"),widths))+'</w:tr>')
    for i,metric in enumerate(metrics):
        rows.append('<w:tr><w:trPr><w:cantSplit/></w:trPr>'
                    +''.join(_tc(t,w,alternate=i%2==0,preset=preset) for t,w in zip((metric.label,metric.value,metric.unit),widths))+'</w:tr>')
    return ''.join(rows)+'</w:tbl>'


def _style(id,name,size,color,*,bold=False,base="Normal",before=0,after=120,keep=False,outline=False,align=None,font="Times New Roman",border=None,line_spacing=264):
    # All arguments are fixed literals supplied below.
    return (f'<w:style w:type="paragraph" w:styleId="{id}"'+(' w:default="1"' if id=="Normal" else '')+'>'
            f'<w:name w:val="{name}"/>'
            +(f'<w:basedOn w:val="{base}"/> <w:next w:val="Normal"/>' if id!="Normal" else '')
            +'<w:qFormat/><w:pPr>'
            +('<w:keepNext/><w:keepLines/>' if keep else '')
            +(f'<w:pBdr><w:left w:val="single" w:sz="20" w:space="4" w:color="{border}"/></w:pBdr>' if border else '')
            +f'<w:spacing w:before="{before}" w:after="{after}" w:line="{line_spacing}" w:lineRule="auto"/>'
            +('<w:ind w:left="100"/>' if border else '')
            +('<w:outlineLvl w:val="0"/>' if outline else '')
            +(f'<w:jc w:val="{align}"/>' if align else '')
            +f'</w:pPr><w:rPr><w:rFonts w:ascii="{font}" w:hAnsi="{font}" '
            f'w:eastAsia="{font}" w:cs="{font}"/>'
            +('<w:b/>' if bold else '')
            +f'<w:color w:val="{color}"/><w:sz w:val="{size}"/><w:szCs w:val="{size}"/>'
            '<w:lang w:val="ro-RO"/></w:rPr></w:style>')


def _styles(preset=None):
    if preset is not None:
        font=preset.word_font
        sidebar=preset.heading if preset.frame=="rail" else None
        spacing=240 if preset.leading<=13 else 264
        # Native styles remain editable. Sidebar accent lives on the heading,
        # not outside the body margins or in a floating text box.
        return (_DECL+f'<w:styles xmlns:w="{_W}">'
                +_style("Normal","Normal",2*preset.body_size,preset.ink,font=font,after=20*preset.gap,line_spacing=spacing)
                +_style("Title","Title",2*preset.title_size,preset.title,bold=True,after=160,keep=True,font=font)
                +_style("Subtitle","Subtitle",24,preset.muted,after=200,keep=True,font=font)
                +_style("Heading1","heading 1",2*preset.heading_size,preset.heading,bold=True,before=28*preset.gap,after=100,keep=True,outline=True,font=font,border=sidebar)
                +_style("TableHead","Table header",20,preset.table_text,bold=True,after=0,font=font)
                +_style("TableBody","Table body",20,preset.ink,after=0,font=font)
                +_style("Header","header",18,preset.muted,bold=True,after=0,font=font,border=sidebar)
                +_style("Footer","footer",18,preset.muted,after=0,align="center",font=font)
                +'</w:styles>')
    return (_DECL+f'<w:styles xmlns:w="{_W}">'
            +_style("Normal","Normal",24,"243746")
            +_style("Title","Title",42,"17364B",bold=True,after=160,keep=True)
            +_style("Subtitle","Subtitle",26,"52687A",after=200,keep=True)
            +_style("Heading1","heading 1",30,"006B73",bold=True,before=220,after=100,keep=True,outline=True)
            +_style("TableHead","Table header",22,"FFFFFF",bold=True,after=0)
            +_style("TableBody","Table body",22,"243746",after=0)
            +_style("Header","header",20,"17364B",bold=True,after=0)
            +_style("Footer","footer",18,"52687A",after=0,align="center")
            +'</w:styles>')


def _chart_picture(i):
    # Fixed inline drawing: no user resource path, attribute, link or alt text.
    # 5.6 million EMU fits the A4 170 mm text area, preserving 14:9.
    size='<a:ext cx="5600000" cy="3600000"/>'
    return ('<w:p><w:pPr><w:jc w:val="center"/><w:keepNext/></w:pPr><w:r><w:drawing>'
            f'<wp:inline xmlns:wp="{_WP}" xmlns:a="{_A}" xmlns:pic="{_PIC}" distT="0" distB="0" distL="0" distR="0">'
            '<wp:extent cx="5600000" cy="3600000"/><wp:effectExtent l="0" t="0" r="0" b="0"/>'
            f'<wp:docPr id="{i}" name="Generated raster chart {i}"/>'
            '<wp:cNvGraphicFramePr><a:graphicFrameLocks noChangeAspect="1"/></wp:cNvGraphicFramePr>'
            f'<a:graphic><a:graphicData uri="{_PIC}"><pic:pic><pic:nvPicPr>'
            f'<pic:cNvPr id="{i}" name="Generated raster chart {i}"/><pic:cNvPicPr><a:picLocks noChangeAspect="1"/></pic:cNvPicPr></pic:nvPicPr>'
            f'<pic:blipFill><a:blip r:embed="rId{i+3}"/><a:stretch><a:fillRect/></a:stretch></pic:blipFill>'
            '<pic:spPr><a:xfrm><a:off x="0" y="0"/>'+size+'</a:xfrm>'
            '<a:prstGeom prst="rect"><a:avLst/></a:prstGeom></pic:spPr>'
            '</pic:pic></a:graphicData></a:graphic></wp:inline></w:drawing></w:r></w:p>')


def _document(data,preset=None,images=()):
    body=[_p(data.title,"Title"),_p(data.subtitle,"Subtitle")]
    for section in data.sections:
        body.append(_p(section.heading,"Heading1"))
        body.extend(_p(t) for t in section.paragraphs)
    body.extend((_p("Mărimi și valori","Heading1"),_table(data.metrics,preset)))
    if images:
        body.append(_p("Grafice","Heading1"))
        for i in range(1,len(images)+1):
            body.extend((_chart_picture(i),_p("Grafic raster static; datele nu sunt editabile.")))
    body.append(_p("Ipoteze și limitări","Heading1"))
    body.extend(_p(t) for t in data.assumptions)
    body.extend((_p("Sursă","Heading1"),_p(data.source_note)))
    body.append('<w:sectPr><w:headerReference w:type="default" r:id="rId2"/>'
                '<w:footerReference w:type="default" r:id="rId3"/>'
                '<w:pgSz w:w="11906" w:h="16838" w:orient="portrait"/>'
                '<w:pgMar w:top="1134" w:right="1134" w:bottom="1134" w:left="1134"'
                ' w:header="567" w:footer="567" w:gutter="0"/></w:sectPr>')
    return _DECL+f'<w:document xmlns:w="{_W}" xmlns:r="{_R}"><w:body>'+''.join(body)+'</w:body></w:document>'


def _parts(data,preset=None,images=()):
    types=(_DECL+f'<Types xmlns="{_CT}">'
           '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
           '<Default Extension="xml" ContentType="application/xml"/>'
           '<Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/>'
           '<Override PartName="/word/styles.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.styles+xml"/>'
           '<Override PartName="/word/header1.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.header+xml"/>'
           '<Override PartName="/word/footer1.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.footer+xml"/>'
           '</Types>')
    root_rels=(_DECL+f'<Relationships xmlns="{_PR}"><Relationship Id="rId1" Type="{_R}/officeDocument" Target="word/document.xml"/></Relationships>')
    document_rels=(_DECL+f'<Relationships xmlns="{_PR}">'
                   f'<Relationship Id="rId1" Type="{_R}/styles" Target="styles.xml"/>'
                   f'<Relationship Id="rId2" Type="{_R}/header" Target="header1.xml"/>'
                   f'<Relationship Id="rId3" Type="{_R}/footer" Target="footer1.xml"/></Relationships>')
    header=_DECL+f'<w:hdr xmlns:w="{_W}">'+_p("NAZERA / RAPORT TEHNIC" if preset is None else "RAPORT TEHNIC","Header")+'</w:hdr>'
    # Only fixed built-in PAGE field, cached value for viewers before layout.
    # No user field content, link, template, dynamic reference or macro.
    footer=(_DECL+f'<w:ftr xmlns:w="{_W}"><w:p><w:pPr><w:pStyle w:val="Footer"/></w:pPr>'
            '<w:r><w:t xml:space="preserve">Pagina </w:t></w:r>'
            '<w:fldSimple w:instr="PAGE"><w:r><w:t>1</w:t></w:r></w:fldSimple></w:p></w:ftr>')
    if preset is not None:
        types=types.replace("</Types>",'<Override PartName="/docProps/core.xml" ContentType="application/vnd.openxmlformats-package.core-properties+xml"/></Types>')
        root_rels=root_rels.replace("</Relationships>",'<Relationship Id="rId2" Type="http://schemas.openxmlformats.org/package/2006/relationships/metadata/core-properties" Target="docProps/core.xml"/></Relationships>')
    if images:
        types=types.replace("</Types>",'<Default Extension="png" ContentType="image/png"/></Types>')
        document_rels=document_rels.replace("</Relationships>",
            ''.join(f'<Relationship Id="rId{i+3}" Type="{_R}/image" Target="media/chart{i}.png"/>'
                    for i in range(1,len(images)+1))+"</Relationships>")
    parts=(("[Content_Types].xml",types),("_rels/.rels",root_rels),
            ("word/document.xml",_document(data,preset,images)),("word/styles.xml",_styles(preset)),
            ("word/_rels/document.xml.rels",document_rels),
            ("word/header1.xml",header),("word/footer1.xml",footer))
    if preset is not None:
        core=(_DECL+'<cp:coreProperties xmlns:cp="http://schemas.openxmlformats.org/package/2006/metadata/core-properties" xmlns:dc="http://purl.org/dc/elements/1.1/">'
              +'<dc:title>'+escape(data.title)+'</dc:title><dc:creator/></cp:coreProperties>')
        parts+=(("docProps/core.xml",core),)
    return parts+tuple((f"word/media/chart{i}.png",raw) for i,raw in enumerate(images,1))


def build_docx(data: Report, *, template_id: str | None=None, charts=()) -> DocxResult | Refused:
    """Return bounded DOCX bytes; charts use only the qualified local PNG renderer."""
    try:preset=select_preset(template_id)
    except ValueError:return Refused("TEMPLATE")
    try:_validate(data,charts)
    except _Refusal as exc:return Refused(str(exc))
    try:images=tuple(_generated_png(png.build_png(chart)) for chart in charts)
    except _Refusal as exc:return Refused(str(exc))
    out=BytesIO()
    try:
        # Fixed names/order/time/permissions, stored bytes to avoid compressor
        # drift; the XML part set plus optional fixed generated PNGs is complete.
        with ZipFile(out,"w",compression=ZIP_STORED,allowZip64=False) as archive:
            for name,text in _parts(data,preset,images):
                info=ZipInfo(name,(1980,1,1,0,0,0))
                info.compress_type=ZIP_STORED
                info.create_system=3
                info.external_attr=0o600<<16
                archive.writestr(info,text if type(text) is bytes else text.encode("utf-8"))
        raw=out.getvalue()
        if len(raw)>(MAX_DOCX_CHART_BYTES if images else MAX_DOCX_BYTES):return Refused("LIMIT")
        return DocxResult(raw,sha256(raw).hexdigest())
    except (ValueError,TypeError,OverflowError):
        return Refused("RENDER")
