"""Bounded offline LineChart rasterization; no untrusted images or file output."""
from dataclasses import dataclass
from fractions import Fraction
from hashlib import sha256
from io import BytesIO
from importlib.machinery import BuiltinImporter,FrozenImporter,PathFinder,FileFinder
import os
from pathlib import Path
import stat
import struct
import sys
from threading import RLock
import zipimport
import zlib

import document_pdf_report as d

WIDTH,HEIGHT=1400,900
MAX_PNG_BYTES=1024*1024
PILLOW_VERSION="13.0.0"
_PILLOW_DIGEST="9a3093ed33cc2185b48843ca86edc6b53420a76f3c8863f7b2b2dee77a7cabc3"
_ALLOWED=frozenset(chr(i) for i in range(32,127))|frozenset(
    "ăâîșțĂÂÎȘȚşţŞŢ°µμ±×÷ΩΔ²³·–—αβγλπσφρτω")
_LOCK=RLock()
_MODULES=None
_SIGNATURE=b"\x89PNG\r\n\x1a\n"
_COLORS=((0,107,115),(180,83,9))


@dataclass(frozen=True,slots=True)
class PngResult:
    png: bytes
    width: int
    height: int
    sha256: str


def _need(ok,reason):
    if not ok:raise d._Refusal(reason)


def _clean_host():
    _need(sys.platform=="linux" and sys.flags.isolated and sys.flags.no_site
          and sys.flags.dont_write_bytecode and Path(sys.executable).resolve()==(d._RUNTIME/"bin/python3.12").resolve()
          and tuple(sys.path)==d._CLEAN_PATH and tuple(sys.meta_path)==(BuiltinImporter,FrozenImporter,PathFinder)
          and len(sys.path_hooks)==2 and sys.path_hooks[0] is zipimport.zipimporter
          and getattr(sys.path_hooks[1],"__module__",None)=="_frozen_importlib_external"
          and getattr(sys.path_hooks[1],"__qualname__",None)=="FileFinder.path_hook.<locals>.path_hook_for_FileFinder"
          and all(v is None or type(v) in (FileFinder,zipimport.zipimporter) for v in sys.path_importer_cache.values())
          and "site" not in sys.modules and not any(k.startswith(("PILLOW_","FREETYPE_","LD_","DYLD_")) for k in os.environ),
          "HOST")
    home=Path(os.environ["HOME"])
    _need(home.is_absolute() and home.resolve()==home and home.is_relative_to(Path("/tmp"))
          and home!=Path("/tmp"),"HOST")
    st=home.stat()
    _need(stat.S_ISDIR(st.st_mode) and st.st_uid==os.getuid() and st.st_mode&0o7777==0o700,"HOST")
    pkg=PathFinder.find_spec("PIL",list(d._CLEAN_PATH))
    _need(pkg is not None and pkg.origin==str(d._SITE/"PIL/__init__.py"),"DEPENDENCY")
    loaded={k:v for k,v in sys.modules.items() if k=="PIL" or k.startswith("PIL.")}
    _need((not loaded if _MODULES is None else set(loaded)==set(_MODULES)
           and all(loaded[k] is _MODULES[k] for k in loaded)),"HOST")


def _dependency_pin():
    # Fixed local immutable managed package, including pyc and bundled libs.
    rows=[];total=0
    for folder in ("PIL","pillow.libs"):
        base=d._SITE/folder
        _need(base.is_dir() and not base.is_symlink(),"DEPENDENCY")
        entries=[]
        for p in base.rglob("*"):
            _need(len(entries)<256 and len(p.relative_to(base).parts)<=2,"DEPENDENCY")
            s=p.lstat()
            _need(not p.is_symlink() and (stat.S_ISDIR(s.st_mode) or stat.S_ISREG(s.st_mode)),"DEPENDENCY")
            entries.append(p)
        for p in sorted(entries):
            s=p.lstat()
            _need(not p.is_symlink() and (stat.S_ISDIR(s.st_mode) or stat.S_ISREG(s.st_mode)),"DEPENDENCY")
            if stat.S_ISDIR(s.st_mode):continue
            _need(len(rows)<256 and 0<=s.st_size<=8*1024*1024,"DEPENDENCY")
            with p.open("rb") as f:raw=f.read(s.st_size+1)
            total+=len(raw)
            _need(len(raw)==s.st_size and total<=32*1024*1024,"DEPENDENCY")
            rows.append(p.relative_to(d._SITE).as_posix().encode()+bytes([0])+sha256(raw).digest())
    _need(len(rows)==229 and sha256(b"".join(rows)).hexdigest()==_PILLOW_DIGEST,"DEPENDENCY")


def _renderer():
    global _MODULES
    _clean_host()
    if _MODULES is None:_dependency_pin()
    import PIL
    _need(PIL.__version__==PILLOW_VERSION,"DEPENDENCY")
    from PIL import Image,ImageDraw,ImageFont
    _need(not any(k in sys.modules for k in ("PIL.ImageMath","PIL.PngImagePlugin")),"HOST")
    return Image,ImageDraw,ImageFont


def _font_bytes():
    out=[]
    for _,path,digest in d._FONT_FILES:
        with Path(path).open("rb") as f:raw=f.read(1024*1024+1)
        _need(len(raw)<=1024*1024 and sha256(raw).hexdigest()==digest,"FONT")
        out.append(raw)
    return tuple(out)


def _chunk(kind,payload):
    return struct.pack(">I",len(payload))+kind+payload+struct.pack(">I",zlib.crc32(kind+payload)&0xffffffff)


def _encode(pixels):
    stride=WIDTH*3
    _need(type(pixels) is bytes and len(pixels)==stride*HEIGHT,"FORMAT")
    rows=b"".join(b"\0"+pixels[i:i+stride] for i in range(0,len(pixels),stride))
    header=struct.pack(">IIBBBBB",WIDTH,HEIGHT,8,2,0,0,0)
    raw=_SIGNATURE+_chunk(b"IHDR",header)+_chunk(b"IDAT",zlib.compress(rows,9))+_chunk(b"IEND",b"")
    _verify(raw,rows)
    return raw


def _verify(raw,expected_rows):
    _need(type(raw) is bytes and len(raw)<=MAX_PNG_BYTES and raw.startswith(_SIGNATURE),"FORMAT")
    offset=len(_SIGNATURE);payloads=[]
    for expected in (b"IHDR",b"IDAT",b"IEND"):
        _need(offset+12<=len(raw),"FORMAT")
        n=struct.unpack_from(">I",raw,offset)[0];end=offset+12+n
        _need(end<=len(raw) and raw[offset+4:offset+8]==expected,"FORMAT")
        payload=raw[offset+8:end-4]
        _need(struct.unpack_from(">I",raw,end-4)[0]==zlib.crc32(expected+payload)&0xffffffff,"FORMAT")
        payloads.append(payload);offset=end
    _need(offset==len(raw) and payloads[0]==struct.pack(">IIBBBBB",WIDTH,HEIGHT,8,2,0,0,0)
          and not payloads[2],"FORMAT")
    stream=zlib.decompressobj();decoded=stream.decompress(payloads[1],(WIDTH*3+1)*HEIGHT+1)
    _need(stream.eof and not stream.unused_data and not stream.unconsumed_tail
          and decoded==expected_rows and len(decoded)==(WIDTH*3+1)*HEIGHT,"FORMAT")



def _png_tick(value,precision=6):
    """Readable decimal tick only; exact rational remains in domain footer."""
    den=value.denominator
    for factor in (2,5):
        while den%factor==0:den//=factor
    exact=d._chart_tick(value)
    if den==1 and "/" not in exact and not exact.startswith("~"):
        return exact
    # Rendering label only, never geometry. Bound scientific notation too.
    for digits in range(precision,3,-1):
        label=f"~{float(value):.{digits}g}"
        if len(label)<=14:return label
    return f"~{float(value):.3g}"


def _axis_labels(low,high):
    if low==high:return ((2,_png_tick(low)),)
    vals=tuple(low+Fraction(i,4)*(high-low) for i in range(5))
    # Prefer six significant figures. Increase only to distinguish intervals.
    for precision in range(6,11):
        labels=tuple(_png_tick(v,precision) for v in vals)
        if len(set(labels))==5:return tuple(enumerate(labels))
    if labels[0]==labels[-1]:return ((2,labels[0]),)
    return ((0,labels[0]),(4,labels[-1]))


def _marker_indices(series):
    """Sparse visual markers; never subsample the actual line path."""
    n=len(series)
    if n<=24:return tuple(range(n))
    indices={round(Fraction(i*(n-1),15)) for i in range(16)}
    indices.update((0,n-1,min(range(n),key=lambda j:series[j][1]),
                    max(range(n),key=lambda j:series[j][1])))
    return tuple(sorted(indices))


def _series_pixels(series,x0,x1,top,bottom,xmin,xmax,ymin,ymax):
    points=[]
    for x,v in series:
        nx,ny=d._chart_normalize(x,v,xmin,xmax,ymin,ymax)
        points.append((x0+round(nx*(x1-x0)),bottom-round(ny*(bottom-top))))
    return tuple(points)

def build_png(chart:d.LineChart)->PngResult|d.Refused:
    """Exact typed series -> neutral fixed RGB PNG; no paths or export grant."""
    global _MODULES
    try:
        # Reuse actual PDF typed shape/text/numeric validator; no report output.
        dummy=d.Report("Chart","Chart",(d.Section("Chart",("Chart",)),),
                        (d.Metric("Chart","1","1"),),"Chart",("Chart",))
        values=d._validate(dummy,(chart,))
        _need(all(c in _ALLOWED for s in values for c in s),"GLYPH")
    except d._Refusal as exc:return d.Refused(str(exc))
    with _LOCK:
        try:
            Image,Draw,Font=_renderer()
            regular,bold=_font_bytes()
            def font(raw,size):return Font.truetype(BytesIO(raw),size,layout_engine=Font.Layout.BASIC)
            title,body,tick,small=font(bold,34),font(regular,21),font(regular,18),font(regular,17)
            image=Image.new("RGB",(WIDTH,HEIGHT),(255,255,255));draw=Draw.Draw(image)
            ink=(27,47,63);muted=(70,93,110);grid=(218,227,233)
            def wrap(text,f,width):
                rows=[];line=""
                for c in text:
                    if line and f.getlength(line+c)>width:
                        rows.append(line);line=""
                    line+=c
                return rows+[line]
            def block(lines,x,y,f,leading,color=ink):
                for line in lines:draw.text((x,y),line,font=f,fill=color,anchor="lt");y+=leading
                return y
            pts,xmin,xmax,ymin,ymax=d._chart_geometry(chart)
            y=block(wrap(chart.title,title,1300),48,40,title,42)
            y=block(wrap(f"X: {chart.x_label} ({chart.x_unit})",body,1300),48,y+7,body,27,muted)
            y=block(wrap(f"Y: {chart.y_label} ({chart.y_unit})",body,1300),48,y,body,27,muted)
            domains=wrap(f"Limite exacte X: {xmin} .. {xmax}; Y: {ymin} .. {ymax}.",small,1300)+[
                "Axe ~ aproximative; poziții rotunjite la pixeli; legături liniare între probe."]
            legends=[wrap(s.label,body,1220) for s in chart.series]
            x0,x1=172,1350;top=y+18
            bottom=HEIGHT-38-22*len(domains)-sum(27*len(ls)+8 for ls in legends)-44
            _need(bottom-top>=220,"LAYOUT")
            for t in (0,1,2,3,4):
                gx=x0+round(Fraction(t,4)*(x1-x0));gy=top+round(Fraction(t,4)*(bottom-top))
                draw.line((gx,top,gx,bottom),fill=grid,width=1)
                draw.line((x0,gy,x1,gy),fill=grid,width=1)
            draw.rectangle((x0,top,x1,bottom),outline=muted,width=2)
            def right(text,x,y):draw.text((x-tick.getlength(text),y),text,font=tick,fill=muted,anchor="lt")
            for i,label in _axis_labels(ymin,ymax):
                gy=bottom-round(Fraction(i,4)*(bottom-top))
                _need(tick.getlength(label)<=x0-24,"LAYOUT")
                right(label,x0-12,min(bottom-16,max(top-5,gy-9)))
            xlabels=_axis_labels(xmin,xmax)
            # If labels would overlap, keep only endpoints (or one shared
            # approximate value at center for a very narrow exact domain).
            if len(xlabels)>2 and any(tick.getlength(t)>(x1-x0)/4-14 for _,t in xlabels):
                xlabels=(xlabels[0],xlabels[-1])
            for i,label in xlabels:
                gx=x0+round(Fraction(i,4)*(x1-x0))
                width=tick.getlength(label)
                left=gx if i==0 else gx-width if i==4 else gx-width/2
                draw.text((left,bottom+12),label,font=tick,fill=muted,anchor="lt")
            for i,series in enumerate(pts):
                points=_series_pixels(series,x0,x1,top,bottom,xmin,xmax,ymin,ymax)
                dense=len(points)>24
                draw.line(points,fill=_COLORS[i],width=2 if dense else 3)
                for index in _marker_indices(series):
                    x,y=points[index];radius=3 if dense else 4
                    bounds=(x-radius,y-radius,x+radius,y+radius)
                    (draw.ellipse if i==0 else draw.rectangle)(bounds,fill=_COLORS[i])
            y=bottom+48
            for i,ls in enumerate(legends):
                draw.line((48,y+10,84,y+10),fill=_COLORS[i],width=4)
                (draw.ellipse if i==0 else draw.rectangle)((62,y+6,70,y+14),fill=_COLORS[i])
                y=block(ls,96,y,body,27)+8
            y=block(domains,48,y,small,22,muted)
            _need(y<=HEIGHT-12,"LAYOUT")
            raw=_encode(image.tobytes())
            _MODULES={k:v for k,v in sys.modules.items() if k=="PIL" or k.startswith("PIL.")}
            return PngResult(raw,WIDTH,HEIGHT,sha256(raw).hexdigest())
        except d._Refusal as exc:return d.Refused(str(exc))
        except Exception:return d.Refused("RENDER")
