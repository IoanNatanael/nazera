"""Pure bounded editable OOXML report; no renderer, resource or file input."""
from dataclasses import dataclass
from hashlib import sha256
from io import BytesIO
from xml.sax.saxutils import escape
from zipfile import ZipFile, ZipInfo, ZIP_STORED
from document_pdf_report import Report, _validate, _Refusal

MAX_DOCX_BYTES=512*1024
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


def _tc(text,width,header=False,alternate=False):
    color="17364B" if header else ("F0F5F6" if alternate else "FFFFFF")
    return (f'<w:tc><w:tcPr><w:tcW w:w="{width}" w:type="dxa"/>'
            f'<w:shd w:val="clear" w:color="auto" w:fill="{color}"/>'
            '<w:vAlign w:val="top"/></w:tcPr>'
            +_p(text,"TableHead" if header else "TableBody",keep=header)+'</w:tc>')


def _table(metrics):
    widths=(4140,3500,1998)
    borders="".join(f'<w:{e} w:val="single" w:sz="4" w:color="D9E1E5"/>'
                    for e in ("top","left","bottom","right","insideH","insideV"))
    margins="".join(f'<w:{e} w:w="100" w:type="dxa"/>' for e in ("top","left","bottom","right"))
    rows=['<w:tbl><w:tblPr><w:tblW w:w="9638" w:type="dxa"/>'
          f'<w:tblBorders>{borders}</w:tblBorders><w:tblLayout w:type="fixed"/><w:tblCellMar>{margins}</w:tblCellMar></w:tblPr>'
          '<w:tblGrid>'+''.join(f'<w:gridCol w:w="{w}"/>' for w in widths)+'</w:tblGrid>']
    rows.append('<w:tr><w:trPr><w:cantSplit/><w:tblHeader/></w:trPr>'
                +''.join(_tc(t,w,True) for t,w in zip(("Mărime","Valoare","Unitate"),widths))+'</w:tr>')
    for i,metric in enumerate(metrics):
        rows.append('<w:tr><w:trPr><w:cantSplit/></w:trPr>'
                    +''.join(_tc(t,w,alternate=i%2==0) for t,w in zip((metric.label,metric.value,metric.unit),widths))+'</w:tr>')
    return ''.join(rows)+'</w:tbl>'


def _style(id,name,size,color,*,bold=False,base="Normal",before=0,after=120,keep=False,outline=False,align=None):
    # All arguments are fixed literals supplied below.
    return (f'<w:style w:type="paragraph" w:styleId="{id}"'+(' w:default="1"' if id=="Normal" else '')+'>'
            f'<w:name w:val="{name}"/>'
            +(f'<w:basedOn w:val="{base}"/> <w:next w:val="Normal"/>' if id!="Normal" else '')
            +'<w:qFormat/><w:pPr>'
            +('<w:keepNext/><w:keepLines/>' if keep else '')
            +f'<w:spacing w:before="{before}" w:after="{after}" w:line="264" w:lineRule="auto"/>'
            +('<w:outlineLvl w:val="0"/>' if outline else '')
            +(f'<w:jc w:val="{align}"/>' if align else '')
            +'</w:pPr><w:rPr><w:rFonts w:ascii="Times New Roman" w:hAnsi="Times New Roman" '
            'w:eastAsia="Times New Roman" w:cs="Times New Roman"/>'
            +('<w:b/>' if bold else '')
            +f'<w:color w:val="{color}"/><w:sz w:val="{size}"/><w:szCs w:val="{size}"/>'
            '<w:lang w:val="ro-RO"/></w:rPr></w:style>')


def _styles():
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


def _document(data):
    body=[_p(data.title,"Title"),_p(data.subtitle,"Subtitle")]
    for section in data.sections:
        body.append(_p(section.heading,"Heading1"))
        body.extend(_p(t) for t in section.paragraphs)
    body.extend((_p("Mărimi și valori","Heading1"),_table(data.metrics),
                 _p("Ipoteze și limitări","Heading1")))
    body.extend(_p(t) for t in data.assumptions)
    body.extend((_p("Sursă","Heading1"),_p(data.source_note)))
    body.append('<w:sectPr><w:headerReference w:type="default" r:id="rId2"/>'
                '<w:footerReference w:type="default" r:id="rId3"/>'
                '<w:pgSz w:w="11906" w:h="16838" w:orient="portrait"/>'
                '<w:pgMar w:top="1134" w:right="1134" w:bottom="1134" w:left="1134"'
                ' w:header="567" w:footer="567" w:gutter="0"/></w:sectPr>')
    return _DECL+f'<w:document xmlns:w="{_W}" xmlns:r="{_R}"><w:body>'+''.join(body)+'</w:body></w:document>'


def _parts(data):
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
    header=_DECL+f'<w:hdr xmlns:w="{_W}">'+_p("NAZERA / RAPORT TEHNIC","Header")+'</w:hdr>'
    # Only fixed built-in PAGE field, cached value for viewers before layout.
    # No user field content, link, template, dynamic reference or macro.
    footer=(_DECL+f'<w:ftr xmlns:w="{_W}"><w:p><w:pPr><w:pStyle w:val="Footer"/></w:pPr>'
            '<w:r><w:t xml:space="preserve">Pagina </w:t></w:r>'
            '<w:fldSimple w:instr="PAGE"><w:r><w:t>1</w:t></w:r></w:fldSimple></w:p></w:ftr>')
    return (("[Content_Types].xml",types),("_rels/.rels",root_rels),
            ("word/document.xml",_document(data)),("word/styles.xml",_styles()),
            ("word/_rels/document.xml.rels",document_rels),
            ("word/header1.xml",header),("word/footer1.xml",footer))


def build_docx(data: Report) -> DocxResult | Refused:
    """Return canonical bounded DOCX bytes (no file I/O, no dependency import)."""
    try:_validate(data)
    except _Refusal as exc:return Refused(str(exc))
    out=BytesIO()
    try:
        # Fixed names/order/time/permissions, stored bytes to avoid compressor
        # drift; the tiny XML part set is the complete package.
        with ZipFile(out,"w",compression=ZIP_STORED,allowZip64=False) as archive:
            for name,text in _parts(data):
                info=ZipInfo(name,(1980,1,1,0,0,0))
                info.compress_type=ZIP_STORED
                info.create_system=3
                info.external_attr=0o600<<16
                archive.writestr(info,text.encode("utf-8"))
        raw=out.getvalue()
        if len(raw)>MAX_DOCX_BYTES:return Refused("LIMIT")
        return DocxResult(raw,sha256(raw).hexdigest())
    except (ValueError,TypeError,OverflowError):
        return Refused("RENDER")
