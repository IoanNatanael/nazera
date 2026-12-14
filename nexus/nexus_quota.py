"""Read only Codex usage windows over the official stdio protocol."""
import json
import subprocess
import threading
import time


def read_limits(exe):
    with subprocess.Popen([exe, 'app-server'], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                          stderr=subprocess.DEVNULL, creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0)) as proc:
        timer = threading.Timer(15, proc.kill)
        timer.start()
        try:
            def request(**msg):
                proc.stdin.write(json.dumps(msg).encode() + b"\n")
                proc.stdin.flush()

            request(id=1, method='initialize', params={'clientInfo': {'name':'nexus','version':'1'}})
            for raw in proc.stdout:
                msg = json.loads(raw)
                if msg.get('id') == 1 and 'result' in msg:
                    request(method='initialized')
                    request(id=2, method='account/rateLimits/read', params={})
                elif msg.get('id') == 2:
                    limits = msg['result']['rateLimits']
                    if limits.get('limitId') not in (None, 'codex'):
                        return {}
                    windows = {}
                    for key in ('primary', 'secondary'):
                        w = limits.get(key) or {}
                        duration = w.get('windowDurationMins')
                        used = w.get('usedPercent')
                        reset = w.get('resetsAt')
                        if duration in (300, 10080) and type(used) is int and 0 <= used <= 100:
                            if reset is None or reset > time.time():
                                windows[str(duration)] = [100-used, reset]
                    return windows
            return {}
        finally:
            timer.cancel()
            proc.kill()
