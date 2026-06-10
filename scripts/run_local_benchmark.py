#!/usr/bin/env python3
"""Run local lightweight benchmark tasks and summarize results."""

from __future__ import annotations

import argparse
import json
import time
from collections import Counter
from pathlib import Path
from typing import Any

import sys

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from harness.agents.mock import metadata_mock_agent
from harness.agents.mini_swe_agent import MiniSweAgentAdapter
from harness.episode import EpisodeRunner, EpisodeRunnerConfig, EpisodeResult
from harness.task_spec import TaskSpec


def main() -> int:
    args = parse_args()
    tasks = discover_tasks(args)
    if not tasks:
        raise SystemExit("No benchmark tasks selected.")

    run_dir = args.output_dir / args.run_id
    episodes_dir = run_dir / "episodes"
    run_dir.mkdir(parents=True, exist_ok=True)
    (run_dir / "episodes.jsonl").unlink(missing_ok=True)
    (run_dir / "summary.json").unlink(missing_ok=True)
    (run_dir / "selected_tasks.json").write_text(
        json.dumps([str(task.source_path) for task in tasks], indent=2),
        encoding="utf-8",
    )

    runner = EpisodeRunner(
        EpisodeRunnerConfig(
            output_dir=episodes_dir,
            workspace_root=args.workspace_root,
            keep_workspace=args.keep_workspace,
            max_output_chars=args.max_output_chars,
            hide_hidden_tests_from_agent=not args.expose_hidden_tests_to_agent,
        )
    )
    agent = build_agent(args)

    records: list[dict[str, Any]] = []
    started_at = time.time()
    for index, task in enumerate(tasks, start=1):
        print(f"[{index}/{len(tasks)}] Running {task.id}", flush=True)
        try:
            result = runner.run(task, agent)
            records.append(record_from_result(task, result))
        except Exception as exc:  # noqa: BLE001 - keep batch runs moving by default
            record = {
                "task_id": task.id,
                "status": "runner_error",
                "error": f"{type(exc).__name__}: {exc}",
                "metadata": task.metadata,
                "source_path": str(task.source_path),
            }
            records.append(record)
            print(f"[error] {task.id}: {record['error']}", file=sys.stderr, flush=True)
            if args.fail_fast:
                raise

        append_jsonl(run_dir / "episodes.jsonl", records[-1])

    summary = summarize(records, elapsed_seconds=time.time() - started_at)
    (run_dir / "summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")

    print(json.dumps(summary, indent=2))
    print(f"Run directory: {run_dir}")
    if args.fail_on_incomplete and summary["status_counts"].get("passed", 0) != summary["total"]:
        return 1
    return 0


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--benchmark-root", type=Path, default=Path("tasks/benchmarks"))
    parser.add_argument("--suite", action="append", default=[], help="Benchmark suite, e.g. smoke or local_python.")
    parser.add_argument("--difficulty", action="append", default=[], help="Difficulty filter, e.g. easy/medium/hard.")
    parser.add_argument("--task-id", action="append", default=[], help="Run a specific task id. Repeatable.")
    parser.add_argument("--start", type=int, default=0)
    parser.add_argument("--limit", type=int, default=0, help="Maximum number of tasks to run. 0 means all.")

    parser.add_argument("--output-dir", type=Path, default=Path("outputs/local_benchmark"))
    parser.add_argument("--run-id", default=time.strftime("%Y%m%d-%H%M%S"))
    parser.add_argument("--workspace-root", type=Path, default=None)
    parser.add_argument("--keep-workspace", action="store_true")
    parser.add_argument("--max-output-chars", type=int, default=12_000)
    parser.add_argument("--expose-hidden-tests-to-agent", action="store_true")
    parser.add_argument("--fail-fast", action="store_true")
    parser.add_argument("--fail-on-incomplete", action="store_true")

    parser.add_argument("--agent", choices=["mock", "mini"], default="mini")
    parser.add_argument("--model", default=None, help="mini-swe-agent model, e.g. openai/Qwen3.")
    parser.add_argument("--model-class", default="litellm_textbased")
    parser.add_argument("--agent-class", default="default")
    parser.add_argument("--environment-class", default="local")
    parser.add_argument("--config", action="append", default=None)
    parser.add_argument("--max-steps", type=int, default=None, help="Override TaskSpec max_steps for mini-swe-agent.")
    parser.add_argument("--format-error-limit", type=int, default=3)
    parser.add_argument("--cost-limit", type=float, default=None)
    parser.add_argument("--wall-time-limit-seconds", type=int, default=None)
    parser.add_argument("--model-kwarg", action="append", default=[])
    return parser.parse_args()


def discover_tasks(args: argparse.Namespace) -> list[TaskSpec]:
    root = args.benchmark_root.resolve()
    specs = [TaskSpec.from_file(path) for path in sorted(root.rglob("task.json"))]

    if args.suite:
        suites = set(args.suite)
        specs = [task for task in specs if task.metadata.get("benchmark") in suites]
    if args.difficulty:
        difficulties = set(args.difficulty)
        specs = [task for task in specs if task.metadata.get("difficulty") in difficulties]
    if args.task_id:
        wanted = set(args.task_id)
        specs = [task for task in specs if task.id in wanted]
    if args.start:
        specs = specs[args.start :]
    if args.limit > 0:
        specs = specs[: args.limit]
    return specs


def build_agent(args: argparse.Namespace):
    if args.agent == "mock":
        return metadata_mock_agent
    return MiniSweAgentAdapter(
        model_name=args.model,
        model_class=args.model_class,
        agent_class=args.agent_class,
        environment_class=args.environment_class,
        config_specs=args.config or ["mini_textbased.yaml"],
        step_limit=args.max_steps,
        format_error_limit=args.format_error_limit,
        cost_limit=args.cost_limit,
        wall_time_limit_seconds=args.wall_time_limit_seconds,
        model_kwargs=parse_key_values(args.model_kwarg),
    )


def parse_key_values(values: list[str]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for value in values:
        key, raw = value.split("=", 1)
        try:
            result[key] = json.loads(raw)
        except json.JSONDecodeError:
            result[key] = raw
    return result


def record_from_result(task: TaskSpec, result: EpisodeResult) -> dict[str, Any]:
    return {
        "task_id": result.task_id,
        "status": result.status,
        "reward": result.reward,
        "agent_status": result.agent.status,
        "agent": result.agent.to_dict(),
        "changed_files": result.changed_files,
        "policy_violations": result.policy_violations,
        "record_path": str(result.record_path),
        "patch_path": str(result.patch_path),
        "trajectory_path": str(result.trajectory_path),
        "metrics": result.metrics,
        "trajectory_stats": trajectory_stats(result.trajectory_path),
        "tests": {
            name: None
            if command_result is None
            else {
                "passed": command_result.passed,
                "returncode": command_result.returncode,
                "timed_out": command_result.timed_out,
                "elapsed_seconds": command_result.elapsed_seconds,
            }
            for name, command_result in result.tests.items()
        },
        "metadata": task.metadata,
        "source_path": str(task.source_path),
    }


def summarize(records: list[dict[str, Any]], *, elapsed_seconds: float) -> dict[str, Any]:
    status_counts = Counter(record["status"] for record in records)
    agent_status_counts = Counter(record.get("agent_status", "") for record in records)
    difficulty_counts = Counter(record.get("metadata", {}).get("difficulty", "unknown") for record in records)
    total_api_calls = 0
    api_call_records = 0
    for record in records:
        api_calls = record.get("trajectory_stats", {}).get("api_calls")
        if api_calls is not None:
            api_call_records += 1
            total_api_calls += int(api_calls)
    return {
        "total": len(records),
        "status_counts": dict(status_counts),
        "agent_status_counts": dict(agent_status_counts),
        "difficulty_counts": dict(difficulty_counts),
        "policy_violation_count": sum(bool(record.get("policy_violations")) for record in records),
        "elapsed_seconds": elapsed_seconds,
        "avg_elapsed_seconds": elapsed_seconds / len(records) if records else 0.0,
        "records_with_api_calls": api_call_records,
        "api_calls_total": total_api_calls,
        "avg_api_calls": total_api_calls / api_call_records if api_call_records else 0.0,
    }


def trajectory_stats(path: Path) -> dict[str, Any]:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except Exception:  # noqa: BLE001 - metrics should not break benchmark runs
        return {}
    model_stats = data.get("info", {}).get("model_stats", {})
    stats: dict[str, Any] = {}
    if "api_calls" in model_stats:
        stats["api_calls"] = model_stats["api_calls"]
    if "instance_cost" in model_stats:
        stats["instance_cost"] = model_stats["instance_cost"]
    return stats


def append_jsonl(path: Path, row: dict[str, Any]) -> None:
    with path.open("a", encoding="utf-8") as file:
        file.write(json.dumps(row, ensure_ascii=False, default=str) + "\n")


if __name__ == "__main__":
    raise SystemExit(main())
