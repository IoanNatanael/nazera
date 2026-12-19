"""NX-203: distinct M / NX / NZ namespace and artifact reference tests."""
import hashlib
import json
import tempfile
import unittest
from pathlib import Path

from nexus_orchestrator import OrchestratorStore, required_artifacts_preflight, try_parse_json_missions


class NamespaceArtifactTests(unittest.TestCase):
    def test_distinct_m_nx_nz_ledger_and_reporting(self):
        with tempfile.TemporaryDirectory() as tmp:
            store = OrchestratorStore(Path(tmp))
            try:
                payload = json.dumps({
                    "missions": [
                        {"id": "M-198", "agent": "WORKER_GPT_I", "scope": "LOCAL_AND_GIT", "prompt": "Historical M"},
                        {"id": "NX-203", "agent": "OPENCODE", "scope": "LOCAL_AND_GIT", "prompt": "NX task"},
                        {"id": "NZ-203", "agent": "SECURITY", "scope": "LOCAL_AND_GIT", "prompt": "NZ task"},
                    ]
                })
                parsed = try_parse_json_missions(payload, valid_agents=set(store.dynamic_agents()))
                self.assertIsNotNone(parsed)
                self.assertEqual([m["id"] for m in parsed["missions"]], ["M-198", "NX-203", "NZ-203"])

                added = store.add_missions(parsed["missions"], source="coordinator", auto_approve=True)
                self.assertEqual(added["added"], ["M-198", "NX-203", "NZ-203"])

                for mid in ("M-198", "NX-203", "NZ-203"):
                    store.record_result(mid, f"Result for {mid}", state="RESULT_READY")

                versions = {mid: store.get(mid)["updated"] for mid in ("M-198", "NX-203", "NZ-203")}
                store.mark_reported(["NX-203", "NZ-203"], result_versions=versions)

                self.assertEqual(store.get("NX-203")["state"], "REPORTED")
                self.assertEqual(store.get("NZ-203")["state"], "REPORTED")
                self.assertEqual(store.get("M-198")["state"], "RESULT_READY")
            finally:
                store.close()

    def test_required_artifacts_preflight_accepts_m_nx_nz_and_isolates_sources(self):
        with tempfile.TemporaryDirectory() as tmp:
            store = OrchestratorStore(Path(tmp))
            try:
                m_bytes = b"historical M archive"
                nx_bytes = b"nx archive payload"
                nz_bytes = b"nz archive payload"
                art_m = store.artifacts.save_artifact("M-052", "bundle.zip", m_bytes, artifact_type="zip")
                art_nx = store.artifacts.save_artifact("NX-203", "bundle.zip", nx_bytes, artifact_type="zip")
                art_nz = store.artifacts.save_artifact("NZ-203", "bundle.zip", nz_bytes, artifact_type="zip")

                self.assertTrue(art_m["artifact_id"].startswith("ART-M-052-"))
                self.assertTrue(art_nx["artifact_id"].startswith("ART-NX-203-"))
                self.assertTrue(art_nz["artifact_id"].startswith("ART-NZ-203-"))

                for expected_art, raw_bytes in (
                    (art_m, m_bytes),
                    (art_nx, nx_bytes),
                    (art_nz, nz_bytes),
                ):
                    sha = hashlib.sha256(raw_bytes).hexdigest()
                    prompt = (
                        f"- Referinta: {expected_art['artifact_id']}\n"
                        f"- Fisier: bundle.zip\n"
                        f"- Dimensiune: {len(raw_bytes)} bytes\n"
                        f"- SHA-256: {sha}\n"
                    )
                    ok, msg, verified = required_artifacts_preflight(store.artifacts, {"prompt": prompt})
                    self.assertTrue(ok, msg)
                    self.assertTrue(verified)
                    self.assertTrue(all(v["artifact_id"] == expected_art["artifact_id"] for v in verified))

                # Cross-namespace isolation: NX-203 reference must NOT accept NZ-203's payload
                nz_sha = hashlib.sha256(nz_bytes).hexdigest()
                cross_prompt = (
                    f"- Referinta: {art_nx['artifact_id']}\n"
                    f"- Fisier: bundle.zip\n"
                    f"- Dimensiune: {len(nz_bytes)} bytes\n"
                    f"- SHA-256: {nz_sha}\n"
                )
                ok_cross, _, _ = required_artifacts_preflight(store.artifacts, {"prompt": cross_prompt})
                self.assertFalse(ok_cross)
            finally:
                store.close()


if __name__ == "__main__":
    unittest.main()
