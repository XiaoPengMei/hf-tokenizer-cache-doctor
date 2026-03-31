from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

DEFAULT_CACHE_DIR = Path("~/.cache/huggingface/hub").expanduser()

ARTIFACT_SPECS: tuple[tuple[str, str], ...] = (
    ("tokenizer_config.json", "config"),
    ("config.json", "config"),
    ("tokenizer.json", "fast-tokenizer"),
    ("special_tokens_map.json", "auxiliary"),
    ("tokenizer.model", "slow-tokenizer"),
    ("spiece.model", "slow-tokenizer"),
    ("sentencepiece.bpe.model", "slow-tokenizer"),
    ("vocab.json", "slow-tokenizer"),
    ("merges.txt", "slow-tokenizer"),
    ("vocab.txt", "slow-tokenizer"),
    ("added_tokens.json", "auxiliary"),
)

SLOW_TOKENIZER_FILES = {
    "tokenizer.model",
    "spiece.model",
    "sentencepiece.bpe.model",
    "vocab.json",
    "merges.txt",
    "vocab.txt",
}


@dataclass(slots=True)
class ArtifactRecord:
    name: str
    kind: str
    present: bool
    path: str | None

    def to_dict(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "kind": self.kind,
            "present": self.present,
            "path": self.path,
        }


@dataclass(slots=True)
class Finding:
    code: str
    severity: str
    message: str

    def to_dict(self) -> dict[str, str]:
        return {
            "code": self.code,
            "severity": self.severity,
            "message": self.message,
        }


@dataclass(slots=True)
class LayoutInspection:
    artifacts: dict[str, ArtifactRecord]
    findings: list[Finding]


@dataclass(slots=True)
class DiagnosisReport:
    input: str
    mode: str
    resolved_path: str | None
    revision: str | None
    artifacts: dict[str, ArtifactRecord] = field(default_factory=dict)
    risk_flags: list[str] = field(default_factory=list)
    findings: list[Finding] = field(default_factory=list)
    verdict: str = "broken"
    smoke_command: str = ""

    @property
    def ok(self) -> bool:
        return self.verdict != "broken"

    def to_dict(self) -> dict[str, Any]:
        return {
            "input": self.input,
            "mode": self.mode,
            "resolved_path": self.resolved_path,
            "revision": self.revision,
            "artifacts": {
                name: artifact.to_dict() for name, artifact in self.artifacts.items()
            },
            "risk_flags": list(self.risk_flags),
            "findings": [finding.to_dict() for finding in self.findings],
            "verdict": self.verdict,
            "ok": self.ok,
            "smoke_command": self.smoke_command,
        }


def diagnose_target(target: str, *, cache_dir: str | Path | None = None, revision: str | None = None) -> DiagnosisReport:
    input_path = Path(target).expanduser()
    if input_path.exists():
        if not input_path.is_dir():
            raise ValueError("target must be an existing directory or a model id")
        resolved_path = str(input_path.resolve())
        inspection = inspect_layout(input_path)
        return build_report(
            input_value=target,
            mode="local-directory",
            resolved_path=resolved_path,
            revision=None,
            artifacts=inspection.artifacts,
            findings=inspection.findings,
            smoke_command=build_smoke_command(resolved_path),
        )

    if looks_like_local_path(target):
        raise ValueError(f"local path does not exist: {target}")

    resolved_cache_dir = Path(cache_dir).expanduser() if cache_dir else DEFAULT_CACHE_DIR
    return diagnose_model_id(target, cache_dir=resolved_cache_dir, revision=revision)


def diagnose_model_id(model_id: str, *, cache_dir: Path, revision: str | None = None) -> DiagnosisReport:
    resolved_revision = revision or "main"
    repo_dir = cache_dir / repo_cache_dir_name(model_id)
    findings = [
        Finding(
            code="repo_id_local_files_only_offline_hazard",
            severity="warning",
            message=(
                "Model-id cache mode still depends on local repo-id resolution semantics; "
                "prefer the resolved snapshot path when you need the most deterministic offline smoke check."
            ),
        )
    ]
    artifacts = empty_artifacts()
    resolved_path: str | None = None

    if not repo_dir.is_dir():
        findings.append(
            Finding(
                code="cache_entry_missing",
                severity="error",
                message=f"No local cache entry exists for {model_id!r} under {cache_dir}",
            )
        )
        return build_report(
            input_value=model_id,
            mode="cache-model-id",
            resolved_path=None,
            revision=resolved_revision,
            artifacts=artifacts,
            findings=findings,
            smoke_command=build_repo_id_smoke_command(model_id, cache_dir=str(cache_dir), revision=resolved_revision),
        )

    snapshot_dir = repo_dir / "snapshots" / resolved_revision
    if not snapshot_dir.is_dir():
        ref_path = repo_dir / "refs" / resolved_revision
        if not ref_path.is_file():
            findings.append(
                Finding(
                    code="revision_ref_missing",
                    severity="error",
                    message=f"The local cache entry is missing refs/{resolved_revision}",
                )
            )
            return build_report(
                input_value=model_id,
                mode="cache-model-id",
                resolved_path=None,
                revision=resolved_revision,
                artifacts=artifacts,
                findings=findings,
                smoke_command=build_repo_id_smoke_command(model_id, cache_dir=str(cache_dir), revision=resolved_revision),
            )

        snapshot_hash = ref_path.read_text(encoding="utf-8").strip()
        snapshot_dir = repo_dir / "snapshots" / snapshot_hash
        resolved_path = str(snapshot_dir)
        if not snapshot_hash or not snapshot_dir.is_dir():
            findings.append(
                Finding(
                    code="snapshot_missing",
                    severity="error",
                    message=f"The local cache ref {resolved_revision!r} points to a missing snapshot directory",
                )
            )
            return build_report(
                input_value=model_id,
                mode="cache-model-id",
                resolved_path=resolved_path,
                revision=resolved_revision,
                artifacts=artifacts,
                findings=findings,
                smoke_command=build_repo_id_smoke_command(model_id, cache_dir=str(cache_dir), revision=resolved_revision),
            )

    resolved_path = str(snapshot_dir.resolve())
    inspection = inspect_layout(snapshot_dir)
    findings.extend(inspection.findings)
    artifacts = inspection.artifacts

    return build_report(
        input_value=model_id,
        mode="cache-model-id",
        resolved_path=resolved_path,
        revision=resolved_revision,
        artifacts=artifacts,
        findings=findings,
        smoke_command=build_smoke_command(resolved_path),
    )


def repo_cache_dir_name(model_id: str) -> str:
    return f"models--{model_id.replace('/', '--')}"


def looks_like_local_path(target: str) -> bool:
    if target.startswith(("./", "../", "~/", "/")):
        return True
    return target.count("/") > 1 or "\\" in target


def inspect_layout(path: Path) -> LayoutInspection:
    artifacts = empty_artifacts(path)
    findings: list[Finding] = []

    tokenizer_config = load_json_if_present(path / "tokenizer_config.json", findings)
    config = load_json_if_present(path / "config.json", findings)

    if not artifacts["tokenizer_config.json"].present:
        findings.append(
            Finding(
                code="missing_tokenizer_config_json",
                severity="error",
                message="tokenizer_config.json is missing",
            )
        )

    if not artifacts["config.json"].present:
        findings.append(
            Finding(
                code="missing_config_json",
                severity="error",
                message="config.json is missing",
            )
        )

    has_fast_tokenizer = artifacts["tokenizer.json"].present
    slow_assets = [name for name in SLOW_TOKENIZER_FILES if artifacts[name].present]

    if not has_fast_tokenizer and not slow_assets:
        findings.append(
            Finding(
                code="no_tokenizer_assets",
                severity="error",
                message="No tokenizer.json or slow tokenizer asset files were found",
            )
        )
    elif not has_fast_tokenizer and slow_assets:
        findings.append(
            Finding(
                code="slow_only_tokenizer_assets",
                severity="warning",
                message="Only slow tokenizer assets were found; tokenizer.json is missing",
            )
        )

    for payload, source_name in ((tokenizer_config, "tokenizer_config.json"), (config, "config.json")):
        if isinstance(payload, dict) and "auto_map" in payload:
            findings.append(
                Finding(
                    code="remote_code_possible",
                    severity="warning",
                    message=f"{source_name} contains auto_map, which may require trust_remote_code logic offline",
                )
            )

    return LayoutInspection(artifacts=artifacts, findings=dedupe_findings(findings))


def load_json_if_present(path: Path, findings: list[Finding]) -> dict[str, Any] | None:
    if not path.is_file():
        return None
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        findings.append(
            Finding(
                code=f"invalid_{path.name.replace('.', '_')}",
                severity="error",
                message=f"{path.name} is not valid JSON: {exc.msg}",
            )
        )
        return None
    if not isinstance(data, dict):
        findings.append(
            Finding(
                code=f"invalid_{path.name.replace('.', '_')}",
                severity="error",
                message=f"{path.name} must contain a JSON object",
            )
        )
        return None
    return data


def empty_artifacts(base_path: Path | None = None) -> dict[str, ArtifactRecord]:
    return {
        name: ArtifactRecord(
            name=name,
            kind=kind,
            present=(base_path / name).is_file() if base_path else False,
            path=str((base_path / name).resolve()) if base_path and (base_path / name).is_file() else None,
        )
        for name, kind in ARTIFACT_SPECS
    }


def dedupe_findings(findings: list[Finding]) -> list[Finding]:
    seen: set[tuple[str, str, str]] = set()
    unique: list[Finding] = []
    for finding in findings:
        key = (finding.code, finding.severity, finding.message)
        if key not in seen:
            seen.add(key)
            unique.append(finding)
    return unique


def build_report(
    *,
    input_value: str,
    mode: str,
    resolved_path: str | None,
    revision: str | None,
    artifacts: dict[str, ArtifactRecord],
    findings: list[Finding],
    smoke_command: str,
) -> DiagnosisReport:
    unique_findings = dedupe_findings(findings)
    severities = {finding.severity for finding in unique_findings}
    if "error" in severities:
        verdict = "broken"
    elif "warning" in severities:
        verdict = "warning"
    else:
        verdict = "healthy"
    risk_flags = [finding.code for finding in unique_findings if finding.severity in {"warning", "error"}]
    return DiagnosisReport(
        input=input_value,
        mode=mode,
        resolved_path=resolved_path,
        revision=revision,
        artifacts=artifacts,
        risk_flags=risk_flags,
        findings=unique_findings,
        verdict=verdict,
        smoke_command=smoke_command,
    )


def build_smoke_command(target: str, *, cache_dir: str | None = None, revision: str | None = None) -> str:
    arguments = [repr(target)]
    if cache_dir is not None:
        arguments.append(f"cache_dir={cache_dir!r}")
    if revision is not None:
        arguments.append(f"revision={revision!r}")
    arguments.append("local_files_only=True")
    code = f"from transformers import AutoTokenizer; AutoTokenizer.from_pretrained({', '.join(arguments)})"
    escaped_code = code.replace("\\", "\\\\").replace('"', '\\"')
    return f'python -c "{escaped_code}"'


def build_repo_id_smoke_command(model_id: str, *, cache_dir: str | None = None, revision: str | None = None) -> str:
    return f"Less-deterministic repo-id smoke command: {build_smoke_command(model_id, cache_dir=cache_dir, revision=revision)}"


def render_human_report(report: DiagnosisReport) -> str:
    lines = [
        "HF tokenizer cache doctor",
        f"Input: {report.input}",
        f"Mode: {report.mode}",
        f"Resolved path: {report.resolved_path or '-'}",
        f"Revision: {report.revision or '-'}",
        f"Verdict: {report.verdict}",
        "",
        "Artifacts:",
    ]
    for artifact in report.artifacts.values():
        status = "present" if artifact.present else "missing"
        location = artifact.path or "-"
        lines.append(f"- {artifact.name}: {status} ({artifact.kind}) {location}")

    lines.append("")
    lines.append("Risk flags:")
    if report.risk_flags:
        for flag in report.risk_flags:
            lines.append(f"- {flag}")
    else:
        lines.append("- none")

    lines.append("")
    lines.append("Findings:")
    if report.findings:
        for finding in report.findings:
            lines.append(f"- [{finding.severity}] {finding.code}: {finding.message}")
    else:
        lines.append("- none")

    lines.append("")
    lines.append(f"Smoke command: {report.smoke_command}")
    return "\n".join(lines)
