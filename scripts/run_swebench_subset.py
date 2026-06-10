#!/usr/bin/env python3
"""Run a small local SWE-bench subset and write prediction files."""

from __future__ import annotations

import argparse
import io
import json
import os
import shutil
import subprocess
import sys
import tarfile
import time
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from harness.agents.mock import metadata_mock_agent
from harness.agents.mini_swe_agent import MiniSweAgentAdapter
from harness.episode import EpisodeRunner, EpisodeRunnerConfig
from harness.task_spec import PolicySpec, RepoSpec, TaskSpec, TestCommand, TestsSpec, WorkspaceSpec


def main() -> int:
    args = parse_args()
    os.chdir(ROOT)

    instances = load_instances(args.dataset_path, split=args.split)
    instances = select_instances(instances, start=args.start, limit=args.limit, instance_ids=args.instance_id)
    if not instances:
        raise SystemExit("No SWE-bench instances selected.")

    run_dir = args.output_dir / args.run_id
    paths = prepare_output_dirs(run_dir)
    write_jsonl(paths["instances_jsonl"], instances)

    agent = build_agent(args)
    runner = EpisodeRunner(
        EpisodeRunnerConfig(
            output_dir=paths["episodes_dir"],
            workspace_root=args.workspace_root,
            keep_workspace=args.keep_workspace,
            max_output_chars=args.max_output_chars,
        )
    )

    predictions: list[dict[str, Any]] = []
    failures = 0

    for index, instance in enumerate(instances, start=1):
        instance_id = str(instance["instance_id"])
        print(f"[{index}/{len(instances)}] Running {instance_id}", flush=True)
        try:
            repo_source = prepare_repo_source(instance, args, paths["sources_dir"])
            task = build_task_spec(instance, repo_source, args)
            result = runner.run(task, agent)
            patch_path = paths["patches_dir"] / f"{safe_name(instance_id)}.patch"
            patch_path.write_text(result.patch, encoding="utf-8")

            prediction = {
                "instance_id": instance_id,
                "model_name_or_path": args.model_name_or_path or args.model or args.agent,
                "model_patch": result.patch,
            }
            predictions.append(prediction)

            episode_record = {
                "instance_id": instance_id,
                "repo": instance.get("repo"),
                "base_commit": instance.get("base_commit"),
                "status": result.status,
                "reward": result.reward,
                "changed_files": result.changed_files,
                "policy_violations": result.policy_violations,
                "record_path": str(result.record_path),
                "patch_path": str(patch_path),
                "trajectory_path": str(result.trajectory_path),
                "tests": {name: item.to_dict() if item else None for name, item in result.tests.items()},
            }
            append_jsonl(paths["episodes_jsonl"], episode_record)
        except Exception as exc:  # noqa: BLE001 - keep batch runs moving by default
            failures += 1
            error_record = {
                "instance_id": instance_id,
                "repo": instance.get("repo"),
                "base_commit": instance.get("base_commit"),
                "status": "runner_error",
                "error": f"{type(exc).__name__}: {exc}",
            }
            append_jsonl(paths["episodes_jsonl"], error_record)
            print(f"[error] {instance_id}: {type(exc).__name__}: {exc}", file=sys.stderr, flush=True)
            if args.fail_fast:
                raise

    write_predictions(paths, predictions)
    print(f"Run directory: {run_dir}")
    print(f"Predictions: {paths['predictions_jsonl']}")
    print(f"Completed {len(predictions)} instances, failures={failures}")
    return 1 if failures else 0


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dataset-path", type=Path, default=Path("data/hf"), help="Local HF dataset directory.")
    parser.add_argument("--split", default="test", help="Dataset split to load.")
    parser.add_argument("--start", type=int, default=0, help="Start offset after filtering.")
    parser.add_argument("--limit", type=int, default=5, help="Maximum number of instances to run. Use 0 for all.")
    parser.add_argument("--instance-id", action="append", default=[], help="Specific SWE-bench instance id. Repeatable.")

    parser.add_argument("--repo-cache", type=Path, default=Path("data/repos"), help="Local Git repo cache.")
    parser.add_argument("--offline", action="store_true", help="Do not clone or fetch repos.")
    parser.add_argument("--fetch", action="store_true", help="Fetch existing repos before exporting base commits.")
    parser.add_argument("--workspace-root", type=Path, default=None)
    parser.add_argument("--keep-workspace", action="store_true")

    parser.add_argument("--output-dir", type=Path, default=Path("outputs/swebench_lite"))
    parser.add_argument("--run-id", default=time.strftime("%Y%m%d-%H%M%S"))
    parser.add_argument("--max-output-chars", type=int, default=12_000)
    parser.add_argument("--max-steps", type=int, default=30)
    parser.add_argument("--max-patch-bytes", type=int, default=2_000_000)
    parser.add_argument(
        "--post-test-command",
        default="$PYTHON -c \"print('SWE-bench patch generation only')\"",
        help="Cheap command run after each episode. Official SWE-bench evaluation is separate.",
    )
    parser.add_argument("--post-test-timeout", type=int, default=30)
    parser.add_argument("--include-hints", action="store_true")
    parser.add_argument("--fail-fast", action="store_true")

    parser.add_argument("--agent", choices=["mini", "mock"], default="mini")
    parser.add_argument("--model", default=None, help="mini-swe-agent model, e.g. openai/Qwen3.")
    parser.add_argument("--model-name-or-path", default=None, help="Value written to predictions.")
    parser.add_argument("--model-class", default="litellm_textbased")
    parser.add_argument("--agent-class", default="default")
    parser.add_argument("--environment-class", default="local")
    parser.add_argument("--config", action="append", default=None)
    parser.add_argument("--cost-limit", type=float, default=None)
    parser.add_argument("--wall-time-limit-seconds", type=int, default=None)
    parser.add_argument("--model-kwarg", action="append", default=[])
    return parser.parse_args()


def load_instances(dataset_path: Path, *, split: str) -> list[dict[str, Any]]:
    dataset_path = dataset_path.resolve()
    if not dataset_path.exists():
        raise FileNotFoundError(f"Dataset path does not exist: {dataset_path}")

    if (dataset_path / "dataset_info.json").exists() or (dataset_path / "state.json").exists():
        try:
            from datasets import DatasetDict, load_from_disk  # type: ignore[import-not-found]
        except ImportError as exc:
            raise RuntimeError("Reading datasets.save_to_disk output requires the datasets package.") from exc
        dataset = load_from_disk(str(dataset_path))
        if isinstance(dataset, DatasetDict):
            dataset = dataset[split]
        return [dict(row) for row in dataset]

    jsonl_files = find_data_files(dataset_path, [".jsonl"], split)
    if jsonl_files:
        rows: list[dict[str, Any]] = []
        for path in jsonl_files:
            with path.open(encoding="utf-8") as file:
                for line in file:
                    if line.strip():
                        rows.append(json.loads(line))
        return rows

    json_files = find_data_files(dataset_path, [".json"], split)
    if json_files:
        rows = []
        for path in json_files:
            data = json.loads(path.read_text(encoding="utf-8"))
            if isinstance(data, list):
                rows.extend(data)
            elif isinstance(data, dict) and split in data and isinstance(data[split], list):
                rows.extend(data[split])
            else:
                rows.append(data)
        return rows

    parquet_files = find_data_files(dataset_path, [".parquet"], split)
    if parquet_files:
        return load_parquet_rows(parquet_files)

    raise FileNotFoundError(f"No jsonl/json/parquet files found under {dataset_path}")


def find_data_files(root: Path, suffixes: list[str], split: str) -> list[Path]:
    files = [path for suffix in suffixes for path in root.rglob(f"*{suffix}")]
    files = [path for path in files if not any(part.startswith(".") for part in path.parts)]
    split_files = [
        path
        for path in files
        if split in path.stem.lower().split("-") or split == path.parent.name.lower() or split in path.name.lower()
    ]
    return sorted(split_files or files)


def load_parquet_rows(paths: list[Path]) -> list[dict[str, Any]]:
    try:
        import pyarrow.parquet as pq  # type: ignore[import-not-found]
    except ImportError as pyarrow_error:
        try:
            from datasets import load_dataset  # type: ignore[import-not-found]
        except ImportError as datasets_error:
            raise RuntimeError("Reading parquet requires either pyarrow or datasets.") from datasets_error
        dataset = load_dataset("parquet", data_files=[str(path) for path in paths], split="train")
        return [dict(row) for row in dataset]

    rows: list[dict[str, Any]] = []
    for path in paths:
        rows.extend(pq.read_table(path).to_pylist())
    return rows


def select_instances(
    instances: list[dict[str, Any]], *, start: int, limit: int, instance_ids: list[str]
) -> list[dict[str, Any]]:
    if instance_ids:
        wanted = set(instance_ids)
        instances = [item for item in instances if str(item.get("instance_id")) in wanted]
    if start:
        instances = instances[start:]
    if limit > 0:
        instances = instances[:limit]
    return instances


def prepare_output_dirs(run_dir: Path) -> dict[str, Path]:
    paths = {
        "run_dir": run_dir,
        "sources_dir": run_dir / "sources",
        "episodes_dir": run_dir / "episodes",
        "patches_dir": run_dir / "patches",
        "instances_jsonl": run_dir / "instances.jsonl",
        "episodes_jsonl": run_dir / "episodes.jsonl",
        "predictions_jsonl": run_dir / "predictions.jsonl",
        "predictions_json": run_dir / "predictions.json",
        "preds_by_instance_json": run_dir / "preds_by_instance.json",
    }
    for key in ["sources_dir", "episodes_dir", "patches_dir"]:
        paths[key].mkdir(parents=True, exist_ok=True)
    paths["run_dir"].mkdir(parents=True, exist_ok=True)
    for key in ["instances_jsonl", "episodes_jsonl", "predictions_jsonl"]:
        paths[key].unlink(missing_ok=True)
    return paths


def prepare_repo_source(instance: dict[str, Any], args: argparse.Namespace, sources_dir: Path) -> Path:
    repo = str(instance["repo"])
    base_commit = str(instance["base_commit"])
    cache_dir = args.repo_cache / repo.replace("/", "__")
    ensure_repo_cache(repo, base_commit, cache_dir, offline=args.offline, fetch=args.fetch)

    source_dir = sources_dir / safe_name(str(instance["instance_id"]))
    if source_dir.exists():
        shutil.rmtree(source_dir)
    source_dir.mkdir(parents=True)
    export_commit(cache_dir, base_commit, source_dir)
    return source_dir


def ensure_repo_cache(repo: str, commit: str, cache_dir: Path, *, offline: bool, fetch: bool) -> None:
    if not cache_dir.exists():
        if offline:
            raise FileNotFoundError(f"Repo cache missing in offline mode: {cache_dir}")
        cache_dir.parent.mkdir(parents=True, exist_ok=True)
        run(["git", "clone", f"https://github.com/{repo}.git", str(cache_dir)])
    elif fetch and not offline:
        run(["git", "-C", str(cache_dir), "fetch", "--all", "--tags", "--prune"])

    if has_commit(cache_dir, commit):
        return
    if offline:
        raise RuntimeError(f"Commit {commit} not found in offline repo cache: {cache_dir}")
    run(["git", "-C", str(cache_dir), "fetch", "origin", commit])
    if not has_commit(cache_dir, commit):
        raise RuntimeError(f"Commit {commit} still not found after fetch: {cache_dir}")


def has_commit(repo_dir: Path, commit: str) -> bool:
    result = subprocess.run(
        ["git", "-C", str(repo_dir), "cat-file", "-e", f"{commit}^{{commit}}"],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )
    return result.returncode == 0


def export_commit(repo_dir: Path, commit: str, dest: Path) -> None:
    archive = subprocess.run(
        ["git", "-C", str(repo_dir), "archive", "--format=tar", commit],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        check=True,
    ).stdout
    with tarfile.open(fileobj=io.BytesIO(archive), mode="r:") as tar:
        tar.extractall(dest)


def build_task_spec(instance: dict[str, Any], repo_source: Path, args: argparse.Namespace) -> TaskSpec:
    problem = str(instance["problem_statement"])
    hints = str(instance.get("hints_text") or "").strip()
    if args.include_hints and hints:
        problem = f"{problem}\n\nHints:\n{hints}"

    return TaskSpec(
        id=str(instance["instance_id"]),
        language="python",
        task_type="swebench",
        repo=RepoSpec(source="local", path=repo_source, base_commit=str(instance.get("base_commit"))),
        problem_statement=problem,
        workspace=WorkspaceSpec(
            timeout_seconds=args.wall_time_limit_seconds or 0 or 3600,
            max_steps=args.max_steps,
            max_patch_bytes=args.max_patch_bytes,
            allowed_paths=(),
        ),
        tests=TestsSpec(
            public=TestCommand(command=args.post_test_command, timeout_seconds=args.post_test_timeout),
            hidden=None,
        ),
        policy=PolicySpec(allow_network=False, allow_shell=True, allow_modify_tests=False),
        metadata={"swebench": shrink_instance_metadata(instance)},
    )


def shrink_instance_metadata(instance: dict[str, Any]) -> dict[str, Any]:
    keys = [
        "instance_id",
        "repo",
        "base_commit",
        "version",
        "created_at",
        "FAIL_TO_PASS",
        "PASS_TO_PASS",
        "test_patch",
        "patch",
    ]
    return {key: instance.get(key) for key in keys if key in instance}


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


def write_predictions(paths: dict[str, Path], predictions: list[dict[str, Any]]) -> None:
    write_jsonl(paths["predictions_jsonl"], predictions)
    paths["predictions_json"].write_text(json.dumps(predictions, indent=2), encoding="utf-8")
    by_instance = {item["instance_id"]: item for item in predictions}
    paths["preds_by_instance_json"].write_text(json.dumps(by_instance, indent=2), encoding="utf-8")


def write_jsonl(path: Path, rows: list[dict[str, Any]]) -> None:
    with path.open("w", encoding="utf-8") as file:
        for row in rows:
            file.write(json.dumps(row, ensure_ascii=False, default=str) + "\n")


def append_jsonl(path: Path, row: dict[str, Any]) -> None:
    with path.open("a", encoding="utf-8") as file:
        file.write(json.dumps(row, ensure_ascii=False, default=str) + "\n")


def safe_name(value: str) -> str:
    return "".join(ch if ch.isalnum() or ch in {"-", "_", "."} else "_" for ch in value)


def run(command: list[str]) -> None:
    subprocess.run(command, check=True)


if __name__ == "__main__":
    raise SystemExit(main())
