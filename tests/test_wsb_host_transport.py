"""Synthetic gateway and independent verifier only. No CLI/OS effects."""
from dataclasses import replace
import json
import unittest
from xml.etree import ElementTree

from tools.wsb_host_controller import (
    Budget, CommandEvidence, Controller, Fence, ListEvidence, Operation, Phase,
    Record, RestrictedConfig,
)
from tools.wsb_host_transport import (
    CliRequest, DispatchPermit, ExecutableIdentity, GatewayAttestation, GatewayReceipt,
    MAX_IDS, MAX_STDERR, MAX_STDOUT, RESTRICTED_XML, TransportRefused, WsbCliTransport,
)

ID = "12345678-1234-4234-8234-1234567890ab"
OTHER = "12345678-1234-4234-8234-1234567890ac"
TOKEN = "12345678-1234-4234-8234-1234567890ad"
GATEWAY = "12345678-1234-4234-8234-1234567890ae"
FENCE = Fence(ID, TOKEN)
CONFIG = RestrictedConfig()
IMAGE = ExecutableIdentity("Synthetic_WSB_package", "0.8.114.0", "a"*64, 42, "b"*32)
CUTOFFS = {Operation.START: 170, Operation.STOP: 190, Operation.LIST: 200}
ORDER = [Operation.START, Operation.STOP, Operation.LIST]
XML = ("<Configuration><vGPU>Disable</vGPU><Networking>Disable</Networking>"
       "<ClipboardRedirection>Disable</ClipboardRedirection><AudioInput>Disable</AudioInput>"
       "<VideoInput>Disable</VideoInput><PrinterRedirection>Disable</PrinterRedirection>"
       "<ProtectedClient>Enable</ProtectedClient></Configuration>")


def encoded(value):
    return json.dumps(value, separators=(",", ":")).encode("utf-8")


class Clock:
    def __init__(self):
        self.ms = 100

    def __call__(self):
        return self.ms


class FakeGateway:
    """Atomic synthetic effect transition; recording a tuple is its only effect."""
    def __init__(self, clock):
        self.clock = clock
        self.effects, self.attempts, self.attestations = [], [], []
        self.live = FENCE
        self.image = IMAGE
        self.permit = None
        self.last_receipt = None
        self.attestation_mutation = lambda att: att
        self.receipt_mutation = lambda receipt: receipt
        self.before_effect = lambda: None
        self.delay = 1
        self.outputs = {
            Operation.START: encoded({"Id": ID}),
            Operation.STOP: b"",
            Operation.LIST: encoded({"WindowsSandboxEnvironments": []}),
        }

    def attest(self, request):
        self.attestations.append(request)
        return self.attestation_mutation(GatewayAttestation(
            request, GATEWAY, self.image, 300, True, True, b"synthetic-attestation"))

    def dispatch(self, request, permit):
        self.attempts.append(request)
        self.before_effect()
        expected_args = {
            Operation.START: ("start", "--id", ID, "--config", XML, "--raw"),
            Operation.STOP: ("stop", "--id", ID, "--raw"),
            Operation.LIST: ("list", "--raw"),
        }
        # The fake models one atomic transition at the effect boundary:
        # exact live permit/image/binding/cutoff and slot, then consume+record.
        if (permit is not self.permit or permit.attestation.request != request
                or self.live != request.fence or request.instance_id != ID
                or self.image != IMAGE or request.executable != self.image
                or len(self.effects) >= len(ORDER)
                or request.operation is not ORDER[len(self.effects)]
                or request.args != expected_args[request.operation]
                or request.deadline_ms != CUTOFFS[request.operation]
                or self.clock.ms >= request.deadline_ms
                or request.stdout_limit != MAX_STDOUT or request.stderr_limit != MAX_STDERR):
            raise PermissionError("synthetic effect boundary denied")
        self.permit = None
        started = self.clock.ms
        self.effects.append(request)
        self.clock.ms += self.delay
        raw = self.outputs[request.operation]
        # Capture bounds are modeled before return, not just adapter checks.
        complete = len(raw) <= request.stdout_limit
        receipt = GatewayReceipt(request, permit, GATEWAY, self.image, started,
            self.clock.ms, 0, raw[:request.stdout_limit], b"", complete, True,
            False, True, b"synthetic-receipt")
        self.last_receipt = self.receipt_mutation(receipt)
        return self.last_receipt


class FakeVerifier:
    """Injected trusted synthetic verifier, not physical authentication."""
    def __init__(self, clock, gateway):
        self.clock, self.gateway = clock, gateway
        self.authorized = True
        self.receipt_valid = True
        self.permit_mutation = lambda permit: permit
        self.before_authorize = lambda: None
        self.before_verify = lambda: None

    def authorize(self, gateway, request, attestation):
        self.before_authorize()
        if (not self.authorized or gateway is not self.gateway
                or attestation.proof != b"synthetic-attestation"
                or attestation.request != request or attestation.gateway_id != GATEWAY
                or attestation.executable != IMAGE):
            return None
        permit = DispatchPermit(attestation, b"synthetic-permit")
        gateway.permit = permit
        return self.permit_mutation(permit)

    def verify_receipt(self, gateway, request, permit, receipt):
        self.before_verify()
        return (self.receipt_valid and gateway is self.gateway
                and receipt is gateway.last_receipt and receipt.proof == b"synthetic-receipt"
                and receipt.request == request and receipt.permit is permit)


class AdapterTests(unittest.TestCase):
    def setUp(self):
        self.reset()

    def reset(self):
        self.clock = Clock()
        self.gateway = FakeGateway(self.clock)
        self.verifier = FakeVerifier(self.clock, self.gateway)
        self.adapter = WsbCliTransport(self.clock, IMAGE, self.gateway, self.verifier)

    def start(self):
        return self.adapter.start(ID, FENCE, CONFIG, 170)

    def stop(self):
        return self.adapter.stop(ID, FENCE, 190)

    def listing(self):
        return self.adapter.list(ID, FENCE, 200)

    def assert_latched(self):
        self.assertTrue(self.adapter.held)
        count = len(self.gateway.attempts)
        for action in (self.start, self.stop, self.listing):
            with self.assertRaises(TransportRefused):
                action()
        self.assertEqual(len(self.gateway.attempts), count)

    def test_exact_start_stop_list_arguments_and_no_observation(self):
        self.assertEqual(self.start(), CommandEvidence(Operation.START, ID, 101, True))
        self.assertEqual(self.stop(), CommandEvidence(Operation.STOP, ID, 102, True))
        result = self.listing()
        self.assertEqual(result, ListEvidence(CommandEvidence(Operation.LIST, ID, 103, True), None))
        self.assertEqual([x.args for x in self.gateway.effects],
                         [("start", "--id", ID, "--config", XML, "--raw"),
                          ("stop", "--id", ID, "--raw"), ("list", "--raw")])
        self.assertEqual([x.deadline_ms for x in self.gateway.effects], [170, 190, 200])
        self.assertTrue(all(x.fence == FENCE and x.executable == IMAGE for x in self.gateway.effects))

    def test_fixed_restrictive_xml_no_mapped_logon_or_default(self):
        root = ElementTree.fromstring(RESTRICTED_XML)
        self.assertEqual(root.tag, "Configuration")
        self.assertEqual({e.tag:e.text for e in root}, {
            "vGPU":"Disable", "Networking":"Disable", "ClipboardRedirection":"Disable",
            "AudioInput":"Disable", "VideoInput":"Disable", "PrinterRedirection":"Disable",
            "ProtectedClient":"Enable"})
        self.assertEqual(len(root), 7)
        self.assertEqual(RESTRICTED_XML, XML)

    def test_at01_unsafe_config_and_type_refused_before_attestation(self):
        for config in (replace(CONFIG, networking=True), replace(CONFIG, clipboard=True),
                       replace(CONFIG, vgpu=True), replace(CONFIG, audio_input=True),
                       replace(CONFIG, video_input=True), replace(CONFIG, printer_redirection=True),
                       replace(CONFIG, protected_client=False), replace(CONFIG, logon_command="bad"),
                       replace(CONFIG, mapped_folders=("bad",)), replace(CONFIG, networking=0),
                       None, "<Configuration/>", {}):
            with self.subTest(config=config):
                self.reset()
                with self.assertRaises(TransportRefused):
                    self.adapter.start(ID, FENCE, config, 170)
                self.assertEqual(self.gateway.attempts, [])
                self.assertEqual(self.gateway.attestations, [])

    def test_at01_malformed_id_or_fence_refused(self):
        for ident, fence in ((ID+" --raw", FENCE), (ID.upper(), FENCE),
                             (ID, Fence(OTHER, TOKEN)), (ID, Fence(ID, ID)),
                             (ID, Fence(ID, "bad"))):
            with self.subTest(ident=ident, fence=fence):
                self.reset()
                with self.assertRaises(TransportRefused):
                    self.adapter.start(ident, fence, CONFIG, 170)
                self.assertFalse(self.gateway.attempts)

    def test_at01_attested_args_tampered_zero_dispatch(self):
        self.gateway.attestation_mutation = lambda att: replace(
            att, request=replace(att.request, args=("exec", "--id", ID)))
        with self.assertRaises(TransportRefused):
            self.start()
        self.assertFalse(self.gateway.attempts)
        self.assert_latched()

    def test_at01_inplace_args_tampering_refused_before_dispatch(self):
        def mutate(att):
            object.__setattr__(att.request, "args", ("connect", "--id", ID))
            return att
        self.gateway.attestation_mutation = mutate
        with self.assertRaises(TransportRefused):
            self.start()
        self.assertFalse(self.gateway.attempts)

    def test_no_gateway_or_verifier_zero_dispatch(self):
        for gateway, verifier in ((None, None), (self.gateway, None), (None, self.verifier)):
            with self.subTest(gateway=gateway, verifier=verifier):
                adapter = WsbCliTransport(self.clock, IMAGE, gateway, verifier)
                with self.assertRaises(TransportRefused):
                    adapter.start(ID, FENCE, CONFIG, 170)
        self.assertFalse(self.gateway.attestations)
        self.assertFalse(self.gateway.attempts)

    def test_unqualified_image_or_version(self):
        for image in (replace(IMAGE, version="new"), replace(IMAGE, sha256="bad"),
                      replace(IMAGE, file_id="0"*32), replace(IMAGE, package="wsb.exe --raw")):
            adapter = WsbCliTransport(self.clock, image, self.gateway, self.verifier)
            with self.assertRaises(TransportRefused):
                adapter.start(ID, FENCE, CONFIG, 170)
        self.assertFalse(self.gateway.attempts)

    def test_mismatched_attested_image_zero_dispatch(self):
        self.gateway.image = replace(IMAGE, sha256="f"*64)
        with self.assertRaises(TransportRefused):
            self.start()
        self.assertFalse(self.gateway.attempts)

    def test_unbounded_unfenced_or_expired_attestation_zero_dispatch(self):
        for fields in ({"bounded_io":False}, {"atomic_fence":False}, {"valid_until_ms":169},
                       {"proof":b""}, {"gateway_id":"bad"}):
            with self.subTest(fields=fields):
                self.reset()
                self.gateway.attestation_mutation = lambda att: replace(att, **fields)
                with self.assertRaises(TransportRefused):
                    self.start()
                self.assertFalse(self.gateway.attempts)

    def test_self_asserted_attestation_without_independent_authorization(self):
        self.verifier.authorized = False
        with self.assertRaises(TransportRefused):
            self.start()
        self.assertFalse(self.gateway.attempts)
        self.assert_latched()

    def test_permit_tampering_refused(self):
        self.verifier.permit_mutation = lambda permit: replace(permit, attestation=replace(permit.attestation))
        with self.assertRaises(TransportRefused):
            self.start()
        self.assertFalse(self.gateway.attempts)

    def test_at05_fence_revoked_at_effect_boundary_zero_effect(self):
        self.gateway.before_effect = lambda: setattr(self.gateway, "live", None)
        with self.assertRaises(TransportRefused):
            self.start()
        self.assertEqual(len(self.gateway.attempts), 1)
        self.assertEqual(self.gateway.effects, [])
        self.assert_latched()

    def test_at05_executable_swapped_at_effect_boundary_zero_effect(self):
        self.gateway.before_effect = lambda: setattr(self.gateway, "image", replace(IMAGE, sha256="f"*64))
        with self.assertRaises(TransportRefused):
            self.start()
        self.assertFalse(self.gateway.effects)

    def test_at05_effect_deadline_reached_zero_effect(self):
        self.gateway.before_effect = lambda: setattr(self.clock, "ms", 170)
        with self.assertRaises(TransportRefused):
            self.start()
        self.assertFalse(self.gateway.effects)

    def test_wrong_cutoff_rejected_at_gateway_effect_boundary(self):
        with self.assertRaises(TransportRefused):
            self.adapter.start(ID, FENCE, CONFIG, 171)
        self.assertFalse(self.gateway.effects)

    def test_no_out_of_order_operations_or_replay(self):
        with self.assertRaises(TransportRefused):
            self.stop()
        self.assertFalse(self.gateway.attempts)
        self.reset()
        self.start()
        with self.assertRaises(TransportRefused):
            self.start()
        self.assertEqual(len(self.gateway.effects), 1)
        self.assert_latched()

    def test_binding_cannot_change_midflight(self):
        self.start()
        with self.assertRaises(TransportRefused):
            self.adapter.stop(ID, Fence(ID, GATEWAY), 190)
        self.assertEqual(len(self.gateway.attempts), 1)
        self.assert_latched()

    def test_at02_strict_start_json_schema_and_identity(self):
        for raw in (b"", b'{"Id":', b'{"Id":"x"}', encoded({"Id": OTHER}),
                    encoded({"Id": ID, "State": "Running"}),
                    ('{"Id":"'+ID+'","Id":"'+ID+'"}').encode(),
                    encoded([{"Id":ID}]), b'{"Id":NaN}', b'\xff', b'{}',
                    encoded({"Id":"{"+ID+"}"}), encoded({"Id":ID.replace("-", "")})):
            with self.subTest(raw=raw):
                self.reset()
                self.gateway.outputs[Operation.START] = raw
                with self.assertRaises(TransportRefused):
                    self.start()
                self.assert_latched()

    def test_uuid_response_case_normalized_without_alternative_format(self):
        self.gateway.outputs[Operation.START] = encoded({"Id": ID.upper()})
        self.assertTrue(self.start().accepted)

    def test_at02_list_unknown_truncated_duplicate_or_contradictory_rejected(self):
        row = {"Id": ID}
        for raw in (b'{"WindowsSandboxEnvironments":[', b'[]', b'{}',
                    encoded({"WindowsSandboxEnvironments":None}),
                    encoded({"WindowsSandboxEnvironments":[row,row]}),
                    encoded({"WindowsSandboxEnvironments":[row,{"Id":ID.upper()}]}),
                    encoded({"WindowsSandboxEnvironments":[{"Id":ID,"State":"Stopped"}]}),
                    encoded({"WindowsSandboxEnvironments":[{"Id":ID,"IsRunning":True}]}),
                    encoded({"WindowsSandboxEnvironments":[{"Id":"bad"}]}),
                    encoded({"WindowsSandboxEnvironments":[row], "Error":"unknown"}),
                    b'{"WindowsSandboxEnvironments":[],"WindowsSandboxEnvironments":[]}',
                    encoded({"WindowsSandboxEnvironments":[row]*(MAX_IDS+1)})):
            with self.subTest(raw=raw):
                self.reset()
                self.start()
                self.stop()
                self.gateway.outputs[Operation.LIST] = raw
                with self.assertRaises(TransportRefused):
                    self.listing()
                self.assert_latched()

    def test_at03_absent_or_id_only_list_never_observation(self):
        for rows in ([], [{"Id":OTHER}], [{"Id":ID}], [{"Id":ID},{"Id":OTHER}]):
            with self.subTest(rows=rows):
                self.reset()
                self.start()
                self.assertTrue(self.stop().accepted)
                self.gateway.outputs[Operation.LIST] = encoded({"WindowsSandboxEnvironments":rows})
                self.assertIsNone(self.listing().observation)

    def test_at03_stop_nonempty_output_rejected(self):
        self.start()
        self.gateway.outputs[Operation.STOP] = b"{}"
        with self.assertRaises(TransportRefused):
            self.stop()
        self.assert_latched()

    def test_capture_bound_and_truncation_rejected(self):
        self.gateway.outputs[Operation.START] = b"x"*(MAX_STDOUT+1)
        with self.assertRaises(TransportRefused):
            self.start()
        self.assert_latched()

    def test_at04_timeout_error_incomplete_or_stderr_refused(self):
        for fields in ({"timed_out":True}, {"exit_code":1}, {"exit_code":False},
                       {"stdout_complete":False}, {"stderr_complete":False},
                       {"stderr":b"warning"}, {"stderr":b"x"*(MAX_STDERR+1)},
                       {"slot_consumed_at_effect":False}, {"stdout":b"x"*(MAX_STDOUT+1)}):
            with self.subTest(fields=fields):
                self.reset()
                self.gateway.receipt_mutation = lambda receipt: replace(receipt, **fields)
                with self.assertRaises(TransportRefused):
                    self.start()
                self.assert_latched()

    def test_at04_late_receipt_no_retry(self):
        self.gateway.delay = 70
        with self.assertRaises(TransportRefused):
            self.start()
        self.assertEqual(len(self.gateway.effects), 1)
        self.assert_latched()

    def test_at04_late_attestation_or_authorize_zero_dispatch(self):
        self.verifier.before_authorize = lambda: setattr(self.clock, "ms", 170)
        with self.assertRaises(TransportRefused):
            self.start()
        self.assertFalse(self.gateway.attempts)

    def test_at04_late_verification_latches_after_effect(self):
        self.verifier.before_verify = lambda: setattr(self.clock, "ms", 170)
        with self.assertRaises(TransportRefused):
            self.start()
        self.assertEqual(len(self.gateway.effects), 1)
        self.assert_latched()

    def test_stale_or_future_timestamps_rejected(self):
        for fields in ({"started_ms":99}, {"finished_ms":102}, {"finished_ms":99}):
            self.reset()
            self.gateway.receipt_mutation = lambda receipt: replace(receipt, **fields)
            with self.assertRaises(TransportRefused):
                self.start()
            self.assert_latched()

    def test_receipt_identity_or_request_tampering_refused(self):
        for mutation in (lambda r: replace(r, gateway_id=OTHER),
                         lambda r: replace(r, executable=replace(IMAGE, sha256="f"*64)),
                         lambda r: replace(r, request=replace(r.request, args=("share",))),
                         lambda r: replace(r, permit=replace(r.permit))):
            self.reset()
            self.gateway.receipt_mutation = mutation
            with self.assertRaises(TransportRefused):
                self.start()
            self.assert_latched()

    def test_receipt_provenance_unverified(self):
        self.verifier.receipt_valid = False
        with self.assertRaises(TransportRefused):
            self.start()
        self.assert_latched()

    def test_missing_receipt_and_exception_latch(self):
        self.gateway.receipt_mutation = lambda _: None
        with self.assertRaises(TransportRefused):
            self.start()
        self.assert_latched()

    def test_clock_regression_no_further_dispatch(self):
        self.start()
        self.clock.ms = 99
        with self.assertRaises(TransportRefused):
            self.stop()
        self.assertEqual(len(self.gateway.attempts), 1)

    def test_controller_integration_cli_inventory_never_terminates(self):
        class Authority:
            def claim(self, instance_id):
                return FENCE
            def latch_hold(self):
                self.closed = True
        class Journal:
            row = Record(ID)
            finalization_called = False
            def read(self):
                return self.row
            def compare_and_append(self, expected, new):
                if expected != self.row:
                    return False
                self.row = new
                return True
            def finalize_before(self, *args):
                self.finalization_called = True
                raise AssertionError("CLI cannot qualify lifecycle")
            def verify_completion(self, receipt):
                return False
        journal, authority = Journal(), Authority()
        ctrl = Controller(self.clock, self.adapter, journal, authority)
        self.assertIs(ctrl.start(CONFIG, Budget(100,20,10)), Phase.RUNNING)
        self.assertIs(ctrl.stop(), Phase.HOLD)
        self.assertTrue(authority.closed)
        self.assertFalse(journal.finalization_called)
        self.assertEqual(ctrl.synthetic_evidence({},b"",{})["native_admission"], "NO_NATIVE_ADMISSION")


if __name__ == "__main__":
    unittest.main()
