"""Offline port failures. No application import, listener or operator terminal."""
import threading
import unittest
from unittest.mock import Mock, patch

from windows_pair_console import definitions


class ConsoleTests(unittest.TestCase):
    def setUp(self):
        self.issue = Mock(return_value="dummy")
        self.ns = definitions(self.issue)
        self.port = Mock()
        self.port.interactive.return_value = True
        self.ns["_ConsolePort"] = Mock(return_value=self.port)
        self.done = threading.Event()
        self.addCleanup(self.done.set)

    def start(self):
        return self.ns["start_pair_console"](None, None, self.done)

    def test_bad_first_poll(self):
        for result in (b"", b"bad", OSError("private")):
            with self.subTest(kind=type(result)):
                self.port.read.side_effect = [result]
                self.assertFalse(self.start())
        self.issue.assert_not_called()
        self.port.prompt.assert_not_called()

    def test_failed_prompt(self):
        self.port.read.return_value = None
        self.port.prompt.side_effect = OSError("private")
        self.assertFalse(self.start())
        self.issue.assert_not_called()

    def test_blocked_poll_cannot_issue_after_timeout(self):
        gate = threading.Event()
        exited = threading.Event()
        self.port.read.side_effect = lambda: gate.wait(5) and b"p"
        self.port.write.side_effect = lambda _: exited.set()
        try:
            self.assertFalse(self.start())
        finally:
            gate.set()
        self.assertTrue(exited.wait(1))
        self.port.prompt.assert_not_called()
        self.port.read.assert_called_once()
        self.issue.assert_not_called()

    def test_invalid_line_and_reader_loss(self):
        wire = b"private" * 1000 + b"pair\npair\n"
        self.port.read.side_effect = [bytes([x]) for x in wire] + [OSError("private")]
        # Single participant to exercise the managed failure path synchronously.
        self.ns["_console_pair_reader"](self.port, self.done, threading.Barrier(1))
        self.issue.assert_called_once()
        self.port.publish.assert_called_once_with("dummy")
        self.assertEqual(self.port.prompt.call_count, 2)
        feedback = [call.args[0] for call in self.port.write.call_args_list]
        self.assertEqual(len(feedback), 2)
        self.assertTrue(feedback[-1].startswith(b"HOLD"))
        self.assertNotIn(b"private", b"".join(feedback))

    def test_failed_publication_and_warning(self):
        self.ns["_pair_pending"] = ("dummy",)
        self.port.read.side_effect = [b"p", b"a", b"i", b"r", b"\n"]
        self.port.publish.side_effect = self.port.write.side_effect = OSError("private")
        with patch("os.write") as fallback:
            self.ns["_console_pair_reader"](self.port, self.done, threading.Barrier(1))
        self.assertIsNone(self.ns["_pair_pending"])
        fallback.assert_called_once_with(2, b"HOLD: pairing console unavailable. Ctrl+C to stop.\n")
        self.issue.assert_called_once()
