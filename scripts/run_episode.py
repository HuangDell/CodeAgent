#!/usr/bin/env python3
"""Run one local Code Agent episode."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from harness.agents.mock import metadata_mock_agent
from harness.agents.mini_swe_agent import MiniSweAgentAdapter
from harness.episode import EpisodeRunner, EpisodeRunnerConfig
from harness.task_spec import TaskSpec


def main() -> int:
    args = parse_args()
    task = TaskSpec.from_file(args.task)
    runner = EpisodeRunner(
        EpisodeRunnerConfig(
            output_dir=args.output_dir,
            workspace_root=args.workspace_root,
            keep_workspace=args.keep_workspace,
            max_output_chars=args.max_output_chars,
            hide_hidden_tests_from_agent=not args.expose_hidden_tests_to_agent,
        )
    )
    result = runner.run(task, build_agent(args))
    print(
        json.dumps(
            {
                "task_id": result.task_id,
                "status": result.status,
                "reward": result.reward,
                "changed_files": result.changed_files,
                "policy_violations": result.policy_violations,
                "record_path": str(result.record_path),
                "patch_path": str(result.patch_path),
                "trajectory_path": str(result.trajectory_path),
                "tests": {
                    name: None
                    if command_result is None
                    else {
                        "passed": command_result.passed,
                        "returncode": command_result.returncode,
                        "timed_out": command_result.timed_out,
                    }
                    for name, command_result in result.tests.items()
                },
            },
            indent=2,
        )
    )
    return 0 if result.status == "passed" else 1


def build_agent(args: argparse.Namespace):
    if args.agent == "mock":
        return metadata_mock_agent
    if args.agent == "mini":
        model_kwargs = parse_key_values(args.model_kwarg)
        return MiniSweAgentAdapter(
            model_name=args.model,
            model_class=args.model_class,
            agent_class=args.agent_class,
            environment_class=args.environment_class,
            config_specs=args.config or ["mini.yaml"],
            step_limit=args.step_limit,
            format_error_limit=args.format_error_limit,
            cost_limit=args.cost_limit,
            wall_time_limit_seconds=args.wall_time_limit_seconds,
            model_kwargs=model_kwargs,
        )
    raise ValueError(f"Unknown agent: {args.agent}")


def parse_key_values(values: list[str]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for value in values:
        key, raw = value.split("=", 1)
        try:
            result[key] = json.loads(raw)
        except json.JSONDecodeError:
            result[key] = raw
    return result


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--task", type=Path, required=True, help="Path to a TaskSpec JSON/YAML file.")
    parser.add_argument("--agent", choices=["mock", "mini"], default="mock", help="Agent backend to run.")
    parser.add_argument("--output-dir", type=Path, default=Path("outputs/episodes"))
    parser.add_argument("--workspace-root", type=Path, default=None)
    parser.add_argument("--keep-workspace", action="store_true")
    parser.add_argument("--max-output-chars", type=int, default=12_000)
    parser.add_argument("--expose-hidden-tests-to-agent", action="store_true")

    parser.add_argument("--model", default=None, help="mini-swe-agent model name.")
    parser.add_argument("--model-class", default="litellm", help="mini-swe-agent model class.")
    parser.add_argument("--agent-class", default="default", help="mini-swe-agent agent class.")
    parser.add_argument("--environment-class", default="local", help="mini-swe-agent environment class.")
    parser.add_argument("--config", action="append", default=None, help="mini-swe-agent config spec.")
    parser.add_argument("--step-limit", type=int, default=None)
    parser.add_argument("--format-error-limit", type=int, default=3)
    parser.add_argument("--cost-limit", type=float, default=None)
    parser.add_argument("--wall-time-limit-seconds", type=int, default=None)
    parser.add_argument(
        "--model-kwarg",
        action="append",
        default=[],
        help="Extra model kwarg as key=value. Values are parsed as JSON when possible.",
    )
    return parser.parse_args()


if __name__ == "__main__":
    raise SystemExit(main())
