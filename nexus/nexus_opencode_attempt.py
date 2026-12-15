"""Host-owned durable attempt evidence; no code from the workspace runs here."""
from dataclasses import asdict
import hashlib
import json
import os
from pathlib import Path

from nexus_redaction import redact_secrets

MAX_EVENTS = 512
MAX_BYTES = 8_000_000


def _json(obj):
    return json.dumps(obj, sort_keys=True, ensure_ascii=False, allow_nan=False)


class Attempt:
    def __init__(self, root, mission, attempt):
        self.root = Path(root).resolve(strict=True)
        self.key = hashlib.sha256(_json([mission, attempt]).encode()).hexdigest()
        self.path = self.root / self.key
        self.count = 0
        self.size = 0

    def claim(self, identity):
        # Atomic exclusive creation. A crash without final.json is never replayed.
        try:
            self.path.mkdir(mode=0o700)
        except FileExistsError:
            return False
        if os.name == "posix":
            fd = os.open(self.root, os.O_RDONLY | os.O_DIRECTORY)
            try:
                os.fsync(fd)
            finally:
                os.close(fd)
        self._write("identity.json", identity)
        return True

    def _write(self, name, data):
        target = self.path / name
        tmp = self.path / (name + ".tmp")
        with tmp.open("x", encoding="utf-8") as f:
            os.chmod(tmp, 0o600)
            f.write(_json(data) + "\n")
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp, target)
        if os.name == "posix":
            fd = os.open(self.path, os.O_RDONLY | os.O_DIRECTORY)
            try:
                os.fsync(fd)
            finally:
                os.close(fd)

    def identity(self):
        return self._read("identity.json")

    def prior(self):
        return self._read("final.json")

    def _read(self, name):
        try:
            data = json.loads((self.path / name).read_text(encoding="utf-8"))
            return data if isinstance(data, dict) else None
        except (OSError, ValueError):
            return None

    def record(self, event, allowed, secrets=()):
        """Store only host-cleared, sanitized evidence; never raw model output."""
        if self.count >= MAX_EVENTS:
            raise ValueError("evidence event limit")
        if not isinstance(event, dict):
            raise ValueError("evidence event")
        # Sanitize strings before JSON encoding (including escaped credentials).
        # The external policy remains mandatory; patterns alone are not proof.
        def clean(value):
            if isinstance(value, str):
                for secret in secrets:
                    if secret:
                        value = value.replace(secret, "[REDACTED]")
                return redact_secrets(value)
            if isinstance(value, list):
                return [clean(v) for v in value]
            if isinstance(value, dict):
                return {clean(k): clean(v) for k, v in value.items()}
            return value
        data = clean(event)
        if allowed(_json(data)) is not True:
            data = {"kind": "withheld", "output": "[DATA_POLICY_WITHHELD]"}
        line = (_json(data) + "\n").encode()
        if self.size + len(line) > MAX_BYTES:
            raise ValueError("evidence size limit")
        with (self.path / "events.jsonl").open("ab") as f:
            os.chmod(self.path / "events.jsonl", 0o600)
            f.write(line)
            f.flush()
            os.fsync(f.fileno())
        self.count += 1
        self.size += len(line)
        return data.get("kind") != "withheld"

    def finish(self, result):
        self._write("final.json", asdict(result))
        self._write("final.seal.json", {
            "identity_sha256": hashlib.sha256((self.path / "identity.json").read_bytes()).hexdigest(),
            "final_sha256": hashlib.sha256((self.path / "final.json").read_bytes()).hexdigest(),
        })

    def evidence(self):
        path = self.path / "events.jsonl"
        return {"attempt_key": self.key, "event_count": self.count,
                "events_sha256": hashlib.sha256(path.read_bytes()).hexdigest() if path.exists() else "",
                "evidence_bytes": self.size}
