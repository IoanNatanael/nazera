"""Pure fakes: no Windows, processes, network, OS APIs or real time."""
import hashlib
import json
import unittest
from dataclasses import replace

from tools.external_boundary_contract import BASE_COMMIT, BASE_TREE, SCHEMA
from tools.wsb_host_controller import (
    Budget, CommandEvidence, Controller, ListEvidence, Observation,
    Operation, Phase, Record, RestrictedConfig,
)

ID = "12345678-1234-4234-8234-1234567890ab"
OTHER = "12345678-1234-4234-8234-1234567890ac"
CONFIG = RestrictedConfig()
BUDGET = Budget(100, 20, 10)


class Clock:
    def __init__(self):
        self.now = 100

    def __call__(self):
        return self.now


class Journal:
    def __init__(self):
        self.row = Record(ID)
        self.events = []
        self.reject = set()
        self.cost = {}

    def read(self):
        return self.row

    def compare_and_append(self, expected, new):
        if self.row != expected or new.phase in self.reject:
            return False
        self.row = new
        self.events.append(new)
        if new.phase in self.cost:
            self.clock.now += self.cost[new.phase]
        return True


class Transport:
    def __init__(self, clock, journal):
        self.clock, self.journal = clock, journal
        self.calls = []
        self.mutations = {}
        self.delay = {}

    def _invoke(self, op, instance_id, limit, required):
        assert self.journal.row.phase is required
        assert self.journal.row.instance_id == instance_id
        self.calls.append((op, instance_id, limit))
        self.clock.now += self.delay.get(op, 1)
        cmd = CommandEvidence(op, instance_id, self.clock.now, True)
        if op is Operation.LIST:
            cmd = ListEvidence(cmd, Observation(instance_id, self.clock.now,
                                True, True, True, True, 0))
        return self.mutations.get(op, lambda x: x)(cmd)

    def start(self, instance_id, config, deadline_ms):
        assert self.journal.row.config == config == CONFIG
        return self._invoke(Operation.START, instance_id, deadline_ms, Phase.ARMED)

    def stop(self, instance_id, deadline_ms):
        return self._invoke(Operation.STOP, instance_id, deadline_ms, Phase.STOPPING)

    def list(self, instance_id, deadline_ms):
        return self._invoke(Operation.LIST, instance_id, deadline_ms, Phase.CONFIRMING)


def fail(_):
    raise TimeoutError("synthetic transport timeout")


def crash(_):
    raise KeyboardInterrupt("synthetic abrupt loss")


def encoded(obj):
    return json.dumps(obj, sort_keys=True).encode("utf-8")


class LifecycleTests(unittest.TestCase):
    def setUp(self):
        self.clock, self.journal = Clock(), Journal()
        self.journal.clock = self.clock
        self.port = Transport(self.clock, self.journal)
        self.ctrl = Controller(self.clock, self.port, self.journal)

    def start(self):
        self.assertIs(self.ctrl.start(CONFIG, BUDGET), Phase.RUNNING)

    def held(self):
        self.assertIs(self.ctrl.phase, Phase.HOLD)
        calls = list(self.port.calls)
        self.ctrl.start(CONFIG, BUDGET)
        self.ctrl.stop()
        self.ctrl.tick()
        self.assertEqual(self.port.calls, calls)
        recovered = Controller(self.clock, self.port, self.journal)
        self.assertIs(recovered.start(CONFIG, BUDGET), Phase.HOLD)
        self.assertEqual(self.port.calls, calls)

    def test_explicit_positive_confirmation_and_fixed_deadlines(self):
        self.start()
        self.assertEqual(self.ctrl.record.deadline_ms, 200)
        self.assertEqual(self.ctrl.record.work_until_ms, 170)
        self.assertEqual(self.ctrl.record.stop_until_ms, 190)
        self.assertIs(self.ctrl.stop(), Phase.TERMINATED)
        self.assertEqual(self.port.calls, [(Operation.START, ID, 170),
                         (Operation.STOP, ID, 190), (Operation.LIST, ID, 200)])
        self.assertEqual([x.phase for x in self.journal.events],
                         [Phase.ARMED, Phase.RUNNING, Phase.STOPPING,
                          Phase.CONFIRMING, Phase.TERMINATED])
        self.ctrl.stop()
        self.ctrl.start(CONFIG, BUDGET)
        self.assertEqual(len(self.port.calls), 3)

    def test_tick_waits_and_stops_once_at_cutoff(self):
        self.start()
        self.clock.now = 169
        self.assertIs(self.ctrl.tick(), Phase.RUNNING)
        self.clock.now = 170
        self.assertIs(self.ctrl.tick(), Phase.TERMINATED)
        self.ctrl.tick()
        self.assertEqual(len(self.port.calls), 3)
        self.assertEqual(self.ctrl.record.reason, "work_cutoff")

    def test_missing_journal(self):
        self.journal.row = None
        self.ctrl = Controller(self.clock, self.port, self.journal)
        self.held()

    def test_old_ready_record_refused(self):
        self.journal.row = replace(self.journal.row, revision=1)
        self.ctrl = Controller(self.clock, self.port, self.journal)
        self.held()

    def test_restrictive_configuration(self):
        self.ctrl.start(replace(CONFIG, networking=True), BUDGET)
        self.held()
        self.assertFalse(self.port.calls)

    def test_budget_requires_reserve(self):
        self.ctrl.start(CONFIG, Budget(20, 10, 10))
        self.held()
        self.assertFalse(self.port.calls)

    def test_arm_persistence_failure_prevents_start(self):
        self.journal.reject.add(Phase.ARMED)
        self.ctrl.start(CONFIG, BUDGET)
        self.held()
        self.assertFalse(self.port.calls)

    def test_arm_consumes_start_budget(self):
        self.journal.cost[Phase.ARMED] = 70
        self.ctrl.start(CONFIG, BUDGET)
        self.held()
        self.assertFalse(self.port.calls)

    def test_known_start_uses_reserved_stop_after_journal_delay(self):
        self.journal.cost[Phase.RUNNING] = 69
        self.assertIs(self.ctrl.start(CONFIG, BUDGET), Phase.TERMINATED)
        self.assertEqual(len(self.port.calls), 3)
        self.assertEqual(self.ctrl.record.deadline_ms, 200)

    def test_start_missing(self):
        self.port.mutations[Operation.START] = lambda _: None
        self.ctrl.start(CONFIG, BUDGET)
        self.held()
        self.assertEqual(len(self.port.calls), 1)

    def test_start_timeout(self):
        self.port.mutations[Operation.START] = fail
        self.ctrl.start(CONFIG, BUDGET)
        self.held()
        self.assertEqual(len(self.port.calls), 1)

    def test_start_wrong_id(self):
        self.port.mutations[Operation.START] = lambda x: replace(x, instance_id=OTHER)
        self.ctrl.start(CONFIG, BUDGET)
        self.held()

    def test_start_late(self):
        self.port.delay[Operation.START] = 70
        self.ctrl.start(CONFIG, BUDGET)
        self.held()

    def test_crash_after_start_intent(self):
        self.port.mutations[Operation.START] = crash
        with self.assertRaises(KeyboardInterrupt):
            self.ctrl.start(CONFIG, BUDGET)
        self.assertIs(self.journal.row.phase, Phase.ARMED)
        self.ctrl = Controller(self.clock, self.port, self.journal)
        self.held()
        self.assertEqual(len(self.port.calls), 1)

    def test_failed_hold_write_leaves_armed_marker(self):
        self.journal.reject.add(Phase.HOLD)
        self.port.mutations[Operation.START] = fail
        self.ctrl.start(CONFIG, BUDGET)
        self.assertFalse(self.ctrl.hold_persisted)
        self.assertIs(self.journal.row.phase, Phase.ARMED)
        self.held()

    def test_crash_running_requires_manual_reconciliation(self):
        self.start()
        self.ctrl = Controller(self.clock, self.port, self.journal)
        self.held()
        self.assertEqual(len(self.port.calls), 1)

    def test_stop_intent_persistence_failure(self):
        self.start()
        self.journal.reject.add(Phase.STOPPING)
        self.ctrl.stop()
        self.held()
        self.assertEqual(len(self.port.calls), 1)

    def test_stop_timeout_no_retry(self):
        self.start()
        self.port.mutations[Operation.STOP] = fail
        self.ctrl.stop()
        self.held()
        self.assertEqual(len(self.port.calls), 2)

    def test_stop_rejected_no_list(self):
        self.start()
        self.port.mutations[Operation.STOP] = lambda x: replace(x, accepted=False)
        self.ctrl.stop()
        self.held()
        self.assertEqual(len(self.port.calls), 2)

    def test_crash_after_stop_intent(self):
        self.start()
        self.port.mutations[Operation.STOP] = crash
        with self.assertRaises(KeyboardInterrupt):
            self.ctrl.stop()
        self.assertIs(self.journal.row.phase, Phase.STOPPING)
        self.ctrl = Controller(self.clock, self.port, self.journal)
        self.held()
        self.assertEqual(len(self.port.calls), 2)

    def test_stop_budget_spent(self):
        self.start()
        self.clock.now = 190
        self.ctrl.tick()
        self.held()
        self.assertEqual(len(self.port.calls), 1)

    def test_stop_late(self):
        self.start()
        self.clock.now = 170
        self.port.delay[Operation.STOP] = 20
        self.ctrl.tick()
        self.held()
        self.assertEqual(len(self.port.calls), 2)

    def test_list_missing(self):
        self.start()
        self.port.mutations[Operation.LIST] = lambda _: None
        self.ctrl.stop()
        self.held()

    def test_list_timeout(self):
        self.start()
        self.port.mutations[Operation.LIST] = fail
        self.ctrl.stop()
        self.held()

    def test_list_command_error(self):
        self.start()
        self.port.mutations[Operation.LIST] = lambda x: replace(
            x, command=replace(x.command, accepted=False))
        self.ctrl.stop()
        self.held()

    def test_stop_exit_or_missing_id_not_termination(self):
        self.start()
        self.port.mutations[Operation.LIST] = lambda x: replace(x, observation=None)
        self.ctrl.stop()
        self.held()

    def reject_observation(self, **fields):
        self.start()
        self.port.mutations[Operation.LIST] = lambda x: replace(
            x, observation=replace(x.observation, **fields))
        self.ctrl.stop()
        self.held()

    def test_incomplete_list(self):
        self.reject_observation(complete=False)

    def test_other_instance_observation(self):
        self.reject_observation(instance_id=OTHER)

    def test_stale_observation(self):
        self.reject_observation(observed_ms=100)

    def test_no_independent_accounting(self):
        self.reject_observation(independent_host=False)

    def test_not_explicitly_terminated(self):
        self.reject_observation(explicitly_terminated=False)

    def test_remaining_descendants(self):
        self.reject_observation(remaining=1)

    def test_incomplete_tree_accounting(self):
        self.reject_observation(whole_tree_accounted=False)

    def test_list_after_deadline(self):
        self.start()
        self.clock.now = 170
        self.port.delay[Operation.LIST] = 29
        self.ctrl.tick()
        self.held()

    def test_confirmation_persistence_consumes_deadline(self):
        self.start()
        self.journal.cost[Phase.TERMINATED] = 100
        self.ctrl.stop()
        self.held()

    def test_clock_regression(self):
        self.start()
        self.clock.now = 99
        self.ctrl.tick()
        self.held()

    def test_two_ready_controllers_only_one_start(self):
        other = Controller(self.clock, self.port, self.journal)
        self.start()
        self.assertIs(other.start(CONFIG, BUDGET), Phase.HOLD)
        self.assertEqual(len(self.port.calls), 1)

    def evidence(self):
        expected = dict(run_id=ID, controller_id="host", fixture_id="guest",
                        fixture_sha256="a"*64, command_sha256="b"*64,
                        base_commit=BASE_COMMIT, base_tree=BASE_TREE,
                        limit_ms=100, case_ids=["synthetic"])
        binding = {k: v for k, v in expected.items() if k not in ("limit_ms", "case_ids")}
        fixture = {k: expected[k] for k in ("run_id", "fixture_id",
                                            "fixture_sha256", "command_sha256")}
        fixture.update(exit_code=0, cases={"synthetic": "PASS"})
        accounting = dict(run_id=ID, controller_id="host", fixture_id="guest",
                          source="INDEPENDENT_OS_ACCOUNTING", contained_before_launch=True,
                          whole_tree_accounted=True, root_exited=True,
                          descendants_remaining=0, checked_ms=103)
        artifacts = {"fixture-result.json": encoded(fixture),
                     "controller.log": b"synthetic only",
                     "tree-accounting.json": encoded(accounting)}
        receipt = dict(binding, schema=SCHEMA, mode="SYNTHETIC",
                       deadline=dict(scope="FULL_FIXTURE_LIFETIME", independent=True,
                                     armed_ms=100, launch_ms=101, exit_ms=102,
                                     teardown_ms=103, deadline_ms=200,
                                     outcome="COMPLETED", forced_termination=False),
                       manifest={k: {"bytes": len(v), "sha256": hashlib.sha256(v).hexdigest()}
                                 for k, v in artifacts.items()})
        return expected, encoded(receipt), artifacts

    def test_nz015_integration_pass_is_synthetic_only(self):
        self.start()
        self.ctrl.stop()
        result = self.ctrl.synthetic_evidence(*self.evidence())
        self.assertEqual(result["verdict"], "PASS_SYNTHETIC")
        self.assertEqual(result["native_admission"], "NO_NATIVE_ADMISSION")
        self.assertEqual(result["physical_boundary"], "HOLD_EXTERNAL_BOUNDARY")

    def test_nz015_integrity_failure_holds(self):
        self.start()
        self.ctrl.stop()
        expected, receipt, artifacts = self.evidence()
        artifacts["controller.log"] = b"changed"
        self.assertEqual(self.ctrl.synthetic_evidence(expected, receipt, artifacts)["verdict"], "HOLD")

    def test_nz015_not_enough_without_lifecycle(self):
        self.assertEqual(self.ctrl.synthetic_evidence(*self.evidence())["verdict"], "HOLD")

    def test_nz015_wrong_timeline_holds(self):
        self.start()
        self.ctrl.stop()
        expected, raw, artifacts = self.evidence()
        receipt = json.loads(raw)
        receipt["deadline"]["armed_ms"] = 99
        receipt["deadline"]["deadline_ms"] = 199
        self.assertEqual(self.ctrl.synthetic_evidence(expected, encoded(receipt), artifacts)["verdict"], "HOLD")


if __name__ == "__main__":
    unittest.main()
