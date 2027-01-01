"""Pure, bounded discharge telemetry analysis; no I/O or runtime authority."""
from dataclasses import dataclass
from fractions import Fraction
import re

MAX_BYTES = 64 * 1024
MAX_ROWS = 4096
MAX_ROW_CHARS = 256
HEADER = "Timp_sec,Tensiune_V,Curent_A,Putere_W,Ah,Wh,Status"
STATUSES = frozenset({"DESCARCARE", "DESCĂRCARE", "DISCHARGE", "DISCHARGING",
                      "RUNNING", "STOPPED", "OPRIT", "OK", "TEST", "AVERTIZARE"})
_SCALE = 10**9
_NUMBER = re.compile(r"[0-9]{1,12}(?:\.[0-9]{1,9})?", re.ASCII)


@dataclass(frozen=True, slots=True)
class Invalid:
    reason: str
    row: int | None = None  # one-based data row, never source text


@dataclass(frozen=True, slots=True)
class Range:
    minimum: Fraction
    maximum: Fraction


@dataclass(frozen=True, slots=True)
class Counter:
    initial: Fraction
    final: Fraction
    delta: Fraction


@dataclass(frozen=True, slots=True)
class Report:
    rows: int
    start_seconds: Fraction
    end_seconds: Fraction
    duration_seconds: Fraction
    sample_interval_seconds: Range
    mean_interval_seconds: Fraction
    voltage_v: Range
    current_a: Range
    reported_power_w: Range
    integrated_ah: Fraction
    integrated_wh: Fraction
    counter_ah: Counter
    counter_wh: Counter
    status_counts: tuple[tuple[str, int], ...]


def _integer(value):
    """Fixed-point scale, exact and bounded before conversion."""
    if _NUMBER.fullmatch(value) is None:
        raise ValueError
    whole, _, part = value.partition(".")
    return int(whole) * _SCALE + int(part.ljust(9, "0"))


def _fraction(value):
    return Fraction(value, _SCALE)


def _range(lo, hi):
    return Range(_fraction(lo), _fraction(hi))


def _counter(first, last):
    return Counter(_fraction(first), _fraction(last), _fraction(last-first))


def analyze_csv_bytes(raw: bytes) -> Report | Invalid:
    """Analyze the observed domain only; reject the entire invalid input.

    Plain seven-field CSV, decimal dot, exact header and fixed status labels.
    LF or consistently CRLF, with optional final terminator. No quoting,
    formulas, whitespace, exponent notation, signed or nonfinite numbers.
    All arithmetic is exact integer/fraction, independent of global rounding.
    Reported power is integrated directly, not silently replaced by V*I.
    No battery capacity, autonomy estimate, load/charger or health inference.
    """
    return _analyze_csv_bytes(raw)


def _analyze_csv_bytes(raw, samples=None, warning=None):
    """One strict pass; optional private numeric samples for the report.

    The consumer discards samples upon Invalid; no source strings retained.
    """
    if type(raw) is not bytes:
        return Invalid("INPUT_TYPE")
    if not raw or len(raw)>MAX_BYTES:
        return Invalid("SIZE")
    try:
        data=raw.decode("utf-8", "strict")
    except UnicodeError:
        return Invalid("ENCODING")
    if "\r" in data:
        if "\r" in data.replace("\r\n","") or "\n" in data.replace("\r\n",""):
            return Invalid("FRAMING")
        data=data.replace("\r\n","\n")
    # Count before split to bound allocated row objects.
    line_count=data.count("\n")+1-int(data.endswith("\n"))
    if not 3<=line_count<=MAX_ROWS+1:
        return Invalid("ROW_COUNT")
    lines=data[:-1].split("\n") if data.endswith("\n") else data.split("\n")
    if lines[0]!=HEADER:
        return Invalid("HEADER")
    first=previous=None
    low=high=None
    min_dt=max_dt=None
    ah_sum=wh_sum=0
    counts={}
    for i,line in enumerate(lines[1:],1):
        if not line or len(line)>MAX_ROW_CHARS or any(
                ord(c)<32 or ord(c)==127 or c in '"\'\\' for c in line):
            return Invalid("FRAMING",i)
        fields=line.split(",")
        if len(fields)!=7:
            return Invalid("FIELD_COUNT",i)
        try:
            row=tuple(_integer(v) for v in fields[:6])
        except ValueError:
            return Invalid("NUMBER",i)
        status=fields[6]
        if status not in STATUSES:
            return Invalid("STATUS",i)
        counts[status]=counts.get(status,0)+1
        if previous is None:
            first=row
            low=list(row[1:4]);high=list(row[1:4])
        else:
            dt=row[0]-previous[0]
            if dt<=0:
                return Invalid("TIME_ORDER",i)
            if row[4]<previous[4] or row[5]<previous[5]:
                return Invalid("COUNTER_ORDER",i)
            min_dt=dt if min_dt is None else min(min_dt,dt)
            max_dt=dt if max_dt is None else max(max_dt,dt)
            for k,value in enumerate(row[1:4]):
                low[k]=min(low[k],value);high[k]=max(high[k],value)
            ah_sum+=dt*(previous[2]+row[2])
            wh_sum+=dt*(previous[3]+row[3])
        if warning is not None and not warning and status=="AVERTIZARE":
            warning.append(_fraction(row[0]))
        if samples is not None:
            samples.append((_fraction(row[0]),_fraction(row[1]),_fraction(row[2]),
                            Fraction(wh_sum,7200*_SCALE**2),_fraction(row[5]-first[5])))
        previous=row
    duration=previous[0]-first[0]
    intervals=len(lines)-2
    divisor=7200*_SCALE**2
    return Report(len(lines)-1,_fraction(first[0]),_fraction(previous[0]),
                  _fraction(duration),_range(min_dt,max_dt),
                  Fraction(duration,_SCALE*intervals),
                  _range(low[0],high[0]),_range(low[1],high[1]),
                  _range(low[2],high[2]),Fraction(ah_sum,divisor),
                  Fraction(wh_sum,divisor),_counter(first[4],previous[4]),
                  _counter(first[5],previous[5]),tuple(sorted(counts.items())))
