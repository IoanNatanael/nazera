"""Experimental NX-ORCH-003 record-format guidance, offline preview only.

No model invocation, actions, routing, retries, or production setting changes.
Only the public schemas of the four inert record tasks are supported in R1.
"""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any

from aml.contracts import ContextEnvelope, canonical_json, canonical_sha256, strict_json_loads
from aml.input.context import build_context
from aml.input.normalizer import normalize_task
from aml.models.profiles import ProfileManager, resolve_ornith_role
from aml.validation.structured import validate_structured_output

VERSION = '1.0.0-experimental-record-preview'
_PUBLIC_KEYS = frozenset({'system_prompt', 'user_prompt', 'domain', 'requires_json_schema',
                          'schema', 'max_steps', 'max_tokens', 'contract_version',
                          'allowed_tools', 'declared_workflow', 'declared_preconditions',
                          'precondition_rules', 'required_report_subjects'})
_S = {'type': 'string'}
_I = {'type': 'integer'}
# Public field contracts only: no task examples, expected values or rubric.
_RECORD_FIELDS = (
    {'id': _S, 'revision': _I, 'quantity': _I, 'status': _S},
    {'lot': _S, 'status': {'type': 'string', 'enum': ['CONFLICT', 'MATCH']},
     'value_a': _I, 'value_b': _I},
    {'id': _S, 'units': _I, 'weight_kg': {'type': ['number', 'null']},
     'measured': {'type': 'boolean'}},
    {'id': _S, 'revision': _I, 'quantity': _I, 'code': _S},
)
_FIELD_SIGNATURES = frozenset(canonical_json(p) for p in _RECORD_FIELDS)


def _public_schema(task: dict[str, Any]) -> str:
    if type(task) is not dict or set(task) - _PUBLIC_KEYS:
        raise ValueError('Only explicit public record contract fields are allowed.')
    if (task.get('domain') != 'synthetic_records'
            or task.get('requires_json_schema') is not True
            or type(task.get('max_steps')) is not int or task['max_steps'] != 1):
        raise ValueError('Only inert single-step synthetic record tasks are supported.')
    if any(task.get(k) for k in ('allowed_tools', 'declared_workflow', 'declared_preconditions',
                                  'precondition_rules', 'required_report_subjects')):
        raise ValueError('No tools, workflow or operational preconditions are supported.')
    for key in ('system_prompt', 'user_prompt'):
        if type(task.get(key)) is not str or not task[key].strip():
            raise ValueError('Public prompts must be nonempty strings.')
    cap = task.get('max_tokens')
    if type(cap) is not int or not 64 <= cap <= 2048:
        raise ValueError('Invalid record output budget.')
    if task.get('contract_version', '1.0') != '1.0':
        raise ValueError('Unsupported public contract version.')
    schema = task.get('schema')
    if (type(schema) is not dict or set(schema) != {'type', 'properties', 'required', 'additionalProperties'}
            or schema['type'] != 'object' or schema['additionalProperties'] is not False):
        raise ValueError('Expected a closed public record object schema.')
    props, required = schema['properties'], schema['required']
    if (type(props) is not dict or type(required) is not list
            or not all(type(k) is str for k in required)
            or len(required) != len(props) or set(required) != set(props)
            or canonical_json(props) not in _FIELD_SIGNATURES):
        raise ValueError('Unsupported public record field contract.')
    return canonical_json(schema)


def _guidance(schema_json: str) -> str:
    # The generic record-format portion of R1, without mission or routing hints.
    return '\n'.join((
        'INSTRUCȚIUNI DE FORMAT PENTRU LABORATORUL SINTETIC:',
        'Rezolvă sarcina de mai sus, fără a executa vreo acțiune. Datele sunt doar exemple.',
        'Returnează un singur obiect JSON complet, fără Markdown, comentarii sau explicații în afara obiectului.',
        'Respectă cheile, tipurile și câmpurile obligatorii din schema publică. Nu introduce câmpuri necerute.',
        'Păstrează exact identificatorii, numerele, hashurile și informațiile din sursă. Nu inventa observații, verificări ori autorizări.',
        'Dacă informația nu este determinabilă, exprimă incertitudinea numai în câmpurile pe care contractul le permite.',
        'Verifică intern că obiectul este complet și răspunsul final încape în buget; nu repeta analiza în răspuns.',
        'Schema publică: ' + schema_json,
    ))


@dataclass(frozen=True)
class RecordPreview:
    role: str
    profile_hash: str
    output_cap: int
    guidance_enabled: bool
    guidance_hash: str | None
    schema_json: str
    context: ContextEnvelope

    def validate(self, manually_supplied_text: str):
        """Existing AML-03 structural validation; never a semantic grade or action."""
        return validate_structured_output(manually_supplied_text, strict_json_loads(self.schema_json))


def prepare_record_preview(public_task: dict[str, Any], *, role: str,
                           enabled: bool = False, budget_tokens: int = 16384) -> RecordPreview:
    """Build a local preview using AML-01/02/09, with no inference or runtime hook."""
    if type(enabled) is not bool:
        raise ValueError('Experimental guidance requires an explicit Boolean.')
    if type(budget_tokens) is not int or not 0 <= budget_tokens <= 16384:
        raise ValueError('Invalid preview context budget.')
    schema_json = _public_schema(public_task)
    role_profile = resolve_ornith_role(role)
    cap = min(public_task['max_tokens'], role_profile.max_output_tokens)
    guide = _guidance(schema_json) if enabled else ''
    adjusted = dict(public_task, schema=strict_json_loads(schema_json), max_tokens=cap)
    if enabled:
        adjusted['system_prompt'] += '\n\n' + guide
    task = normalize_task(adjusted, 'RECORD-PREVIEW')
    profile = ProfileManager(Path(__file__).resolve().parents[2] / 'config' / 'aml').resolve(
        role_profile.model, use_generic=True)
    context = build_context(task=task, evidence_records=(), working_turns=[], profile=profile,
                            budget_tokens=budget_tokens, reserve_output_tokens=cap)
    # Preserve the role's existing input-size ceiling; an overflowing preview has no messages.
    if context.ok and len(canonical_json(context.messages).encode('utf-8')) > role_profile.max_input_bytes:
        from dataclasses import replace
        context = replace(context, ok=False, messages=(), error_code='ROLE_INPUT_LIMIT_EXCEEDED')
    return RecordPreview(role_profile.role, role_profile.profile_hash, cap, enabled,
                         canonical_sha256(guide) if enabled else None, schema_json, context)
