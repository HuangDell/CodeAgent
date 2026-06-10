#!/usr/bin/env python3
"""Analyze local benchmark outputs without rerunning episodes."""

from __future__ import annotations

import argparse
import csv
import json
import re
import sys
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from harness.task_spec import TaskSpec


COMPLETE_MARKER = "COMPLETE_TASK_AND_SUBMIT_FINAL_OUTPUT"
COMPLETE_COMMAND = f"echo {COMPLETE_MARKER}"
COMMAND_BLOCK_RE = re.compile(r"```(?:mswea_bash_command|bash|sh|shell)?\s*\n(.*?)```", re.DOTALL)
READ_COMMAND_RE = re.compile(r"(^|\s)(ls|find|rg|grep|cat|sed|nl|head|tail|python\s+-m\s+pytest\s+--collect-only)\b")
TEST_COMMAND_RE = re.compile(r"(pytest|unittest|tests_public|tests_hidden|test_.*\.py|python\s+-m\s+pytest)")
EDIT_COMMAND_RE = re.compile(
    r"(sed\s+-i|apply_patch|cat\s+<<|tee\s+|>\s*[\w./-]+|>>\s*[\w./-]+|"
    r"write_text\(|open\([^)]*,\s*['\"]w|perl\s+-pi)"
)
CAPABILITY_SLICE_TASK_IDS = {
    "local_python__medium_atomic_order_allocation__001",
    "local_python__medium_key_normalization__001",
    "local_python__medium_original_order_metrics__001",
    "local_python__medium_pattern_precedence__001",
    "local_python__medium_rejected_transfer_state__001",
    "local_python__medium_reservation_rollback__001",
    "local_python__medium_route_specificity__001",
    "local_python__medium_slug_tokenization__001",
    "local_python__medium_transactional_replay__001",
    "local_python__medium_unsorted_window_counts__001",
}


@dataclass
class CommandEvent:
    index: int
    command: str
    returncode: int | None = None
    exception_info: str = ""
    observation: str = ""


@dataclass
class TrajectoryAnalysis:
    path: str = ""
    api_calls: int | None = None
    instance_cost: float | None = None
    exit_status: str = ""
    message_count: int = 0
    assistant_message_count: int = 0
    observation_count: int = 0
    command_count: int = 0
    unique_command_count: int = 0
    duplicate_command_count: int = 0
    repeated_last_command_count: int = 0
    read_command_count: int = 0
    edit_command_count: int = 0
    test_command_count: int = 0
    submit_command_seen: bool = False
    format_error_count: int = 0
    format_error_response_count: int = 0
    last_format_error_response_excerpt: str = ""
    nonzero_command_count: int = 0
    exception_count: int = 0
    first_edit_call: int | None = None
    last_edit_call: int | None = None
    first_test_call: int | None = None
    last_test_call: int | None = None
    calls_after_last_edit: int | None = None
    commands_after_last_edit: int | None = None
    last_command: str = ""
    last_observation_excerpt: str = ""
    commands: list[CommandEvent] = field(default_factory=list)


@dataclass
class TaskAnalysis:
    record: dict[str, Any]
    task: TaskSpec | None
    trajectory: TrajectoryAnalysis
    max_steps: int | None
    allowed_paths: list[str]
    budget_ratio: float | None
    hit_step_limit: bool
    likely_failure: str
    evidence: list[str]


def main() -> int:
    args = parse_args()
    input_path = resolve_input_path(args.input)
    records = load_records(input_path)
    if not records:
        raise SystemExit(f"No episode records found in {input_path}")

    output_dir = args.output_dir or default_output_dir(input_path)
    output_dir.mkdir(parents=True, exist_ok=True)

    search_roots = record_search_roots(input_path)
    analyses = [analyze_record(record, search_roots=search_roots) for record in records]
    summary = build_summary(analyses)

    write_csv(output_dir / "task_analysis.csv", analyses)
    write_failure_template(output_dir / "failure_taxonomy_template.jsonl", analyses)
    report = render_report(summary, analyses, input_path=input_path, output_dir=output_dir)
    report_path = output_dir / "report.md"
    report_path.write_text(report, encoding="utf-8")

    print(f"Wrote analysis report: {report_path}")
    print(f"Wrote per-task CSV: {output_dir / 'task_analysis.csv'}")
    print(f"Wrote failure taxonomy template: {output_dir / 'failure_taxonomy_template.jsonl'}")
    print(json.dumps(summary["topline"], indent=2, ensure_ascii=False))
    return 0


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "input",
        nargs="?",
        type=Path,
        default=None,
        help="Benchmark run directory or episodes.jsonl. Defaults to latest outputs/local_benchmark run.",
    )
    parser.add_argument("--output-dir", type=Path, default=None, help="Directory for report/CSV/JSONL outputs.")
    return parser.parse_args()


def resolve_input_path(path: Path | None) -> Path:
    if path is not None:
        resolved = path.resolve()
        if resolved.is_dir():
            candidate = resolved / "episodes.jsonl"
            if candidate.exists():
                return candidate
            raise SystemExit(f"Run directory does not contain episodes.jsonl: {resolved}")
        return resolved

    benchmark_root = ROOT / "outputs" / "local_benchmark"
    candidates = sorted(
        (candidate for candidate in benchmark_root.glob("*/episodes.jsonl") if candidate.is_file()),
        key=lambda item: item.stat().st_mtime,
        reverse=True,
    )
    if not candidates:
        raise SystemExit(
            "No local benchmark run found. Pass a run directory or episodes.jsonl explicitly, "
            "for example: scripts/analyze_local_benchmark.py outputs/local_benchmark/<run-id>"
        )
    return candidates[0]


def default_output_dir(input_path: Path) -> Path:
    if input_path.name == "episodes.jsonl":
        return input_path.parent / "analysis"
    return input_path.with_suffix("") / "analysis"


def load_records(path: Path) -> list[dict[str, Any]]:
    records: list[dict[str, Any]] = []
    with path.open(encoding="utf-8") as file:
        for line_number, line in enumerate(file, start=1):
            line = line.strip()
            if not line:
                continue
            try:
                record = json.loads(line)
            except json.JSONDecodeError as exc:
                raise SystemExit(f"Invalid JSON on {path}:{line_number}: {exc}") from exc
            if not isinstance(record, dict):
                raise SystemExit(f"Expected object on {path}:{line_number}")
            records.append(record)
    return records


def analyze_record(record: dict[str, Any], *, search_roots: list[Path] | None = None) -> TaskAnalysis:
    task = load_task(record)
    trajectory_path = resolve_record_path(record.get("trajectory_path"), search_roots=search_roots)
    trajectory = analyze_trajectory(trajectory_path)
    max_steps = task.workspace.max_steps if task else None
    allowed_paths = list(task.workspace.allowed_paths) if task else []
    api_calls = trajectory.api_calls
    if api_calls is None:
        api_calls = nested_int(record, "trajectory_stats", "api_calls")
        trajectory.api_calls = api_calls
    if trajectory.instance_cost is None:
        trajectory.instance_cost = nested_float(record, "trajectory_stats", "instance_cost")
    if not trajectory.exit_status:
        trajectory.exit_status = str(nested_get(record, "agent", "data", "exit_status", default="") or "")
    format_error_count = nested_int(record, "agent", "data", "format_error_count")
    if format_error_count is not None:
        trajectory.format_error_count = max(trajectory.format_error_count, format_error_count)
    budget_ratio = api_calls / max_steps if api_calls is not None and max_steps else None
    hit_step_limit = bool(
        record.get("agent_status") == "LimitsExceeded"
        and api_calls is not None
        and max_steps is not None
        and api_calls >= max_steps
    )
    if trajectory.calls_after_last_edit is None and api_calls is not None and trajectory.last_edit_call is not None:
        trajectory.calls_after_last_edit = max(api_calls - trajectory.last_edit_call, 0)
    likely_failure, evidence = infer_failure(record, task, trajectory, max_steps, budget_ratio, hit_step_limit)
    return TaskAnalysis(
        record=record,
        task=task,
        trajectory=trajectory,
        max_steps=max_steps,
        allowed_paths=allowed_paths,
        budget_ratio=budget_ratio,
        hit_step_limit=hit_step_limit,
        likely_failure=likely_failure,
        evidence=evidence,
    )


def load_task(record: dict[str, Any]) -> TaskSpec | None:
    source_path = record.get("source_path")
    if source_path:
        path = Path(str(source_path))
        if path.exists():
            try:
                return TaskSpec.from_file(path)
            except Exception:
                return None
    return find_task_by_id(str(record.get("task_id", "")))


def find_task_by_id(task_id: str) -> TaskSpec | None:
    if not task_id:
        return None
    for path in sorted((ROOT / "tasks" / "benchmarks").rglob("task.json")):
        try:
            task = TaskSpec.from_file(path)
        except Exception:
            continue
        if task.id == task_id:
            return task
    return None


def record_search_roots(input_path: Path) -> list[Path]:
    roots: list[Path] = []
    for candidate in [input_path.parent, *input_path.parent.parents]:
        if candidate not in roots:
            roots.append(candidate)
    if ROOT not in roots:
        roots.append(ROOT)
    return roots


def resolve_record_path(value: Any, *, search_roots: list[Path] | None = None) -> Path | None:
    if not value:
        return None
    path = Path(str(value))
    if path.is_absolute():
        return path if path.exists() else None
    roots = search_roots or [ROOT]
    for root in roots:
        candidate = root / path
        if candidate.exists():
            return candidate
    return None


def analyze_trajectory(path: Path | None) -> TrajectoryAnalysis:
    result = TrajectoryAnalysis(path=str(path or ""))
    if not path or not path.exists():
        return result
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return result

    info = data.get("info", {}) if isinstance(data, dict) else {}
    model_stats = info.get("model_stats", {}) if isinstance(info, dict) else {}
    result.api_calls = as_int(model_stats.get("api_calls"))
    result.instance_cost = as_float(model_stats.get("instance_cost"))
    result.exit_status = str(info.get("exit_status") or "")

    messages = data.get("messages", []) if isinstance(data, dict) else []
    if not isinstance(messages, list):
        return result
    result.message_count = len(messages)
    result.assistant_message_count = sum(1 for message in messages if message.get("role") == "assistant")

    pending: list[CommandEvent] = []
    for message in messages:
        if not isinstance(message, dict):
            continue
        role = message.get("role")
        extra = message.get("extra", {}) if isinstance(message.get("extra"), dict) else {}
        content = message.get("content", "")
        if role == "assistant":
            commands = extract_commands(message)
            for command in commands:
                event = CommandEvent(index=len(result.commands) + 1, command=normalize_command(command))
                result.commands.append(event)
                pending.append(event)
        elif role in {"user", "tool"} and ("returncode" in extra or "raw_output" in extra or "exception_info" in extra):
            result.observation_count += 1
            if pending:
                event = pending.pop(0)
                event.returncode = as_int(extra.get("returncode"))
                event.exception_info = str(extra.get("exception_info") or "")
                event.observation = str(extra.get("raw_output") or content or "")
        if extra.get("interrupt_type") == "FormatError" or "Format error:" in str(content):
            result.format_error_count += 1
            response = extra.get("raw_format_error_response")
            if response is None:
                response = extra.get("model_response")
            if response is not None:
                result.format_error_response_count += 1
                result.last_format_error_response_excerpt = excerpt(
                    json.dumps(response, ensure_ascii=False, default=str)
                )

    finalize_trajectory_analysis(result)
    return result


def extract_commands(message: dict[str, Any]) -> list[str]:
    extra = message.get("extra", {}) if isinstance(message.get("extra"), dict) else {}
    actions = extra.get("actions", [])
    commands: list[str] = []
    if isinstance(actions, list):
        for action in actions:
            if isinstance(action, dict) and action.get("command"):
                commands.append(str(action["command"]))
    if commands:
        return commands

    content = str(message.get("content") or "")
    return [match.group(1) for match in COMMAND_BLOCK_RE.finditer(content)]


def finalize_trajectory_analysis(result: TrajectoryAnalysis) -> None:
    commands = result.commands
    result.command_count = len(commands)
    normalized_commands = [event.command for event in commands]
    counts = Counter(normalized_commands)
    result.unique_command_count = len(counts)
    result.duplicate_command_count = sum(count - 1 for count in counts.values() if count > 1)
    result.repeated_last_command_count = longest_tail_repeat(normalized_commands)
    result.read_command_count = sum(is_read_command(event.command) for event in commands)
    result.edit_command_count = sum(is_edit_command(event.command) for event in commands)
    result.test_command_count = sum(is_test_command(event.command) for event in commands)
    result.submit_command_seen = any(COMPLETE_MARKER in event.command for event in commands)
    result.nonzero_command_count = sum(
        1 for event in commands if event.returncode is not None and event.returncode != 0
    )
    result.exception_count = sum(1 for event in commands if event.exception_info)

    edit_indexes = [event.index for event in commands if is_edit_command(event.command)]
    test_indexes = [event.index for event in commands if is_test_command(event.command)]
    result.first_edit_call = edit_indexes[0] if edit_indexes else None
    result.last_edit_call = edit_indexes[-1] if edit_indexes else None
    result.first_test_call = test_indexes[0] if test_indexes else None
    result.last_test_call = test_indexes[-1] if test_indexes else None
    if result.last_edit_call is not None:
        result.commands_after_last_edit = len(commands) - result.last_edit_call
        if result.api_calls is not None:
            result.calls_after_last_edit = max(result.api_calls - result.last_edit_call, 0)
    if commands:
        last = commands[-1]
        result.last_command = last.command
        result.last_observation_excerpt = excerpt(last.observation)


def normalize_command(command: str) -> str:
    return "\n".join(line.rstrip() for line in command.strip().splitlines()).strip()


def is_read_command(command: str) -> bool:
    if is_edit_command(command):
        return False
    return bool(READ_COMMAND_RE.search(command))


def is_test_command(command: str) -> bool:
    return bool(TEST_COMMAND_RE.search(command))


def is_edit_command(command: str) -> bool:
    if command.strip() == COMPLETE_COMMAND:
        return False
    return bool(EDIT_COMMAND_RE.search(command))


def longest_tail_repeat(commands: list[str]) -> int:
    if not commands:
        return 0
    last = commands[-1]
    count = 0
    for command in reversed(commands):
        if command != last:
            break
        count += 1
    return count


def infer_failure(
    record: dict[str, Any],
    task: TaskSpec | None,
    trajectory: TrajectoryAnalysis,
    max_steps: int | None,
    budget_ratio: float | None,
    hit_step_limit: bool,
) -> tuple[str, list[str]]:
    evidence: list[str] = []
    status = str(record.get("status") or "")
    agent_status = str(record.get("agent_status") or "")
    changed_files = record.get("changed_files") or []
    policy_violations = record.get("policy_violations") or []
    public_passed = test_passed(record, "public")
    hidden_passed = test_passed(record, "hidden")

    if policy_violations:
        evidence.append("; ".join(str(item) for item in policy_violations))
        return "policy_violation", evidence
    if agent_status == "ToolFormatError":
        evidence.append(f"format_error_count={trajectory.format_error_count}")
        if trajectory.format_error_response_count:
            evidence.append(f"raw_format_error_response_count={trajectory.format_error_response_count}")
        return "tool_format_error", evidence
    if status == "passed_unsubmitted":
        evidence.append("tests passed but agent did not submit")
        if not trajectory.submit_command_seen:
            evidence.append("submit command was not seen")
        return "passed_but_no_submit_or_stop", evidence
    if status == "passed" and agent_status == "LimitsExceeded":
        evidence.append("hidden tests passed but agent stopped via LimitsExceeded")
        if not trajectory.submit_command_seen:
            evidence.append("submit command was not seen")
        return "passed_but_no_submit_or_stop", evidence
    if status == "passed":
        return "passed", evidence
    if agent_status == "agent_error":
        evidence.append(str(record.get("agent", {}).get("error") or "agent_error"))
        return "agent_error", evidence
    if hit_step_limit or agent_status == "LimitsExceeded":
        evidence.append(format_budget_evidence(trajectory.api_calls, max_steps, budget_ratio))
        if not changed_files:
            evidence.append("no changed files")
            return "limit_no_patch", evidence
        if trajectory.first_test_call is None:
            evidence.append("no test command detected in trajectory")
            return "limit_without_testing", evidence
        if trajectory.calls_after_last_edit is not None and trajectory.calls_after_last_edit >= 5:
            evidence.append(f"calls_after_last_edit={trajectory.calls_after_last_edit}")
            return "limit_after_patch_no_convergence", evidence
        evidence.append("changed files present but final tests failed")
        return "limit_patch_failed_tests", evidence
    if changed_files and public_passed is True and hidden_passed is False:
        evidence.append("public passed, hidden failed")
        if trajectory.format_error_count:
            evidence.append(f"format_error_count={trajectory.format_error_count}")
        return "overfit_public_tests_or_missing_edge_case", evidence
    if changed_files and public_passed is False:
        evidence.append("patch exists but public tests failed")
        return "patch_breaks_public_tests", evidence
    if trajectory.format_error_count:
        evidence.append(f"format_error_count={trajectory.format_error_count}")
        return "tool_format_error", evidence
    if not changed_files:
        evidence.append("no changed files")
        return "no_patch", evidence
    if task and task.workspace.allowed_paths:
        disallowed = [
            path
            for path in changed_files
            if not any(path == allowed or path.startswith(f"{allowed.rstrip('/')}/") for allowed in task.workspace.allowed_paths)
        ]
        if disallowed:
            evidence.append(f"changed disallowed paths: {', '.join(disallowed)}")
            return "irrelevant_or_disallowed_patch", evidence
    evidence.append("fallback classification")
    return "failed_needs_manual_review", evidence


def format_budget_evidence(api_calls: int | None, max_steps: int | None, budget_ratio: float | None) -> str:
    if api_calls is None or max_steps is None:
        return "LimitsExceeded"
    if budget_ratio is None:
        return f"api_calls={api_calls}, max_steps={max_steps}"
    return f"api_calls={api_calls}, max_steps={max_steps}, budget_ratio={budget_ratio:.2f}"


def build_summary(analyses: list[TaskAnalysis]) -> dict[str, Any]:
    records = [analysis.record for analysis in analyses]
    status_counts = Counter(str(record.get("status") or "") for record in records)
    agent_status_counts = Counter(str(record.get("agent_status") or "") for record in records)
    difficulty_counts = Counter(difficulty(analysis) for analysis in analyses)
    likely_failure_counts = Counter(analysis.likely_failure for analysis in analyses)
    by_difficulty_status: dict[str, Counter[str]] = defaultdict(Counter)
    by_task_group_status: dict[str, Counter[str]] = defaultdict(Counter)
    for analysis in analyses:
        status = str(analysis.record.get("status") or "")
        by_difficulty_status[difficulty(analysis)][status] += 1
        by_task_group_status[task_group(analysis)][status] += 1

    api_calls = [analysis.trajectory.api_calls for analysis in analyses if analysis.trajectory.api_calls is not None]
    budget_ratios = [analysis.budget_ratio for analysis in analyses if analysis.budget_ratio is not None]
    total = len(analyses)
    strict_pass_count = status_counts.get("passed", 0)
    code_correct_count = strict_pass_count + status_counts.get("passed_unsubmitted", 0)
    submitted_count = agent_status_counts.get("Submitted", 0)
    public_pass_hidden_fail_count = sum(
        1 for analysis in analyses if test_passed(analysis.record, "public") is True and test_passed(analysis.record, "hidden") is False
    )
    format_error_with_patch_count = sum(
        1
        for analysis in analyses
        if analysis.trajectory.format_error_count > 0 and bool(analysis.record.get("changed_files") or [])
    )
    passed_but_limited = sum(
        1 for analysis in analyses if analysis.record.get("status") == "passed" and analysis.record.get("agent_status") == "LimitsExceeded"
    )
    hit_step_limit = sum(1 for analysis in analyses if analysis.hit_step_limit)
    no_submit = sum(1 for analysis in analyses if not analysis.trajectory.submit_command_seen)

    return {
        "topline": {
            "total": total,
            "status_counts": dict(status_counts),
            "agent_status_counts": dict(agent_status_counts),
            "difficulty_counts": dict(difficulty_counts),
            "likely_failure_counts": dict(likely_failure_counts),
            "strict_pass_count": strict_pass_count,
            "strict_pass_rate": ratio(strict_pass_count, total),
            "code_correct_count": code_correct_count,
            "code_correct_rate": ratio(code_correct_count, total),
            "submitted_count": submitted_count,
            "submitted_rate": ratio(submitted_count, total),
            "public_pass_hidden_fail_count": public_pass_hidden_fail_count,
            "format_error_with_patch_count": format_error_with_patch_count,
            "passed_but_limited": passed_but_limited,
            "hit_step_limit": hit_step_limit,
            "missing_submit_command": no_submit,
            "avg_api_calls": average(api_calls),
            "avg_budget_ratio": average(budget_ratios),
        },
        "by_difficulty_status": {key: dict(value) for key, value in by_difficulty_status.items()},
        "by_task_group_status": {key: dict(value) for key, value in by_task_group_status.items()},
    }


def write_csv(path: Path, analyses: list[TaskAnalysis]) -> None:
    fieldnames = [
        "task_id",
        "task_group",
        "difficulty",
        "benchmark",
        "task_type",
        "status",
        "agent_status",
        "public_passed",
        "hidden_passed",
        "reward",
        "elapsed_seconds",
        "api_calls",
        "max_steps",
        "budget_ratio",
        "hit_step_limit",
        "patch_bytes",
        "changed_file_count",
        "scratch_file_count",
        "scratch_files_removed",
        "changed_files",
        "policy_violations",
        "command_count",
        "unique_command_count",
        "duplicate_command_count",
        "repeated_last_command_count",
        "read_command_count",
        "edit_command_count",
        "test_command_count",
        "format_error_count",
        "format_error_response_count",
        "last_format_error_response_excerpt",
        "nonzero_command_count",
        "exception_count",
        "first_edit_call",
        "first_test_call",
        "calls_after_last_edit",
        "commands_after_last_edit",
        "submit_command_seen",
        "likely_failure",
        "evidence",
        "trajectory_path",
        "patch_path",
        "record_path",
    ]
    with path.open("w", encoding="utf-8", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=fieldnames)
        writer.writeheader()
        for analysis in analyses:
            writer.writerow(csv_row(analysis))


def csv_row(analysis: TaskAnalysis) -> dict[str, Any]:
    record = analysis.record
    metadata = record.get("metadata", {}) if isinstance(record.get("metadata"), dict) else {}
    metrics = record.get("metrics", {}) if isinstance(record.get("metrics"), dict) else {}
    trajectory = analysis.trajectory
    return {
        "task_id": record.get("task_id", ""),
        "task_group": task_group(analysis),
        "difficulty": metadata.get("difficulty", ""),
        "benchmark": metadata.get("benchmark", ""),
        "task_type": analysis.task.task_type if analysis.task else "",
        "status": record.get("status", ""),
        "agent_status": record.get("agent_status", ""),
        "public_passed": test_passed(record, "public"),
        "hidden_passed": test_passed(record, "hidden"),
        "reward": record.get("reward", ""),
        "elapsed_seconds": metrics.get("elapsed_seconds", ""),
        "api_calls": trajectory.api_calls if trajectory.api_calls is not None else "",
        "max_steps": analysis.max_steps if analysis.max_steps is not None else "",
        "budget_ratio": f"{analysis.budget_ratio:.3f}" if analysis.budget_ratio is not None else "",
        "hit_step_limit": analysis.hit_step_limit,
        "patch_bytes": metrics.get("patch_bytes", ""),
        "changed_file_count": metrics.get("changed_file_count", len(record.get("changed_files") or [])),
        "scratch_file_count": metrics.get("scratch_file_count", ""),
        "scratch_files_removed": ";".join(str(item) for item in metrics.get("scratch_files_removed", []) or []),
        "changed_files": ";".join(str(item) for item in record.get("changed_files") or []),
        "policy_violations": ";".join(str(item) for item in record.get("policy_violations") or []),
        "command_count": trajectory.command_count,
        "unique_command_count": trajectory.unique_command_count,
        "duplicate_command_count": trajectory.duplicate_command_count,
        "repeated_last_command_count": trajectory.repeated_last_command_count,
        "read_command_count": trajectory.read_command_count,
        "edit_command_count": trajectory.edit_command_count,
        "test_command_count": trajectory.test_command_count,
        "format_error_count": trajectory.format_error_count,
        "format_error_response_count": trajectory.format_error_response_count,
        "last_format_error_response_excerpt": trajectory.last_format_error_response_excerpt,
        "nonzero_command_count": trajectory.nonzero_command_count,
        "exception_count": trajectory.exception_count,
        "first_edit_call": trajectory.first_edit_call or "",
        "first_test_call": trajectory.first_test_call or "",
        "calls_after_last_edit": trajectory.calls_after_last_edit if trajectory.calls_after_last_edit is not None else "",
        "commands_after_last_edit": (
            trajectory.commands_after_last_edit if trajectory.commands_after_last_edit is not None else ""
        ),
        "submit_command_seen": trajectory.submit_command_seen,
        "likely_failure": analysis.likely_failure,
        "evidence": " | ".join(analysis.evidence),
        "trajectory_path": record.get("trajectory_path", ""),
        "patch_path": record.get("patch_path", ""),
        "record_path": record.get("record_path", ""),
    }


def write_failure_template(path: Path, analyses: list[TaskAnalysis]) -> None:
    with path.open("w", encoding="utf-8") as file:
        for analysis in analyses:
            record = analysis.record
            row = {
                "task_id": record.get("task_id"),
                "task_group": task_group(analysis),
                "difficulty": difficulty(analysis),
                "status": record.get("status"),
                "agent_status": record.get("agent_status"),
                "likely_failure": analysis.likely_failure,
                "evidence": analysis.evidence,
                "human_failure_category": "",
                "notes": "",
                "trajectory_path": record.get("trajectory_path"),
                "patch_path": record.get("patch_path"),
            }
            file.write(json.dumps(row, ensure_ascii=False) + "\n")


def render_report(
    summary: dict[str, Any],
    analyses: list[TaskAnalysis],
    *,
    input_path: Path,
    output_dir: Path,
) -> str:
    lines: list[str] = []
    topline = summary["topline"]
    lines.append("# Local Benchmark Analysis")
    lines.append("")
    lines.append(f"- Input: `{relative(input_path)}`")
    lines.append(f"- Output: `{relative(output_dir)}`")
    lines.append(f"- Total episodes: {topline['total']}")
    lines.append(f"- Status counts: `{json.dumps(topline['status_counts'], ensure_ascii=False)}`")
    lines.append(f"- Agent status counts: `{json.dumps(topline['agent_status_counts'], ensure_ascii=False)}`")
    lines.append(f"- Likely failure counts: `{json.dumps(topline['likely_failure_counts'], ensure_ascii=False)}`")
    lines.append(
        f"- Strict pass rate: {format_count_rate(topline['strict_pass_count'], topline['total'], topline['strict_pass_rate'])}"
    )
    lines.append(
        f"- Code-correct rate: {format_count_rate(topline['code_correct_count'], topline['total'], topline['code_correct_rate'])}"
    )
    lines.append(
        f"- Submitted rate: {format_count_rate(topline['submitted_count'], topline['total'], topline['submitted_rate'])}"
    )
    lines.append(f"- Public pass / hidden fail: {topline['public_pass_hidden_fail_count']}")
    lines.append(f"- Format errors with patch: {topline['format_error_with_patch_count']}")
    lines.append(f"- Avg API calls: {format_number(topline['avg_api_calls'])}")
    lines.append(f"- Avg budget ratio: {format_number(topline['avg_budget_ratio'])}")
    lines.append("")
    lines.extend(render_diagnostics(topline))
    lines.append("")
    lines.append("## Status By Difficulty")
    lines.append("")
    lines.extend(render_counter_table(summary["by_difficulty_status"], first_column="difficulty"))
    lines.append("")
    lines.append("## Status By Task Group")
    lines.append("")
    lines.extend(render_counter_table(summary["by_task_group_status"], first_column="task_group"))
    lines.append("")
    lines.append("## Per Task")
    lines.append("")
    lines.extend(render_task_table(analyses))
    lines.append("")
    lines.append("## Next Manual Review")
    lines.append("")
    lines.append("Use `failure_taxonomy_template.jsonl` to fill `human_failure_category` with one primary label.")
    lines.append("Recommended labels: `no_localization`, `wrong_requirement`, `wrong_file`, `incomplete_patch`, "
                 "`test_not_run`, `test_feedback_not_used`, `tool_loop`, `environment_issue`, "
                 "`policy_violation`.")
    lines.append("")
    lines.append("Open the highest-signal artifacts first: the row's `trajectory_path`, then `patch_path`, then "
                 "`record_path` if the test output is needed.")
    lines.append("")
    return "\n".join(lines)


def render_diagnostics(topline: dict[str, Any]) -> list[str]:
    lines = ["## Diagnostics", ""]
    total = int(topline["total"])
    agent_status_counts = topline["agent_status_counts"]
    if total and agent_status_counts.get("LimitsExceeded") == total:
        lines.append("- Every episode ended with `LimitsExceeded`; treat solve rate as a harness/budget signal first.")
    elif agent_status_counts.get("LimitsExceeded"):
        lines.append(f"- `{agent_status_counts['LimitsExceeded']}` episodes ended with `LimitsExceeded`.")
    if topline["passed_but_limited"]:
        lines.append(f"- `{topline['passed_but_limited']}` passed episodes still ended by limit; inspect stop/submit behavior.")
    if topline["missing_submit_command"]:
        lines.append(f"- `{topline['missing_submit_command']}` trajectories did not show the submit command.")
    if topline["hit_step_limit"]:
        lines.append(f"- `{topline['hit_step_limit']}` episodes consumed the configured step budget.")
    if len(lines) == 2:
        lines.append("- No budget-wide anomaly detected from the available fields.")
    return lines


def render_counter_table(data: dict[str, dict[str, int]], *, first_column: str) -> list[str]:
    columns = sorted({column for counts in data.values() for column in counts})
    lines = ["| " + " | ".join([first_column, *columns, "total"]) + " |"]
    lines.append("| " + " | ".join(["---", *("---" for _ in columns), "---"]) + " |")
    for key in sorted(data):
        counts = data[key]
        total = sum(counts.values())
        values = [str(counts.get(column, 0)) for column in columns]
        lines.append("| " + " | ".join([key, *values, str(total)]) + " |")
    return lines


def render_task_table(analyses: list[TaskAnalysis]) -> list[str]:
    lines = [
        "| task | diff | status | agent | api/max | pub/hid | patch | first edit/test | after edit | likely failure |",
        "| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |",
    ]
    for analysis in sorted(analyses, key=lambda item: (difficulty(item), str(item.record.get("task_id", "")))):
        record = analysis.record
        trajectory = analysis.trajectory
        api = trajectory.api_calls if trajectory.api_calls is not None else "?"
        max_steps = analysis.max_steps if analysis.max_steps is not None else "?"
        pub = pass_marker(test_passed(record, "public"))
        hid = pass_marker(test_passed(record, "hidden"))
        patch_bytes = nested_get(record, "metrics", "patch_bytes", default="")
        changed_count = nested_get(record, "metrics", "changed_file_count", default=len(record.get("changed_files") or []))
        first_edit = trajectory.first_edit_call or "-"
        first_test = trajectory.first_test_call or "-"
        after_edit = trajectory.calls_after_last_edit if trajectory.calls_after_last_edit is not None else "-"
        lines.append(
            "| "
            + " | ".join(
                [
                    str(record.get("task_id", "")),
                    difficulty(analysis),
                    str(record.get("status", "")),
                    str(record.get("agent_status", "")),
                    f"{api}/{max_steps}",
                    f"{pub}/{hid}",
                    f"{changed_count} files, {patch_bytes} B",
                    f"{first_edit}/{first_test}",
                    str(after_edit),
                    analysis.likely_failure,
                ]
            )
            + " |"
        )
    return lines


def difficulty(analysis: TaskAnalysis) -> str:
    metadata = analysis.record.get("metadata", {}) if isinstance(analysis.record.get("metadata"), dict) else {}
    if metadata.get("difficulty"):
        return str(metadata["difficulty"])
    if analysis.task and analysis.task.metadata.get("difficulty"):
        return str(analysis.task.metadata["difficulty"])
    return "unknown"


def task_group(analysis: TaskAnalysis) -> str:
    task_id = str(analysis.record.get("task_id") or "")
    if task_id in CAPABILITY_SLICE_TASK_IDS:
        return "capability_slice"
    return "original"


def test_passed(record: dict[str, Any], name: str) -> bool | None:
    tests = record.get("tests", {})
    if not isinstance(tests, dict) or not isinstance(tests.get(name), dict):
        return None
    return bool(tests[name].get("passed"))


def pass_marker(value: bool | None) -> str:
    if value is None:
        return "-"
    return "pass" if value else "fail"


def nested_get(data: dict[str, Any], *keys: str, default: Any = None) -> Any:
    current: Any = data
    for key in keys:
        if not isinstance(current, dict):
            return default
        current = current.get(key)
    return current if current is not None else default


def nested_int(data: dict[str, Any], *keys: str) -> int | None:
    return as_int(nested_get(data, *keys))


def nested_float(data: dict[str, Any], *keys: str) -> float | None:
    return as_float(nested_get(data, *keys))


def as_int(value: Any) -> int | None:
    if value is None or value == "":
        return None
    try:
        return int(value)
    except (TypeError, ValueError):
        return None


def as_float(value: Any) -> float | None:
    if value is None or value == "":
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def average(values: list[int | float | None]) -> float | None:
    clean = [float(value) for value in values if value is not None]
    return sum(clean) / len(clean) if clean else None


def ratio(numerator: int, denominator: int) -> float | None:
    if denominator <= 0:
        return None
    return numerator / denominator


def format_number(value: float | None) -> str:
    if value is None:
        return "n/a"
    return f"{value:.2f}"


def format_count_rate(count: int, total: int, value: float | None) -> str:
    if value is None:
        return f"{count}/{total} (n/a)"
    return f"{count}/{total} ({value:.2%})"


def excerpt(text: str, *, max_chars: int = 240) -> str:
    clean = " ".join(text.split())
    if len(clean) <= max_chars:
        return clean
    return clean[: max_chars - 3] + "..."


def relative(path: Path) -> str:
    try:
        return str(path.resolve().relative_to(ROOT))
    except ValueError:
        return str(path)


if __name__ == "__main__":
    raise SystemExit(main())
