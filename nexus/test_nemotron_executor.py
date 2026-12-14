import json
from pathlib import Path
import tempfile
import threading
import unittest
import os
from types import SimpleNamespace
from unittest.mock import patch

import nexus_orchestrator as nx


class TestNemotronExecutor(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.store = nx.OrchestratorStore(self.root / "store")
        self.addCleanup(self.store.close)
        self.store.set_setting("codex_workspace", str(self.root))
        self.store.set_setting("codex_sandbox", "workspace-write")
        self.store.set_setting("nemotron_data_transfer_approved", "1")
        self.store.set_setting("nemotron_free_only_confirmed", "1")

    def add_nemotron_mission(self, mission_id="NEMO-1"):
        self.store.add_missions(
            [{
                "id": mission_id,
                "agent": "NEMOTRON",
                "scope": "LOCAL_AND_GIT",
                "prompt": "Inspect the authorized fixture and report its marker.",
            }],
            source="coordinator:test",
            auto_approve=True,
        )

    def test_nvidia_profile_uses_existing_launcher_and_streams_redacted_jsonl(self):
        stdout = "\n".join([
            json.dumps({"type": "thread.started", "thread_id": "11111111-1111-1111-1111-111111111111"}),
            json.dumps({"type": "item.started", "item": {
                "id": "tool-1", "type": "command_execution",
                "command": "python read_fixture.py NVIDIA_GATEWAY_API_KEY=very-secret-value",
                "arguments": {"nvidia_api_key": "nested-secret-value"},
            }}),
            json.dumps({"type": "item.completed", "item": {
                "id": "tool-1", "type": "command_execution", "exit_code": 0,
                "aggregated_output": "marker=fixture-42",
            }}),
            json.dumps({"type": "item.completed", "item": {
                "id": "reasoning-1", "type": "reasoning", "text": "not for diagnostics",
            }}),
            json.dumps({"type": "item.completed", "item": {
                "id": "message-1", "type": "agent_message", "text": "marker=fixture-42",
            }}),
            json.dumps({"type": "turn.started", "model": "nvidia/nemotron-3.5-lightning-30b-a3b"}),
            json.dumps({"type": "turn.completed", "usage": {"input_tokens": 12, "output_tokens": 4}}),
        ]).encode()
        captured = {}

        def fake_runner(args, **kwargs):
            captured["args"] = args
            out_path = Path(args[args.index("--output-last-message") + 1])
            out_path.write_text("marker=fixture-42", encoding="utf-8")
            return SimpleNamespace(returncode=0, stdout=stdout, stderr=b"")

        events = []
        with patch.object(nx, "find_codex", return_value="codex.exe"), patch.object(
            nx, "find_nemotron_launcher", return_value=("python.exe", "start_codex.py")
        ):
            result = nx.run_codex_mission(
                "Inspect fixture",
                workspace=self.root,
                sandbox="workspace-write",
                model="nvidia/nemotron-3.5-lightning-30b-a3b",
                reasoning="high",
                profile="nvidia",
                event_callback=events.append,
                runner=fake_runner,
            )

        self.assertTrue(result["ok"], result)
        self.assertEqual(result["response"], "marker=fixture-42")
        self.assertEqual(captured["args"][:2], ["python.exe", "start_codex.py"])
        self.assertNotIn("--ignore-user-config", captured["args"])
        self.assertNotIn('model_provider="openai"', captured["args"])
        self.assertIn("nvidia/nemotron-3.5-lightning-30b-a3b", captured["args"])
        self.assertTrue(any(event.get("item_type") == "command_execution" for event in events))
        self.assertTrue(any(event.get("event_type") == "turn.completed" for event in events))
        self.assertTrue(any(event.get("model") == "nvidia/nemotron-3.5-lightning-30b-a3b" for event in events))
        self.assertEqual(result['effective_telemetry']['observed_tool_calls'], 1)
        self.assertEqual(result['effective_telemetry']['tool_call_limit'], 'LIMIT_NOT_ENFORCED')
        self.assertNotIn("not for diagnostics", json.dumps(events))
        self.assertNotIn("very-secret-value", json.dumps(events))
        self.assertNotIn("nested-secret-value", json.dumps(events))

    def test_nemotron_is_explicit_and_never_falls_back_when_provider_fails(self):
        self.add_nemotron_mission()
        calls = []

        def codex_runner(prompt, **kwargs):
            calls.append(kwargs)
            return {"ok": False, "response": "", "error": "NVIDIA provider unavailable"}

        def ollama_runner(*args, **kwargs):
            self.fail("NEMOTRON must not be substituted by OLLAMA_LOCAL")

        self.store.set_setting("codex_mode", "disabled")
        self.store.set_setting("ollama_fallback", "1")
        autopilot = nx.AutopilotController(
            self.store, codex_runner=codex_runner, local_agent_runner=ollama_runner, background=False
        )
        autopilot.enabled = True
        autopilot.step_once()

        mission = self.store.get("NEMO-1")
        self.assertEqual(mission["state"], "FAILED")
        self.assertEqual(mission["actual_executor"], "NEMOTRON")
        self.assertEqual(calls[0]["profile"], "nvidia")
        self.assertEqual(calls[0]["model"], "nvidia/nemotron-3.5-lightning-30b-a3b")
        events = [event for event in self.store.list_events(limit=20) if event.get("mission") == "NEMO-1"]
        self.assertFalse(any(event["event"] in ("CODEX_FALLBACK_OLLAMA", "OLLAMA_PRIMARY") for event in events))

    def test_nemotron_policy_gate_blocks_before_cli_launch(self):
        self.add_nemotron_mission()
        self.store.set_setting("nemotron_data_transfer_approved", "0")
        calls = []
        autopilot = nx.AutopilotController(
            self.store,
            codex_runner=lambda *args, **kwargs: calls.append(kwargs),
            background=False,
        )
        autopilot.enabled = True
        autopilot.step_once()

        mission = self.store.get("NEMO-1")
        self.assertEqual(mission["state"], "BLOCKED")
        self.assertIn("NVIDIA", mission["error"])
        self.assertFalse(calls)

    def test_individual_stop_preserves_autopilot_and_partial_session(self):
        self.add_nemotron_mission()
        started = threading.Event()

        def codex_runner(prompt, cancel_event=None, **kwargs):
            started.set()
            cancel_event.wait(5)
            return {
                "ok": False,
                "cancelled": True,
                "response": "partial CLI result",
                "session_id": "11111111-1111-1111-1111-111111111111",
                "error": "stopped",
            }

        autopilot = nx.AutopilotController(self.store, codex_runner=codex_runner, background=False)
        autopilot.enabled = True
        step = threading.Thread(target=autopilot.step_once)
        step.start()
        self.assertTrue(started.wait(5))
        mission = self.store.get("NEMO-1")
        result = autopilot.stop_local_mission("NEMO-1", mission["attempt_id"])
        self.assertTrue(result["ok"], result)
        step.join(5)

        mission = self.store.get("NEMO-1")
        self.assertFalse(step.is_alive())
        self.assertTrue(autopilot.enabled)
        self.assertEqual(mission["state"], "CANCELLED")
        self.assertEqual(mission["response"], "partial CLI result")
        self.assertEqual(mission["session_id"], "11111111-1111-1111-1111-111111111111")

    def test_mission_parser_preserves_nemotron_model_identifier(self):
        parsed = nx.try_parse_json_missions(json.dumps({
            "missions": [{
                "id": "NEMO-2",
                "agent": "NEMOTRON",
                "scope": "REVIEW",
                "model": "nvidia/nemotron-3.5-lightning-30b-a3b",
                "prompt": "Inspect the fixture",
            }]
        }))
        self.assertEqual(parsed["missions"][0]["scope"], "REVIEW")
        self.assertEqual(parsed["missions"][0]["model"], "nvidia/nemotron-3.5-lightning-30b-a3b")

    def test_scope_controls_actual_cli_sandbox_without_elevation(self):
        self.assertEqual(nx.nemotron_mission_sandbox('REVIEW', 'workspace-write'), 'read-only')
        self.assertEqual(nx.nemotron_mission_sandbox('DOCUMENTATION', 'full-pc'), 'read-only')
        self.assertEqual(nx.nemotron_mission_sandbox('LOCAL_AND_GIT', 'workspace-write'), 'workspace-write')
        self.assertEqual(nx.nemotron_mission_sandbox('LOCAL_AND_GIT', 'read-only'), 'read-only')
        self.assertEqual(nx.nemotron_mission_sandbox('LOCAL_AND_GIT', 'full-pc'), 'workspace-write')
        self.add_nemotron_mission('NEMO-REVIEW')
        self.store.update_agent('NEMO-REVIEW', 'NEMOTRON')
        self.assertEqual(self.store.get('NEMO-REVIEW')['scope'], 'LOCAL_AND_GIT')
        parsed = nx.try_parse_json_missions(json.dumps({'missions':[{'id':'NEMO-RO','agent':'NEMOTRON','scope':'REVIEW','prompt':'Inspect only'}]}))
        self.store.add_missions(parsed['missions'])
        self.assertEqual(self.store.get('NEMO-RO')['scope'], 'REVIEW')

    def test_exact_git_trust_is_opt_in_and_child_scoped(self):
        repo = self.root / 'repo'; (repo / '.git').mkdir(parents=True)
        with patch.dict(os.environ, {'NEXUS_NEMOTRON_SAFE_GIT_DIR': str(repo)}, clear=False):
            env = nx.nemotron_child_env(repo)
            slot = int(env['GIT_CONFIG_COUNT']) - 1
            self.assertEqual(env[f'GIT_CONFIG_KEY_{slot}'], 'safe.directory')
            self.assertEqual(env[f'GIT_CONFIG_VALUE_{slot}'], repo.as_posix())
            with self.assertRaises(ValueError): nx.nemotron_child_env(self.root)
        with patch.dict(os.environ, {'NEXUS_NEMOTRON_SAFE_GIT_DIR': ''}, clear=False):
            self.assertEqual(nx.nemotron_child_env(repo).get('GIT_CONFIG_COUNT'), os.environ.get('GIT_CONFIG_COUNT'))

    def test_cli_session_metadata_and_tool_count_are_observed(self):
        session_id = '11111111-1111-1111-1111-111111111111'
        sessions = self.root / 'sessions'; sessions.mkdir()
        path = sessions / ('rollout-' + session_id + '.jsonl')
        records = [
            {'type':'session_meta','payload':{'model_provider':'nvidia'}},
            {'type':'turn_context','payload':{'model':'nvidia/nemotron-test','effort':'low','sandbox_policy':{'type':'read-only'}}},
            {'type':'response_item','payload':{'type':'function_call'}},
            {'type':'response_item','payload':{'type':'function_call_output'}},
            {'type':'response_item','payload':{'type':'function_call'}},
        ]
        path.write_text('\n'.join(json.dumps(x) for x in records),encoding='utf-8')
        observed = nx.codex_session_telemetry(session_id, sessions)
        self.assertEqual(observed, {'effective_provider':'nvidia','effective_model':'nvidia/nemotron-test',
                                    'effective_reasoning':'low','effective_sandbox':'read-only','observed_tool_calls':2})


if __name__ == "__main__":
    unittest.main()
