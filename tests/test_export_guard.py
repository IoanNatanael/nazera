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

    def test_diagnostics_and_opaque_exports(self):
        marker='fixture-only-credential'
        with patch.object(g,'known_secrets',return_value={marker}):
            self.assertNotIn(marker,g.diagnostic('error '+marker))
            self.assertFalse(g.downloadable('report.xlsx',b'opaque'))
            self.assertFalse(g.downloadable(marker+'.txt',b'ordinary'))
            self.assertTrue(g.downloadable('report.txt',b'ordinary'))
            self.assertFalse(g.permitted(marker.encode('utf-16-le')))

    def test_cli_and_programmatic_export_share_guard(self):
        import intelligence_lab as il
        marker='fixture-only-credential'
        with patch.object(g,'known_secrets',return_value={marker}),patch.object(il,'_export_impl',return_value='result '+marker):
            with self.assertRaises(PermissionError):il.export('json')
