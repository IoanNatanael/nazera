"""Offline provenance guard tests; no Ollama, controller, GitHub or external tools."""
import hashlib
import unittest

from nexus_mission_provenance import mission_requirement_source, mission_requirement_digest

ORIGINAL = 'Explain feedback control without files.'
SUFFIX = '\n\n[NEXUS GITHUB DELIVERY RULE]: If needed create a ZIP archive and SHA-256.'
AML = '\n\n[MANDAT NEXUS-AML | Profil: generic | Sandbox autorizat: workspace-write]'


class CanonicalProvenanceTests(unittest.TestCase):
    def test_inert_decorated(self):
        self.assertEqual(mission_requirement_source(ORIGINAL + SUFFIX + AML, ORIGINAL), ORIGINAL)

    def test_direct_canonical(self):
        self.assertEqual(mission_requirement_source(ORIGINAL), ORIGINAL)

    def test_genuine_archive(self):
        original = 'Inspect ZIP archive sample.zip.'
        self.assertEqual(mission_requirement_source(original + SUFFIX + AML, original), original)

    def test_missing_original_fails_closed(self):
        with self.assertRaisesRegex(ValueError, 'PROVENANCE_MISSING'):
            mission_requirement_source(ORIGINAL + SUFFIX)

    def test_mismatch_refused(self):
        with self.assertRaisesRegex(ValueError, 'PROVENANCE_MISMATCH'):
            mission_requirement_source(ORIGINAL + SUFFIX, 'Unrelated')

    def test_noninternal_suffix_refused(self):
        with self.assertRaisesRegex(ValueError, 'PROVENANCE_MISMATCH'):
            mission_requirement_source(ORIGINAL + '\nUse ZIP archives.', ORIGINAL)

    def test_unknown_checkpoint_origin_refused(self):
        with self.assertRaisesRegex(ValueError, 'PROVENANCE_MISSING'):
            mission_requirement_source(ORIGINAL + '\n[CHECKPOINT_RESUME id=xxx prev_model=ornith]')

    def test_digest_stable(self):
        self.assertEqual(mission_requirement_digest(ORIGINAL),
                         hashlib.sha256(ORIGINAL.encode()).hexdigest())

    def test_trailing_whitespace_canonical(self):
        source = ORIGINAL + '\n  '
        shown = source + SUFFIX + AML
        self.assertEqual(mission_requirement_source(shown, source), ORIGINAL)


if __name__ == '__main__':
    unittest.main()
