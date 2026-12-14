"""Offline tests, all project fixtures are temporary."""
from pathlib import Path
import stat
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from aml import workspace_lookup as lookup


class WorkspaceLookupTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(dir=Path(__file__).parent)
        self.addCleanup(tmp.cleanup)
        self.base = Path(tmp.name)
        self.root = self.base / 'workspace'
        self.root.mkdir()

    def test_explicit_intent(self):
        for command, expected in [
            ('caută fișierul Manual.pdf', 'Manual.pdf'),
            ('TE ROG, CAUTA FISIERUL script', 'script'),
            ('găsește Readme.md', 'Readme.md'),
            ('Găsește „Plan nou.md”', 'Plan nou.md'),
            ('caută fișierul "Notițe locale.txt"', 'Notițe locale.txt')]:
            self.assertEqual(lookup.parse_lookup(command), expected)
        for command in ('nu căuta fișierul test.txt', 'găsește soluția', 'unde este fișierul X?',
                        'cauta fisierul ../test', 'cauta fisierul *.pdf', 'caută fișierul',
                        'cauta fisierul X și rulează', 'găsește "a & b"', 'caută fișierul a\nb'):
            self.assertIsNone(lookup.parse_lookup(command), command)

    def test_relative_paths_only_with_no_content_reads(self):
        (self.root/'doc').mkdir()
        (self.root/'doc'/'Fișa.txt').write_text('private content', encoding='utf8')
        for folder in ('cache', 'node_modules', '.hidden', 'secrets', 'venv'):
            (self.root/folder).mkdir()
            (self.root/folder/'Fișa.md').touch()
        (self.root/'Fișa.sqlite').touch()
        (self.root/'Fișa.password.txt').touch()
        with patch.object(Path, 'open', side_effect=AssertionError('content read')):
            result = lookup.lookup_files(self.root, 'FIȘA')
        self.assertEqual(result.splitlines()[1:], ['doc/Fișa.txt'])
        self.assertNotIn(str(self.root), result)
        self.assertNotIn('private content', result)

    def test_reparse_and_hidden_directories_are_not_entered(self):
        original = Path.lstat
        for name in ('linked', 'hidden'):
            (self.root/name).mkdir()
            (self.root/name/'report.txt').touch()

        def metadata(path):
            if path.name in ('linked', 'hidden'):
                return SimpleNamespace(st_mode=stat.S_IFDIR, st_file_attributes=(
                    stat.FILE_ATTRIBUTE_REPARSE_POINT if path.name == 'linked' else stat.FILE_ATTRIBUTE_HIDDEN))
            return original(path)

        with patch.object(Path, 'lstat', metadata):
            result = lookup.lookup_files(self.root, 'report')
        self.assertIn('0 potriviri', result)
        self.assertIn('2 elemente excluse', result)

    def test_missing_scope_or_invalid_query_does_not_scan(self):
        with patch.object(lookup.os, 'scandir', side_effect=AssertionError('unexpected traversal')):
            for workspace in ('', None, '.', self.root.parent/'missing', self.root.anchor, self.root/'..'):
                self.assertIn('Workspace indisponibil', lookup.lookup_files(workspace, 'x'))
            with patch.object(Path, 'home', return_value=self.root):
                self.assertIn('Workspace indisponibil', lookup.lookup_files(self.root, 'x'))
            for name in ('', 'a;b', 'abc/xyz', '..', 'c:\\test', 'x'*121):
                self.assertIn('fără cale', lookup.lookup_files(self.root, name))

    def test_entry_result_and_time_limits(self):
        for i in range(20):
            (self.root/f'notes{i}.md').touch()
        result = lookup.lookup_files(self.root, 'notes')
        self.assertIn('parțiale', result)
        self.assertEqual(len(result.splitlines()), lookup._MAX_RESULTS+1)
        with patch.object(lookup, '_MAX_ENTRIES', 3):
            self.assertIn('3 elemente examinate', lookup.lookup_files(self.root, 'notes'))
        with patch.object(lookup.time, 'monotonic', side_effect=[10, 12]):
            self.assertIn('parțiale', lookup.lookup_files(self.root, 'notes'))
