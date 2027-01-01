"""Actual POSIX refusal and pure challenge state only; no simulated native success."""
import hashlib
import os
import unittest
from unittest.mock import patch

from tools.restricted_demo import retained_owner_v2 as native, launch_receipt_v2 as receipt


class RetainedOwnerTests(unittest.TestCase):
    def test_public_off_and_hold_no_native_or_caller_claim(self):
        for enabled,status in ((False,"OFF"),(True,"HOLD_NATIVE_RETAINED_OWNER_ISSUER_UNAVAILABLE")):
            r=native.retained_owner_admission(enabled=enabled)
            self.assertEqual(r.status,status)
            self.assertFalse(r.native_evidence_measured or r.launch_authorized
                             or r.operational_authority or r.listener_created or r.cleanup_qualified)
        with self.assertRaises(TypeError):native.retained_owner_admission(enabled=True,source=True)

    @unittest.skipUnless(os.name=="posix","actual non-Windows refusal")
    def test_actual_nonwindows_refuses_before_import_or_path_selection(self):
        with patch.object(native,"_need",wraps=native._need) as check:
            with self.assertRaisesRegex(native._Hold,"^HOLD_NATIVE_WINDOWS_REQUIRED$"):
                with native._native_retention(None,None,None,None,None):self.fail("native")
            check.assert_called_once_with(False,"HOLD_NATIVE_WINDOWS_REQUIRED")

    def test_native_branch_not_wired_even_if_platform_predicate_true(self):
        # Only a denied-path test; never simulate native evidence or handles.
        with patch.object(native,"_windows",return_value=True):
            with self.assertRaisesRegex(native._Hold,"^HOLD_NATIVE_RETAINED_OWNER_ISSUER_UNAVAILABLE$"):
                with native._native_retention(None,None,None,None,None):self.fail("native")
            with self.assertRaises(native._Hold):native._PrivateRetainedOwner(None,None,None,None,None,None)

    def test_challenge_exact_launch_action_consumed_once_digest_only(self):
        with patch.object(native.secrets,"token_hex",return_value="a"*32):
            c=native._LaunchChallenge(100)
        self.assertEqual(c.prompt(),"START OFFLINE "+"a"*32)
        result=c.consume_line(c.prompt()+"\n",101)
        self.assertEqual((result.digest,result.consent_ns,result.expires_ns),
                         (hashlib.sha256(b"a"*32).hexdigest(),101,100+receipt.MAX_LIFETIME_NS))
        self.assertIsNone(c._text)
        with self.assertRaisesRegex(native._Hold,"^HOLD_CHALLENGE_SPENT$"):c.prompt()
        with self.assertRaisesRegex(native._Hold,"^HOLD_CHALLENGE_SPENT$"):c.consume_line("START OFFLINE "+"a"*32+"\n",102)

    def test_acquisition_wrong_challenge_expiry_and_clock_inversion_spend(self):
        for line,now in (("CONFIRM OFFLINE "+"a"*32+"\n",101),
                         ("START OFFLINE "+"b"*32+"\n",101),
                         ("START OFFLINE "+"a"*32+"\n",100+receipt.MAX_LIFETIME_NS),
                         ("START OFFLINE "+"a"*32+"\n",99)):
            with patch.object(native.secrets,"token_hex",return_value="a"*32):
                c=native._LaunchChallenge(100)
            with self.assertRaisesRegex(native._Hold,"^HOLD_LAUNCH_CHALLENGE$"):c.consume_line(line,now)
            self.assertIsNone(c._text)
            with self.assertRaisesRegex(native._Hold,"^HOLD_CHALLENGE_SPENT$"):c.consume_line("START OFFLINE "+"a"*32+"\n",101)
