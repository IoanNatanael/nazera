"""NICE 0.6: pure, bounded inference policy and explicit JSON validation.
No file, network, tool execution, automatic model switches or permission changes.
Metadata describes declared capabilities, never measured intelligence.
"""
from dataclasses import dataclass
import json
import math

DEFAULT_CONTEXT = 8192
MAX_JSON_BYTES = 32768

@dataclass(frozen=True)
class ModelProfile:
    name: str
    capabilities: tuple[str, ...] | None = None
    declared_context: int | None = None
    parameter_size: str = ''
    quantization: str = ''

    def supports(self, capability):
        return None if self.capabilities is None else capability in self.capabilities

    @property
    def context(self):
        return min(DEFAULT_CONTEXT, self.declared_context or DEFAULT_CONTEXT)

    def report(self):
        def flag(x):
            v = self.supports(x)
            return 'necunoscut' if v is None else ('declarat' if v else 'nedeclarat')
        return (f'Model selectat: {self.name}\n'
                f'Vision: {flag("vision")} · Thinking: {flag("thinking")}\n'
                f'Parametri: {self.parameter_size or "necunoscut"} · Cuantizare: {self.quantization or "necunoscută"}\n'
                f'Context declarat: {self.declared_context or "necunoscut"} · Limită NICE chat: {self.context}\n'
                'Metadate Ollama, nu benchmark. Limita NICE nu reprezintă o garanție de memorie VRAM disponibilă.')


def parse_model_profile(name, data):
    data = data if isinstance(data, dict) else {}
    caps = data.get('capabilities')
    capabilities = tuple(sorted(set(x.lower() for x in caps if isinstance(x,str)))) if isinstance(caps,list) and caps and all(isinstance(x,str) for x in caps) else None
    info = data.get('model_info')
    info = info if isinstance(info,dict) else {}
    arch = info.get('general.architecture')
    limit = info.get(arch + '.context_length') if isinstance(arch,str) and arch else None
    # Do not mistake vision context or arbitrary model metadata for language context.
    if type(limit) is not int or not 1 <= limit <= 10_000_000:
        limit = None
    details = data.get('details')
    details = details if isinstance(details,dict) else {}
    def text(key):
        v = details.get(key)
        return v[:80] if isinstance(v,str) else ''
    return ModelProfile(str(name), capabilities, limit, text('parameter_size'), text('quantization_level'))


@dataclass(frozen=True)
class InferencePolicy:
    context: int
    output_limit: int
    thinking: str
    estimated_input: int
    review: bool


def inference_policy(model, messages, reasoning, *, simple=False, review=False, structured=False):
    """Estimate input size conservatively for planning, not as a tokenizer.
    Never remove current messages or silently change the selected model.
    """
    level = str(reasoning or 'medium').lower()
    if level not in ('off','instant','low','medium','high'):
        level = 'medium'
    effective = 'instant' if simple else level
    estimate = 32
    for m in messages:
        estimate += 24 + math.ceil(len(str(m.get('content','')).encode('utf-8')) / 3)
        # Image token costs are architecture-dependent. An allowance is not a bound.
        estimate += 768 * len(m.get('images') or [])
    ctx = model.context
    target = {'off':1024, 'instant':512 if simple else 1024, 'low':1536, 'medium':2048, 'high':4096}[effective]
    if structured and effective == 'high':
        target = 4096
    available = ctx - estimate - 128
    output = min(target, max(0, available))
    thinking = 'unsupported' if model.supports('thinking') is False else effective
    return InferencePolicy(ctx, output, thinking, estimate, bool(review))


def strict_json(text):
    """Validate complete JSON, reject duplicate keys and nonfinite numeric values.
    Never execute or interpret the JSON as tool instructions.
    """
    if not isinstance(text,str) or len(text.encode('utf-8')) > MAX_JSON_BYTES:
        raise ValueError('JSON prea mare sau invalid')
    # Bound nesting before parsing, ignoring bracket characters inside strings.
    depth = 0
    quoted = escaped = False
    for ch in text:
        if quoted:
            if escaped:
                escaped = False
            elif ch == '\\':
                escaped = True
            elif ch == '"':
                quoted = False
        elif ch == '"':
            quoted = True
        elif ch in '[{':
            depth += 1
            if depth > 64:
                raise ValueError('JSON prea adânc (maximum 64 niveluri)')
        elif ch in ']}':
            depth -= 1
    def object_pairs(pairs):
        result = {}
        for k,v in pairs:
            if k in result:
                raise ValueError('Cheie JSON duplicată')
            result[k] = v
        return result
    def constant(_):
        raise ValueError('Valoare numerică nefinita')
    def finite_float(value):
        n = float(value)
        if not math.isfinite(n):
            raise ValueError('Valoare numerică nefinita')
        return n
    try:
        return json.loads(text, object_pairs_hook=object_pairs, parse_constant=constant, parse_float=finite_float)
    except (ValueError, RecursionError, OverflowError) as exc:
        raise ValueError('JSON invalid: ' + str(exc)[:180]) from exc


def json_command(prompt):
    """Only a literal user command, never inferred from document content."""
    text = str(prompt or '').strip()
    if text == '/verifica-json':
        return ''
    if text.startswith('/verifica-json\n') or text.startswith('/verifica-json '):
        return text[len('/verifica-json'):].strip()
    return None


def check_json_command(prompt):
    data = json_command(prompt)
    if data is None:
        return None
    try:
        strict_json(data)
        return {'ok':True, 'response':'JSON valid sintactic (fără chei duplicate sau valori numerice nefinite). Conținutul semantic nu a fost verificat.', 'quality_route':'json_validation','review_status':'deterministic'}
    except ValueError as exc:
        return {'ok':False, 'response':'JSON nevalid.', 'error':str(exc), 'quality_route':'json_validation','review_status':'deterministic'}


def model_advice(models, purpose='quick'):
    """Metadata-only recommendation. Never selects, loads or calls a model.

    Disk size is a rough cost proxy, not VRAM or quality. Vision must be declared.
    """
    if purpose not in ('quick', 'vision', 'complex'):
        raise ValueError('Scop necunoscut.')
    candidates = []
    for row in models if isinstance(models, (tuple,list)) else ():
        if not isinstance(row, dict):
            continue
        name, size = row.get('name'), row.get('size_gb')
        if not isinstance(name,str) or not name.strip() or len(name)>200:
            continue
        if type(size) not in (int,float) or not 0 < size <= 1_000_000 or not math.isfinite(size):
            size = None
        caps = row.get('capabilities')
        caps = caps if isinstance(caps,(tuple,list)) else ()
        candidates.append((name, size, row.get('loaded') is True, 'vision' in caps))
    if not candidates:
        return 'Nu există metadate locale suficiente. Reîncarcă lista Ollama.'
    if purpose == 'complex':
        return 'Calitatea raționamentului nu poate fi dedusă din dimensiune sau din numele modelului. Compară modelele prin benchmarkul NICE 1.0; alegerea rămâne manuală.'
    if purpose == 'vision':
        candidates = [m for m in candidates if m[3]]
        if not candidates:
            return 'Lista curentă nu confirmă suportul vision. Consultă /profil-model pentru modelul selectat. Nu aleg automat un model.'
    # For interactive latency only, prefer an already-loaded model, then smaller known size.
    candidates.sort(key=lambda m: (not m[2], m[1] is None, m[1] or 0, m[0]))
    name,size,loaded,_ = candidates[0]
    return (f'Candidat orientativ: {name} · ' + ('raportat activ' if loaded else 'nu este raportat activ')
            + (f' · {size:g} GiB pe disc' if size is not None else ' · dimensiune necunoscută')
            + '. Recomandare de cost/latentie, nu de corectitudine sau memorie VRAM. Modelul selectat nu a fost schimbat.')
