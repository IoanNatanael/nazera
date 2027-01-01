"""Bounded offline plain-text A4 report; optional pinned local renderer only."""
from dataclasses import dataclass
from fractions import Fraction
from hashlib import sha256
from io import BytesIO
from pathlib import Path
import os
import sys
from importlib.machinery import BuiltinImporter, FrozenImporter, PathFinder, FileFinder
import zipimport
from threading import RLock
import unicodedata
from document_report_templates import select_preset

MAX_CHARS=16000
MAX_PAGES=20
MAX_PDF_BYTES=1024*1024
MAX_CHARTS=3
MAX_CHART_POINTS=512
MAX_CHART_MAGNITUDE=10**12
MAX_RATIONAL_BITS=128
REPORTLAB_VERSION="4.4.10"
_FONT_FILES=(
    ("NAZERAD1NotoRegular","/usr/share/fonts/truetype/noto/NotoSans-Regular.ttf",
     "89c3c497f618fdaa0b2d1e98fef93582f28c71debd2c4a8cdf41f190ced2909d"),
    ("NAZERAD1NotoBold","/usr/share/fonts/truetype/noto/NotoSans-Bold.ttf",
     "e83493c945848ecd4a9ad0f6d19164541a0d3e23a9c952304a00a46e00272ac5"),
)
_SERIF_FILES=(
    ("NAZERAD1NotoSerifRegular","/usr/share/fonts/truetype/noto/NotoSerif-Regular.ttf",
     "9d7583b7dc9e812afd32a14280c5cac3160012efe50c8d08938f4fea266ff67f"),
    ("NAZERAD1NotoSerifBold","/usr/share/fonts/truetype/noto/NotoSerif-Bold.ttf",
     "0af0ff2be8f84910fb21ec5fe1b6b7395e3073250502a334baf6ca2f860c88fe"),
)
_SERIF_FONTS=None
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
class ChartPoint:
    x: int | Fraction
    y: int | Fraction


@dataclass(frozen=True,slots=True)
class ChartSeries:
    label: str
    points: tuple[ChartPoint,...]


@dataclass(frozen=True,slots=True)
class LineChart:
    title: str
    x_label: str
    x_unit: str
    y_label: str
    y_unit: str
    series: tuple[ChartSeries,...]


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


def _number(value):
    # Reject floats (including NaN/Inf), bool, subclasses and unbounded
    # integers before any rational conversion or arithmetic.
    if type(value) is int:
        if value.bit_length()>MAX_RATIONAL_BITS:raise _Refusal("CHART_NUMBER")
        value=Fraction(value)
    elif type(value) is not Fraction:
        raise _Refusal("CHART_NUMBER")
    if (value.numerator.bit_length()>MAX_RATIONAL_BITS
            or value.denominator.bit_length()>MAX_RATIONAL_BITS
            or abs(value)>MAX_CHART_MAGNITUDE):
        raise _Refusal("CHART_NUMBER")
    return value


def _validate(data,charts=()):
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
    if type(charts) is not tuple or len(charts)>MAX_CHARTS:
        raise _Refusal("CHART_SHAPE")
    for chart in charts:
        if type(chart) is not LineChart or type(chart.series) is not tuple or not 1<=len(chart.series)<=2:
            raise _Refusal("CHART_SHAPE")
        text(chart.title,90);text(chart.x_label,60);text(chart.x_unit,20)
        text(chart.y_label,60);text(chart.y_unit,20)
        count=0;labels=set()
        for series in chart.series:
            if type(series) is not ChartSeries or type(series.points) is not tuple or not 2<=len(series.points)<=MAX_CHART_POINTS:
                raise _Refusal("CHART_SHAPE")
            text(series.label,80)
            if series.label in labels:raise _Refusal("CHART_SHAPE")
            labels.add(series.label)
            count+=len(series.points)
            if count>MAX_CHART_POINTS:raise _Refusal("CHART_LIMIT")
            previous=None
            for point in series.points:
                if type(point) is not ChartPoint:raise _Refusal("CHART_SHAPE")
                x=_number(point.x);_number(point.y)
                if previous is not None and x<=previous:raise _Refusal("CHART_ORDER")
                previous=x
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


def _pinned_fonts(pm,TTFont,files):
    fonts=[]
    for name,path,digest in files:
        # Fixed trusted local dependency only; no caller-supplied path.
        try:
            with Path(path).open("rb") as f:raw=f.read(1024*1024+1)
        except OSError:
            raise _Refusal("FONT") from None
        if len(raw)>1024*1024 or sha256(raw).hexdigest()!=digest:
            raise _Refusal("FONT")
        font=TTFont(name,BytesIO(raw),validate=1,shapable=False)
        pm.registerFont(font)
        if pm.getFont(name) is not font:raise _Refusal("FONT")
        fonts.append(font)
    return tuple(fonts)


def _classic_fonts(pm):
    global _SERIF_FONTS
    # Called only after the qualified renderer is initialized under _LOCK.
    from reportlab.pdfbase.ttfonts import TTFont
    if _SERIF_FONTS is None:_SERIF_FONTS=_pinned_fonts(pm,TTFont,_SERIF_FILES)
    if any(pm.getFont(f.fontName) is not f for f in _SERIF_FONTS):
        raise _Refusal("FONT")
    return _SERIF_FONTS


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
    if _FONTS is None:_FONTS=_pinned_fonts(pdfmetrics,TTFont,_FONT_FILES)
    if any(pdfmetrics.getFont(f.fontName) is not f for f in _FONTS):
        raise _Refusal("FONT")
    return canvas,A4,pdfmetrics,_FONTS



def _chart_geometry(chart):
    """Exact common bounds of an already validated LineChart."""
    pts=tuple(tuple((Fraction(p.x),Fraction(p.y)) for p in series.points)
              for series in chart.series)
    return (pts,min(x for series in pts for x,_ in series),
            max(x for series in pts for x,_ in series),
            min(v for series in pts for _,v in series),
            max(v for series in pts for _,v in series))


def _chart_normalize(x,v,xmin,xmax,ymin,ymax):
    return ((x-xmin)/(xmax-xmin),
            Fraction(1,2) if ymin==ymax else (v-ymin)/(ymax-ymin))


def _chart_tick(value):
    # Prefer exact terminating decimals for ordinary axes.
    den=value.denominator;finite=den
    for factor in (2,5):
        while finite%factor==0:finite//=factor
    if finite==1:
        whole,rem=divmod(abs(value.numerator),den);digits=[]
        while rem and len(digits)<12:
            digit,rem=divmod(rem*10,den);digits.append(str(digit))
        exact=("-" if value<0 else "")+str(whole)+("."+"".join(digits) if digits else "")
        if not rem and len(exact)<=13:return exact
    exact=str(value)
    return exact if len(exact)<=13 else f"~{float(value):.7g}"

def build_pdf(data: Report, *, charts: tuple[LineChart,...]=(), template_id: str | None=None) -> PdfResult | Refused:
    """Only plain typed data, deterministic PDF bytes or fixed refusal."""
    global _RENDERER_MODULES
    try:preset=select_preset(template_id)
    except ValueError:return Refused("TEMPLATE")
    try:values=_validate(data,charts)
    except _Refusal as exc:return Refused(str(exc))
    with _LOCK:
        try:
            canvas,A4,pm,fonts=_renderer()
            if template_id=="classic":fonts=_classic_fonts(pm)
            # Both fonts must cover all actual requested glyphs.
            if any(not f.face.charToGlyph.get(ord(c)) for f in fonts for s in values for c in s):
                raise _Refusal("GLYPH")
            regular,bold=(f.fontName for f in fonts)
            out=BytesIO()
            pdf=canvas.Canvas(out,pagesize=A4,invariant=1,pageCompression=1)
            pdf.setTitle("NAZERA - raport offline" if preset is None else data.title)
            pdf.setAuthor("NAZERA" if preset is None else "")
            w,h=A4;left=50;right=w-50;usable=right-left
            bottom=57
            page=0;y=0
            navy="#17364B";teal="#006B73";ink="#243746";muted="#52687A"
            table="#17364B";table_text="#FFFFFF";alternate="#F0F5F6";rule="#CCD8DE"
            title_size=23;heading_size=13;body_size=10;body_leading=15;body_gap=5
            if preset is not None:
                navy,teal,ink,muted=("#"+v for v in (preset.title,preset.heading,preset.ink,preset.muted))
                table,table_text,alternate,rule=("#"+v for v in (preset.table,preset.table_text,preset.alternate,preset.rule))
                title_size,heading_size,body_size,body_leading,body_gap=(preset.title_size,preset.heading_size,preset.body_size,preset.leading,preset.gap)
            def line(s,x,baseline,size=10,font=regular,color=ink):
                pdf.setFont(font,size);pdf.setFillColor(color)
                pdf.drawString(x,baseline,s)
            def new_page():
                nonlocal page,y
                if page:pdf.showPage()
                page+=1
                if page>MAX_PAGES:raise _Refusal("LIMIT")
                if preset is None:
                    pdf.setFillColor(navy);pdf.rect(0,h-31,w,31,fill=1,stroke=0)
                    line("NAZERA  /  RAPORT TEHNIC",left,h-20,9,bold,"#FFFFFF")
                    pdf.setStrokeColor("#CCD8DE");pdf.line(left,43,right,43)
                    line("Raport offline  •  Date furnizate",left,27,8,regular,muted)
                else:
                    if preset.frame=="bar":
                        pdf.setFillColor(navy);pdf.rect(left,h-32,usable,20,fill=1,stroke=0)
                        line("RAPORT TEHNIC",left+8,h-25,9,bold,"#FFFFFF")
                    else:
                        if preset.frame=="rail":
                            pdf.setFillColor(teal);pdf.rect(0,0,7,h,fill=1,stroke=0)
                        line("RAPORT TEHNIC",left,h-24,9,bold,muted)
                        pdf.setStrokeColor(rule);pdf.line(left,h-34,right,h-34)
                    pdf.setStrokeColor(rule);pdf.line(left,43,right,43)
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
            def block(s,size=body_size,font=regular,color=ink,leading=body_leading,gap=body_gap):
                nonlocal y
                for text in wrap(s,usable,font,size):
                    ensure(leading)
                    line(text,left,y,size,font,color);y-=leading
                y-=gap
            def heading(s):
                nonlocal y
                leading=heading_size+5
                ls=wrap(s,usable,bold,heading_size);ensure(leading*len(ls)+20)
                for text in ls:
                    line(text,left,y,heading_size,bold,teal);y-=leading
                y-=4
            new_page()
            block(data.title,title_size,bold,navy,title_size+6,6)
            block(data.subtitle,12,regular,muted,17,14)
            for section in data.sections:
                heading(section.heading)
                for para in section.paragraphs:block(para)
                y-=8
            heading("Mărimi și valori")
            widths=(usable*.45,usable*.35,usable*.20)
            def table_header():
                nonlocal y
                ensure(28);pdf.setFillColor(table);pdf.rect(left,y-19,usable,23,fill=1,stroke=0)
                if preset is not None:
                    pdf.setStrokeColor(rule);pdf.line(left,y-19,right,y-19)
                x=left
                for text,width in zip(("Mărime","Valoare","Unitate"),widths):
                    line(text,x+7,y-10,9,bold,table_text);x+=width
                y-=23
            table_header()
            for index,metric in enumerate(data.metrics):
                cells=[wrap(s,width-14,regular,9) for s,width in zip((metric.label,metric.value,metric.unit),widths)]
                height=14*max(map(len,cells))+12
                if y-height<bottom:new_page();table_header()
                pdf.setFillColor(alternate if index%2==0 else "#FFFFFF")
                pdf.rect(left,y-height+4,usable,height,fill=1,stroke=0)
                if preset is not None:
                    pdf.setStrokeColor(rule);pdf.line(left,y-height+4,right,y-height+4)
                x=left
                for texts,width in zip(cells,widths):
                    for j,text in enumerate(texts):line(text,x+7,y-8-14*j,9)
                    x+=width
                y-=height
            y-=18
            def draw_chart(chart):
                nonlocal y
                # Both axes use exact rational bounds. Only normalized
                # bounded PDF point coordinates are converted to floats.
                pts,xmin,xmax,ymin,ymax=_chart_geometry(chart)
                tick=_chart_tick
                subtitle=(f"X: {chart.x_label} ({chart.x_unit}); Y: {chart.y_label} ({chart.y_unit})")
                domain=(f"Limite exacte X: {xmin} .. {xmax}; Y: {ymin} .. {ymax}. "
                        "Axe ~ aproximative; legături liniare între probe.")
                titles=wrap(chart.title,usable,bold,13)
                subtitles=wrap(subtitle,usable,regular,9)
                domains=wrap(domain,usable,regular,8)
                legends=[wrap(series.label,usable-30,regular,9) for series in chart.series]
                required=18*len(titles)+13*len(subtitles)+145+12*len(domains)+sum(13*len(ls)+4 for ls in legends)+12
                ensure(required)
                for t in titles:line(t,left,y,13,bold,teal);y-=18
                for t in subtitles:line(t,left,y,9,regular,muted);y-=13
                x0=left+90;x1=right-10
                top=y-8;floor=top-106
                width=x1-x0;height=top-floor
                pdf.setStrokeColor("#CCD8DE");pdf.setLineWidth(0.7)
                pdf.line(x0,floor,x1,floor);pdf.line(x0,floor,x0,top)
                pdf.setFont(regular,8);pdf.setFillColor(muted)
                if ymin==ymax:
                    pdf.drawRightString(x0-5,floor+height/2,tick(ymin))
                else:
                    pdf.drawRightString(x0-5,top-3,tick(ymax))
                    pdf.drawRightString(x0-5,floor,tick(ymin))
                line(tick(xmin),x0,floor-13,8,regular,muted)
                pdf.setFont(regular,8);pdf.setFillColor(muted)
                pdf.drawRightString(x1,floor-13,tick(xmax))
                colors=("#006B73","#B45309") if preset is None else (teal,navy if navy!=teal else muted)
                for i,series in enumerate(pts):
                    pdf.setStrokeColor(colors[i]);pdf.setLineWidth(1.6)
                    pdf.setDash(4,3) if i else pdf.setDash()
                    path=pdf.beginPath()
                    for j,(x,v) in enumerate(series):
                        nx,ny=_chart_normalize(x,v,xmin,xmax,ymin,ymax)
                        px=x0+width*float(nx)
                        py=floor+height/2 if ymin==ymax else floor+height*float(ny)
                        if j:path.lineTo(px,py)
                        else:path.moveTo(px,py)
                    pdf.drawPath(path)
                pdf.setDash();pdf.setLineWidth(1)
                y=floor-28
                for i,ls in enumerate(legends):
                    pdf.setStrokeColor(colors[i]);pdf.setLineWidth(1.6)
                    pdf.setDash(4,3) if i else pdf.setDash()
                    pdf.line(left,y+3,left+24,y+3)
                    pdf.setDash();pdf.setLineWidth(1)
                    for t in ls:line(t,left+30,y,9);y-=13
                    y-=4
                for t in domains:line(t,left,y,8,regular,muted);y-=12
                y-=12
            for chart in charts:
                draw_chart(chart)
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
