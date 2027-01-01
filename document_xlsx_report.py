"""Pure bounded editable XLSX report; native numbers plus exact source text."""
from dataclasses import dataclass
from decimal import (Context, Decimal, DecimalException, DivisionByZero,
                     InvalidOperation, Overflow, ROUND_HALF_EVEN)
from fractions import Fraction
from hashlib import sha256
from io import BytesIO
import unicodedata
from xml.sax.saxutils import escape
from zipfile import ZipFile, ZipInfo, ZIP_STORED
from document_pdf_report import Report, _validate, _Refusal

MAX_ROWS=512
MAX_COLUMNS=8
MAX_CELL_CHARS=256
MAX_DATA_CHARS=64*1024
MAX_XLSX_BYTES=1024*1024
MAX_MAGNITUDE=10**12
MAX_RATIONAL_BITS=128
_SIGNIFICANT_DIGITS=15
_S="http://schemas.openxmlformats.org/spreadsheetml/2006/main"
_R="http://schemas.openxmlformats.org/officeDocument/2006/relationships"
_PR="http://schemas.openxmlformats.org/package/2006/relationships"
_CT="http://schemas.openxmlformats.org/package/2006/content-types"
_DECL='<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'


@dataclass(frozen=True,slots=True)
class Column:
    label: str
    unit: str
    kind: str  # NUMBER or TEXT, never inferred


@dataclass(frozen=True,slots=True)
class WorkbookReport:
    summary: Report
    columns: tuple[Column,...]
    rows: tuple[tuple[str | int | Fraction,...],...]


@dataclass(frozen=True,slots=True)
class XlsxResult:
    xlsx: bytes
    sha256: str


@dataclass(frozen=True,slots=True)
class Refused:
    reason: str


def _number(value):
    if type(value) is int:
        if value.bit_length()>MAX_RATIONAL_BITS:raise _Refusal("NUMBER")
        value=Fraction(value)
    elif type(value) is not Fraction:
        raise _Refusal("NUMBER")
    if (value.numerator.bit_length()>MAX_RATIONAL_BITS
            or value.denominator.bit_length()>MAX_RATIONAL_BITS
            or abs(value)>MAX_MAGNITUDE):
        raise _Refusal("NUMBER")
    # Explicit decimal half-even 15 significant digits. Excel may further
    # approximate as binary64; a paired inline-text cell preserves the
    # complete exact source rational, not the floating-point projection.
    # Specify every Context field: omitted values otherwise inherit the
    # mutable process DefaultContext, including its traps and exponent range.
    ctx=Context(prec=_SIGNIFICANT_DIGITS,rounding=ROUND_HALF_EVEN,
                Emin=-1000,Emax=1000,capitals=1,clamp=0,flags=[],
                traps=[InvalidOperation,DivisionByZero,Overflow])
    try:decimal=ctx.divide(Decimal(value.numerator),Decimal(value.denominator))
    except DecimalException:raise _Refusal("NUMBER") from None
    if not decimal.is_finite():raise _Refusal("NUMBER")
    return format(decimal,"f"),str(value)


def _prepare(data):
    if (type(data) is not WorkbookReport or type(data.columns) is not tuple
            or not 1<=len(data.columns)<=MAX_COLUMNS or type(data.rows) is not tuple
            or not 1<=len(data.rows)<=MAX_ROWS):
        raise _Refusal("SHAPE")
    _validate(data.summary)
    total=0
    def text(value,limit=MAX_CELL_CHARS,nonblank=False):
        nonlocal total
        if (type(value) is not str or len(value)>limit or (nonblank and not value.strip())
                or unicodedata.normalize("NFC",value)!=value
                or any(unicodedata.category(c)[0]=="C" or
                       unicodedata.category(c) in {"Zl","Zp"} for c in value)):
            raise _Refusal("TEXT")
        total+=len(value)
        if total>MAX_DATA_CHARS:raise _Refusal("LIMIT")
        return value
    labels=set();reserved="sursă exactă:"
    for col in data.columns:
        if type(col) is not Column or type(col.kind) is not str or col.kind not in ("NUMBER","TEXT"):
            raise _Refusal("SHAPE")
        text(col.label,80,True);text(col.unit,24,True)
        # Reserve the exact-source namespace and check every expanded
        # displayed header (also insensitive to case/outer whitespace).
        normalized=col.label.strip().casefold()
        if normalized.startswith(reserved):raise _Refusal("SHAPE")
        expanded=(col.label,"Sursă exactă: "+col.label) if col.kind=="NUMBER" else (col.label,)
        for label in expanded:
            key=label.strip().casefold()
            if key in labels:raise _Refusal("SHAPE")
            labels.add(key)
    prepared=[]
    for row in data.rows:
        if type(row) is not tuple or len(row)!=len(data.columns):
            raise _Refusal("SHAPE")
        cells=[]
        for value,col in zip(row,data.columns):
            if col.kind=="TEXT":cells.append(("text",text(value)))
            else:
                number,exact=_number(value)
                # Account for both numeric and exact-source strings.
                text(number);text(exact)
                cells.extend((("number",number),("exact",exact)))
        prepared.append(tuple(cells))
    return prepared


def _cell(col,row,value,kind="text",style=0):
    # Cell coordinate and style originate only in fixed loops. All supplied
    # text enters escaped inlineStr; never a formula, relation, XML or name.
    loc=chr(65+col)+str(row)
    if kind=="number":
        return f'<c r="{loc}" s="{style}" t="n"><v>{value}</v></c>'
    return (f'<c r="{loc}" s="{style}" t="inlineStr"><is>'
            f'<t xml:space="preserve">{escape(value)}</t></is></c>')


def _row(i,cells,height=None):
    return f'<row r="{i}"'+(f' ht="{height}" customHeight="1"' if height else '')+">"+''.join(cells)+"</row>"


def _worksheet(rows,widths,merges=(),freeze=0,landscape=False):
    view=(f'<sheetViews><sheetView workbookViewId="0"><pane ySplit="{freeze}" topLeftCell="A{freeze+1}"'
          ' activePane="bottomLeft" state="frozen"/></sheetView></sheetViews>' if freeze else
          '<sheetViews><sheetView workbookViewId="0"/></sheetViews>')
    cols='<cols>'+''.join(f'<col min="{i}" max="{i}" width="{w}" customWidth="1"/>'
                         for i,w in enumerate(widths,1))+'</cols>'
    merged=(f'<mergeCells count="{len(merges)}">'+''.join(f'<mergeCell ref="{m}"/>' for m in merges)+'</mergeCells>') if merges else ""
    setup='<sheetPr><pageSetUpPr fitToPage="1"/></sheetPr>'
    print_layout=('<pageMargins left="0.3" right="0.3" top="0.4" bottom="0.4" header="0.15" footer="0.15"/>'
                  f'<pageSetup paperSize="9" orientation="{"landscape" if landscape else "portrait"}" fitToWidth="1" fitToHeight="0"/>')
    return (_DECL+f'<worksheet xmlns="{_S}">'+setup+view+'<sheetFormatPr defaultRowHeight="18"/>'+
            cols+'<sheetData>'+''.join(rows)+'</sheetData>'+merged+print_layout+'</worksheet>')


def _summary(data):
    rows=[];merges=[]
    def single(value,style,height):
        i=len(rows)+1;rows.append(_row(i,[_cell(0,i,value,style=style)],height));merges.append(f"A{i}:C{i}")
    single(data.title,3,28);single(data.subtitle,0,24)
    for section in data.sections:
        single(section.heading,1,24)
        for t in section.paragraphs:
            # Editable wrapping; capped row height avoids Excel's 409pt cap.
            single(t,0,min(400,18*(len(t)//95+2)))
    single("Mărimi și valori",1,24)
    i=len(rows)+1;rows.append(_row(i,[_cell(j,i,x,style=1) for j,x in enumerate(("Mărime","Valoare","Unitate"))],24))
    for metric in data.metrics:
        i=len(rows)+1;rows.append(_row(i,[_cell(j,i,x,style=0) for j,x in enumerate((metric.label,metric.value,metric.unit))],min(100,18*(max(len(metric.label)//26,len(metric.value)//50,len(metric.unit)//15)+2))))
    single("Ipoteze și limitări",1,24)
    for t in data.assumptions:single(t,0,min(400,18*(len(t)//95+2)))
    single("Sursă",1,24);single(data.source_note,0,min(400,18*(len(data.source_note)//95+2)))
    single("Notă numerică: în Date, celulele numerice sunt rotunjite zecimal la 15 cifre semnificative, half-even; Excel le poate aproxima binar. Coloanele Sursă exactă păstrează fracția/întregul inițial complet; după editare nu se actualizează automat. Fără formule generate.",0,80)
    return _worksheet(rows,(28,56,20),merges)


def _data(data,prepared):
    labels=[];units=[];widths=[]
    for col in data.columns:
        labels.append(col.label);units.append(col.unit);widths.append(26 if col.kind=="NUMBER" else 42)
        if col.kind=="NUMBER":
            labels.append("Sursă exactă: "+col.label);units.append(col.unit);widths.append(34)
    rows=[_row(1,[_cell(j,1,x,style=1) for j,x in enumerate(labels)],44),
          _row(2,[_cell(j,2,x,style=2) for j,x in enumerate(units)],24)]
    for i,cells in enumerate(prepared,3):
        # Conservative wrapped text heights; values remain intact/editable
        # even if a different spreadsheet viewer selects another font.
        height=min(300,18*(max(len(value)//20 for _,value in cells)+1))
        rows.append(_row(i,[_cell(j,i,value,kind,style=4 if kind=="exact" else (5 if kind=="number" else 6))
                            for j,(kind,value) in enumerate(cells)],height))
    return _worksheet(rows,widths,freeze=2,landscape=True)


def _styles():
    return (_DECL+f'<styleSheet xmlns="{_S}">'
            '<fonts count="3"><font><sz val="11"/><name val="Calibri"/></font>'
            '<font><b/><color rgb="FFFFFFFF"/><sz val="11"/><name val="Calibri"/></font>'
            '<font><b/><color rgb="FF17364B"/><sz val="16"/><name val="Calibri"/></font></fonts>'
            '<fills count="4"><fill><patternFill patternType="none"/></fill><fill><patternFill patternType="gray125"/></fill>'
            '<fill><patternFill patternType="solid"><fgColor rgb="FF17364B"/><bgColor indexed="64"/></patternFill></fill>'
            '<fill><patternFill patternType="solid"><fgColor rgb="FFF0F5F6"/><bgColor indexed="64"/></patternFill></fill></fills>'
            '<borders count="2"><border><left/><right/><top/><bottom/><diagonal/></border><border><left style="thin"><color rgb="FFD9E1E5"/></left><right style="thin"><color rgb="FFD9E1E5"/></right><top style="thin"><color rgb="FFD9E1E5"/></top><bottom style="thin"><color rgb="FFD9E1E5"/></bottom><diagonal/></border></borders>'
            '<cellStyleXfs count="1"><xf numFmtId="0" fontId="0" fillId="0" borderId="0"/></cellStyleXfs>'
            '<cellXfs count="7">'
            '<xf numFmtId="0" fontId="0" fillId="0" borderId="0" xfId="0" applyAlignment="1"><alignment vertical="top" wrapText="1"/></xf>'
            '<xf numFmtId="0" fontId="1" fillId="2" borderId="0" xfId="0" applyAlignment="1"><alignment vertical="center" wrapText="1"/></xf>'
            '<xf numFmtId="0" fontId="0" fillId="3" borderId="0" xfId="0" applyAlignment="1"><alignment vertical="top" wrapText="1"/></xf>'
            '<xf numFmtId="0" fontId="2" fillId="0" borderId="0" xfId="0" applyAlignment="1"><alignment vertical="center" wrapText="1"/></xf>'
            '<xf numFmtId="49" fontId="0" fillId="3" borderId="1" xfId="0" applyNumberFormat="1" applyBorder="1" applyAlignment="1"><alignment horizontal="left" vertical="top" indent="1" wrapText="1"/></xf>'
            '<xf numFmtId="0" fontId="0" fillId="0" borderId="1" xfId="0" applyBorder="1" applyAlignment="1"><alignment horizontal="right" vertical="top" indent="1" wrapText="1"/></xf>'
            '<xf numFmtId="0" fontId="0" fillId="0" borderId="1" xfId="0" applyBorder="1" applyAlignment="1"><alignment horizontal="left" vertical="top" indent="1" wrapText="1"/></xf>'
            '</cellXfs><cellStyles count="1"><cellStyle name="Normal" xfId="0" builtinId="0"/></cellStyles></styleSheet>')


def _parts(data,prepared):
    types=(_DECL+f'<Types xmlns="{_CT}">'
           '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
           '<Default Extension="xml" ContentType="application/xml"/>'
           '<Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/>'
           '<Override PartName="/xl/styles.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.styles+xml"/>'
           '<Override PartName="/xl/worksheets/sheet1.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/>'
           '<Override PartName="/xl/worksheets/sheet2.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/></Types>')
    root=(_DECL+f'<Relationships xmlns="{_PR}"><Relationship Id="rId1" Type="{_R}/officeDocument" Target="xl/workbook.xml"/></Relationships>')
    workbook=(_DECL+f'<workbook xmlns="{_S}" xmlns:r="{_R}"><bookViews><workbookView/></bookViews><sheets>'
              '<sheet name="Rezumat" sheetId="1" r:id="rId1"/><sheet name="Date" sheetId="2" r:id="rId2"/></sheets></workbook>')
    relationships=(_DECL+f'<Relationships xmlns="{_PR}">'
           f'<Relationship Id="rId1" Type="{_R}/worksheet" Target="worksheets/sheet1.xml"/>'
           f'<Relationship Id="rId2" Type="{_R}/worksheet" Target="worksheets/sheet2.xml"/>'
           f'<Relationship Id="rId3" Type="{_R}/styles" Target="styles.xml"/></Relationships>')
    return (("[Content_Types].xml",types),("_rels/.rels",root),("xl/workbook.xml",workbook),
            ("xl/_rels/workbook.xml.rels",relationships),("xl/styles.xml",_styles()),
            ("xl/worksheets/sheet1.xml",_summary(data.summary)),("xl/worksheets/sheet2.xml",_data(data,prepared)))


def build_xlsx(data: WorkbookReport) -> XlsxResult | Refused:
    """Fixed stored OOXML ZIP in memory, no formula construction or I/O."""
    try:prepared=_prepare(data)
    except _Refusal as exc:return Refused(str(exc))
    out=BytesIO()
    try:
        with ZipFile(out,"w",compression=ZIP_STORED,allowZip64=False) as archive:
            for name,text in _parts(data,prepared):
                info=ZipInfo(name,(1980,1,1,0,0,0))
                info.compress_type=ZIP_STORED;info.create_system=3;info.external_attr=0o600<<16
                archive.writestr(info,text.encode("utf-8"))
        raw=out.getvalue()
        if len(raw)>MAX_XLSX_BYTES:return Refused("LIMIT")
        return XlsxResult(raw,sha256(raw).hexdigest())
    except (ValueError,TypeError,OverflowError):
        return Refused("RENDER")
