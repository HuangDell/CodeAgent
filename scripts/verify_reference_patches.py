#!/usr/bin/env python3
"""Apply benchmark reference patches in temp workspaces and run their tests."""

from __future__ import annotations

import argparse
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from harness.task_spec import TaskSpec


def main() -> int:
    args = parse_args()
    tasks = discover_tasks(args)
    if not tasks:
        raise SystemExit("No tasks selected.")

    failures: list[str] = []
    temp_root = tempfile.mkdtemp(prefix="reference-patches-", dir=args.workspace_root)
    temp_root_path = Path(temp_root)
    print(f"Workspace root: {temp_root_path}")

    try:
        for task in tasks:
            ok = verify_task(task, temp_root_path, keep_workspace=args.keep_workspace)
            if not ok:
                failures.append(task.id)
    finally:
        if not args.keep_workspace:
            shutil.rmtree(temp_root_path, ignore_errors=True)

    if failures:
        print("\nFailed reference patches:")
        for task_id in failures:
            print(f"- {task_id}")
        return 1

    print(f"\nAll {len(tasks)} reference patches applied and passed public+hidden tests.")
    return 0


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--benchmark-root", type=Path, default=Path("tasks/benchmarks"))
    parser.add_argument(
        "--suite",
        action="append",
        default=[],
        help="Benchmark suite to verify. Defaults to trace. Repeatable.",
    )
    parser.add_argument("--task-id", action="append", default=[])
    parser.add_argument("--workspace-root", type=Path, default=None)
    parser.add_argument("--keep-workspace", action="store_true")
    return parser.parse_args()


def discover_tasks(args: argparse.Namespace) -> list[TaskSpec]:
    root = args.benchmark_root.resolve()
    specs = [TaskSpec.from_file(path) for path in sorted(root.rglob("task.json"))]

    suites = set(args.suite or ["trace"])
    specs = [task for task in specs if task.metadata.get("benchmark") in suites]
    if args.task_id:
        wanted = set(args.task_id)
        specs = [task for task in specs if task.id in wanted]
    return specs


def verify_task(task: TaskSpec, temp_root: Path, *, keep_workspace: bool) -> bool:
    if task.source_path is None:
        print(f"[fail] {task.id}: missing source_path")
        return False

    patch_path = task.source_path.parent / "reference.patch"
    if not patch_path.exists():
        print(f"[fail] {task.id}: missing {patch_path}")
        return False

    workspace = temp_root / task.id
    shutil.copytree(task.repo.path, workspace, ignore=ignore_workspace_noise)

    print(f"\n[{task.id}] applying {patch_path}")
    apply_result = subprocess.run(
        ["git", "apply", "--whitespace=nowarn", str(patch_path)],
        cwd=workspace,
        text=True,
        capture_output=True,
        check=False,
    )
    if apply_result.returncode != 0:
        print("[fail] patch apply failed")
        print_output(apply_result)
        return False

    public_ok = run_test(
        "public",
        task.tests.public.command,
        task.tests.public.timeout_seconds,
        workspace,
    )
    hidden_ok = True
    if task.tests.hidden is not None:
        hidden_ok = run_test(
            "hidden",
            task.tests.hidden.command,
            task.tests.hidden.timeout_seconds,
            workspace,
        )

    if public_ok and hidden_ok:
        print(f"[pass] {task.id}")
    elif keep_workspace:
        print(f"[debug] kept workspace: {workspace}")
    return public_ok and hidden_ok


def ignore_workspace_noise(_directory: str, names: list[str]) -> set[str]:
    return {
        name
        for name in names
        if name in {"__pycache__", ".pytest_cache"} or name.endswith(".pyc")
    }


def run_test(label: str, command: str, timeout_seconds: int, cwd: Path) -> bool:
    env = os.environ.copy()
    env.setdefault("PYTHONDONTWRITEBYTECODE", "1")
    env["PYTHON"] = sys.executable
    result = subprocess.run(
        command,
        cwd=cwd,
        shell=True,
        env=env,
        text=True,
        capture_output=True,
        timeout=timeout_seconds,
        check=False,
    )
    if result.returncode == 0:
        print(f"[ok] {label}: {command}")
        return True

    print(f"[fail] {label}: {command}")
    print_output(result)
    return False


def print_output(result: subprocess.CompletedProcess[str]) -> None:
    if result.stdout:
        print(result.stdout.rstrip())
    if result.stderr:
        print(result.stderr.rstrip(), file=sys.stderr)


if __name__ == "__main__":
    raise SystemExit(main())
