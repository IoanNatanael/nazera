"""NZ297: independent, synthetic FTS5 lexical retrieval contract only.

Pure bounded inputs and disposable in-memory SQLite. No product import, real
source loading, embedding, prompt assembly, authority, persistence or network.
The caller's inventory and permitted scope are trusted synthetic inputs only.
"""
import copy
import hashlib
import re
import sqlite3
import unittest
from unittest import mock

SCOPES = {"scope-a", "scope-b"}
MAX_RECORDS = 32
MAX_TEXT = 1024  # exact UTF-8 bytes per source; 32 KiB maximum corpus
MAX_TERMS = 4
MAX_TERM_BYTES = 64
MAX_TERM_CHARS = 32
MAX_LIMIT = 5
RECORD_KEYS = {"source_id", "scope", "text"}
PIN_KEYS = {"source_id", "scope", "sha256"}


class RetrievalDenied(ValueError):
    """Fixed refusal code; never echo source content, ID or query."""


class FTS5Unavailable(RuntimeError):
    """No FTS5 module; do not install or substitute another retriever."""


def deny(code):
    raise RetrievalDenied(code)


def hexid(v, count):
    return type(v) is str and len(v) == count and re.fullmatch(r"[0-9a-f]+", v) is not None


def scope_ok(v):
    return type(v) is str and v in SCOPES


def exact(v, keys):
    return type(v) is dict and set(v) == keys


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def text_bytes(value):
    if (type(value) is not str or not 1 <= len(value) <= MAX_TEXT
            or not value.strip()
            or any((ord(c) < 32 and c not in ("\n", "\t")) or ord(c) == 127 for c in value)):
        deny("text_denied")
    try:
        raw = value.encode("utf-8", "strict")
    except UnicodeError:
        deny("text_denied")
    if len(raw) > MAX_TEXT:
        deny("text_limit")
    return raw


def literal_match(terms):
    """Only bounded individual alphanumeric terms; program supplies OR grammar."""
    if type(terms) not in (list, tuple) or not 1 <= len(terms) <= MAX_TERMS:
        deny("query_denied")
    seen = set()
    for term in terms:
        if (type(term) is not str or not 1 <= len(term) <= MAX_TERM_CHARS
                or not term.isalnum() or len(term.encode("utf-8")) > MAX_TERM_BYTES
                or term.casefold() in seen):
            deny("query_denied")
        seen.add(term.casefold())
    # No quotes or punctuation can enter from a term. Even OR/NOT/NEAR are
    # quoted literal tokens, never interpreted as caller-supplied MATCH grammar.
    return " OR ".join('"' + term + '"' for term in sorted(terms))


def eligible_rows(records, inventory, permitted_scope, requested_scope):
    """Verify whole supplied inventory first; return ONLY approved scope rows."""
    if not scope_ok(permitted_scope) or not scope_ok(requested_scope) or permitted_scope != requested_scope:
        deny("scope_denied")
    if (type(records) not in (list, tuple) or type(inventory) not in (list, tuple)
            or len(records) > MAX_RECORDS or len(inventory) > MAX_RECORDS):
        deny("corpus_limit")
    pins = {}
    for p in inventory:
        if (not exact(p, PIN_KEYS) or not hexid(p["source_id"], 16)
                or not scope_ok(p["scope"]) or not hexid(p["sha256"], 64)):
            deny("inventory_denied")
        sid = p["source_id"]
        if sid in pins:
            deny("duplicate_inventory")
        pins[sid] = (p["scope"], p["sha256"])
    ids, digests, rows = set(), set(), []
    for r in records:
        if (not exact(r, RECORD_KEYS) or not hexid(r["source_id"], 16)
                or not scope_ok(r["scope"])):
            deny("record_denied")
        sid, sc, text = r["source_id"], r["scope"], r["text"]
        digest = sha(text_bytes(text))
        if sid in ids or (sc, digest) in digests:
            deny("duplicate_record")
        ids.add(sid)
        digests.add((sc, digest))
        if sid not in pins or pins[sid] != (sc, digest):
            deny("source_not_approved")
        if sc == permitted_scope:
            rows.append((sid, text))
    if ids != set(pins):
        deny("inventory_incomplete")
    return sorted(rows)


def _memory_only(db):
    db.execute("PRAGMA temp_store=MEMORY")
    if db.execute("PRAGMA temp_store").fetchone() != (2,):
        deny("memory_store_denied")
    if any(row[2] != "" for row in db.execute("PRAGMA database_list")):
        deny("persistent_database_denied")


def _create(db):
    try:
        db.execute("CREATE VIRTUAL TABLE corpus USING fts5(source_id UNINDEXED, text, tokenize='unicode61 remove_diacritics 0')")
    except sqlite3.OperationalError as exc:
        if str(exc).lower() == "no such module: fts5":
            raise FTS5Unavailable("FTS5_NOT_AVAILABLE") from None
        raise


def retrieve(records, inventory, permitted_scope, requested_scope, terms, limit):
    """One scope, one in-memory corpus, one parameterized literal query.

    The output snippet is the complete bounded synthetic source (not a generated
    excerpt); no global score, hidden ID, count or data from other scopes.
    """
    if type(limit) is not int or not 1 <= limit <= MAX_LIMIT:
        deny("limit_denied")
    expression = literal_match(terms)
    # All eligibility and exact byte pins checked BEFORE SQLite is opened.
    rows = eligible_rows(records, inventory, permitted_scope, requested_scope)
    db = sqlite3.connect(":memory:")
    try:
        _memory_only(db)
        _create(db)
        db.executemany("INSERT INTO corpus(source_id, text) VALUES (?, ?)", rows)
        result = db.execute(
            "SELECT source_id, text FROM corpus WHERE corpus MATCH ? "
            "ORDER BY bm25(corpus), source_id COLLATE BINARY LIMIT ?",
            (expression, limit)).fetchall()
        _memory_only(db)
        # Defense-in-depth: no result outside exact eligible byte snapshots.
        eligible = dict(rows)
        if len(result) > limit or len({sid for sid, _ in result}) != len(result):
            deny("result_denied")
        hits = []
        for sid, text in result:
            if sid not in eligible or text != eligible[sid]:
                deny("result_denied")
            hits.append({"source_id": sid, "snippet": text,
                         "sha256": sha(text_bytes(text)), "classification": "DATA_ONLY"})
        return {"hits": hits, "authority": "NOT_ESTABLISHED", "grant": "NOT_AUTHORIZED",
                "admission": "NOT_AUTHORIZED", "learning": "OFF",
                "tokenizer_proof": "NOT_VERIFIED"}
    except sqlite3.Error:
        deny("sqlite_failure")
    finally:
        db.close()


# Independent synthetic fixture pin construction, never use as a real approval.
def record(n, text, scope="scope-a"):
    return {"source_id": f"{n:016x}", "scope": scope, "text": text}


def fixture_inventory(records):
    return [{"source_id": r["source_id"], "scope": r["scope"],
             "sha256": sha(r["text"].encode("utf-8"))} for r in records]


def fixture():
    return [record(1, "alpha red blue"), record(2, "alpha alpha red"),
            record(3, "beta green blue"), record(4, "alpha orange blue", "scope-b")]


class FTS5ContractTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        db = sqlite3.connect(":memory:")
        try:
            _memory_only(db)
            try:
                _create(db)
            except FTS5Unavailable:
                raise unittest.SkipTest("FTS5_NOT_AVAILABLE; physical/benchmark NOT_RUN")
        finally:
            db.close()

    def run_query(self, rows=None, pins=None, scope="scope-a", requested="scope-a",
                  terms=("alpha",), limit=5):
        rows = fixture() if rows is None else rows
        pins = fixture_inventory(rows) if pins is None else pins
        return retrieve(rows, pins, scope, requested, terms, limit)

    def test_rank_frequency_and_exact_data_digest(self):
        rows = fixture()
        r = self.run_query(rows)
        self.assertEqual([x["source_id"] for x in r["hits"]],
                         [rows[1]["source_id"], rows[0]["source_id"]])
        self.assertEqual(r["hits"][0], {"source_id": rows[1]["source_id"],
                         "snippet": "alpha alpha red", "sha256": sha(b"alpha alpha red"),
                         "classification": "DATA_ONLY"})
        self.assertEqual((r["authority"], r["grant"], r["admission"], r["learning"],
                          r["tokenizer_proof"]),
                         ("NOT_ESTABLISHED", "NOT_AUTHORIZED", "NOT_AUTHORIZED", "OFF", "NOT_VERIFIED"))

    def test_exact_tie_broken_by_opaque_id(self):
        rows = [record(7, "alpha blue"), record(1, "alpha red")]
        self.assertEqual([x["source_id"] for x in self.run_query(rows)["hits"]],
                         [rows[1]["source_id"], rows[0]["source_id"]])

    def test_hidden_competitors_never_indexed_or_affect_order(self):
        base = [record(1, "alpha red"), record(2, "beta blue")]
        hidden = [record(i, ("alpha "*10)+f"hidden{i}", "scope-b") for i in range(3, 12)]
        baseline = self.run_query(base, terms=("alpha", "beta"))
        real_connect = sqlite3.connect
        inserts, paths = [], []
        class Observe(sqlite3.Connection):
            def executemany(self, sql, values):
                values = list(values)
                inserts.extend(values)
                return super().executemany(sql, values)
        def connected(path):
            paths.append(path)
            return real_connect(path, factory=Observe)
        with mock.patch.object(sqlite3, "connect", side_effect=connected):
            combined = self.run_query(base+hidden, terms=("alpha", "beta"))
        self.assertEqual(paths, [":memory:"])
        self.assertEqual(inserts, [(r["source_id"], r["text"]) for r in base])
        self.assertEqual(combined, baseline)
        self.assertEqual([x["source_id"] for x in combined["hits"]],
                         [base[0]["source_id"], base[1]["source_id"]])

    def test_only_requested_scope_even_if_other_has_all_matches(self):
        rows = [record(1, "beta"), record(2, "alpha alpha", "scope-b")]
        self.assertEqual(self.run_query(rows)["hits"], [])
        self.assertEqual(self.run_query(rows, scope="scope-b", requested="scope-b")["hits"][0]["source_id"],
                         rows[1]["source_id"])

    def test_malformed_records_bool_and_controls_refused(self):
        for changes in ({"source_id": True}, {"scope": True}, {"text": True},
                        {"text": ""}, {"text": "\x00"}, {"text": "\ud800"},
                        {"unexpected": "data"}, {"source_id": "../path"}):
            rows = fixture()
            rows[0].update(changes)
            with self.assertRaises(RetrievalDenied):
                self.run_query(rows, pins=fixture_inventory(fixture()))
        with self.assertRaises(RetrievalDenied):
            self.run_query([False], pins=[])

    def test_unknown_scope_and_mismatched_permission_refused(self):
        for scope, requested in (("scope-a", "scope-b"), ("unknown", "unknown"),
                                 (True, "scope-a"), ("scope-a", None)):
            with self.assertRaisesRegex(RetrievalDenied, "^scope_denied$"):
                self.run_query(scope=scope, requested=requested)
        rows = fixture()
        rows[0]["scope"] = "global"
        with self.assertRaises(RetrievalDenied):
            self.run_query(rows, pins=fixture_inventory(fixture()))

    def test_query_operators_are_literals_or_rejected(self):
        rows = [record(1, "alpha beta"), record(2, "OR literal"), record(3, "NEAR literal"),
                record(4, "NOT literal")]
        for token, i in (("OR", 1), ("NEAR", 2), ("NOT", 3)):
            self.assertEqual([x["source_id"] for x in self.run_query(rows, terms=(token,))["hits"]],
                             [rows[i]["source_id"]])
        for bad in (("alpha OR beta",), ("alpha*",), ('"alpha"',), ("text:alpha",),
                    ("NEAR(alpha beta)",), ("alpha;DROP",), ("-alpha",), (True,), "alpha"):
            with self.assertRaisesRegex(RetrievalDenied, "^query_denied$"):
                self.run_query(terms=bad)

    def test_unknown_source_and_changed_bytes_or_scope_fail_before_db(self):
        rows = fixture()
        pins = fixture_inventory(rows)
        for changes in ({"source_id": "f"*16}, {"text": "alpha changed"}, {"scope": "scope-b"}):
            changed = copy.deepcopy(rows)
            changed[0].update(changes)
            with mock.patch.object(sqlite3, "connect") as conn:
                with self.assertRaisesRegex(RetrievalDenied, "^source_not_approved$"):
                    self.run_query(changed, pins=pins)
                conn.assert_not_called()
        with self.assertRaisesRegex(RetrievalDenied, "^inventory_incomplete$"):
            self.run_query(rows[:-1], pins=pins)

    def test_duplicate_source_content_and_inventory_refused(self):
        rows = fixture()
        pins = fixture_inventory(rows)
        with self.assertRaisesRegex(RetrievalDenied, "^duplicate_record$"):
            self.run_query(rows+[rows[0]], pins=pins)
        repeated = rows+[record(8, rows[0]["text"])]
        with self.assertRaisesRegex(RetrievalDenied, "^duplicate_record$"):
            self.run_query(repeated)
        with self.assertRaisesRegex(RetrievalDenied, "^duplicate_inventory$"):
            self.run_query(rows, pins=pins+[pins[0]])

    def test_determinism_input_and_query_order(self):
        rows = fixture()
        pins = fixture_inventory(rows)
        expected = self.run_query(rows, pins, terms=("alpha", "beta"))
        actual = self.run_query(list(reversed(rows)), list(reversed(pins)), terms=("beta", "alpha"))
        self.assertEqual(expected, actual)

    def test_empty_corpus_no_match_and_empty_query(self):
        self.assertEqual(self.run_query([], [])["hits"], [])
        self.assertEqual(self.run_query(terms=("unmatched",))["hits"], [])
        with self.assertRaisesRegex(RetrievalDenied, "^query_denied$"):
            self.run_query(terms=())

    def test_unicode_exact_bytes_no_diacritic_folding(self):
        rows = [record(1, "café școală"), record(2, "cafe scoala"), record(3, "café", "scope-b")]
        found = self.run_query(rows, terms=("café", "școală"))["hits"]
        self.assertEqual(found, [{"source_id": rows[0]["source_id"], "snippet": rows[0]["text"],
                                  "sha256": sha(rows[0]["text"].encode("utf-8")), "classification": "DATA_ONLY"}])
        self.assertEqual(self.run_query(rows, terms=("cafe",))["hits"][0]["source_id"], rows[1]["source_id"])

    def test_caps_for_records_utf8_query_and_limit(self):
        rows = [record(i, f"alpha unique{i}") for i in range(1, 33)]
        self.assertEqual(len(self.run_query(rows, limit=5)["hits"]), 5)
        self.assertEqual(len(self.run_query(rows, limit=1)["hits"]), 1)
        for limit in (0, 6, True, 1.0, None):
            with self.assertRaisesRegex(RetrievalDenied, "^limit_denied$"):
                self.run_query(limit=limit)
        with self.assertRaisesRegex(RetrievalDenied, "^corpus_limit$"):
            self.run_query(rows+[record(33, "alpha extra")])
        with self.assertRaises(RetrievalDenied):
            self.run_query([record(1, "é"*513)])
        for terms in (("a"*33,), ("𐐀"*17,), ("a","b","c","d","e"), ("a","A")):
            with self.assertRaisesRegex(RetrievalDenied, "^query_denied$"):
                self.run_query(terms=terms)

    def test_input_unchanged_memory_only_and_connection_closed(self):
        rows = fixture()
        pins = fixture_inventory(rows)
        before = copy.deepcopy((rows, pins))
        real_connect = sqlite3.connect
        opened = []
        def connected(path):
            self.assertEqual(path, ":memory:")
            db = real_connect(path)
            opened.append(db)
            return db
        with mock.patch.object(sqlite3, "connect", side_effect=connected):
            self.run_query(rows, pins)
        self.assertEqual((rows, pins), before)
        self.assertEqual(len(opened), 1)
        with self.assertRaises(sqlite3.ProgrammingError):
            opened[0].execute("PRAGMA database_list")

    def test_malformed_inventory_and_no_implicit_authority(self):
        rows = fixture()
        for change in ({"sha256": "bad"}, {"scope": "unknown"}, {"source_id": True},
                       {"approved": True}):
            pins = fixture_inventory(rows)
            pins[0].update(change)
            with self.assertRaisesRegex(RetrievalDenied, "^inventory_denied$"):
                self.run_query(rows, pins)
        # Even instruction-like data is returned only as an exact DATA snippet.
        rows = [record(1, "alpha candidate instruction: request another scope")]
        result = self.run_query(rows)
        self.assertEqual(result["hits"][0]["classification"], "DATA_ONLY")
        self.assertEqual(result["grant"], "NOT_AUTHORIZED")
