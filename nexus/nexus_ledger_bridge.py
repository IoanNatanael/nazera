"""M159 host-only, one-shot native quota operations. No provider or shell."""
from pathlib import Path, PureWindowsPath
import hashlib
import json
import math
import os
import re
import subprocess
import sys
import tempfile
import time

MAX_REPLY = 16384
OPS = {"snapshot", "cooldown", "reserve", "daily", "observe"}
STATES = {"ATTEMPT_RESERVED", "AGENT_LIMIT", "DAILY_LIMIT", "RPM_LIMIT",
          "TPM_LIMIT", "TOKEN_ESTIMATE_REQUIRED", "QUOTA_COOLDOWN"}


def _json_load(data):
    def pairs(items):
        result = {}
        for key, value in items:
            if key in result:
                raise ValueError("duplicate ledger field")
            result[key] = value
        return result
    def constant(_):
        raise ValueError("nonfinite ledger field")
    return json.loads(data, object_pairs_hook=pairs, parse_constant=constant)


def digest(path):
    with Path(path).open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def is_wsl():
    if sys.platform != "linux":
        return False
    try:
        return "microsoft" in Path("/proc/sys/kernel/osrelease").read_text().lower() or bool(os.environ.get("WSL_INTEROP"))
    except OSError:
        return bool(os.environ.get("WSL_INTEROP"))


def require_native_ledger(path):
    """Never use Linux SQLite on a Windows/shared mount in WSL."""
    if not is_wsl():
        return
    path = Path(path).resolve()
    # Longest matching mount, including bind mounts, not just /mnt/c.
    mounts = []
    for line in Path("/proc/self/mountinfo").read_text().splitlines():
        left, right = line.split(" - ", 1)
        mount = Path(re.sub(r"\\([0-7]{3})", lambda m: chr(int(m[1], 8)), left.split()[4]))
        if path.is_relative_to(mount):
            mounts.append((len(mount.parts), right.split()[0]))
    if not mounts or max(mounts)[1] not in {"ext4", "tmpfs", "ramfs", "btrfs", "xfs"}:
        raise OSError("WINDOWS_NATIVE_LEDGER_REQUIRED")


def windows_binding():
    """Only Windows parent supplies this; not a field of the mission."""
    from aml.provider_budget import default_budget_path
    if os.name != "nt":
        raise OSError("WINDOWS_OWNER_REQUIRED")
    db = default_budget_path().resolve(strict=True)
    helper = Path(__file__).resolve(strict=True)
    python = Path(sys.executable).resolve(strict=True)
    return dict(db=str(db), python=str(python), helper=str(helper),
                python_sha256=digest(python), helper_sha256=digest(helper),
                budget_sha256=digest(helper.parent/"aml"/"provider_budget.py"))


def _win_path(value):
    p = PureWindowsPath(value)
    if not p.is_absolute() or not re.fullmatch(r"[A-Za-z]:", p.drive) or ".." in p.parts:
        raise ValueError("native absolute path required")
    return p


def _translate(flag, path):
    return subprocess.check_output(["/usr/bin/wslpath", flag, str(path)],
                                   timeout=3, text=True).strip()


class WindowsLedger:
    def __init__(self, binding, budget, cancel, deadline, protected=()):
        if not isinstance(binding, dict) or set(binding) != {
                "db", "python", "helper", "python_sha256", "helper_sha256", "budget_sha256"}:
            raise ValueError("ledger binding")
        self.binding = dict(binding)
        self.cancel, self.deadline = cancel, deadline
        self.db = _win_path(binding["db"])
        self.python = Path(_translate("-u", _win_path(binding["python"]))).resolve(strict=True)
        self.helper = Path(_translate("-u", _win_path(binding["helper"]))).resolve(strict=True)
        self.budget = Path(budget).resolve(strict=True)
        if (_win_path(_translate("-w", self.budget)) != self.db
                or self.db.name != "provider_probe_budget.sqlite3"
                or self.db.parent.name != "aml-data"
                or self.helper.name != Path(__file__).name
                or not self.budget.is_file()
                or any(p.is_relative_to(root) for p in (self.python, self.helper, self.budget, Path(__file__).resolve(), self.helper.parent/"aml"/"provider_budget.py")
                       for root in protected)):
            raise ValueError("ledger identity/scope")
        self._verify()

    def _verify(self):
        if (digest(self.python) != self.binding["python_sha256"]
                or digest(self.helper) != self.binding["helper_sha256"]
                or digest(Path(__file__)) != self.binding["helper_sha256"]
                or digest(self.helper.parent/"aml"/"provider_budget.py") != self.binding["budget_sha256"]
                or digest(Path(__file__).parent/"aml"/"provider_budget.py") != self.binding["budget_sha256"]):
            raise OSError("ledger code identity")

    def _stopped(self):
        return self.cancel.is_set() or time.time() >= self.deadline

    def _exchange(self, request):
        if self._stopped():
            raise OSError("ledger cancelled")
        self._verify()
        if self._stopped():
            raise OSError("ledger cancelled")
        # Fixed native interpreter + fixed trusted helper + fixed ledger path.
        # No shell, mission-derived path, SQL or provider credentials.
        payload = json.dumps(request, allow_nan=False).encode()
        if len(payload)>8192:
            raise ValueError("ledger request too large")
        with tempfile.TemporaryFile() as output:
            proc = subprocess.Popen([str(self.python), "-I", "-B", str(_win_path(self.binding["helper"])),
                                     "--native", str(self.db)], stdin=subprocess.PIPE,
                                    stdout=output, stderr=subprocess.DEVNULL)
            end = time.monotonic()+8
            try:
                first = True
                while True:
                    if self._stopped() or time.monotonic() >= end:
                        raise OSError("ledger response ambiguous")
                    try:
                        proc.communicate(input=payload if first else None, timeout=.2)
                        break
                    except subprocess.TimeoutExpired:
                        first = False
                if proc.returncode or self._stopped():
                    raise OSError("ledger response ambiguous")
                output.seek(0)
                data = output.read(MAX_REPLY+1)
                if len(data)>MAX_REPLY:
                    raise OSError("ledger reply too large")
                return _json_load(data)
            finally:
                if proc.poll() is None:
                    try:
                        proc.kill()
                        proc.wait(timeout=2)
                    except (OSError, subprocess.TimeoutExpired):
                        pass  # No response is ever accepted; reservation may remain.

    def call(self, op, **args):
        if self._stopped() or op not in OPS:
            raise OSError("ledger cancelled or invalid operation")
        nonce = os.urandom(16).hex()
        request = dict(version=1, nonce=nonce, op=op, args=args)
        try:
            response = self._exchange(request)
            if (self._stopped() or not isinstance(response,dict)
                    or set(response)!={"version","nonce","op","value"}
                    or type(response["version"]) is not int or response["version"]!=1 or response["nonce"]!=nonce or response["op"]!=op):
                raise ValueError("ledger reply identity")
            value=response["value"]
            if op=="reserve" and value not in STATES:
                raise ValueError("reservation reply")
            if op in ("daily","observe") and value!="RECORDED":
                raise ValueError("write reply")
            if op=="cooldown" and (type(value) not in (int,float) or not math.isfinite(value) or value<0):
                raise ValueError("cooldown reply")
            if op=="snapshot":
                from aml.provider_budget import PROBE_NAMES
                if (not isinstance(value,dict) or value.get("provider_quota_verified") is not False
                        or set(value)!={"models","ledger","reset_at","provider_quota_verified"}
                        or type(value["reset_at"]) not in (int,float) or not math.isfinite(value["reset_at"])
                        or value.get("ledger") not in ("OBSERVED","NO_ATTEMPT_TABLE")
                        or not isinstance(value.get("models"),list)
                        or {r["model"] for r in value["models"]}!=set(PROBE_NAMES)
                        or len(value["models"])!=len(PROBE_NAMES)
                        or any(not isinstance(r,dict) or set(r)!={"model","name","used","remaining","rpd","rpm","tpm","calls_60s","estimated_tokens_60s","state"}
                            or r["name"]!=PROBE_NAMES[r["model"]]
                            or any(type(r[k]) is not int or r[k]<0 for k in ("rpd","rpm","tpm"))
                            or any(r[k] is not None and (type(r[k]) is not int or r[k]<0) for k in ("used","remaining","calls_60s","estimated_tokens_60s"))
                            or r["state"] not in {"DISABLED","DAILY_LIMIT_OBSERVED","LOCAL_DAILY_LIMIT",
                            "LOCAL_RPM_LIMIT","LOCAL_TPM_LIMIT","UNKNOWN","LOCAL_HEADROOM"} for r in value["models"])):
                    raise ValueError("snapshot reply")
            return value
        except (OSError,ValueError,TypeError,KeyError,AttributeError,subprocess.SubprocessError) as exc:
            raise OSError("WINDOWS_LEDGER_UNAVAILABLE_OR_AMBIGUOUS") from None


def native_operation(db, request):
    """Reuse the existing native transaction implementation; no second DB."""
    from aml.provider_budget import (ProbeBudget, PROBE_NAMES, agent_call, gemini_quota_snapshot,
                                     mark_daily_limit, cooldown_until, observe_cooldown)
    if (not isinstance(request,dict) or set(request)!={"version","nonce","op","args"}
            or type(request["version"]) is not int or request["version"]!=1 or not re.fullmatch(r"[0-9a-f]{32}",request["nonce"])):
        raise ValueError("request")
    op,args=request["op"],request["args"]
    if op not in OPS or not isinstance(args,dict) or not Path(db).is_file():
        raise ValueError("operation or existing ledger")
    fields={"snapshot":set(),"cooldown":{"model"},"reserve":{"job","model","tokens","remaining","reserve","cap"},
            "daily":{"model"},"observe":{"model","seconds"}}
    if set(args)!=fields[op] or (op!="snapshot" and args["model"] not in PROBE_NAMES):
        raise ValueError("arguments")
    class ExistingBudget(ProbeBudget):
        # The owner never recreates a missing database, including if deleted
        # between validation and opening the transaction.
        def _connect(self, *, create=False):
            return super()._connect(create=False)
    budget=ExistingBudget(db)
    if op=="snapshot":
        value=gemini_quota_snapshot(db,time.time())
    elif op=="cooldown":
        value=cooldown_until(db,args["model"])
    elif op=="reserve":
        if (not isinstance(args["job"],str) or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]{0,100}",args["job"])
                or any(type(args[k]) is not int for k in ("tokens","remaining","reserve","cap"))
                or not 1<=args["tokens"]<=908192 or not 1<=args["cap"]<=40
                or not 0<=args["reserve"]<=args["remaining"]<=10**9):
            raise ValueError("reservation arguments")
        value=("QUOTA_COOLDOWN" if cooldown_until(db,args["model"])>time.time()
               else agent_call(budget,**args))
    elif op=="daily":
        mark_daily_limit(budget,args["model"])
        value="RECORDED"
    else:
        if type(args["seconds"]) is not int or not 60<=args["seconds"]<=86400:
            raise ValueError("cooldown arguments")
        observe_cooldown(budget,args["model"],args["seconds"])
        value="RECORDED"
    return dict(version=1,nonce=request["nonce"],op=op,value=value)


def main():
    if os.name!="nt" or len(sys.argv)!=3 or sys.argv[1]!="--native":
        return 2
    try:
        p=_win_path(sys.argv[2])
        db=Path(p).resolve(strict=True)
        # Native caller binding points at the existing canonical ledger only.
        if (PureWindowsPath(db)!=p or db.name!="provider_probe_budget.sqlite3"
                or db.parent.name!="aml-data" or not db.is_file()):
            return 2
        sys.path.insert(0,str(Path(__file__).resolve().parent))
        raw=sys.stdin.buffer.read(8193)
        if len(raw)>8192:
            return 2
        print(json.dumps(native_operation(db,_json_load(raw)),allow_nan=False),flush=True)
        return 0
    except Exception:
        return 2


if __name__=="__main__":
    raise SystemExit(main())
