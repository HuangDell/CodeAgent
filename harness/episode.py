"""Episode runner for local Code Agent tasks."""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
from collections.abc import Callable
from dataclasses import dataclass, field
from fnmatch import fnmatch
from pathlib import Path
from typing import Any

from harness.task_spec import TaskSpec, TestCommand


AgentCallable = Callable[[TaskSpec, Path, Path], Any]


@dataclass
class AgentRunResult:
    status: str = "submitted"
    data: dict[str, Any] = field(default_factory=dict)
    error: str = ""

    @classmethod
    def from_value(cls, value: dict[str, Any] | "AgentRunResult" | None) -> "AgentRunResult":
        if value is None:
            return cls()
        if isinstance(value, cls):
            return value
        status = str(value.get("status") or value.get("exit_status") or "submitted")
        return cls(status=status, data=dict(value), error=str(value.get("error", "")))

    def to_dict(self) -> dict[str, Any]:
        return {"status": self.status, "data": self.data, "error": self.error}


@dataclass
class CommandResult:
    command: str
    returncode: int
    output: str
    timeout_seconds: int
    elapsed_seconds: float
    timed_out: bool = False
    exception_info: str = ""

    @property
    def passed(self) -> bool:
        return self.returncode == 0 and not self.timed_out

    def to_dict(self) -> dict[str, Any]:
        return {
            "command": self.command,
            "returncode": self.returncode,
            "output": self.output,
            "timeout_seconds": self.timeout_seconds,
            "elapsed_seconds": self.elapsed_seconds,
            "timed_out": self.timed_out,
            "exception_info": self.exception_info,
            "passed": self.passed,
        }


@dataclass
class EpisodeRunnerConfig:
    output_dir: Path = Path("outputs/episodes")
    workspace_root: Path | None = None
    keep_workspace: bool = False
    max_output_chars: int = 12_000
    hide_hidden_tests_from_agent: bool = True
    hidden_test_dir_names: tuple[str, ...] = ("tests_hidden",)
    cleanup_untracked_scratch_files: bool = True
    scratch_file_globs: tuple[str, ...] = (
        "test_*.py",
        "*_test.py",
        "test.py",
        "tests.py",
        "repro*.py",
        "reproduce*.py",
        "debug*.py",
        "check*.py",
        "scratch*.py",
    )


@dataclass
class EpisodeResult:
    task_id: str
    status: str
    reward: float
    workspace_path: Path
    record_path: Path
    patch_path: Path
    trajectory_path: Path
    patch: str
    changed_files: list[str]
    policy_violations: list[str]
    tests: dict[str, CommandResult | None]
    agent: AgentRunResult
    metrics: dict[str, Any]

    def to_dict(self) -> dict[str, Any]:
        return {
            "task_id": self.task_id,
            "status": self.status,
            "reward": self.reward,
            "workspace_path": str(self.workspace_path),
            "record_path": str(self.record_path),
            "patch_path": str(self.patch_path),
            "trajectory_path": str(self.trajectory_path),
            "patch": self.patch,
            "changed_files": self.changed_files,
            "policy_violations": self.policy_violations,
            "tests": {name: result.to_dict() if result else None for name, result in self.tests.items()},
            "agent": self.agent.to_dict(),
            "metrics": self.metrics,
        }


class EpisodeRunner:
    """Run one TaskSpec in an isolated workspace copy.

    The MVP accepts an `agent` callback so that the task lifecycle can be tested
    before binding to mini-swe-agent or a live model backend.
    """

    def __init__(self, config: EpisodeRunnerConfig | None = None):
        self.config = config or EpisodeRunnerConfig()

    def run(self, task: TaskSpec, agent: AgentCallable | None = None) -> EpisodeResult:
        started_at = time.time()
        episode_dir = self._episode_dir(task)
        episode_dir.mkdir(parents=True, exist_ok=True)
        trajectory_path = episode_dir / "raw_trajectory.json"
        patch_path = episode_dir / "patch.diff"
        record_path = episode_dir / "episode.json"
        self._reset_episode_outputs(record_path, patch_path, trajectory_path)

        workspace_cm = self._workspace(task)
        workspace = workspace_cm.__enter__()
        agent_result = AgentRunResult(status="not_run")

        try:
            if agent:
                try:
                    agent_result = AgentRunResult.from_value(agent(task, workspace, trajectory_path))
                except Exception as exc:  # noqa: BLE001 - record agent errors in episode output
                    agent_result = AgentRunResult(status="agent_error", error=f"{type(exc).__name__}: {exc}")
            self._ensure_trajectory_file(task, trajectory_path, agent_result)
            scratch_files_removed = self._cleanup_untracked_scratch_files(task, workspace)
            patch = self._git_diff(workspace)
            changed_files = self._changed_files(workspace)
            policy_violations = self._policy_violations(task, changed_files, patch)
            patch_path.write_text(patch, encoding="utf-8")

            public_result = self._run_test(task.tests.public, workspace)
            if task.tests.hidden and self.config.hide_hidden_tests_from_agent:
                self._restore_hidden_tests(workspace)
            tests = {
                "public": public_result,
                "hidden": self._run_test(task.tests.hidden, workspace),
            }
            reward = self._reward(tests, policy_violations, agent_result)
            status = self._status(tests, policy_violations, agent_result)

            result = EpisodeResult(
                task_id=task.id,
                status=status,
                reward=reward,
                workspace_path=workspace,
                record_path=record_path,
                patch_path=patch_path,
                trajectory_path=trajectory_path,
                patch=patch,
                changed_files=changed_files,
                policy_violations=policy_violations,
                tests=tests,
                agent=agent_result,
                metrics={
                    "elapsed_seconds": time.time() - started_at,
                    "patch_bytes": len(patch.encode("utf-8")),
                    "changed_file_count": len(changed_files),
                    "scratch_files_removed": scratch_files_removed,
                    "scratch_file_count": len(scratch_files_removed),
                },
            )
            record_path.write_text(json.dumps(result.to_dict(), indent=2), encoding="utf-8")
            return result
        finally:
            workspace_cm.__exit__(None, None, None)

    def _episode_dir(self, task: TaskSpec) -> Path:
        return self.config.output_dir / self._safe_task_id(task.id)

    def _safe_task_id(self, task_id: str) -> str:
        return "".join(ch if ch.isalnum() or ch in {"-", "_", "."} else "_" for ch in task_id)

    def _reset_episode_outputs(self, *paths: Path) -> None:
        for path in paths:
            path.unlink(missing_ok=True)

    def _ensure_trajectory_file(self, task: TaskSpec, trajectory_path: Path, agent_result: AgentRunResult) -> None:
        if trajectory_path.exists():
            return
        trajectory = {
            "trajectory_format": "coder-runner-1.0",
            "info": {
                "task_id": task.id,
                "agent": agent_result.to_dict(),
                "note": "Agent did not write a raw trajectory; EpisodeRunner created this placeholder.",
            },
            "messages": [],
        }
        trajectory_path.write_text(json.dumps(trajectory, indent=2), encoding="utf-8")

    def _workspace(self, task: TaskSpec):
        root = self.config.workspace_root
        if root:
            root.mkdir(parents=True, exist_ok=True)
        temp_dir = Path(
            tempfile.mkdtemp(prefix=f"coder-{self._safe_task_id(task.id)}-", dir=str(root) if root else None)
        )
        workspace = temp_dir / "repo"

        class WorkspaceContext:
            def __enter__(self_nonlocal) -> Path:
                shutil.copytree(
                    task.repo.path,
                    workspace,
                    ignore=shutil.ignore_patterns(".git", "__pycache__", ".pytest_cache", "*.pyc", "*.pyo"),
                )
                if self.config.hide_hidden_tests_from_agent:
                    self._stash_hidden_tests(workspace)
                self._init_git(workspace)
                return workspace

            def __exit__(self_nonlocal, exc_type, exc, tb) -> None:
                if not self.config.keep_workspace:
                    shutil.rmtree(temp_dir, ignore_errors=True)

        return WorkspaceContext()

    def _hidden_tests_stash(self, workspace: Path) -> Path:
        return workspace.parent / "hidden_tests"

    def _stash_hidden_tests(self, workspace: Path) -> None:
        stash = self._hidden_tests_stash(workspace)
        hidden_names = set(self.config.hidden_test_dir_names)
        if not hidden_names:
            return
        candidates = [
            path
            for path in sorted(workspace.rglob("*"), key=lambda item: len(item.parts))
            if path.is_dir() and path.name in hidden_names
        ]
        for source in candidates:
            if not source.exists():
                continue
            relative = source.relative_to(workspace)
            target = stash / relative
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.move(str(source), str(target))

    def _restore_hidden_tests(self, workspace: Path) -> None:
        stash = self._hidden_tests_stash(workspace)
        if stash.exists():
            shutil.copytree(stash, workspace, dirs_exist_ok=True)

    def _init_git(self, workspace: Path) -> None:
        self._run_git(["init", "-q"], workspace)
        self._write_git_excludes(workspace)
        self._run_git(["add", "-A"], workspace)
        self._run_git(
            [
                "-c",
                "user.name=Coder Harness",
                "-c",
                "user.email=coder@example.invalid",
                "commit",
                "--allow-empty",
                "-qm",
                "baseline",
            ],
            workspace,
        )

    def _write_git_excludes(self, workspace: Path) -> None:
        exclude_path = workspace / ".git" / "info" / "exclude"
        exclude_path.write_text(
            "\n".join(
                [
                    "__pycache__/",
                    "*.py[cod]",
                    "*.pyo",
                    ".pytest_cache/",
                    "",
                ]
            ),
            encoding="utf-8",
        )

    def _run_git(self, args: list[str], cwd: Path) -> str:
        result = subprocess.run(
            ["git", *args],
            cwd=cwd,
            text=True,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            check=True,
        )
        return result.stdout

    def _git_diff(self, workspace: Path) -> str:
        self._mark_untracked_for_diff(workspace)
        return self._run_git(["diff", "--binary"], workspace)

    def _changed_files(self, workspace: Path) -> list[str]:
        self._mark_untracked_for_diff(workspace)
        output = self._run_git(["diff", "--name-only"], workspace)
        return [line.strip() for line in output.splitlines() if line.strip()]

    def _mark_untracked_for_diff(self, workspace: Path) -> None:
        self._run_git(["add", "-N", "."], workspace)

    def _cleanup_untracked_scratch_files(self, task: TaskSpec, workspace: Path) -> list[str]:
        if not self.config.cleanup_untracked_scratch_files:
            return []
        output = self._run_git(["ls-files", "--others", "--exclude-standard"], workspace)
        removed: list[str] = []
        for line in output.splitlines():
            relative = line.strip()
            if not relative:
                continue
            path = Path(relative)
            if len(path.parts) != 1:
                continue
            if self._path_allowed(task, relative):
                continue
            if not any(fnmatch(relative, pattern) for pattern in self.config.scratch_file_globs):
                continue
            target = workspace / path
            if target.is_file() or target.is_symlink():
                target.unlink()
                removed.append(relative)
        return removed

    def _run_test(self, test: TestCommand | None, workspace: Path) -> CommandResult | None:
        if test is None:
            return None
        started_at = time.time()
        env = os.environ.copy()
        env.update(
            {
                "PAGER": "cat",
                "MANPAGER": "cat",
                "PIP_PROGRESS_BAR": "off",
                "TQDM_DISABLE": "1",
                "PYTHON": sys.executable,
                "CODER_PYTHON": sys.executable,
                "PYTHONDONTWRITEBYTECODE": "1",
            }
        )
        try:
            completed = subprocess.run(
                test.command,
                shell=True,
                cwd=workspace,
                env=env,
                text=True,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                timeout=test.timeout_seconds,
                encoding="utf-8",
                errors="replace",
            )
            output = _truncate(completed.stdout, self.config.max_output_chars)
            return CommandResult(
                command=test.command,
                returncode=completed.returncode,
                output=output,
                timeout_seconds=test.timeout_seconds,
                elapsed_seconds=time.time() - started_at,
            )
        except subprocess.TimeoutExpired as exc:
            output = exc.output or ""
            if isinstance(output, bytes):
                output = output.decode("utf-8", errors="replace")
            return CommandResult(
                command=test.command,
                returncode=-1,
                output=_truncate(output, self.config.max_output_chars),
                timeout_seconds=test.timeout_seconds,
                elapsed_seconds=time.time() - started_at,
                timed_out=True,
                exception_info=f"Timed out after {test.timeout_seconds} seconds",
            )
        except Exception as exc:  # noqa: BLE001 - record execution errors
            return CommandResult(
                command=test.command,
                returncode=-1,
                output="",
                timeout_seconds=test.timeout_seconds,
                elapsed_seconds=time.time() - started_at,
                exception_info=f"{type(exc).__name__}: {exc}",
            )

    def _policy_violations(self, task: TaskSpec, changed_files: list[str], patch: str) -> list[str]:
        violations: list[str] = []
        patch_bytes = len(patch.encode("utf-8"))
        if patch_bytes > task.workspace.max_patch_bytes:
            violations.append(f"patch_too_large:{patch_bytes}>{task.workspace.max_patch_bytes}")

        allowed_paths = tuple(path.rstrip("/") + "/" for path in task.workspace.allowed_paths)
        if allowed_paths:
            for path in changed_files:
                if not self._path_allowed(task, path):
                    violations.append(f"changed_path_not_allowed:{path}")

        if not task.policy.allow_modify_tests:
            for path in changed_files:
                parts = Path(path).parts
                if any(part == "tests" or part.startswith("tests_") for part in parts) or path.startswith("test_"):
                    violations.append(f"modified_tests:{path}")

        return violations

    def _path_allowed(self, task: TaskSpec, path: str) -> bool:
        allowed_paths = tuple(path.rstrip("/") + "/" for path in task.workspace.allowed_paths)
        if not allowed_paths:
            return True
        normalized = path.strip("/")
        return any(normalized == prefix.rstrip("/") or normalized.startswith(prefix) for prefix in allowed_paths)

    def _reward(
        self,
        tests: dict[str, CommandResult | None],
        policy_violations: list[str],
        agent_result: AgentRunResult,
    ) -> float:
        reward = 0.0
        public_passed = bool(tests["public"] and tests["public"].passed)
        hidden_passed = bool(tests["hidden"] and tests["hidden"].passed)
        if public_passed:
            reward += 0.2
        if public_passed and hidden_passed:
            reward += 1.0
        if policy_violations:
            reward -= 1.0
        if agent_result.status == "agent_error":
            reward -= 0.5
        return reward

    def _status(
        self,
        tests: dict[str, CommandResult | None],
        policy_violations: list[str],
        agent_result: AgentRunResult,
    ) -> str:
        if agent_result.status == "agent_error":
            return "agent_error"
        if policy_violations:
            return "policy_violation"
        public_passed = bool(tests["public"] and tests["public"].passed)
        hidden_passed = tests["hidden"] is None or tests["hidden"].passed
        if not (public_passed and hidden_passed):
            return "failed"
        if not _agent_submitted(agent_result):
            return "passed_unsubmitted"
        return "passed"


def _truncate(text: str, max_chars: int) -> str:
    if len(text) <= max_chars:
        return text
    half = max_chars // 2
    return text[:half] + "\n...[truncated]...\n" + text[-half:]


def _agent_submitted(agent_result: AgentRunResult) -> bool:
    status = agent_result.status.lower()
    exit_status = str(agent_result.data.get("exit_status", "")).lower()
    return status == "submitted" or exit_status == "submitted"
