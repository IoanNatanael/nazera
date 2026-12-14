"""Read-only presentation of cached Codex quota windows; no runtime decisions."""
from dataclasses import dataclass
import math
import time

WINDOWS = (('300', '5h'), ('10080', 'Săptămânală'))
STALE_SECONDS = 660


@dataclass(frozen=True)
class QuotaWindow:
    label: str
    remaining: int | None
    message: str
    tooltip: str

    @property
    def summary(self):
        return self.message if self.remaining is None else f'{self.remaining}% rămas · {self.message}'


def _number(value):
    try:
        return type(value) in (int, float) and math.isfinite(value)
    except OverflowError:
        return False


def _remaining_time(seconds):
    minutes = math.ceil(seconds / 60)
    if minutes >= 1440:
        days, hours = divmod(math.ceil(minutes / 60), 24)
        return f'{days}z' + (f' {hours}h' if hours else '')
    hours, minutes = divmod(minutes, 60)
    return ' '.join(part for part in (f'{hours}h' if hours else '',
                                      f'{minutes}min' if minutes else '') if part)


def quota_details(snapshot, *, now=None):
    """Immutable display rows; unavailable observations never imply a zero balance."""
    now = time.time() if now is None else now
    q = snapshot if isinstance(snapshot, dict) else {}
    at = q.get('at')
    fresh = (_number(now) and _number(at) and at > 0
             and 0 <= now - at <= STALE_SECONDS)
    windows = q.get('windows')
    windows = windows if isinstance(windows, dict) else {}
    rows = []
    for key, label in WINDOWS:
        remaining = None
        message, tip = 'Cotă necunoscută', 'Nu există o măsurătoare validă pentru această limită.'
        pair = windows.get(key)
        if not fresh:
            if q:
                message = 'Cotă neactualizată'
                tip = 'Așteaptă următoarea măsurătoare Codex; cota disponibilă nu este confirmată.'
        elif isinstance(pair, (list, tuple)) and len(pair) == 2:
            left, reset = pair
            if type(left) is int and 0 <= left <= 100:
                if reset is None:
                    remaining = left
                    message = 'Resetare necunoscută'
                    tip = 'Procent raportat de Codex; timpul resetării nu este cunoscut.'
                elif _number(reset) and reset > 0:
                    delta = reset - now
                    if delta <= 0:
                        message = 'Așteaptă actualizarea cotei'
                        tip = 'Ora resetării a trecut; noul sold nu a fost confirmat.'
                    elif delta <= int(key) * 60 + 60:
                        remaining = left
                        message = f'Se resetează în {_remaining_time(delta)}'
                        tip = 'Timp estimat, rotunjit în sus la minut sau la oră pentru durate de cel puțin o zi.'
        rows.append(QuotaWindow(label, remaining, message, tip))
    return tuple(rows)


def quota_rows(snapshot, *, now=None):
    """Compact text projection for existing text-only surfaces."""
    return tuple((row.label, row.summary, row.tooltip) for row in quota_details(snapshot, now=now))
