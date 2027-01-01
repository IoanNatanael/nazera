"""NZ745: exact production-shaped catalog inventory; classification only.

No profile access, SQL execution, digest implementation, connection owner,
approval, anchor or live integration. A match is only a catalog candidate
and ALWAYS a HOLD. Current metadata digest still accepts its own reviewed
fixture contracts; no catalog override or security_state change is made.
Observed rows must come from an independently reviewed read-only owner;
caller/model/request assertions cannot establish ownership.
"""
from dataclasses import dataclass
import hashlib
import json
from types import MappingProxyType

from project_native_transaction_owner import _FULL
from project_scope_adapter import LEGACY_CATALOG
from security_control import _SCHEMA

VERSION = "project-production-catalog-review-v1"
CLASSIC = "CLASSIC_PROJECT_V1"
AUTONOMOUS = "CLASSIC_AUTONOMOUS_JOURNAL_PROJECT_V1"
CLASSIC_RESULT = "CLASSIC_RESULT_BINDING_PROJECT_V1"
AUTONOMOUS_RESULT = "CLASSIC_AUTONOMOUS_JOURNAL_RESULT_BINDING_PROJECT_V1"

# The result_binding ALTER is explicitly used by actual bind_autonomous_action
# and bind_classic_leaf. Keep exact SQLite stored SQL spelling, no normalization.
_EXECUTIONS = next(s.strip() for s in _SCHEMA.split(";")
                   if s.strip().startswith("CREATE TABLE executions ("))
_EXECUTION_ROW = ("table","executions","executions",_EXECUTIONS)
_RESULT_ROW = ("table","executions","executions",_EXECUTIONS[:-1]+", result_binding TEXT)")
_BASE_AUTO = _FULL | LEGACY_CATALOG
CANDIDATES = MappingProxyType({
    CLASSIC: _FULL,
    AUTONOMOUS: _BASE_AUTO,
    CLASSIC_RESULT: (_FULL-{_EXECUTION_ROW})|{_RESULT_ROW},
    AUTONOMOUS_RESULT: (_BASE_AUTO-{_EXECUTION_ROW})|{_RESULT_ROW},
})

def _optional_row_fingerprint(row):
    return hashlib.sha256(json.dumps(row,ensure_ascii=True,separators=(',',':'),
                                     allow_nan=False).encode('ascii')).hexdigest()


# Frozen *denial-only* row fingerprints of the independently inventoried
# optional source groups in NZ745. No runtime import or initialization of
# CLE envelope/SHADOW/ACTIVE code. Exact current SQL and implicit-index
# spellings are independently materialized and checked in the tests.
# Drift or unrecognized extras remain HOLD_UNKNOWN_CATALOG, never accepted.
OPTIONAL_COMPONENT_FINGERPRINTS = MappingProxyType({
    "CLE_ENVELOPE": frozenset({
        "594b12906e7bcd374253522845a8c10b770e1f3ab5fc68798d55bbd804015f6a",
        "d2d6d3c735371ec4182f7350ae9093c6cd59da6335294bc885171bd5bf4e2e48",
        "0027d84e6c4c5e85998e6b7481abd03af02e0539dbfca98d90ddc15d1cfded04",
        "bbdb7d414b7cbd1053c434f0f58c9d7dd6f0d24d6620dd9d6d30f110bd61a37d",
        "d60a0d3b75737dcae8dcef88c66533ed85d348b5bab06f26fd7376a4faf8a758",
        "50bf008c3bcd385f48474feaf021bea526c4a2ea8eb735810bee7eb4248aa54c",
        "8a1f5b1bd1955e040b98b0e42b6042e356f72f7e4d47ec2ed125220eb9f76ea9",
        "6b160d02463489c524b3358d040e7afa1e66d948a0b6175366cbc7d88de249d7",
        "4fdd62a5d3d23f8bcfcae3a7e8cd26ae38a9b4e254eb711f396068fd4032aba6",
        "fa54cbe3c37791ee224e31fff82d94b01e66c7b3819a84dff9b671467d6b00af",
        "fd564542533eac0e867d49b52621a03e57afa2512798e0951f328c70624b17e4",
        "fff84eb61aa46e22651bbef3184948f7b3baaf1936807cd8a67f131f182c0f28",
        "67eeabb2873d00b5dc65d4b3fe4fb54bf1c6e5a477c58bc3c82ed70c7da34686",
        "177a38d22355a1f3c28b628a1ad5f257eabd642b165af81997fa2f16aa0e971d",
        "6c0e841feb76bc2fb456c75ceff5c32ba7aa73b94797b5ee91a1c129b67103a0",
        "473f5d4dcdef63556723e7c8cf75c98a6113e069558813f49fcedbc09a569d8b",
        "69998bab50fa2b2885767fd1bec0c790d3e4d9d256bd3fa822c0923526e1002a",
        "bd78a3266098b1f8455ceb6d5828ecb7627b686f7d0e2718ee560dc5c5928890",
        "50e0a21575c66eb231b1f58341afdf00a033bd63e8c25d136b18702532441957",
        "fbba7c54f638be96c67f37353b2a6ba8f2ee0d05c642a07848df19cdcc3cb575",
    }),
    "CLE_SHADOW": frozenset({
        "6edcb537515fea4ec93db28522cfd4725aa6e9f589c6d11a475cdd8633fb7426",
    }),
    "CLE_ACTIVE": frozenset({
        "096535fb1de0d9b1b804a141c8874c3182f107c5dd527f92de95109a7ef809fb",
        "08614a7ae7efaa9409209fb33ab27cb173775353f1b9f7bed40efbff808371d7",
        "f4993be231317501bbc1dd99fbe18c5b0168b64a0ee829942aae92a2d745507e",
    }),
    "CLASSIC_REVISION": frozenset({
        "001fcda19fec6c6bd5edabfff3ee406ff5463f434e1446d13f1907927baa682d",
        "ac97e9d6673569880b660bf9a193ed1bd70ad4a8585d240189d48391032bd14d",
        "e27b501ab376da5435af95e3d304d46acead92cecd5361866fa717106db88239",
        "32c55d27ad1fa089c96e06bed922ad2a56c8b4466320edebe816bb1d92662e93",
        "d656cf356cfb2da2fa7d64f7239be25463b1ceb8a65f1e63111a48c753b9dc23",
        "470309a2f05db8aa8e15a972d2e65eff949988cef9011043bd57e80adfe0d881",
    }),
})
# Actual security_state._continuation_schema permits these SQL spellings
# only when no project metadata is present. Catalog match never expands
# that rule. A separate exact qualification is required for coexistence.
CONTINUATION_EXECUTION_ROWS = frozenset(
    ("table","executions","executions",_EXECUTIONS[:-1]+suffix)
    for suffix in (", continuation_binding TEXT)",
                   ", result_binding TEXT, continuation_binding TEXT)",
                   ", continuation_binding TEXT, result_binding TEXT)")
)
MAX_CATALOG_ROWS = 128
MAX_SQL_BYTES = 8192


@dataclass(frozen=True)
class CatalogReview:
    status: str
    version: str = VERSION
    read_only: bool = True
    production_authority: bool = False
    metadata_anchor_verified: bool = False


def _shape(rows):
    if type(rows) is not tuple or not 1<=len(rows)<=MAX_CATALOG_ROWS:
        return False
    for row in rows:
        if type(row) is not tuple or len(row)!=4:return False
        for field in row[:3]:
            if type(field) is not str or not field or len(field)>MAX_SQL_BYTES:
                return False
            if len(field.encode("utf-8","strict"))>MAX_SQL_BYTES or "\x00" in field:
                return False
        sql=row[3]
        if sql is not None and (type(sql) is not str or not sql or len(sql)>MAX_SQL_BYTES
                or len(sql.encode("utf-8","strict"))>MAX_SQL_BYTES or "\x00" in sql):
            return False
    return True


def review_catalog(rows=None, *, expected=None, enabled=False, stopped=None):
    """Bounded exact tuple comparison; catalog evidence only, never READY.

    No automatic mode detection or adoption: expected is a fixed named
    review candidate selected by trusted owner/contract. Unknown columns,
    triggers, optional group combinations, partial installs and drift HOLD.
    STOP input is a cooperative negative observation, not an authority grant.
    Actual host transaction, attached/temp/journal/FK/root and independent
    prior reference checks remain required and are intentionally not claimed.
    """
    if enabled is not True:
        return CatalogReview("OFF")
    if stopped is not False:
        return CatalogReview("HOLD_STOP")
    if type(expected) is not str or expected not in CANDIDATES:
        return CatalogReview("HOLD_UNKNOWN_VARIANT")
    try:
        if not _shape(rows):return CatalogReview("HOLD_INVALID_CATALOG")
        observed=frozenset(rows)
        if len(observed)!=len(rows):return CatalogReview("HOLD_INVALID_CATALOG")
    except (UnicodeError,TypeError,ValueError):
        return CatalogReview("HOLD_INVALID_CATALOG")
    if observed & CONTINUATION_EXECUTION_ROWS:
        return CatalogReview("HOLD_CONTINUATION_PROJECT_INCOMPATIBLE")
    if observed==CANDIDATES[expected]:
        return CatalogReview("HOLD_CATALOG_CANDIDATE_MATCH")
    if any(observed==candidate for name,candidate in CANDIDATES.items() if name!=expected):
        return CatalogReview("HOLD_VARIANT_CHANGED")
    # Full/partial optional groups are recognized only as a blocker. An
    # attacker adding one known object cannot get an accepted subset match.
    fingerprints=frozenset(_optional_row_fingerprint(row) for row in observed)
    if any(fingerprints & group for group in OPTIONAL_COMPONENT_FINGERPRINTS.values()):
        return CatalogReview("HOLD_OPTIONAL_VARIANT_UNREVIEWED")
    return CatalogReview("HOLD_UNKNOWN_CATALOG")
