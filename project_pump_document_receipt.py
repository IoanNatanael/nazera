"""Private selected historical PUMP DOCX presentation only; no export authority."""
from dataclasses import dataclass,field
from hashlib import sha256
from io import BytesIO
from xml.etree import ElementTree as ET
from zipfile import ZipFile, ZipInfo, ZIP_STORED
import struct
import project_pump_ready_history_http as history
import project_mission_pump_http as shared
import project_pump_ready_run as lane
from document_report_templates import select_preset
import document_pdf_report as pdf
import document_docx_report as docx

VERSION="pump_selected_document_receipt_v1"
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


def prepare(c,scope,format,template_id,current):
    """Fixed selected fixture, DOCX only; PDF HOLD until parser/host jointly proven."""
    try:
        if (type(c) is not history.Capture or c.artifact is not None or
            type(scope) is not tuple or len(scope)!=3 or any(type(v) is not str for v in scope)
            or type(format) is not str or format not in ("PDF","DOCX") or type(template_id) is not str
            or not callable(current)):return HOLD
        preset=select_preset(template_id)
        if preset is None or format=="PDF":return HOLD
        if type(c.binding) is not history.Binding or scope!=history._ids(c.binding.permit):return HOLD
        if not history.isolated(c.binding.server):return HOLD
        proof,terminal=history._proof(c,current)
        data=_report(proof)
        _scan(c,[terminal]+[t.encode("utf-8") for t in _texts(data)],current)
        result=docx.build_docx(data,template_id=template_id)
        if type(result) is not docx.DocxResult:return HOLD
        raw=result.docx
        if result.sha256!=sha256(raw).hexdigest():return HOLD
        _scan(c,_docx_parts(raw,data,preset),current)
        now,terminal_now=history._proof(c,current)
        if now!=proof or terminal_now!=terminal or not history.pinned(c) or current() is not True:return HOLD
        return PresentationReceipt(*scope,sha256(terminal).hexdigest(),format,template_id,len(raw),result.sha256,raw)
    except Exception:return HOLD
