"""NZ745: exact production-shaped catalog inventory; classification only.

No profile access, SQL execution, digest implementation, connection owner,
approval, anchor or live integration. A match is only a catalog candidate
and ALWAYS a HOLD. Current metadata digest still accepts its own reviewed
fixture contracts; no catalog override or security_state change is made.
Observed rows must come from an independently reviewed read-only owner;
caller/model/request assertions cannot establish ownership.
"""
from dataclasses import dataclass
from types import MappingProxyType

from project_native_transaction_owner import _FULL
from project_scope_adapter import LEGACY_CATALOG
from security_control import _SCHEMA
from security_state import REVISION_SCHEMA
from cle_budget import SCHEMA as CLE_SCHEMA
from cle_shadow_profile import SCHEMA as SHADOW_SCHEMA
from cle_active_manifest import SCHEMA as ACTIVE_SCHEMA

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

def _table_component(statements,index_counts):
    """Fixed source statement/implicit index inventory, not dynamic SQL parser."""
    rows=set()
    for sql in statements:
        name=sql.split()[2]
        rows.add(("table",name,name,sql))
        rows.update(("index",f"sqlite_autoindex_{name}_{n}",name,None)
                    for n in range(1,index_counts[name]+1))
    return frozenset(rows)


# Independently versioned source groups, NOT approved project coexistence.
# Explicit index counts derive from actual PK/UNIQUE constraints and are
# tested against SQLite materialized source DDL. Combinations stay HOLD.
OPTIONAL_COMPONENTS = MappingProxyType({
    "CLE_ENVELOPE": _table_component(CLE_SCHEMA,{
        "cle_envelope":1,"cle_charge":1,"cle_operation":2,"cle_profile":0,
        "cle_backup":1,"cle_request":2,"cle_observation":2,"cle_action_receipt":3,
    }),
    "CLE_SHADOW": _table_component((SHADOW_SCHEMA,),{"cle_shadow_profile":0}),
    "CLE_ACTIVE": _table_component(ACTIVE_SCHEMA,{"cle_active_profile":0,"cle_active_admin":1}),
    "CLASSIC_REVISION": _table_component((REVISION_SCHEMA,),{"classic_revision_edges":5}),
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
    if any(observed & group for group in OPTIONAL_COMPONENTS.values()):
        return CatalogReview("HOLD_OPTIONAL_VARIANT_UNREVIEWED")
    return CatalogReview("HOLD_UNKNOWN_CATALOG")
