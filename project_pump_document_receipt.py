"""Private selected historical PUMP document presentation; no export authority."""
from dataclasses import dataclass,field
from hashlib import sha256
from fractions import Fraction
from io import BytesIO
from xml.etree import ElementTree as ET
from zipfile import ZipFile, ZipInfo, ZIP_STORED
import struct
import sys
from importlib.machinery import PathFinder
from threading import RLock
import project_pump_ready_history_http as history
import project_mission_pump_http as shared
import project_pump_ready_run as lane
from document_report_templates import select_preset
import document_pdf_report as pdf
import document_docx_report as docx
import document_xlsx_report as xlsx
import document_pptx_report as pptx

VERSION="pump_selected_document_receipt_v1"
_PDF_CANONICAL=pdf.build_pdf
_PDF_LOCK=RLock()
_READER_MODULES=None

_W="{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
_R="{http://schemas.openxmlformats.org/package/2006/relationships}"
_DC="{http://purl.org/dc/elements/1.1/}"
_NAMES=("[Content_Types].xml","_rels/.rels","word/document.xml","word/styles.xml",
        "word/_rels/document.xml.rels","word/header1.xml","word/footer1.xml","docProps/core.xml")


@dataclass(frozen=True,slots=True)
class PresentationReceipt:
    project_id:str
    conversation_id:str
    mission_id:str
    terminal_sha256:str
    format:str
    template_id:str
    bytes_count:int
    artifact_sha256:str
    artifact:bytes=field(repr=False)
    version:str=VERSION
    operational_authority:bool=False
    export_authority:bool=False


@dataclass(frozen=True,slots=True)
class Hold:
    status:str="HOLD"
    operational_authority:bool=False
    export_authority:bool=False


HOLD=Hold()


def _report(proof):
    return pdf.Report("Raport de calcul hidraulic","Rezultat istoric verificat, model conceptual",
        (pdf.Section("Rezumat",("PUMP_ARTIFACTS_VERIFIED; PAUSED_NO_FURTHER_DISPATCH.",
          "MODEL_ASSUMPTIONS_NOT_MEASURED: rezultat de model, nu măsurători fizice.")),),
        (pdf.Metric("Înălțime de pompare",str(proof.head_m),"m"),
         pdf.Metric("Putere hidraulică",str(proof.hydraulic_w),"W"),
         pdf.Metric("Putere la arbore",str(proof.shaft_w),"W")),
        "Proiecție terminală istorică PUMP verificată în proiectul selectat.",
        ("Ipotezele modelului nu sunt validate prin măsurători.",
         "Nu constituie selecție de pompă, confirmare de performanță sau autoritate operațională."))


def _texts(data):
    out=[data.title,data.subtitle]
    for s in data.sections:out.extend((s.heading,*s.paragraphs))
    out.extend(("Mărimi și valori","Mărime","Valoare","Unitate"))
    for m in data.metrics:out.extend((m.label,m.value,m.unit))
    out.extend(("Ipoteze și limitări",*data.assumptions,"Sursă",data.source_note))
    return out


def _scan(c,parts,current):
    import export_guard
    if not history.pinned(c) or current() is not True:raise ValueError
    with lane.callback_guard(c.binding.pin):
        extra=shared._secrets(c)
        # One scan of bounded logical fields, with separators to avoid
        # reconstructing unrelated tokens; scan each complete XML part too.
        if any(type(p) is not bytes for p in parts):raise ValueError
        if not export_guard.permitted(b"\n".join(parts),extra=extra):raise ValueError
    if not history.pinned(c) or current() is not True:raise ValueError


def _docx_parts(raw,data,preset):
    if not 0<len(raw)<=docx.MAX_DOCX_BYTES:raise ValueError
    # Fixed ZIP layout: refuse prefix/trailer, comments, extra fields,
    # non-stored members and hidden slack even if a parser tolerates them.
    if len(raw)<22 or raw[:4]!=b"PK\x03\x04":raise ValueError
    signature,disk,central_disk,on_disk,count,central_size,central_offset,comment=struct.unpack("<4s4H2LH",raw[-22:])
    if (signature!=b"PK\x05\x06" or (disk,central_disk,comment)!=(0,0,0)
        or on_disk!=count or count!=len(_NAMES)
        or central_offset+central_size!=len(raw)-22):raise ValueError
    parts=[raw]
    # Only the exact existing trusted generator's fixed parts may be
    # returned. This is not a scanner for arbitrary DOCX binaries.
    exact=tuple((name,text.encode("utf-8")) for name,text in docx._parts(data,preset))
    # Rebuild the entire canonical container from the trusted ordered
    # logical parts (not the supplied archive headers or a renderer result).
    # This compares every local/central/EOCD byte, including version,
    # flags, time, CRC, size and reserved metadata the parser may ignore.
    canonical=BytesIO()
    with ZipFile(canonical,"w",compression=ZIP_STORED,allowZip64=False) as archive:
        for name,value in exact:
            info=ZipInfo(name,(1980,1,1,0,0,0))
            info.compress_type=ZIP_STORED
            info.create_system=3
            info.external_attr=0o600<<16
            archive.writestr(info,value)
    if raw!=canonical.getvalue():raise ValueError
    with ZipFile(BytesIO(raw)) as z:
        if tuple(z.namelist())!=_NAMES:raise ValueError
        infos=z.infolist()
        if sum(i.file_size for i in infos)>docx.MAX_DOCX_BYTES:raise ValueError
        roots={};offset=0
        if central_size!=sum(46+len(name) for name in _NAMES):raise ValueError
        for i,(name,expected) in zip(infos,exact):
            if (i.flag_bits or i.filename!=name or i.file_size!=len(expected)
                or i.compress_size!=i.file_size or i.compress_type!=ZIP_STORED
                or i.extra or i.comment or i.header_offset!=offset
                or i.date_time!=(1980,1,1,0,0,0)
                or i.create_system!=3 or i.external_attr!=0o600<<16):raise ValueError
            # Stored local member header, no local extra field or skipped bytes.
            local=raw[offset:offset+30]
            if local[:4]!=b"PK\x03\x04" or struct.unpack("<HH",local[26:30])!=(len(name),0):raise ValueError
            if raw[offset+30:offset+30+len(name)]!=name.encode("ascii"):raise ValueError
            offset+=30+len(name)+i.file_size
            value=z.read(i);parts.append(value)
            if value!=expected or b"<!DOCTYPE" in value or b"<!ENTITY" in value:raise ValueError
            root=ET.fromstring(value);roots[name]=root
            for e in root.iter():
                parts.extend(t.encode("utf-8") for t in (e.text,e.tail,*e.attrib.values()) if t is not None)
        if offset!=central_offset:raise ValueError
        for name,targets in (("_rels/.rels",("word/document.xml","docProps/core.xml")),
                             ("word/_rels/document.xml.rels",("styles.xml","header1.xml","footer1.xml"))):
            if tuple(r.get("Target") for r in roots[name])!=targets or any(
                r.tag!=_R+"Relationship" or r.get("TargetMode") is not None for r in roots[name]):raise ValueError
        root=roots["word/document.xml"]
        if [t.text for t in root.iter(_W+"t")]!=_texts(data):raise ValueError
        for tag in ("hyperlink","object","drawing","altChunk","instrText","fldSimple","sdt","customXml"):
            if list(root.iter(_W+tag)):raise ValueError
        if [t.text for t in roots["word/header1.xml"].iter(_W+"t")]!=["RAPORT TEHNIC"]:raise ValueError
        footer=roots["word/footer1.xml"]
        if [t.text for t in footer.iter(_W+"t")]!=["Pagina ","1"]:raise ValueError
        if [t.get(_W+"instr") for t in footer.iter(_W+"fldSimple")]!=["PAGE"]:raise ValueError
        core=roots["docProps/core.xml"]
        if core.findtext(_DC+"title")!=data.title or core.findtext(_DC+"creator") not in ("",None):raise ValueError
    return parts


def _pdf_parts(raw,data,template_id,pages):
    global _READER_MODULES
    if type(raw) is not bytes or not 0<len(raw)<=pdf.MAX_PDF_BYTES or pages!=1:raise ValueError
    with _PDF_LOCK:
        # Exact deterministic trusted output before any independent parser.
        expected=_PDF_CANONICAL(data,template_id=template_id)
        if type(expected) is not pdf.PdfResult or expected.pages!=pages or expected.pdf!=raw:raise ValueError
        pdf._clean_host()
        spec=PathFinder.find_spec("pypdf",list(pdf._CLEAN_PATH))
        if spec is None or spec.origin!=str(pdf._SITE/"pypdf/__init__.py"):raise ValueError
        loaded={k:v for k,v in sys.modules.items() if k=="pypdf" or k.startswith("pypdf.")}
        if _READER_MODULES is None:
            if loaded:raise ValueError
        elif set(loaded)!=set(_READER_MODULES) or any(loaded[k] is not v for k,v in _READER_MODULES.items()):
            raise ValueError
        import pypdf
        if pypdf.__version__!="6.21.4":raise ValueError
        from pypdf.generic import DictionaryObject,ArrayObject,IndirectObject,StreamObject
        reader=pypdf.PdfReader(BytesIO(raw),strict=True)
        if reader.is_encrypted or len(reader.pages)!=1:raise ValueError
        page=reader.pages[0]
        if (set(reader.trailer)!={"/ID","/Info","/Root","/Size"}
                or set(reader.root_object)!={"/PageMode","/Pages","/Type"}
                or set(page)!={"/Contents","/MediaBox","/Parent","/Resources","/Rotate","/Trans","/Type"}
                or abs(float(page.mediabox.width)-595.2756)>0.01
                or abs(float(page.mediabox.height)-841.8898)>0.01):raise ValueError
        if reader.metadata.title!=data.title or reader.metadata.author!="":raise ValueError
        parts=[raw];seen=set();count=0;total=len(raw)
        forbidden={"/AA","/OpenAction","/AcroForm","/Names","/JavaScript","/JS","/URI","/Launch",
                   "/EmbeddedFiles","/Annots","/RichMedia","/GoToR","/SubmitForm","/FileSpec","/XObject"}
        def append(value):
            nonlocal total
            total+=len(value)
            if total>4*1024*1024 or len(parts)>=4096:raise ValueError
            parts.append(value)
        def visit(obj,depth=0):
            nonlocal count
            count+=1
            if count>4096 or depth>40:raise ValueError
            if isinstance(obj,IndirectObject):
                key=(obj.idnum,obj.generation)
                if key in seen:return
                seen.add(key);visit(obj.get_object(),depth+1)
            elif isinstance(obj,DictionaryObject):
                if forbidden.intersection(obj.keys()) or obj.get("/Subtype")=="/Image":raise ValueError
                if isinstance(obj,StreamObject):
                    filters=obj.get("/Filter",[])
                    if isinstance(filters,str):filters=[filters]
                    if any(str(f) not in ("/ASCII85Decode","/FlateDecode") for f in filters):raise ValueError
                    append(obj.get_data())
                for k,v in obj.items():
                    append(str(k).encode("utf-8"));visit(v,depth+1)
            elif isinstance(obj,ArrayObject):
                for v in obj:visit(v,depth+1)
            elif isinstance(obj,str):append(obj.encode("utf-8"))
            elif isinstance(obj,bytes):append(bytes(obj))
        visit(reader.trailer)
        text=page.extract_text()
        expected_text=" ".join(("RAPORT TEHNIC","Pagina 1",*_texts(data)))
        if " ".join(text.split())!=" ".join(expected_text.split()):raise ValueError
        append(text.encode("utf-8"))
        _READER_MODULES={k:v for k,v in sys.modules.items() if k=="pypdf" or k.startswith("pypdf.")}
        return parts



_X="{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"
_A="{http://schemas.openxmlformats.org/drawingml/2006/main}"
_P="{http://schemas.openxmlformats.org/presentationml/2006/main}"
_XLSX_NAMES=("[Content_Types].xml","_rels/.rels","xl/workbook.xml",
             "xl/_rels/workbook.xml.rels","xl/styles.xml",
             "xl/worksheets/sheet1.xml","xl/worksheets/sheet2.xml")
_PPTX_NAMES=("[Content_Types].xml","_rels/.rels","ppt/presentation.xml",
             "ppt/_rels/presentation.xml.rels","ppt/slideMasters/slideMaster1.xml",
             "ppt/slideMasters/_rels/slideMaster1.xml.rels","ppt/slideLayouts/slideLayout1.xml",
             "ppt/slideLayouts/_rels/slideLayout1.xml.rels","ppt/theme/theme1.xml")+tuple(
                 name for i in range(1,6) for name in
                 (f"ppt/slides/slide{i}.xml",f"ppt/slides/_rels/slide{i}.xml.rels"))


def _workbook(data,proof):
    # The terminal is a finite JSON decimal number, not an exact binary
    # measurement. Preserve its existing lexical decimal (same as report)
    # as a rational; Excel's bounded projection is deliberately separate.
    values=(proof.head_m,proof.hydraulic_w,proof.shaft_w)
    if len(data.metrics)!=3 or any(type(v) not in (int,float) or str(v)!=m.value
                                   for v,m in zip(values,data.metrics)):raise ValueError
    return xlsx.WorkbookReport(data,tuple(xlsx.Column(m.label,m.unit,"NUMBER") for m in data.metrics),
                               (tuple(Fraction(m.value) for m in data.metrics),))


def _office_xml(raw,exact,limit,spreadsheet):
    # Only independently rebuilt, exact fixed generator parts. No supplied
    # package is parsed until all local/central/EOCD bytes equal canonical.
    if type(raw) is not bytes or not 0<len(raw)<=limit or not 1<=len(exact)<=50:raise ValueError
    canonical=BytesIO();expected=[]
    with ZipFile(canonical,"w",compression=ZIP_STORED,allowZip64=not spreadsheet) as z:
        for name,text in exact:
            if type(name) is not str or type(text) is not str:raise ValueError
            value=text.encode("utf-8");expected.append((name,value))
            info=ZipInfo(name,(1980,1,1,0,0,0));info.compress_type=ZIP_STORED
            if spreadsheet:
                info.create_system=3;info.external_attr=0o600<<16
            # PPTX deliberately matches its existing ZipInfo defaults.
            z.writestr(info,value)
    if raw!=canonical.getvalue():raise ValueError
    parts=[raw];roots={};total=len(raw)
    forbidden={"hyperlink","hyperlinks","hlinkClick","hlinkMouseOver","externalLink","externalLinks",
               "externalData","drawing","oleObject","oleObjects","oleObj","control","controls",
               "script","f","formula","pic","blip","audio","video","custData","embeddedFontLst",
               "webExtension","extLst","timing","transition"}
    with ZipFile(BytesIO(raw)) as z:
        if tuple(z.namelist())!=tuple(n for n,_ in expected):raise ValueError
        for name,value in expected:
            actual=z.read(name)
            if actual!=value or b"<!DOCTYPE" in actual or b"<!ENTITY" in actual:raise ValueError
            root=ET.fromstring(actual);roots[name]=root;parts.append(actual);total+=len(actual)
            for e in root.iter():
                if e.tag.rsplit("}",1)[-1] in forbidden:raise ValueError
                if e.tag==_R+"Relationship" and e.get("TargetMode") is not None:raise ValueError
                for text in (e.text,e.tail,*e.attrib.values()):
                    if text is not None:
                        b=text.encode("utf-8");parts.append(b);total+=len(b)
                if len(parts)>8192 or total>4*1024*1024:raise ValueError
    return roots,parts


def _rels(roots,name,targets):
    root=roots[name]
    if root.tag!=_R+"Relationships" or tuple(r.get("Target") for r in root)!=targets or any(
        r.tag!=_R+"Relationship" or r.get("TargetMode") is not None for r in root):raise ValueError


def _xlsx_parts(raw,workbook):
    prepared=xlsx._prepare(workbook)
    exact=xlsx._parts(workbook,prepared)
    if tuple(n for n,_ in exact)!=_XLSX_NAMES:raise ValueError
    roots,parts=_office_xml(raw,exact,xlsx.MAX_XLSX_BYTES,True)
    _rels(roots,"_rels/.rels",("xl/workbook.xml",))
    _rels(roots,"xl/_rels/workbook.xml.rels",("worksheets/sheet1.xml","worksheets/sheet2.xml","styles.xml"))
    if (roots["xl/workbook.xml"].tag!=_X+"workbook"
        or tuple(s.get("name") for s in roots["xl/workbook.xml"].iter(_X+"sheet"))!=("Rezumat","Date")
        or any(roots[n].tag!=_X+"worksheet" for n in ("xl/worksheets/sheet1.xml","xl/worksheets/sheet2.xml"))):raise ValueError
    summary=[e.text for e in roots["xl/worksheets/sheet1.xml"].iter(_X+"t")]
    if len(summary)!=len(_texts(workbook.summary))+1 or summary[:-1]!=_texts(workbook.summary):raise ValueError
    if not summary[-1].startswith("Notă numerică:"):raise ValueError
    root=roots["xl/worksheets/sheet2.xml"]
    rows=tuple(root.iter(_X+"row"))
    if len(rows)!=3 or tuple(r.get("r") for r in rows)!=("1","2","3"):raise ValueError
    def cells(row,expected):
        cs=tuple(row)
        if len(cs)!=len(expected):raise ValueError
        for i,(c,(kind,text)) in enumerate(zip(cs,expected)):
            if c.tag!=_X+"c" or c.get("r")!=chr(65+i)+row.get("r"):raise ValueError
            if kind=="number":
                if c.get("t")!="n" or tuple(e.tag for e in c)!=(_X+"v",) or c[0].text!=text:raise ValueError
            elif (c.get("t")!="inlineStr" or tuple(e.tag for e in c)!=(_X+"is",)
                  or tuple(e.tag for e in c[0])!=(_X+"t",) or c[0][0].text!=text):raise ValueError
    cells(rows[0],tuple(("text",t) for col in workbook.columns for t in (col.label,"Sursă exactă: "+col.label)))
    cells(rows[1],tuple(("text",col.unit) for col in workbook.columns for _ in range(2)))
    cells(rows[2],tuple((kind,text) for value in workbook.rows[0] for kind,text in
                       zip(("number","text"),xlsx._number(value))))
    parts.extend(t.encode("utf-8") for t in summary)
    return parts


def _pptx_parts(raw,data,slides_count):
    # Fixed selected report is five editable slides, no raster/chart/media.
    slides=pptx._slides(data)
    if type(slides_count) is not int or slides_count!=5 or len(slides)!=5:raise ValueError
    exact=tuple(pptx._parts(slides,()).items())
    if tuple(n for n,_ in exact)!=_PPTX_NAMES:raise ValueError
    roots,parts=_office_xml(raw,exact,pptx.MAX_PPTX_BYTES,False)
    _rels(roots,"_rels/.rels",("ppt/presentation.xml",))
    _rels(roots,"ppt/_rels/presentation.xml.rels",("slideMasters/slideMaster1.xml",)+
          tuple(f"slides/slide{i}.xml" for i in range(1,6)))
    _rels(roots,"ppt/slideMasters/_rels/slideMaster1.xml.rels",("../slideLayouts/slideLayout1.xml","../theme/theme1.xml"))
    _rels(roots,"ppt/slideLayouts/_rels/slideLayout1.xml.rels",("../slideMasters/slideMaster1.xml",))
    if roots["ppt/presentation.xml"].tag!=_P+"presentation" or len(tuple(roots["ppt/presentation.xml"].iter(_P+"sldId")))!=5:raise ValueError
    expected=((" ",data.title,data.subtitle),
              (" ",data.sections[0].heading,"2",*data.sections[0].paragraphs),
              (" ","Mărimi și valori","3"),
              (" ","Ipoteze și limitări","4",*data.assumptions),
              (" ","Sursă","5",data.source_note))
    def joined(node):return "".join(t.text or "" for t in node.iter(_A+"t"))
    for i,fields in enumerate(expected,1):
        _rels(roots,f"ppt/slides/_rels/slide{i}.xml.rels",("../slideLayouts/slideLayout1.xml",))
        root=roots[f"ppt/slides/slide{i}.xml"]
        if root.tag!=_P+"sld":raise ValueError
        shapes=tuple(joined(s) for s in root.iter(_P+"sp"))
        if shapes!=fields:raise ValueError
        parts.extend(t.encode("utf-8") for t in shapes)
        frames=tuple(root.iter(_P+"graphicFrame"))
        if i!=3:
            if frames:raise ValueError
            continue
        if len(frames)!=1:raise ValueError
        tables=tuple(frames[0].iter(_A+"tbl"))
        if len(tables)!=1:raise ValueError
        rows=tuple(tuple(joined(c) for c in r.iter(_A+"tc")) for r in tables[0].iter(_A+"tr"))
        if rows!=(("Mărime","Valoare","Unitate"),)+tuple((m.label,m.value,m.unit) for m in data.metrics):raise ValueError
        parts.extend(t.encode("utf-8") for row in rows for t in row)
    return parts

def prepare(c,scope,format,template_id,current):
    """Fixed selected fixture; PDF additionally requires the joint clean host."""
    try:
        if (type(c) is not history.Capture or c.artifact is not None or
            type(scope) is not tuple or len(scope)!=3 or any(type(v) is not str for v in scope)
            or type(format) is not str or format not in ("PDF","DOCX","XLSX","PPTX") or type(template_id) is not str
            or not callable(current)):return HOLD
        preset=select_preset(template_id)
        if preset is None or format in ("XLSX","PPTX") and template_id!="classic":return HOLD
        if format=="PDF":pdf._clean_host()
        if type(c.binding) is not history.Binding or scope!=history._ids(c.binding.permit):return HOLD
        if not history.isolated(c.binding.server):return HOLD
        proof,terminal=history._proof(c,current)
        data=_report(proof)
        workbook=_workbook(data,proof) if format=="XLSX" else None
        logical=_texts(data)
        if workbook is not None:
            for column,value in zip(workbook.columns,workbook.rows[0]):
                logical.extend((column.label,column.unit,"Sursă exactă: "+column.label,*xlsx._number(value)))
        _scan(c,[terminal]+[t.encode("utf-8") for t in logical],current)
        if format=="DOCX":
            result=docx.build_docx(data,template_id=template_id)
            if type(result) is not docx.DocxResult:return HOLD
            raw=result.docx
            if result.sha256!=sha256(raw).hexdigest():return HOLD
            parts=_docx_parts(raw,data,preset)
        elif format=="XLSX":
            result=xlsx.build_xlsx(workbook)
            if type(result) is not xlsx.XlsxResult:return HOLD
            raw=result.xlsx
            if type(raw) is not bytes or type(result.sha256) is not str or result.sha256!=sha256(raw).hexdigest():return HOLD
            parts=_xlsx_parts(raw,workbook)
        elif format=="PPTX":
            result=pptx.build_pptx(data,charts=())
            if type(result) is not pptx.PptxResult:return HOLD
            raw=result.pptx
            if type(raw) is not bytes or type(result.sha256) is not str or result.sha256!=sha256(raw).hexdigest():return HOLD
            parts=_pptx_parts(raw,data,result.slides)
        else:
            result=pdf.build_pdf(data,template_id=template_id)
            if type(result) is not pdf.PdfResult:return HOLD
            raw=result.pdf
            if result.sha256!=sha256(raw).hexdigest():return HOLD
            parts=_pdf_parts(raw,data,template_id,result.pages)
        _scan(c,parts,current)
        now,terminal_now=history._proof(c,current)
        if now!=proof or terminal_now!=terminal or not history.pinned(c) or current() is not True:return HOLD
        # The final protected proof includes independent owner callbacks. A
        # callback can register a new secret after our first compound scan.
        # Recheck the same validated bytes and logical fields with only the
        # live local pin predicate; do not invoke external current/owner again.
        _scan(c,[terminal]+[t.encode("utf-8") for t in logical]+parts,lambda:history.pinned(c))
        if scope!=history._ids(c.binding.permit) or not history.pinned(c):return HOLD
        return PresentationReceipt(*scope,sha256(terminal).hexdigest(),format,template_id,len(raw),result.sha256,raw)
    except Exception:return HOLD


def _receipt_fields(value):
    """Strict primitive comparison only; never trust an incoming receipt."""
    if type(value) is not PresentationReceipt or value.operational_authority is not False or value.export_authority is not False:
        raise ValueError
    def hexfield(text,length):
        return type(text) is str and len(text)==length and all(ch in '0123456789abcdef' for ch in text)
    scope=(value.project_id,value.conversation_id,value.mission_id)
    limits={"PDF":pdf.MAX_PDF_BYTES,"DOCX":docx.MAX_DOCX_BYTES,
            "XLSX":xlsx.MAX_XLSX_BYTES,"PPTX":pptx.MAX_PPTX_BYTES}
    if (not all(hexfield(v,32) for v in scope) or not hexfield(value.terminal_sha256,64)
            or type(value.version) is not str or value.version!=VERSION
            or type(value.format) is not str or value.format not in limits
            or type(value.template_id) is not str or not 1<=len(value.template_id)<=32
            or select_preset(value.template_id) is None
            or value.format in ("XLSX","PPTX") and value.template_id!="classic"
            or type(value.bytes_count) is not int or not 0<value.bytes_count<=limits[value.format]
            or type(value.artifact) is not bytes or len(value.artifact)!=value.bytes_count
            or not hexfield(value.artifact_sha256,64) or sha256(value.artifact).hexdigest()!=value.artifact_sha256):
        raise ValueError
    # Every compared item is now an exact built-in primitive; never invoke
    # dataclass/custom equality or coerce an untrusted object.
    return (*scope,value.terminal_sha256,value.format,value.template_id,
            value.bytes_count,value.artifact_sha256,value.artifact,value.version)


def revalidate(c,prior,current):
    """Fresh private presentation equality; never release/export permission.

    Reuse the full protected preparation and independent format/secret scans.
    The prior receipt is only a comparison candidate, not an issuer or grant.
    After the last external current callback, repeat the protected preparation
    with a callback-free local pin predicate: detect late terminal/secret drift
    without another caller callback after the final readback.
    """
    try:
        expected=_receipt_fields(prior)
        if (type(c) is not history.Capture or type(c.binding) is not history.Binding
                or c.artifact is not None or not callable(current)):return HOLD
        scope=history._ids(c.binding.permit)
        if type(scope) is not tuple or len(scope)!=3 or any(type(v) is not str for v in scope) or scope!=expected[:3]:return HOLD
        format,template_id=expected[4:6]
        fresh=prepare(c,scope,format,template_id,current)
        if _receipt_fields(fresh)!=expected or current() is not True or not history.pinned(c):return HOLD
        # No cached caller approval is passed to the renderer or owner.
        # Every internal fence still checks the exact live protected Capture.
        final=prepare(c,scope,format,template_id,lambda:history.pinned(c))
        if _receipt_fields(final)!=expected or not history.pinned(c):return HOLD
        return final
    except Exception:return HOLD
