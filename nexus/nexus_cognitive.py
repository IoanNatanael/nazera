"""NICE 0.2: bounded, tool-free assistance for interactive local chat.

No network, file access, command execution or authority changes. Arithmetic is
exact within explicit resource limits. Routing is conservative, not a classifier
of user intent in general.
"""
from __future__ import annotations

import ast
from dataclasses import dataclass
from fractions import Fraction
import re

MAX_EXPRESSION = 160
MAX_NODES = 64
MAX_DEPTH = 16
MAX_BITS = 512
MAX_POWER = 12

_PREFIX = re.compile(r'^(?:calculeaz[ăa]|calculez[ăa]|c[âa]t (?:este|face)|care este rezultatul(?: lui)?|calculate|compute|what is)\s*[: ]?\s*', re.I)
_EXPECTED = re.compile(r'\s*;\s*(?:rezultat a[șşs]teptat|expected result|m[ăa] a[șşs]tept la)\s*:?\s*([+-]?\d+(?:[.,]\d+)?)\s*(?:,?\s*(?:verific[ăa](?: independent)?|verify))?\s*[.!?]?\s*$', re.I)
_EXPRESSION = re.compile(r'[0-9.,+\-*/^()×÷−\s]+\Z')
_GREETINGS = {'salut', 'bună', 'buna', 'bună ziua', 'buna ziua', 'bună seara', 'buna seara', 'hello', 'hi', 'hey', 'mulțumesc', 'multumesc', 'thanks'}
_LIST_ITEM = re.compile(r'^\s*(?:[-*•]|\d{1,2}[.)])\s+(.+)$')


@dataclass(frozen=True)
class Arithmetic:
    expression: str
    value: Fraction | None
    expected: Fraction | None = None
    error: str | None = None

    def answer(self) -> str:
        if self.error:
            return f'Calculul nu poate fi efectuat: {self.error}'
        value = format_fraction(self.value)
        text = f'{self.expression} = **{value}**.'
        if self.expected is not None:
            match = self.value == self.expected
            text += (f'\n\nRezultatul așteptat ({format_fraction(self.expected)}) '
                     + ('coincide cu rezultatul exact.' if match else 'nu coincide cu rezultatul exact.'))
        return text + '\n\n_Verificat prin aritmetică exactă, fără estimare AI._'


def format_fraction(value: Fraction) -> str:
    """Render terminating decimal exactly, otherwise a reduced fraction."""
    n, d = value.numerator, value.denominator
    rest, twos, fives = d, 0, 0
    while rest % 2 == 0:
        rest //= 2
        twos += 1
    while rest % 5 == 0:
        rest //= 5
        fives += 1
    places = max(twos, fives)
    if rest != 1 or places > 24:
        return f'{n}/{d}'
    scaled = abs(n) * (10 ** places) // d
    digits = str(scaled).zfill(places + 1)
    result = digits if not places else digits[:-places] + ',' + digits[-places:]
    return ('-' if n < 0 else '') + result


def _bounded(value: Fraction) -> Fraction:
    if max(value.numerator.bit_length(), value.denominator.bit_length()) > MAX_BITS:
        raise ValueError('limita de mărime a rezultatului a fost depășită')
    return value


def _evaluate(text: str) -> Fraction:
    source = text.translate(str.maketrans({'×':'*', '÷':'/', '−':'-', ',':'.'})).replace('^', '**').strip()
    if len(source) > MAX_EXPRESSION * 2:
        raise ValueError('expresie prea lungă')
    nesting = 0
    for char in source:
        if char == '(':
            nesting += 1
            if nesting > MAX_DEPTH:
                raise ValueError('expresie prea adâncă')
        elif char == ')':
            nesting -= 1
    tree = ast.parse(source, mode='eval')
    if sum(1 for _ in ast.walk(tree)) > MAX_NODES:
        raise ValueError('prea multe operații')

    def walk(node, depth=0):
        if depth > MAX_DEPTH:
            raise ValueError('expresie prea adâncă')
        if isinstance(node, ast.Constant) and type(node.value) in (int, float):
            literal = ast.get_source_segment(source, node)
            if not literal or not re.fullmatch(r'(?:\d+(?:\.\d*)?|\.\d+)', literal) or len(literal) > 40:
                raise ValueError('literal numeric neacceptat')
            return _bounded(Fraction(literal))
        if isinstance(node, ast.UnaryOp) and isinstance(node.op, (ast.UAdd, ast.USub)):
            val = walk(node.operand, depth + 1)
            return val if isinstance(node.op, ast.UAdd) else -val
        if isinstance(node, ast.BinOp):
            left, right = walk(node.left, depth + 1), walk(node.right, depth + 1)
            op = node.op
            if isinstance(op, ast.Add): val = left + right
            elif isinstance(op, ast.Sub): val = left - right
            elif isinstance(op, ast.Mult): val = left * right
            elif isinstance(op, ast.Div): val = left / right
            elif isinstance(op, ast.Pow):
                if right.denominator != 1 or abs(right.numerator) > MAX_POWER:
                    raise ValueError(f'exponentul trebuie să fie întreg între -{MAX_POWER} și {MAX_POWER}')
                if left == 0 and right == 0:
                    raise ValueError('0 la puterea 0 necesită o convenție explicită')
                val = left ** right.numerator
            else: raise ValueError('operator neacceptat')
            return _bounded(val)
        raise ValueError('expresie neacceptată')
    return walk(tree.body)


def exact_arithmetic(request: str) -> Arithmetic | None:
    """Only a complete arithmetic request; never extract expressions from prose/code.

    No grouping separators. Decimal comma or dot supported. Unsupported requests
    fall through to ordinary conversation. Recognized invalid calculations are
    reported rather than silently guessed.
    """
    text = str(request or '').strip()
    if not text or len(text) > MAX_EXPRESSION + 100 or '\n' in text or '\r' in text:
        return None
    expected = None
    match = _EXPECTED.search(text)
    if match:
        expected = Fraction(match.group(1).replace(',', '.'))
        text = text[:match.start()].strip()
    explicitly_requested = bool(_PREFIX.match(text)) or text.endswith('=') or expected is not None
    text = _PREFIX.sub('', text, count=1).strip().rstrip('?=').strip()
    if not explicitly_requested and re.fullmatch(r'\d{1,4}[-/.]\d{1,2}[-/.]\d{1,4}', text):
        return None  # dates are ambiguous without an explicit calculation request
    percentage = re.fullmatch(r'([+-]?\d+(?:[.,]\d+)?)\s*%\s*(?:din|of)\s*([+-]?\d+(?:[.,]\d+)?)', text, re.I)
    if percentage:
        try:
            a, b = (Fraction(x.replace(',', '.')) for x in percentage.groups())
            return Arithmetic(text, _bounded(a * b / 100), expected)
        except (ValueError, OverflowError) as exc:
            return Arithmetic(text, None, expected, str(exc))
    if len(text) > MAX_EXPRESSION or not _EXPRESSION.fullmatch(text) or not re.search(r'[+*/^×÷−-]', text):
        return None
    # Do not silently interpret Python floor division, tuple syntax or dotted dates.
    if '//' in text or '..' in text or re.search(r'\d\s+\d', text):
        return None
    try:
        return Arithmetic(text, _evaluate(text), expected)
    except ZeroDivisionError:
        return Arithmetic(text, None, expected, 'împărțirea la zero nu este definită')
    except (SyntaxError, ValueError, OverflowError, RecursionError) as exc:
        return Arithmetic(text, None, expected, str(exc) if isinstance(exc, ValueError) else 'expresie invalidă sau peste limite')


@dataclass(frozen=True)
class RequestProfile:
    route: str
    criteria: tuple[str, ...] = ()
    # Extra review only for complex text requests; never increases tool permissions.
    recheck_revision: bool = False
    criteria_truncated: bool = False


def profile_request(request: str, *, images=False, reasoning='medium') -> RequestProfile:
    text = str(request or '').strip()
    if not images and text.casefold().rstrip('!.?').strip() in _GREETINGS:
        return RequestProfile('simple')
    raw = tuple(m.group(1).strip() for line in text.splitlines() if (m := _LIST_ITEM.match(line)))
    truncated = len(raw) > 12 or any(len(c) > 300 for c in raw)
    criteria = tuple(c[:300] for c in raw[:12])
    complex_request = len(criteria) >= 2 or len(text) >= 700
    return RequestProfile('vision' if images else ('structured' if complex_request else 'conversation'), criteria,
                          complex_request and str(reasoning).lower() == 'high', truncated)


def structured_instruction(profile: RequestProfile) -> str:
    if profile.route != 'structured':
        return ''
    return (' Pentru cereri cu mai multe condiții: organizează răspunsul după obiective, '
            'verifică fiecare condiție explicită, precizează ipotezele și ce rămâne neconfirmat. '
            'Nu transforma o condiție într-o dovadă. Nu inventa verificări sau acțiuni.')
