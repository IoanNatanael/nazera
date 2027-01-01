"""Private selected historical PUMP document presentation; no export authority."""
from dataclasses import dataclass,field
from hashlib import sha256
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


def prepare(c,scope,format,template_id,current):
    """Fixed selected fixture; PDF additionally requires the joint clean host."""
    try:
        if (type(c) is not history.Capture or c.artifact is not None or
            type(scope) is not tuple or len(scope)!=3 or any(type(v) is not str for v in scope)
            or type(format) is not str or format not in ("PDF","DOCX") or type(template_id) is not str
            or not callable(current)):return HOLD
        preset=select_preset(template_id)
        if preset is None:return HOLD
        if format=="PDF":pdf._clean_host()
        if type(c.binding) is not history.Binding or scope!=history._ids(c.binding.permit):return HOLD
        if not history.isolated(c.binding.server):return HOLD
        proof,terminal=history._proof(c,current)
        data=_report(proof)
        _scan(c,[terminal]+[t.encode("utf-8") for t in _texts(data)],current)
        if format=="DOCX":
            result=docx.build_docx(data,template_id=template_id)
            if type(result) is not docx.DocxResult:return HOLD
            raw=result.docx
            if result.sha256!=sha256(raw).hexdigest():return HOLD
            parts=_docx_parts(raw,data,preset)
        else:
            result=pdf.build_pdf(data,template_id=template_id)
            if type(result) is not pdf.PdfResult:return HOLD
            raw=result.pdf
            if result.sha256!=sha256(raw).hexdigest():return HOLD
            parts=_pdf_parts(raw,data,template_id,result.pages)
        _scan(c,parts,current)
        now,terminal_now=history._proof(c,current)
        if now!=proof or terminal_now!=terminal or not history.pinned(c) or current() is not True:return HOLD
        return PresentationReceipt(*scope,sha256(terminal).hexdigest(),format,template_id,len(raw),result.sha256,raw)
    except Exception:return HOLD
