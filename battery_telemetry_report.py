"""One strict parse, exact metrics and bounded inert offline artifacts."""
from dataclasses import dataclass
from fractions import Fraction
from hashlib import sha256
from battery_telemetry import Report, Invalid, _analyze_csv_bytes

MAX_SVG_BYTES=128*1024
MAX_MARKDOWN_BYTES=8192
MAX_PLOT_POINTS=512


@dataclass(frozen=True, slots=True)
class AnalysisReport:
    source_sha256: str
    metrics: Report
    plotted_samples: int
    first_warning_seconds: Fraction | None
    markdown: str
    svg: str


def _exact(value):
    """Readable terminating decimal or exact rational; no rounding claim."""
    n,d=value.numerator,value.denominator
    remaining=d
    for p in (2,5):
        while remaining%p==0:
            remaining//=p
    if remaining!=1:
        return f"{n}/{d}"
    whole,remainder=divmod(n,d)
    digits=[]
    while remainder:
        digit,remainder=divmod(remainder*10,d)
        digits.append(str(digit))
    return str(whole)+("."+"".join(digits) if digits else "")


def _axis(value):
    exact=_exact(value)
    return exact if len(exact)<=18 else f"~{float(value):.6g}"


def _plot_indices(samples):
    count=len(samples)
    if count<=MAX_PLOT_POINTS:
        return list(range(count))
    # Fixed evenly spaced indices plus actual global extrema of V and A.
    base=MAX_PLOT_POINTS-4
    indices={i*(count-1)//(base-1) for i in range(base)}
    for k in (1,2):
        indices.add(min(range(count),key=lambda i:samples[i][k]))
        indices.add(max(range(count),key=lambda i:samples[i][k]))
    return sorted(indices)


def _markdown(report,digest,n,warning):
    r=report
    def a(value):
        exact=_exact(value)
        if "/" not in exact:
            return exact
        # Exact integer rounding to six decimal places, not a float conversion.
        scaled=round(value*10**6)
        whole,part=divmod(scaled,10**6)
        return f"{exact} (aprox. {whole}.{part:06d})"
    def span(value):return f"{a(value.minimum)} .. {a(value.maximum)}"
    lines=[
        "# Telemetrie descărcare: interval observat",
        f"SHA-256 sursă: `{digest}`",
        f"Probe: {r.rows}; reprezentate: {n} (capetele și extremele globale V/A păstrate).",
        f"Timp observat: {a(r.start_seconds)} .. {a(r.end_seconds)} s; durată {a(r.duration_seconds)} s.",
        f"Interval eșantionare: {span(r.sample_interval_seconds)} s; medie {a(r.mean_interval_seconds)} s.",
        ("Prima avertizare observată în jurnal: "+a(warning)+" s." if warning is not None else
         "Nicio avertizare observată în jurnal."),
        f"Tensiune: {span(r.voltage_v)} V; curent: {span(r.current_a)} A; putere raportată: {span(r.reported_power_w)} W.",
        "",
        "| Mărime | Contor inițial | Contor final | Diferență contor | Integrală trapezoidală |",
        "|---|---:|---:|---:|---:|",
        f"| Sarcină (Ah) | {a(r.counter_ah.initial)} | {a(r.counter_ah.final)} | {a(r.counter_ah.delta)} | {a(r.integrated_ah)} |",
        f"| Energie (Wh) | {a(r.counter_wh.initial)} | {a(r.counter_wh.final)} | {a(r.counter_wh.delta)} | {a(r.integrated_wh)} |",
        "",
        "Integralele folosesc intervalele observate și curentul/puterea raportate; diferențele contoarelor acoperă același domeniu. "
        "Fracțiile sunt valori raționale exacte. Graficul folosește coordonate în pixeli rotunjite și legături liniare între probele reținute; etichetele de axe marcate ~ sunt aproximative.",
        "Stările jurnalului sunt doar observații de format; avertizările nu stabilesc praguri fizice sau siguranța.",
        "Nu se deduc capacitatea, autonomia, sănătatea bateriei sau protecția hardware.",
    ]
    text="\n".join(lines)+"\n"
    if len(text.encode("utf-8"))>MAX_MARKDOWN_BYTES:
        raise ValueError("report size")
    return text


def _svg(samples,indices,warning):
    # All variable strings are bounded integers or exact nonnegative rational
    # numbers derived from validated fixed-point metrics; no source text.
    # Namespace is XML vocabulary only, not a resource reference.
    parts=['<svg xmlns="http://www.w3.org/2000/svg" width="800" height="620" viewBox="0 0 800 620">',
           '<title>Telemetrie observată la descărcare</title>',
           '<desc>Tensiune, curent și integrală cumulată a puterii raportate versus diferența contorului.</desc>',
           '<rect x="0" y="0" width="800" height="620" fill="#ffffff"/>']
    t0,t1=samples[0][0],samples[-1][0]
    width=600
    for top,keys,label,colors in (
        (34,(1,),"Tensiune (V)",("#1769aa",)),
        (224,(2,),"Curent (A)",("#00796b",)),
        (414,(3,4),"Energie cumulată (Wh)",("#1769aa","#b45309")),
    ):
        vals=[row[k] for row in samples for k in keys]
        lo,hi=min(vals),max(vals)
        x0,y0,height=150,top+36,110
        parts.extend([
            f'<text x="20" y="{top}" font-size="16" fill="#111827">{label}</text>',
            f'<line x1="{x0}" y1="{y0}" x2="{x0}" y2="{y0+height}" stroke="#64748b"/>',
            f'<line x1="{x0}" y1="{y0+height}" x2="{x0+width}" y2="{y0+height}" stroke="#64748b"/>',
            f'<text x="145" y="{y0+5}" font-size="11" text-anchor="end">{_axis(hi)}</text>',
            f'<text x="145" y="{y0+height}" font-size="11" text-anchor="end">{_axis(lo)}</text>',
            f'<text x="{x0}" y="{y0+height+17}" font-size="11">t={_exact(t0)} s</text>',
            f'<text x="{x0+width}" y="{y0+height+17}" font-size="11" text-anchor="end">t={_exact(t1)} s</text>',
        ])
        if warning is not None:
            x=x0+int(width*(warning-t0)/(t1-t0))
            parts.append(f'<line x1="{x}" y1="{y0}" x2="{x}" y2="{y0+height}" stroke="#7e22ce" stroke-dasharray="4 3"/>')
        for k,color in zip(keys,colors):
            points=[]
            for i in indices:
                row=samples[i]
                x=x0+int(width*(row[0]-t0)/(t1-t0))
                y=y0+height//2 if hi==lo else y0+height-int(height*(row[k]-lo)/(hi-lo))
                points.append(f"{x},{y}")
            parts.append(f'<polyline points="{" ".join(points)}" fill="none" stroke="{color}" stroke-width="2"/>')
        if len(keys)==2:
            parts.extend(['<text x="350" y="414" font-size="12" fill="#1769aa">Integrală putere raportată</text>',
                          '<text x="550" y="414" font-size="12" fill="#b45309">Diferență contor</text>'])
    if warning is not None:
        parts.append('<text x="150" y="607" font-size="12" fill="#7e22ce">Linie violetă: prima avertizare din jurnal (nu prag fizic)</text>')
    parts.append('</svg>')
    svg="".join(parts)
    if len(svg.encode("utf-8"))>MAX_SVG_BYTES:
        raise ValueError("chart size")
    return svg


def build_analysis_report(raw: bytes) -> AnalysisReport | Invalid:
    """Return bounded artifacts from one strict pass, or only Invalid."""
    samples=[]
    warnings=[]
    metrics=_analyze_csv_bytes(raw,samples,warnings)
    if type(metrics) is Invalid:
        return metrics
    digest=sha256(raw).hexdigest()
    indices=_plot_indices(samples)
    warning=warnings[0] if warnings else None
    return AnalysisReport(digest,metrics,len(indices),warning,
                          _markdown(metrics,digest,len(indices),warning),_svg(samples,indices,warning))
