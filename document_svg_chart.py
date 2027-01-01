"""Pure bounded offline vector chart from the existing typed LineChart."""
from dataclasses import dataclass
from decimal import Decimal, localcontext, ROUND_HALF_EVEN
from fractions import Fraction
from hashlib import sha256
from xml.sax.saxutils import escape

import document_pdf_report as d

WIDTH, HEIGHT = 1400, 900
MAX_SVG_BYTES = 64 * 1024
_ALLOWED = frozenset(chr(i) for i in range(32, 127)) | frozenset(
    "ăâîșțĂÂÎȘȚşţŞŢ°µμ±×÷ΩΔ²³·–—αβγλπσφρτω")
_COLORS = ("#006b73", "#b45309")
_INK, _MUTED, _GRID = "#1b2f3f", "#465d6e", "#dae3e9"
_SCALE = 10**6


@dataclass(frozen=True, slots=True)
class SvgResult:
    svg: bytes
    width: int
    height: int
    sha256: str


def _decimal(value):
    """Fixed six decimal coordinate places; exact rational math before rounding."""
    n = round(value * _SCALE)
    whole, remainder = divmod(abs(n), _SCALE)
    return ("-" if n < 0 else "") + str(whole) + (f".{remainder:06d}".rstrip("0") if remainder else "")


def _tick(value, precision=9, *, compact=False):
    exact = d._chart_tick(value)
    exact = exact if "/" not in exact and not exact.startswith("~") else None
    if exact is not None and not compact:
        return exact
    # Display only; geometry never uses Decimal or float. Explicit local
    # precision/rounding avoid ambient decimal context altering bytes.
    for places in range(precision, 2, -1):
        with localcontext() as ctx:
            ctx.prec = places
            ctx.rounding = ROUND_HALF_EVEN
            ctx.Emin, ctx.Emax = -999, 999
            ctx.clamp, ctx.capitals = 0, 0
            for signal in ctx.traps:
                ctx.traps[signal] = False
            number = (Decimal(value.numerator) / Decimal(value.denominator)).normalize()
            label = ("" if compact and Fraction(number)==value else "~") + format(number, "g")
        if len(label) <= 13:
            return exact if exact is not None and len(exact)<=len(label) else label
    raise d._Refusal("LAYOUT")


def _label_value(label):
    # An exact 1 and approximate ~1 name the same tick, not two distinct
    # values; compare numerical labels without the approximation marker.
    return Decimal(label.removeprefix("~"))


def _ticks(low, high):
    if low == high:
        return ((2, _tick(low)),)
    values = tuple(low + Fraction(i, 4) * (high-low) for i in range(5))
    labels = tuple(_tick(v) for v in values)
    if len({_label_value(label) for label in labels}) == 5:
        return tuple(enumerate(labels))
    return ((2, "~"+labels[0].removeprefix("~")),) if _label_value(labels[0]) == _label_value(labels[-1]) else ((0, labels[0]), (4, labels[-1]))


def _x_ticks(low,high,left,right):
    preferred=_ticks(low,high)
    if len(preferred)==1:return preferred
    def extent(item):
        i,label=item;gx=left+Fraction(i,4)*(right-left);width=Fraction(len(label)*16*6,5)
        start=gx if i==0 else gx-width if i==4 else gx-width/2
        return start,start+width
    def fits(items):
        return all(extent(a)[1]+10<=extent(b)[0] for a,b in zip(items,items[1:]))
    if len(preferred)==5 and fits(preferred):return preferred
    values=tuple(low+Fraction(i,4)*(high-low) for i in range(5))
    # Prefer six then five significant figures for compact chart labels.
    # If those cannot distinguish a close domain, try higher precision
    # before discarding interior labels; never display duplicates.
    for precision in (6,5,8,7):
        labels=tuple(_tick(v,precision,compact=True) for v in values)
        if len({_label_value(label) for label in labels})!=5:continue
        items=tuple(enumerate(labels))
        if fits(items):return items
    endpoints=(preferred[0],preferred[-1])
    if not fits(endpoints):raise d._Refusal("LAYOUT")
    return endpoints


def _wrap(value, size, width):
    # Conservative 1.2em per supported glyph. Prefer a word boundary and
    # retain its space in a row (xml:space=preserve). Only a
    # token wider than the whole row needs a hard split.
    cap = width * 5 // (size * 6)
    if cap < 1:
        raise d._Refusal("LAYOUT")
    rows=[];start=0
    while len(value)-start>cap:
        end=start+cap
        if value[end]!=" ":
            boundary=value.rfind(" ",start,end)
            if boundary>=start:end=boundary+1
        rows.append(value[start:end]);start=end
    if start<len(value):rows.append(value[start:])
    return tuple(rows)


def build_svg(chart: d.LineChart) -> SvgResult | d.Refused:
    """Return canonical UTF-8 SVG bytes or fixed refusal; no I/O or authority."""
    try:
        dummy = d.Report("Chart", "Chart", (d.Section("Chart", ("Chart",)),),
                         (d.Metric("Chart", "1", "1"),), "Chart", ("Chart",))
        values = d._validate(dummy, (chart,))
        if any(c not in _ALLOWED for s in values for c in s):
            raise d._Refusal("GLYPH")
        pts, xmin, xmax, ymin, ymax = d._chart_geometry(chart)
        content = ['<svg xmlns="http://www.w3.org/2000/svg" width="1400" height="900" viewBox="0 0 1400 900" xml:space="preserve">',
                   '<path d="M0 0H1400V900H0Z" fill="#ffffff"/>']
        def line(x1, y1, x2, y2, color, width=1):
            content.append(f'<line x1="{_decimal(x1)}" y1="{_decimal(y1)}" x2="{_decimal(x2)}" y2="{_decimal(y2)}" stroke="{color}" stroke-width="{width}"/>')
        def text(value, x, y, size, color=_INK, weight="normal", anchor="start"):
            content.append(f'<text x="{_decimal(x)}" y="{_decimal(y)}" font-family="sans-serif" font-size="{size}" font-weight="{weight}" text-anchor="{anchor}" fill="{color}">{escape(value)}</text>')
        def block(lines, x, y, size, leading, color=_INK, weight="normal"):
            for row in lines:
                text(row, x, y, size, color, weight)
                y += leading
            return y
        y = block(_wrap(chart.title, 34, 1300), 48, 64, 34, 42, weight="bold")
        y = block(_wrap(f"X: {chart.x_label} ({chart.x_unit})", 21, 1300), 48, y+5, 21, 27, _MUTED)
        y = block(_wrap(f"Y: {chart.y_label} ({chart.y_unit})", 21, 1300), 48, y, 21, 27, _MUTED)
        domains = _wrap(f"Limite exacte X: {xmin} .. {xmax}; Y: {ymin} .. {ymax}.", 17, 1300) + _wrap(
            "Axe ~ aproximative; coordonate rotunjite la 0.000001; legături liniare între probe.",17,1300)
        legends = tuple(_wrap(s.label, 21, 1220) for s in chart.series)
        yticks=_ticks(ymin,ymax)
        x0=max(145,24+max((len(label)*16*6+4)//5 for _,label in yticks))
        x1,top=1350,y
        bottom = HEIGHT-42-22*len(domains)-sum(27*len(ls)+8 for ls in legends)-44
        if bottom-top < 220:
            raise d._Refusal("LAYOUT")
        for t in range(5):
            gx = x0+Fraction(t, 4)*(x1-x0)
            gy = top+Fraction(t, 4)*(bottom-top)
            line(gx, top, gx, bottom, _GRID)
            line(x0, gy, x1, gy, _GRID)
        for a,b,c,e in ((x0,top,x1,top),(x0,bottom,x1,bottom),(x0,top,x0,bottom),(x1,top,x1,bottom)):
            line(a,b,c,e,_MUTED,2)
        for i,label in yticks:
            gy=bottom-Fraction(i,4)*(bottom-top)
            text(label,x0-12,gy+5,16,_MUTED,anchor="end")
        xticks=_x_ticks(xmin,xmax,x0,x1)
        for i,label in xticks:
            gx=x0+Fraction(i,4)*(x1-x0)
            text(label,gx,bottom+24,16,_MUTED,anchor="start" if i==0 else "end" if i==4 else "middle")
        for i,series in enumerate(pts):
            nodes=[]
            for x,v in series:
                nx,ny=d._chart_normalize(x,v,xmin,xmax,ymin,ymax)
                nodes.append((_decimal(x0+nx*(x1-x0)),_decimal(bottom-ny*(bottom-top))))
            commands=" ".join(("M" if j==0 else "L")+x+" "+y for j,(x,y) in enumerate(nodes))
            content.append(f'<path d="{commands}" fill="none" stroke="{_COLORS[i]}" stroke-width="{2 if len(nodes)>24 else 3}" stroke-linejoin="round" stroke-linecap="round"/>')
            # Sparse endpoint/extrema marker paths, never subsample the line.
            indices=range(len(nodes)) if len(nodes)<=24 else sorted({0,len(nodes)-1,
                min(range(len(nodes)),key=lambda j:series[j][1]),max(range(len(nodes)),key=lambda j:series[j][1])})
            for j in indices:
                x,y=map(Fraction,nodes[j]);r=3
                line(x-r,y,x+r,y,_COLORS[i],2)
                line(x,y-r,x,y+r,_COLORS[i],2)
        y=bottom+54
        for i,rows in enumerate(legends):
            line(48,y-7,84,y-7,_COLORS[i],4)
            y=block(rows,96,y,21,27)+8
        y=block(domains,48,y,17,22,_MUTED)
        if y>HEIGHT:
            raise d._Refusal("LAYOUT")
        content.append("</svg>")
        raw=("\n".join(content)+"\n").encode("utf-8")
        if not 0<len(raw)<=MAX_SVG_BYTES:
            raise d._Refusal("LIMIT")
        return SvgResult(raw,WIDTH,HEIGHT,sha256(raw).hexdigest())
    except d._Refusal as exc:
        return d.Refused(str(exc))
