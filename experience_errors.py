"""Structured operational causes. Exception messages never enter the journal."""
import json
import re
import sqlite3
from dataclasses import asdict, dataclass
from urllib.error import HTTPError, URLError

from benchmark_policy import delivery
from quotas import QuotaError


_CATEGORIES = {
    'model', 'provider', 'network', 'quota', 'permission', 'tool', 'environment',
    'input', 'data', 'validation', 'orchestration', 'interruption', 'unknown',
}
_CODE = re.compile(r'[a-z][a-z0-9_]{0,47}')
_HTTP = re.compile(r'^(?:[\w./:@-]+: )?HTTP ([1-5]\d\d)(?=\b)', re.I)
_DELIVERY = {
    'rate_limited': ('quota', 'provider_rate_limit'),
    'server_error': ('provider', 'http_error'),
    'timeout': ('network', 'timeout'),
    'connection': ('network', 'transport_failure'),
    'local_quota': ('quota', 'local_resource_limit'),
    'access_denied': ('permission', 'access_denied'),
    'model_unavailable': ('provider', 'model_unavailable'),
    'policy_blocked': ('permission', 'policy_restriction'),
    'truncated': ('quota', 'response_truncated'),
    'no_final_text': ('model', 'missing_model_response'),
}
_MESSAGES = {
    'provider_rate_limit': 'Furnizorul a raportat o limită de frecvență',
    'local_quota': 'Cotă locală epuizată',
    'local_resource_limit': 'Limită locală de resurse',
    'local_context_limit': 'Contextul depășește limita adaptorului',
    'timeout': 'Timpul de răspuns a expirat',
    'transport_failure': 'Conexiune indisponibilă',
    'invalid_protocol_response': 'Răspuns API nevalid',
    'http_error': 'Eroare HTTP la furnizor',
    'access_denied': 'Acces refuzat',
    'model_unavailable': 'Model indisponibil',
    'policy_restriction': 'Acțiune restricționată de politică',
    'response_truncated': 'Răspuns trunchiat',
    'response_size_limit': 'Răspunsul depășește limita adaptorului',
    'missing_model_response': 'Lipsește răspunsul final',
    'invalid_model_response': 'Directorul nu a returnat un obiect JSON valid',
    'invalid_decision_contract': 'Contractul acțiunii propuse este invalid',
    'division_by_zero': 'Împărțire la zero',
    'numeric_overflow': 'Depășire numerică',
    'calculation_error': 'Calculul numeric a eșuat',
    'tool_failure': 'Execuția instrumentului a eșuat',
    'validation_failed': 'Rezultatul nu a trecut verificarea',
    'analytical_reference_failed': 'Verificarea analitică a șablonului a eșuat',
    'tool_unavailable': 'Instrument indisponibil',
    'storage_failure': 'Stocarea locală nu este disponibilă',
    'orchestration_error': 'Execuția a fost întreruptă în orchestrator',
    'interrupted': 'Proces întrerupt',
    'cancelled': 'Decizie oprită înainte de execuție',
    'unknown': 'Cauză neidentificată',
}


@dataclass(frozen=True)
class Cause:
    category: str
    code: str
    certainty: str = 'confirmed'
    http_status: int | None = None
    origin_code: str | None = None

    def __post_init__(self):
        if (self.category not in _CATEGORIES or not _CODE.fullmatch(self.code)
                or self.certainty not in ('confirmed', 'inferred', 'unknown')
                or self.origin_code is not None and not _CODE.fullmatch(self.origin_code)
                or self.http_status is not None
                and (type(self.http_status) is not int or not 100 <= self.http_status <= 599)):
            raise ValueError('Invalid structured cause')


class ExecutionError(ValueError):
    """Adapter boundary: supply controlled codes, never remote text or headers."""

    def __init__(self, *causes):
        if not causes or any(not isinstance(cause, Cause) for cause in causes):
            raise TypeError('Expected structured causes')
        self.causes = causes
        super().__init__(message(causes))


class DeliveryError(RuntimeError):
    """Observed failure after delivery, with metrics already available from the adapter."""

    def __init__(self, status, metrics):
        category, tag = _DELIVERY.get(status, ('unknown', 'unknown'))
        self.causes = (Cause(category, tag, origin_code=status),)
        self.usage = metrics
        super().__init__(message(self.causes))


def message(causes):
    primary = causes[0]
    label = _MESSAGES.get(primary.code, _MESSAGES['unknown'])
    return f'{label} (HTTP {primary.http_status})' if primary.http_status else label


def records(causes):
    return [asdict(cause) for cause in causes]


def _http_cause(status, certainty):
    delivery_code = delivery('', {}, f'HTTP {status}')
    category, code = _DELIVERY.get(delivery_code, ('provider', 'http_error'))
    return Cause(category, code, certainty, status)


def invocation(exc):
    if isinstance(exc, (ExecutionError, DeliveryError)):
        return exc.causes
    if isinstance(exc, HTTPError):
        return (_http_cause(exc.code, 'confirmed'),)
    if isinstance(exc, QuotaError):
        return (Cause('quota', 'local_quota'),)
    if isinstance(exc, TimeoutError) or isinstance(exc, URLError) and isinstance(exc.reason, TimeoutError):
        return (Cause('network', 'timeout'),)
    if isinstance(exc, (URLError, ConnectionError)):
        return (Cause('network', 'transport_failure'),)
    if isinstance(exc, (json.JSONDecodeError, UnicodeDecodeError)):
        return (Cause('network', 'invalid_protocol_response'),)
    if isinstance(exc, (sqlite3.Error, OSError)):
        return (Cause('environment', 'storage_failure', 'inferred'),)
    # Older providers wrap typed failures in RuntimeError. Inspect their known
    # signatures before discarding the original message. Generic text is ambiguous.
    if isinstance(exc, (RuntimeError, ValueError)):
        raw = str(exc)
        http = _HTTP.match(raw)
        if http:
            return (_http_cause(int(http[1]), 'inferred'),)
        if 'context' in raw.casefold() and 'prea mare' in raw.casefold():
            return (Cause('quota', 'local_context_limit', 'inferred'),)
        if 'răspuns final absent sau trunchiat' in raw.casefold():
            return (Cause('model', 'missing_model_response', 'inferred'),
                    Cause('quota', 'response_truncated', 'inferred'))
        tag = delivery('', {}, raw)
        if tag in _DELIVERY:
            return (Cause(*_DELIVERY[tag], certainty='inferred'),)
    return (Cause('unknown', 'unknown', 'unknown'),)


def decision_contract(exc):
    if isinstance(exc, ExecutionError):
        return exc.causes
    if isinstance(exc, ValueError) and str(exc) == 'Nicio rută eligibilă în buget și permisiuni':
        return (Cause('permission', 'policy_restriction', 'inferred'),
                Cause('quota', 'local_resource_limit', 'inferred'))
    return (Cause('input', 'invalid_decision_contract'),)


def action(exc, kind, engineering_failure):
    if isinstance(exc, (ExecutionError, DeliveryError)):
        return exc.causes
    if isinstance(exc, engineering_failure):
        code = exc.code
        category, tag = {
            'timeout': ('tool', 'timeout'),
            'resource': ('quota', 'local_resource_limit'),
            'reference': ('validation', 'analytical_reference_failed'),
            'unavailable': ('environment', 'tool_unavailable'),
            'docker': ('environment', 'tool_unavailable'),
            'internal': ('orchestration', 'orchestration_error'),
        }.get(code, ('tool', 'tool_failure'))
        return (Cause(category, tag, origin_code=code if code in engineering_failure.MESSAGES else None),)
    if kind == 'calculate':
        if isinstance(exc, ZeroDivisionError):
            return (Cause('tool', 'division_by_zero'),)
        if isinstance(exc, OverflowError):
            return (Cause('tool', 'numeric_overflow'),)
        if isinstance(exc, (ArithmeticError, ValueError, SyntaxError)):
            return (Cause('tool', 'calculation_error'),)
    if kind in ('delegate', 'review', 'research', 'data'):
        causes = invocation(exc)
        if causes[0].category != 'unknown':
            return causes
    if isinstance(exc, ValueError):
        return (Cause('validation', 'validation_failed', 'inferred'),)
    if isinstance(exc, OSError):
        return (Cause('environment', 'storage_failure', 'inferred'),)
    return (Cause('tool', 'tool_failure', 'inferred'),)
