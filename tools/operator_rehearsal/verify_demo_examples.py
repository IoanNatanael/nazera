"""NZ600: three fixed offline examples, not product or release qualification.

Trusted, quiescent checkout only; not a hostile-filesystem sandbox.
Python 3.12+, standard library. No file generation, network or subprocess.
"""
import hashlib
import json
import os
from pathlib import Path
import stat
import sys
import types

_ROOT = Path(__file__).absolute().parents[2]
_SOFT = "docs/examples/nz521-selected-software/"
_CSV = "docs/examples/nz530-portable-software-cli/"
_PUMP = "docs/examples/nz533-pump-engineering/"
_RESEARCH = "docs/examples/nz532-g3-plc-reference/"
# Exact NZ597 parent bytes (size, SHA-256), not dynamically derived pins.
_PINS = {
    _SOFT + "validator.py": (5653, "4b2b5798be45b379679009491395737a2803233b0422a630f181155fed3400ae"),
    _CSV + "valid.csv": (31, "8ffdeb71af8a604bfcb0fd41739ab401584240f0fa24295954a397265f49be9f"),
    _CSV + "invalid.csv": (23, "f0ab1a68a94ad9c88a86d466a997f6d8e710752f3f5565240ecf8af6e84e5223"),
    _PUMP + "pump_curve.py": (11047, "cca14c9f0e9d1ff2329eca117478fdb4958adacd6cc5a5f9119a73861c0de742"),
    _PUMP + "curve.csv": (446, "8c6ee101773be01f6442927eeec1761c8de50d892086b807392bad5017bc1e3f"),
    _PUMP + "curve.svg": (4549, "7c6c16c7626d28f92316d3b440e84bc4d7713f95a22dd3c095da2e25077c0df4"),
    _PUMP + "report.md": (3856, "99b3f532116b982f460d507b5fb1c366d58d385404e22f543e2cd9dda505d8ad"),
    _RESEARCH + "verify_evidence.py": (10619, "56d51002314497ce7de445fe61faa179a6d5b01c93db260dce97aa965b644a32"),
    _RESEARCH + "report.md": (14145, "fb786e9931c353c03677592bfe53e770bd1db53087f9819881fb227e83bb6f99"),
    _RESEARCH + "sources.json": (13060, "ac29df7683f88abef766bd3bcb2409149f68ca470943e55fa0a6fdc4520edefa"),
}
HOLD = "HOLD_DEMO_EXAMPLES"
OVERALL = "EXPECTED_OFFLINE_DEMO_OBSERVATIONS"


def _need(condition):
    if not condition:
        raise ValueError(HOLD)


def _identity(st):
    return (st.st_dev, st.st_ino, st.st_mode, st.st_size,
            st.st_mtime_ns, st.st_ctime_ns)


def _read_pinned(relative):
    size, digest = _PINS[relative]
    path = _ROOT / relative
    # Reject symlinks in every named directory and final file, plus detectable
    # Windows reparse points. Checks are cooperative, not race-proof.
    def ordinary(st):
        return not (getattr(st, "st_file_attributes", 0)
                    & getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0))
    for parent in reversed(path.parents):
        st = parent.lstat()
        _need(stat.S_ISDIR(st.st_mode) and ordinary(st))
    before = path.lstat()
    _need(stat.S_ISREG(before.st_mode) and ordinary(before) and before.st_size == size)
    flags = (os.O_RDONLY | getattr(os, "O_BINARY", 0)
             | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_NONBLOCK", 0))
    fd = os.open(path, flags)
    try:
        _need(_identity(os.fstat(fd)) == _identity(before))
        chunks = bytearray()
        while len(chunks) < size + 1:
            block = os.read(fd, size + 1 - len(chunks))
            if not block:
                break
            chunks.extend(block)
        _need(_identity(os.fstat(fd)) == _identity(path.lstat()) == _identity(before))
    finally:
        os.close(fd)
    raw = bytes(chunks)
    _need(len(raw) == size and hashlib.sha256(raw).hexdigest() == digest)
    return raw


def _load(name, relative, raw):
    # Execute the already verified bytes, not a second file read or import
    # search. The temporary registration supports dataclasses at definition.
    _need(name not in sys.modules)
    module = types.ModuleType(name)
    module.__file__ = relative
    sys.modules[name] = module
    try:
        exec(compile(raw, relative, "exec"), module.__dict__)
    finally:
        del sys.modules[name]
    return module


def _observations():
    data = {path: _read_pinned(path) for path in _PINS}  # all before load
    v = _load("_nz600_csv", _SOFT + "validator.py", data[_SOFT + "validator.py"])
    valid = v.validate_csv_bytes(data[_CSV + "valid.csv"])
    invalid = v.validate_csv_bytes(data[_CSV + "invalid.csv"])
    _need(type(valid) is v.Valid and valid.status == "VALID" and valid.row_count == 2
          and type(invalid) is v.Invalid and invalid.status == "INVALID"
          and invalid.reason is v.Reason.QUANTITY)

    pump = _load("_nz600_pump", _PUMP + "pump_curve.py", data[_PUMP + "pump_curve.py"])
    p = pump.Parameters()
    points = pump.curve(p)
    _need(len(points) == 5 and points[-1].q_m3_h == 2)
    last = tuple(format(x, ".12g") for x in
                 (points[-1].head_m, points[-1].hydraulic_w, points[-1].shaft_w))
    _need(last == ("10.2849896312", "55.9410871032", "86.063210928"))
    for name, render in (("curve.csv", pump.csv_text), ("curve.svg", pump.svg_text),
                         ("report.md", pump.report_text)):
        _need(render(p).encode("utf-8") == data[_PUMP + name])

    r = _load("_nz600_research", _RESEARCH + "verify_evidence.py",
              data[_RESEARCH + "verify_evidence.py"])
    report, sources = data[_RESEARCH + "report.md"], data[_RESEARCH + "sources.json"]
    incomplete = r.verify_evidence(report, sources)
    _need(type(incomplete) is r.IntegrityResult
          and incomplete.verdict is r.Verdict.INCOMPLETE
          and incomplete.reason is r.Reason.MISSING_CITATIONS
          and (incomplete.registered_count, incomplete.referenced_count,
               incomplete.missing_ids) == (18, 17, ("E18",)))
    url = next(row["url"] for row in json.loads(sources) if row["id"] == "E18")
    corrected = r.verify_evidence(report + f"\n[E18]({url})\n".encode("utf-8"), sources)
    _need(type(corrected) is r.IntegrityResult and corrected.verdict is r.Verdict.PASS
          and corrected.reason is r.Reason.NONE
          and (corrected.registered_count, corrected.referenced_count,
               corrected.missing_ids) == (18, 18, ())
          and corrected.citation_count == incomplete.citation_count + 1)
    for result in (incomplete, corrected):
        _need((result.source_authenticity, result.factual_support, result.experiment_status)
              == ("NOT_VERIFIED", "NOT_VERIFIED", "PLANNED NOT_RUN"))

    return (
        f"SOFTWARE: {valid.status} rows={valid.row_count} / {invalid.status} {invalid.reason.value}",
        f"INGINERIE: Q=2 m3/h H={last[0]} m Ph={last[1]} W Pshaft={last[2]} W; model nemasurat, 3/3 artefacte identice la octet",
        "RESEARCH: INCOMPLETE 18/17, lipseste E18; corectie numai in memorie PASS (integritate, nu surse verificate)",
        OVERALL,
    )


def main(argv):
    try:
        _need(type(argv) is list and not argv)
        lines = _observations()
    except Exception:
        print(HOLD)
        return 3
    print("\n".join(lines))
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
