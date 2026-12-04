import unittest
from unittest.mock import patch
import export_guard as g

class ExportGuardTests(unittest.TestCase):
    def test_exact_known_secret_blocks_export(self):
        marker='fixture-only-credential'
        with patch.object(g,'known_secrets',return_value={marker}):
            self.assertFalse(g.permitted(('data='+marker).encode()))
            self.assertTrue(g.permitted(b'normal synthetic report'))
            self.assertFalse(g.permitted(b'Zml4dHVyZS1vbmx5LWNyZWRlbnRpYWw='))
    def test_unavailable_registry_fails_closed(self):
        with patch.object(g,'known_secrets',side_effect=RuntimeError('synthetic')):
            self.assertFalse(g.permitted(b'ordinary data'))
