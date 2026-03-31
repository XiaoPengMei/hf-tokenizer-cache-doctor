from __future__ import annotations

import json
import subprocess
import sys
import unittest
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[1]
SRC_DIR = PROJECT_ROOT / "src"
FIXTURES = Path(__file__).parent / "fixtures"


class CliTests(unittest.TestCase):
    def run_cli(self, *args: str) -> subprocess.CompletedProcess[str]:
        env = {"PYTHONPATH": str(SRC_DIR)}
        return subprocess.run(
            [sys.executable, "-m", "hf_tokenizer_cache_doctor", *args],
            capture_output=True,
            env=env,
            text=True,
        )

    def test_cli_emits_json_for_healthy_local_directory(self) -> None:
        result = self.run_cli("doctor", str(FIXTURES / "local" / "healthy-fast"), "--json")

        self.assertEqual(result.returncode, 0)
        payload = json.loads(result.stdout)
        self.assertEqual(payload["verdict"], "healthy")
        self.assertEqual(payload["mode"], "local-directory")
        self.assertTrue(payload["artifacts"]["tokenizer.json"]["present"])

    def test_cli_human_output_returns_failure_exit_code_for_broken_layout(self) -> None:
        result = self.run_cli("doctor", str(FIXTURES / "local" / "missing-config"))

        self.assertEqual(result.returncode, 1)
        self.assertIn("Verdict: broken", result.stdout)
        self.assertIn("missing_config_json", result.stdout)
        self.assertIn("Smoke command:", result.stdout)

    def test_cli_emits_json_for_cache_model_id_mode(self) -> None:
        result = self.run_cli(
            "doctor",
            "acme/healthy-tokenizer",
            "--cache-dir",
            str(FIXTURES / "cache" / "healthy"),
            "--json",
        )

        self.assertEqual(result.returncode, 0)
        payload = json.loads(result.stdout)
        self.assertEqual(payload["mode"], "cache-model-id")
        self.assertEqual(payload["revision"], "main")
        self.assertEqual(payload["verdict"], "warning")
        self.assertIn("repo_id_local_files_only_offline_hazard", payload["risk_flags"])
        self.assertIn("snapshots/1111111111111111111111111111111111111111", payload["smoke_command"])

    def test_cli_rejects_nonexistent_path_like_target(self) -> None:
        result = self.run_cli("doctor", "./tests/fixtures/local/does-not-exist")

        self.assertEqual(result.returncode, 2)
        self.assertIn("local path does not exist", result.stderr)

    def test_cli_emits_json_for_missing_cache_entry(self) -> None:
        result = self.run_cli(
            "doctor",
            "acme/not-cached",
            "--cache-dir",
            str(FIXTURES / "cache" / "healthy"),
            "--json",
        )

        self.assertEqual(result.returncode, 1)
        payload = json.loads(result.stdout)
        self.assertIn("cache_entry_missing", payload["risk_flags"])
        self.assertIn("Less-deterministic repo-id smoke command:", payload["smoke_command"])


if __name__ == "__main__":
    unittest.main()
