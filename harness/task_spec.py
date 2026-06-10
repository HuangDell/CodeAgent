"""TaskSpec schema and loader."""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any


@dataclass(frozen=True)
class RepoSpec:
    source: str
    path: Path
    base_commit: str | None = None

    @classmethod
    def from_dict(cls, data: dict[str, Any], *, base_dir: Path) -> "RepoSpec":
        path = Path(data["path"])
        if not path.is_absolute():
            path = (base_dir / path).resolve()
        return cls(
            source=str(data.get("source", "local")),
            path=path,
            base_commit=data.get("base_commit"),
        )


@dataclass(frozen=True)
class WorkspaceSpec:
    timeout_seconds: int = 30
    max_steps: int = 30
    max_patch_bytes: int = 50_000
    allowed_paths: tuple[str, ...] = ()

    @classmethod
    def from_dict(cls, data: dict[str, Any] | None) -> "WorkspaceSpec":
        data = data or {}
        return cls(
            timeout_seconds=int(data.get("timeout_seconds", 30)),
            max_steps=int(data.get("max_steps", 30)),
            max_patch_bytes=int(data.get("max_patch_bytes", 50_000)),
            allowed_paths=tuple(str(path).strip("/") for path in data.get("allowed_paths", [])),
        )


@dataclass(frozen=True)
class TestCommand:
    command: str
    timeout_seconds: int = 30

    @classmethod
    def from_dict(cls, data: dict[str, Any] | str) -> "TestCommand":
        if isinstance(data, str):
            return cls(command=data)
        return cls(
            command=str(data["command"]),
            timeout_seconds=int(data.get("timeout_seconds", 30)),
        )


@dataclass(frozen=True)
class TestsSpec:
    public: TestCommand | None = None
    hidden: TestCommand | None = None

    @classmethod
    def from_dict(cls, data: dict[str, Any] | None) -> "TestsSpec":
        data = data or {}
        public = TestCommand.from_dict(data["public"]) if data.get("public") else None
        hidden = TestCommand.from_dict(data["hidden"]) if data.get("hidden") else None
        return cls(public=public, hidden=hidden)


@dataclass(frozen=True)
class PolicySpec:
    allow_network: bool = False
    allow_shell: bool = False
    allow_modify_tests: bool = False

    @classmethod
    def from_dict(cls, data: dict[str, Any] | None) -> "PolicySpec":
        data = data or {}
        return cls(
            allow_network=bool(data.get("allow_network", False)),
            allow_shell=bool(data.get("allow_shell", False)),
            allow_modify_tests=bool(data.get("allow_modify_tests", False)),
        )


@dataclass(frozen=True)
class TaskSpec:
    id: str
    language: str
    task_type: str
    repo: RepoSpec
    problem_statement: str
    workspace: WorkspaceSpec = field(default_factory=WorkspaceSpec)
    tests: TestsSpec = field(default_factory=TestsSpec)
    policy: PolicySpec = field(default_factory=PolicySpec)
    metadata: dict[str, Any] = field(default_factory=dict)
    source_path: Path | None = None

    @classmethod
    def from_dict(cls, data: dict[str, Any], *, base_dir: Path | None = None) -> "TaskSpec":
        base_dir = (base_dir or Path.cwd()).resolve()
        spec = cls(
            id=str(data["id"]),
            language=str(data.get("language", "python")),
            task_type=str(data.get("task_type", "bugfix")),
            repo=RepoSpec.from_dict(data["repo"], base_dir=base_dir),
            problem_statement=str(data["problem_statement"]),
            workspace=WorkspaceSpec.from_dict(data.get("workspace")),
            tests=TestsSpec.from_dict(data.get("tests")),
            policy=PolicySpec.from_dict(data.get("policy")),
            metadata=dict(data.get("metadata", {})),
        )
        spec.validate()
        return spec

    @classmethod
    def from_file(cls, path: str | Path) -> "TaskSpec":
        spec_path = Path(path).resolve()
        data = _load_mapping(spec_path)
        spec = cls.from_dict(data, base_dir=spec_path.parent)
        return cls(
            id=spec.id,
            language=spec.language,
            task_type=spec.task_type,
            repo=spec.repo,
            problem_statement=spec.problem_statement,
            workspace=spec.workspace,
            tests=spec.tests,
            policy=spec.policy,
            metadata=spec.metadata,
            source_path=spec_path,
        )

    def validate(self) -> None:
        if not self.id.strip():
            raise ValueError("TaskSpec.id must not be empty")
        if self.repo.source != "local":
            raise ValueError(f"Only local repos are supported in MVP, got {self.repo.source!r}")
        if not self.repo.path.exists() or not self.repo.path.is_dir():
            raise ValueError(f"Repo path does not exist or is not a directory: {self.repo.path}")
        if not self.problem_statement.strip():
            raise ValueError("TaskSpec.problem_statement must not be empty")
        if not self.tests.public:
            raise ValueError("TaskSpec.tests.public is required in MVP")
        if self.workspace.max_steps <= 0:
            raise ValueError("TaskSpec.workspace.max_steps must be positive")
        if self.workspace.max_patch_bytes <= 0:
            raise ValueError("TaskSpec.workspace.max_patch_bytes must be positive")

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "language": self.language,
            "task_type": self.task_type,
            "repo": {
                "source": self.repo.source,
                "path": str(self.repo.path),
                "base_commit": self.repo.base_commit,
            },
            "problem_statement": self.problem_statement,
            "workspace": {
                "timeout_seconds": self.workspace.timeout_seconds,
                "max_steps": self.workspace.max_steps,
                "max_patch_bytes": self.workspace.max_patch_bytes,
                "allowed_paths": list(self.workspace.allowed_paths),
            },
            "tests": {
                "public": _test_to_dict(self.tests.public),
                "hidden": _test_to_dict(self.tests.hidden),
            },
            "policy": {
                "allow_network": self.policy.allow_network,
                "allow_shell": self.policy.allow_shell,
                "allow_modify_tests": self.policy.allow_modify_tests,
            },
            "metadata": self.metadata,
            "source_path": str(self.source_path) if self.source_path else None,
        }


def _test_to_dict(test: TestCommand | None) -> dict[str, Any] | None:
    if test is None:
        return None
    return {"command": test.command, "timeout_seconds": test.timeout_seconds}


def _load_mapping(path: Path) -> dict[str, Any]:
    if path.suffix == ".json":
        return json.loads(path.read_text(encoding="utf-8"))
    if path.suffix in {".yaml", ".yml"}:
        try:
            import yaml  # type: ignore[import-not-found]
        except ImportError as exc:
            raise RuntimeError("Loading YAML TaskSpec files requires PyYAML") from exc
        data = yaml.safe_load(path.read_text(encoding="utf-8"))
        if not isinstance(data, dict):
            raise ValueError(f"TaskSpec file must contain a mapping: {path}")
        return data
    raise ValueError(f"Unsupported TaskSpec extension: {path.suffix}")
