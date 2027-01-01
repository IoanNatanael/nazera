"""Bounded offline plain-text A4 report; optional pinned local renderer only."""
from dataclasses import dataclass
from hashlib import sha256
from io import BytesIO
from pathlib import Path
import os
import sys
from importlib.machinery import BuiltinImporter, FrozenImporter, PathFinder, FileFinder
import zipimport
from threading import RLock
import unicodedata

MAX_CHARS=16000
MAX_PAGES=20
MAX_PDF_BYTES=1024*1024
REPORTLAB_VERSION="4.4.10"
_FONT_FILES=(
    ("NAZERAD1NotoRegular","/usr/share/fonts/truetype/noto/NotoSans-Regular.ttf",
     "89c3c497f618fdaa0b2d1e98fef93582f28c71debd2c4a8cdf41f190ced2909d"),
    ("NAZERAD1NotoBold","/usr/share/fonts/truetype/noto/NotoSans-Bold.ttf",
     "e83493c945848ecd4a9ad0f6d19164541a0d3e23a9c952304a00a46e00272ac5"),
)
_LOCK=RLock()
_FONTS=None
_RENDERER_MODULES=None
_RUNTIME=Path("/opt/codex/runtimes/codex-primary-runtime/dependencies/python")
_SITE=_RUNTIME/"lib/python3.12/site-packages"
_CLEAN_PATH=tuple(str(p) for p in (_RUNTIME/"lib/python312.zip",
    _RUNTIME/"lib/python3.12",_RUNTIME/"lib/python3.12/lib-dynload",_SITE))
_AMBIENT=("reportlab_settings","reportlab_mods")
_LOCAL_AMBIENT=("reportlab.local_rl_settings","reportlab.local_rl_mods")



@dataclass(frozen=True,slots=True)
class Section:
    heading: str
    paragraphs: tuple[str,...]


@dataclass(frozen=True,slots=True)
class Metric:
    label: str
    value: str
    unit: str


@dataclass(frozen=True,slots=True)
class Report:
    title: str
    subtitle: str
    sections: tuple[Section,...]
    metrics: tuple[Metric,...]
    source_note: str
    assumptions: tuple[str,...]


@dataclass(frozen=True,slots=True)
class Refused:
    reason: str


@dataclass(frozen=True,slots=True)
class PdfResult:
    pdf: bytes
    pages: int
    sha256: str


class _Refusal(Exception):
    pass


def _validate(data):
    if (type(data) is not Report or type(data.sections) is not tuple
            or not 1<=len(data.sections)<=12 or type(data.metrics) is not tuple
            or not 1<=len(data.metrics)<=64 or type(data.assumptions) is not tuple
            or not 1<=len(data.assumptions)<=12):
        raise _Refusal("SHAPE")
    total=0
    values=[]
    def text(s,limit):
        nonlocal total
        if type(s) is not str or not 1<=len(s)<=limit or not s.strip():
            raise _Refusal("TEXT")
        # No controls, zero width, bidi overrides, line separators or
        # unpaired surrogates. No markup parsing or URL interpretation.
        if (any(unicodedata.category(c)[0]=="C" or
                unicodedata.category(c) in {"Zl","Zp"} for c in s)
                or unicodedata.normalize("NFC",s)!=s
                or any(marker in s.casefold() for marker in ("://","www.","mailto:","file:"))):
            raise _Refusal("TEXT")
        total+=len(s)
        if total>MAX_CHARS:
            raise _Refusal("LIMIT")
        values.append(s)
    text(data.title,120);text(data.subtitle,200)
    for section in data.sections:
        if type(section) is not Section or type(section.paragraphs) is not tuple or not 1<=len(section.paragraphs)<=12:
            raise _Refusal("SHAPE")
        text(section.heading,100)
        for t in section.paragraphs:text(t,1800)
    for metric in data.metrics:
        if type(metric) is not Metric:raise _Refusal("SHAPE")
        text(metric.label,120);text(metric.value,120);text(metric.unit,60)
    text(data.source_note,800)
    for t in data.assumptions:text(t,800)
    return values


def _clean_host():
    # A cooperating offline host, not a sandbox for hostile in-process code.
    # No user/home configuration is read: only a private scratch HOME is
    # supported and ambient settings/mods are detected by spec or lstat.
    if (sys.platform!="linux" or not sys.flags.isolated or not sys.flags.no_site
            or not sys.flags.dont_write_bytecode or
            Path(sys.executable).resolve()!=(_RUNTIME/"bin/python3.12").resolve()
            or tuple(sys.path)!=_CLEAN_PATH or
            tuple(sys.meta_path)!=(BuiltinImporter,FrozenImporter,PathFinder)
            or len(sys.path_hooks)!=2 or sys.path_hooks[0] is not zipimport.zipimporter
            or getattr(sys.path_hooks[1],"__module__",None)!="_frozen_importlib_external"
            or getattr(sys.path_hooks[1],"__qualname__",None)!="FileFinder.path_hook.<locals>.path_hook_for_FileFinder"
            or any(v is not None and type(v) not in (FileFinder,zipimport.zipimporter)
                   for v in sys.path_importer_cache.values())
            or any(k.startswith("RL_") for k in os.environ)
            or "site" in sys.modules):
        raise _Refusal("HOST")
    try:
        home=Path(os.environ["HOME"])
        if (not home.is_absolute() or home.resolve()!=home or
                not home.is_relative_to(Path("/tmp")) or home==Path("/tmp")):
            raise _Refusal("HOST")
        st=home.stat()
        if not home.is_dir() or st.st_uid!=os.getuid() or st.st_mode&0o7777!=0o700:
            raise _Refusal("HOST")
        for name in (".reportlab_settings",".reportlab_mods"):
            try:(home/name).lstat()
            except FileNotFoundError:pass
            else:raise _Refusal("HOST")
        if any(name in sys.modules for name in _AMBIENT+_LOCAL_AMBIENT):
            raise _Refusal("HOST")
        for name in _AMBIENT:
            if PathFinder.find_spec(name,list(_CLEAN_PATH)) is not None:
                raise _Refusal("HOST")
        pkg=PathFinder.find_spec("reportlab",list(_CLEAN_PATH))
        if pkg is None or pkg.origin!=str(_SITE/"reportlab/__init__.py"):
            raise _Refusal("DEPENDENCY")
        for name in _LOCAL_AMBIENT:
            if PathFinder.find_spec(name,[str(_SITE/"reportlab")]) is not None:
                raise _Refusal("HOST")
        loaded={name:obj for name,obj in sys.modules.items()
                if name=="reportlab" or name.startswith("reportlab.")}
        if _RENDERER_MODULES is None:
            if loaded:raise _Refusal("HOST")
        elif set(loaded)!=set(_RENDERER_MODULES) or any(loaded.get(name) is not obj for name,obj in _RENDERER_MODULES.items()):
            raise _Refusal("HOST")
    except (OSError,ValueError,KeyError,ImportError):
        raise _Refusal("HOST") from None


def _renderer():
    global _FONTS,_RENDERER_MODULES
    _clean_host()
    try:
        import reportlab
        if reportlab.Version!=REPORTLAB_VERSION:raise _Refusal("DEPENDENCY")
        from reportlab.pdfbase import pdfmetrics
        from reportlab.pdfbase.ttfonts import TTFont
        from reportlab.pdfgen import canvas
        from reportlab.lib.pagesizes import A4
        if _RENDERER_MODULES is None:
            _RENDERER_MODULES={name:obj for name,obj in sys.modules.items()
                               if name=="reportlab" or name.startswith("reportlab.")}
    except ImportError:
        raise _Refusal("DEPENDENCY") from None
    if _FONTS is None:
        fonts=[]
        for name,path,digest in _FONT_FILES:
            # Fixed trusted local dependency only; no caller-supplied path.
            try:
                with Path(path).open("rb") as f:raw=f.read(1024*1024+1)
            except OSError:
                raise _Refusal("FONT") from None
            if len(raw)>1024*1024 or sha256(raw).hexdigest()!=digest:
                raise _Refusal("FONT")
            font=TTFont(name,BytesIO(raw),validate=1,shapable=False)
            pdfmetrics.registerFont(font)
            if pdfmetrics.getFont(name) is not font:raise _Refusal("FONT")
            fonts.append(font)
        _FONTS=tuple(fonts)
    if any(pdfmetrics.getFont(f.fontName) is not f for f in _FONTS):
        raise _Refusal("FONT")
    return canvas,A4,pdfmetrics,_FONTS


def build_pdf(data: Report) -> PdfResult | Refused:
    """Only plain typed data, deterministic PDF bytes or fixed refusal."""
    global _RENDERER_MODULES
    try:values=_validate(data)
    except _Refusal as exc:return Refused(str(exc))
    with _LOCK:
        try:
            canvas,A4,pm,fonts=_renderer()
            # Both fonts must cover all actual requested glyphs.
            if any(not f.face.charToGlyph.get(ord(c)) for f in fonts for s in values for c in s):
                raise _Refusal("GLYPH")
            regular,bold=(f.fontName for f in fonts)
            out=BytesIO()
            pdf=canvas.Canvas(out,pagesize=A4,invariant=1,pageCompression=1)
            pdf.setTitle("NAZERA - raport offline")
            pdf.setAuthor("NAZERA")
            w,h=A4;left=50;right=w-50;usable=right-left
            bottom=57
            page=0;y=0
            navy="#17364B";teal="#006B73";ink="#243746";muted="#52687A"
            def line(s,x,baseline,size=10,font=regular,color=ink):
                pdf.setFont(font,size);pdf.setFillColor(color)
                pdf.drawString(x,baseline,s)
            def new_page():
                nonlocal page,y
                if page:pdf.showPage()
                page+=1
                if page>MAX_PAGES:raise _Refusal("LIMIT")
                pdf.setFillColor(navy);pdf.rect(0,h-31,w,31,fill=1,stroke=0)
                line("NAZERA  /  RAPORT TEHNIC",left,h-20,9,bold,"#FFFFFF")
                pdf.setStrokeColor("#CCD8DE");pdf.line(left,43,right,43)
                line("Raport offline  •  Date furnizate",left,27,8,regular,muted)
                pdf.setFillColor(muted);pdf.setFont(regular,8)
                pdf.drawRightString(right,27,f"Pagina {page}")
                y=h-61
            def ensure(height):
                if y-height<bottom:new_page()
            def wrap(s,width,font,size):
                # Plain glyph metrics; split overlong tokens character by
                # character so even literal markup cannot overflow.
                lines=[];current=""
                for word in s.split(" "):
                    attempt=word if not current else current+" "+word
                    if pm.stringWidth(attempt,font,size)<=width:
                        current=attempt;continue
                    if current:lines.append(current);current=""
                    for c in word:
                        if current and pm.stringWidth(current+c,font,size)>width:
                            lines.append(current);current=""
                        current+=c
                if current:lines.append(current)
                return lines or [""]
            def block(s,size=10,font=regular,color=ink,leading=15,gap=5):
                nonlocal y
                for text in wrap(s,usable,font,size):
                    ensure(leading)
                    line(text,left,y,size,font,color);y-=leading
                y-=gap
            def heading(s):
                nonlocal y
                ls=wrap(s,usable,bold,13);ensure(18*len(ls)+20)
                for text in ls:
                    line(text,left,y,13,bold,teal);y-=18
                y-=4
            new_page()
            block(data.title,23,bold,navy,29,6)
            block(data.subtitle,12,regular,muted,17,14)
            for section in data.sections:
                heading(section.heading)
                for para in section.paragraphs:block(para)
                y-=8
            heading("Mărimi și valori")
            widths=(usable*.45,usable*.35,usable*.20)
            def table_header():
                nonlocal y
                ensure(28);pdf.setFillColor(navy);pdf.rect(left,y-19,usable,23,fill=1,stroke=0)
                x=left
                for text,width in zip(("Mărime","Valoare","Unitate"),widths):
                    line(text,x+7,y-10,9,bold,"#FFFFFF");x+=width
                y-=23
            table_header()
            for index,metric in enumerate(data.metrics):
                cells=[wrap(s,width-14,regular,9) for s,width in zip((metric.label,metric.value,metric.unit),widths)]
                height=14*max(map(len,cells))+12
                if y-height<bottom:new_page();table_header()
                pdf.setFillColor("#F0F5F6" if index%2==0 else "#FFFFFF")
                pdf.rect(left,y-height+4,usable,height,fill=1,stroke=0)
                x=left
                for texts,width in zip(cells,widths):
                    for j,text in enumerate(texts):line(text,x+7,y-8-14*j,9)
                    x+=width
                y-=height
            y-=18
            heading("Ipoteze și limitări")
            for t in data.assumptions:block(t)
            heading("Sursă")
            block(data.source_note)
            pdf.save()
            raw=out.getvalue()
            if len(raw)>MAX_PDF_BYTES:raise _Refusal("LIMIT")
            _RENDERER_MODULES={name:obj for name,obj in sys.modules.items()
                               if name=="reportlab" or name.startswith("reportlab.")}
            return PdfResult(raw,page,sha256(raw).hexdigest())
        except _Refusal as exc:return Refused(str(exc))
        except Exception:return Refused("RENDER")
