"""Read-only presentation of cached Codex quota windows; no runtime decisions."""
import math
import time

WINDOWS = (('300', '5 ore'), ('10080', '7 zile'))
STALE_SECONDS = 660  # Existing quota freshness policy in AutopilotController.


def _number(value):
    try:
        return type(value) in (int, float) and math.isfinite(value)
    except OverflowError:
        return False


def _remaining_time(seconds):
    minutes = math.ceil(seconds / 60)
    days, minutes = divmod(minutes, 1440)
    hours, minutes = divmod(minutes, 60)
    parts = []
    if days:
        parts.append(f'{days} z')
    if hours:
        parts.append(f'{hours} h')
    if minutes or not parts:
        parts.append(f'{minutes} min')
    return ' '.join(parts)


def quota_rows(snapshot, *, now=None):
    """Two display rows (label, text, tooltip), never infer a replenished balance."""
    now = time.time() if now is None else now
    q = snapshot if isinstance(snapshot, dict) else {}
    at = q.get('at')
    fresh = (_number(now) and _number(at) and at > 0
             and 0 <= now - at <= STALE_SECONDS)
    windows = q.get('windows')
    windows = windows if isinstance(windows, dict) else {}
    rows = []
    for key, label in WINDOWS:
        text, tip = 'Cotă necunoscută', 'Nu există o măsurătoare validă pentru această limită.'
        pair = windows.get(key)
        if not fresh:
            if q:
                text = 'Cotă neactualizată'
                tip = 'Așteaptă următoarea măsurătoare Codex; cota disponibilă nu este confirmată.'
        elif isinstance(pair, (list, tuple)) and len(pair) == 2:
            left, reset = pair
            if type(left) is int and 0 <= left <= 100:
                if reset is None:
                    text = f'{left}% rămas · Resetare necunoscută'
                elif _number(reset) and reset > 0:
                    delta = reset - now
                    if delta <= 0:
                        text = 'Așteaptă actualizarea cotei'
                        tip = 'Ora resetării a trecut; noul sold nu a fost confirmat.'
                    elif delta <= int(key) * 60 + 60:
                        text = f'{left}% rămas · Se resetează în {_remaining_time(delta)}'
                        try:
                            tip = 'Resetare estimată · ' + time.strftime('%d.%m.%Y %H:%M:%S %z', time.localtime(reset))
                        except (OSError, OverflowError, ValueError):
                            tip = 'Data exactă nu poate fi afișată.'
        rows.append((label, text, tip))
    return tuple(rows)
