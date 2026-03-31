from __future__ import annotations

import importlib.util
import sys
import unittest
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[1]
SRC_DIR = PROJECT_ROOT / "src"
FIXTURES = Path(__file__).parent / "fixtures"

if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

DOCTOR_SPEC = importlib.util.spec_from_file_location(
    "hf_tokenizer_cache_doctor.doctor",
    SRC_DIR / "hf_tokenizer_cache_doctor" / "doctor.py",
)
if DOCTOR_SPEC is None or DOCTOR_SPEC.loader is None:
    raise RuntimeError("failed to load doctor module for tests")
DOCTOR_MODULE = importlib.util.module_from_spec(DOCTOR_SPEC)
sys.modules[DOCTOR_SPEC.name] = DOCTOR_MODULE
DOCTOR_SPEC.loader.exec_module(DOCTOR_MODULE)
diagnose_target = DOCTOR_MODULE.diagnose_target


class DiagnoseTargetTests(unittest.TestCase):
    def test_healthy_local_directory_reports_healthy_verdict(self) -> None:
        report = diagnose_target(str(FIXTURES / "local" / "healthy-fast"))

        self.assertTrue(report.ok)
        self.assertEqual(report.mode, "local-directory")
        self.assertEqual(report.verdict, "healthy")
        self.assertTrue(report.artifacts["config.json"].present)
        self.assertTrue(report.artifacts["tokenizer.json"].present)
        self.assertEqual(report.risk_flags, [])
        self.assertIn("local_files_only=True", report.smoke_command)

    def test_missing_tokenizer_assets_reports_broken_verdict(self) -> None:
        report = diagnose_target(str(FIXTURES / "local" / "missing-tokenizer-assets"))

        self.assertFalse(report.ok)
        self.assertEqual(report.verdict, "broken")
        self.assertIn("no_tokenizer_assets", report.risk_flags)

    def test_missing_config_reports_broken_verdict(self) -> None:
        report = diagnose_target(str(FIXTURES / "local" / "missing-config"))

        self.assertFalse(report.ok)
        self.assertEqual(report.verdict, "broken")
        self.assertIn("missing_config_json", report.risk_flags)

    def test_missing_tokenizer_config_reports_broken_verdict(self) -> None:
        report = diagnose_target(str(FIXTURES / "local" / "missing-tokenizer-config"))

        self.assertFalse(report.ok)
        self.assertEqual(report.verdict, "broken")
        self.assertIn("missing_tokenizer_config_json", report.risk_flags)

    def test_slow_only_directory_reports_warning_not_broken(self) -> None:
        report = diagnose_target(str(FIXTURES / "local" / "slow-only"))

        self.assertTrue(report.ok)
        self.assertEqual(report.verdict, "warning")
        self.assertIn("slow_only_tokenizer_assets", report.risk_flags)
        self.assertTrue(report.artifacts["vocab.txt"].present)
        self.assertFalse(report.artifacts["tokenizer.json"].present)

    def test_cache_model_id_resolves_healthy_snapshot_from_local_cache(self) -> None:
        report = diagnose_target(
            "acme/healthy-tokenizer",
            cache_dir=FIXTURES / "cache" / "healthy",
        )

        self.assertTrue(report.ok)
        self.assertEqual(report.mode, "cache-model-id")
        self.assertEqual(report.revision, "main")
        self.assertEqual(report.verdict, "warning")
        self.assertIn("repo_id_local_files_only_offline_hazard", report.risk_flags)
        self.assertIn("remote_code_possible", report.risk_flags)
        self.assertTrue(report.resolved_path.endswith("1111111111111111111111111111111111111111"))

    def test_cache_model_id_reports_missing_ref(self) -> None:
        report = diagnose_target(
            "acme/missing-ref",
            cache_dir=FIXTURES / "cache" / "missing-ref",
        )

        self.assertFalse(report.ok)
        self.assertEqual(report.verdict, "broken")
        self.assertIn("revision_ref_missing", report.risk_flags)

    def test_cache_model_id_reports_missing_snapshot(self) -> None:
        report = diagnose_target(
            "acme/missing-snapshot",
            cache_dir=FIXTURES / "cache" / "missing-snapshot",
        )

        self.assertFalse(report.ok)
        self.assertEqual(report.verdict, "broken")
        self.assertIn("snapshot_missing", report.risk_flags)
        self.assertIn("Less-deterministic repo-id smoke command:", report.smoke_command)

    def test_cache_model_id_reports_missing_cache_entry(self) -> None:
        report = diagnose_target(
            "acme/not-cached",
            cache_dir=FIXTURES / "cache" / "healthy",
        )

        self.assertFalse(report.ok)
        self.assertEqual(report.verdict, "broken")
        self.assertIn("cache_entry_missing", report.risk_flags)
        self.assertIn("Less-deterministic repo-id smoke command:", report.smoke_command)

    def test_nonexistent_path_like_target_raises_local_path_error(self) -> None:
        with self.assertRaisesRegex(ValueError, r"local path does not exist"):
            diagnose_target("./tests/fixtures/local/does-not-exist")

    def test_healthy_cache_model_uses_resolved_snapshot_smoke_command(self) -> None:
        report = diagnose_target(
            "acme/healthy-tokenizer",
            cache_dir=FIXTURES / "cache" / "healthy",
        )

        self.assertIn("snapshots/1111111111111111111111111111111111111111", report.smoke_command)
        self.assertNotIn("Less-deterministic repo-id smoke command:", report.smoke_command)


if __name__ == "__main__":
    unittest.main()
