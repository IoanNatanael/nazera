"""Bounded hypothetical water system demand, not a pump selection model."""
from dataclasses import dataclass, fields, replace
import math
import re
import sys

G = 9.81
# Numerical domain only: not a guarantee of physical plausibility.
RANGES = {
    "hstatic": (0, 1000), "diameter": (0.001, 5), "length": (0, 10000),
    "friction": (0, 1), "sum_k": (0, 1000), "efficiency": (0.01, 1),
    "density": (900, 1100), "qmax": (0, 1000),
}


@dataclass(frozen=True)
class Parameters:
    hstatic: float = 8.0
    diameter: float = 0.025
    length: float = 30.0
    friction: float = 0.025
    sum_k: float = 5.0
    efficiency: float = 0.65
    density: float = 998.0
    qmax: float = 2.0
    points: int = 5


@dataclass(frozen=True)
class Point:
    q_m3_h: float
    velocity_m_s: float
    friction_head_m: float
    minor_head_m: float
    head_m: float
    hydraulic_w: float
    shaft_w: float


def _check(p):
    if type(p) is not Parameters:
        raise ValueError("invalid parameters")
    for name, (lo, hi) in RANGES.items():
        value = getattr(p, name)
        if type(value) not in (int, float) or not lo <= value <= hi:
            raise ValueError("invalid parameters")
        if not math.isfinite(value):
            raise ValueError("invalid parameters")
    if type(p.points) is not int or not 2 <= p.points <= 101:
        raise ValueError("invalid parameters")


def curve(p=Parameters()):
    """Return immutable points in SI except Q in m³/h; no I/O."""
    _check(p)
    result = []
    for i in range(p.points):
        q = float(p.qmax * (i / (p.points - 1)))
        flow = q / 3600.0
        v = 4 * flow / (math.pi * p.diameter ** 2)
        hv = v ** 2 / (2 * G)
        hf = p.friction * p.length / p.diameter * hv
        hm = p.sum_k * hv
        h = p.hstatic + hf + hm
        ph = p.density * G * flow * h
        result.append(Point(q, v, hf, hm, h, ph, ph / p.efficiency))
    return tuple(result)


def _n(x):
    return format(x if x != 0 else 0, ".12g")


def csv_text(p):
    rows = [",".join(f.name for f in fields(Point))]
    for point in curve(p):
        rows.append(",".join(_n(getattr(point, f.name)) for f in fields(Point)))
    return "\n".join(rows) + "\n"


def svg_text(p):
    points = curve(p)
    # Different vertical scales, both starting at zero; both share Q.
    out = [
        '<svg xmlns="http://www.w3.org/2000/svg" width="880" height="680" viewBox="0 0 880 680" role="img" aria-labelledby="title description">',
        '<title id="title">Curba necesarului instalației ipotetice</title>',
        '<desc id="description">Două grafice cu axa debitului în m³/h: înălțime totală în metri și putere la arbore în wați. Nu reprezintă curba unei pompe reale.</desc>',
        '<rect width="880" height="680" fill="#f3f6f5"/>',
        '<g font-family="sans-serif" fill="#20312f">',
        '<text x="32" y="34" font-size="24" font-weight="bold">Necesar hidraulic · model ipotetic</text>',
        f'<text x="32" y="57" font-size="13">Hstatic={_n(p.hstatic)} m · D={_n(p.diameter)} m · L={_n(p.length)} m · f={_n(p.friction)} · K={_n(p.sum_k)}</text>',
        f'<text x="32" y="76" font-size="13">η={_n(p.efficiency)} · ρ={_n(p.density)} kg/m³ · Qmax={_n(p.qmax)} m³/h · {p.points} puncte</text>',
    ]
    x0, width, height = 118, 710, 172
    xmax = p.qmax or 1.0
    for top, attr, label, color in (
        (119, "head_m", "Înălțime totală H (m)", "#087d69"),
        (395, "shaft_w", "Putere la arbore P (W)", "#325e9e"),
    ):
        bottom = top + height
        ymax = max(getattr(row, attr) for row in points) or 1.0
        out.append(f'<rect x="18" y="{top-30}" width="844" height="256" rx="8" fill="white"/>')
        out.append(f'<text x="32" y="{top-9}" font-size="18" font-weight="bold">{label}</text>')
        for i in range(5):
            x = x0 + width * i / 4
            y = bottom - height * i / 4
            out.extend((
                f'<path d="M{x:.2f} {top} V{bottom} M{x0} {y:.2f} H{x0+width}" stroke="#dce5e1" fill="none"/>',
                f'<text x="{x:.2f}" y="{bottom+19}" text-anchor="middle" font-size="12">{xmax*i/4:.5g}</text>',
                f'<text x="{x0-10}" y="{y+4:.2f}" text-anchor="end" font-size="12">{ymax*i/4:.5g}</text>',
            ))
        out.append(f'<path d="M{x0} {top} V{bottom} H{x0+width}" fill="none" stroke="#71827e"/>')
        coords = [(x0 + width * row.q_m3_h / xmax,
                   bottom - height * getattr(row, attr) / ymax) for row in points]
        line = " ".join(f"{x:.3f},{y:.3f}" for x, y in coords)
        out.append(f'<polyline points="{line}" fill="none" stroke="{color}" stroke-width="3"/>')
        for x, y in coords:
            out.append(f'<circle cx="{x:.3f}" cy="{y:.3f}" r="2.8" fill="{color}"/>')
        out.append(f'<text x="{x0+width/2}" y="{bottom+39}" text-anchor="middle" font-size="13">Debit Q (m³/h)</text>')
    out.extend(('<text x="32" y="658" font-size="13">Ipoteze constante · fără măsurători · nu indică punctul de funcționare al unei pompe.</text>', '</g>', '</svg>'))
    return "\n".join(out) + "\n"


def sensitivity(p):
    """At Qmax, compare fixed Darcy factors and diameters, all else equal."""
    return tuple((d, f, curve(replace(p, diameter=d, friction=f, points=2))[-1])
                 for d in (0.025, 0.032) for f in (0.02, 0.025, 0.03))


def report_text(p):
    rows = curve(p)
    out = [
        "# Necesarul hidraulic al unei instalații ipotetice",
        "",
        "**MODEL_ASSUMPTIONS_NOT_MEASURED.** Transfer de apă între două rezervoare mari, deschise.",
        "Presiunile la suprafețele libere sunt egale, vitezele acolo neglijabile; regim staționar, fluid incompresibil, diametru interior unic. Factorul Darcy f (nu Fanning), suma K raportată la viteza din aceeași conductă și randamentul pompei sunt ipoteze constante.",
        "",
        "## Parametri și ecuații",
        "",
        f"Hstatic={_n(p.hstatic)} m; D={_n(p.diameter)} m; L={_n(p.length)} m; f={_n(p.friction)}; ΣK={_n(p.sum_k)}; η={_n(p.efficiency)}; ρ={_n(p.density)} kg/m³; g=9.81 m/s²; Qmax={_n(p.qmax)} m³/h; {p.points} puncte.",
        "",
        "- Qs = Q/3600 (m³/s); v = 4 Qs/(π D²).",
        "- hf = f L/D × v²/(2g); hm = ΣK × v²/(2g).",
        "- H = Hstatic + hf + hm = Hstatic + (f L/D + ΣK) × 8 Qs²/(π² g D⁴).",
        "- Ph = ρ g Qs H (W); Pshaft = Ph/η (W la arbore, nu putere electrică).",
        "",
        "## Rezultate calculate",
        "",
        "| Q (m³/h) | v (m/s) | hf (m) | hm (m) | H (m) | Ph (W) | Pshaft (W) |",
        "|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for row in rows:
        out.append("| " + " | ".join(_n(getattr(row, f.name)) for f in fields(Point)) + " |")
    out.extend(("", "## Sensibilitate la debitul maxim", "",
                f"Q={_n(p.qmax)} m³/h; ceilalți parametri rămân identici. Se variază D și f independent.",
                "",
                "| D (m) | f Darcy | H (m) | Ph (W) | Pshaft (W) |",
                "|---:|---:|---:|---:|---:|"))
    for d, f, row in sensitivity(p):
        out.append("| " + " | ".join(_n(x) for x in (d, f, row.head_m, row.hydraulic_w, row.shaft_w)) + " |")
    out.extend((
        "", "## Interpretare și limite", "",
        "La aceleași ipoteze, pierderile cresc cu pătratul debitului; pentru D mai mare sau f mai mic scade necesarul de înălțime și de putere la același debit pozitiv. K este menținut constant în comparație, nu recalibrat pentru accesorii reale. La Q=0 modelul dă puteri zero, nu consumul real al unei pompe la debit închis. Valorile sunt curba cerută de instalație, nu caracteristica unei pompe și nu indică un punct de funcționare.",
        "Factorul f depinde în realitate de Reynolds, rugozitate și viscozitate; η depinde de debit și pompă. Domeniul numeric nu este un domeniu validat fizic. Nu se calculează NPSH/cavitația, lovitura de berbec, variații de temperatură/nivel, controlul, presiunile locale, motorul sau dimensionarea electrică. Sunt necesare curbele H-Q, η-Q și NPSHr ale producătorului, datele reale de conductă și accesorii, NPSHa, proprietățile fluidului, controlul și măsurătorile înaintea oricărei decizii. Nicio recomandare de pompă sau achiziție.",
        "", "## Surse tehnice primare", "",
        "- USBR, *Final Feasibility-Level Engineering Report, Odessa Subarea Special Study*, §2.2.12.3, pagina tipărită 2-40 ([PDF](https://www.usbr.gov/pn/programs/eis/odessa/finaleis/engine.pdf#page=80)): relația Darcy-Weisbach pentru pierderi liniare și dependența factorului de rugozitate.",
        "- DOE/Hydraulic Institute, *Improving Pumping System Performance*, ediția a doua (mai 2006), paginile tipărite 7, 9 și 48, Appendix C Tip Sheet 4 p.109 ([PDF](https://www.energy.gov/sites/prod/files/2014/05/f16/pump.pdf#page=113)): componentele înălțimii, puterea fluidului și raportul dintre puterea fluidului și cea la arbore, pierderile cuadratice și distincția față de eficiența întregului sistem electric.",
        "Sursele susțin relațiile fizice, nu parametrii ipotetici sau rezultate măsurate ale acestui exemplu. Consultate 2026-12-29.",
        "",
    ))
    return "\n".join(out)


OPTIONS = {"--hstatic": "hstatic", "--diameter": "diameter", "--length": "length",
           "--friction": "friction", "--sum-k": "sum_k", "--efficiency": "efficiency",
           "--density": "density", "--qmax": "qmax", "--points": "points"}
FORMATS = {"csv": csv_text, "svg": svg_text, "report": report_text}
DECIMAL = re.compile(r"-?(?:[0-9]+(?:\.[0-9]+)?|\.[0-9]+)", re.ASCII)


def parse_args(args):
    """Exact mode followed by zero or more unique option/value pairs."""
    if type(args) not in (list, tuple) or not 1 <= len(args) <= 19 or len(args) % 2 != 1:
        raise ValueError("invalid arguments")
    if any(type(s) is not str or len(s) > 32 for s in args):
        raise ValueError("invalid arguments")
    if args[0] not in FORMATS:
        raise ValueError("invalid arguments")
    values = {}
    for i in range(1, len(args), 2):
        name = OPTIONS.get(args[i])
        value = args[i+1]
        if name is None or name in values or DECIMAL.fullmatch(value) is None:
            raise ValueError("invalid arguments")
        if name == "points":
            if re.fullmatch(r"[0-9]{1,3}", value) is None:
                raise ValueError("invalid arguments")
            values[name] = int(value)
        else:
            values[name] = float(value)
    p = Parameters(**values)
    _check(p)
    return args[0], p


def main(args):
    try:
        mode, params = parse_args(args)
        result = FORMATS[mode](params).encode("utf-8")
        if len(result) > 65536:
            raise ValueError("output bound")
    except ValueError:
        sys.stderr.write("REFUSED: invalid arguments\n")
        return 2
    sys.stdout.buffer.write(result)
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
