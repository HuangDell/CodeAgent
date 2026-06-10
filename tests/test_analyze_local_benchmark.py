import json
import tempfile
import unittest
from pathlib import Path

from scripts.analyze_local_benchmark import analyze_record, build_summary


class AnalyzeLocalBenchmarkTests(unittest.TestCase):
    def test_classifies_passed_but_limited_and_extracts_commands(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            task_path = self._write_task(root, max_steps=3)
            trajectory_path = root / "raw_trajectory.json"
            trajectory_path.write_text(
                json.dumps(
                    {
                        "trajectory_format": "mini-swe-agent-1.1",
                        "info": {
                            "model_stats": {"api_calls": 3, "instance_cost": 0.01},
                            "exit_status": "LimitsExceeded",
                        },
                        "messages": [
                            {"role": "assistant", "content": "```mswea_bash_command\nsed -n '1,40p' calc.py\n```"},
                            {
                                "role": "user",
                                "content": "<returncode>0</returncode>",
                                "extra": {"returncode": 0, "raw_output": "def add(a, b): ..."},
                            },
                            {
                                "role": "assistant",
                                "content": "```mswea_bash_command\npython - <<'PY'\nfrom pathlib import Path\nPath('calc.py').write_text('def add(a, b):\\n    return a + b\\n')\nPY\n```",
                            },
                            {
                                "role": "user",
                                "content": "<returncode>0</returncode>",
                                "extra": {"returncode": 0, "raw_output": ""},
                            },
                            {"role": "assistant", "content": "```mswea_bash_command\n$PYTHON -m pytest tests_public\n```"},
                            {
                                "role": "user",
                                "content": "<returncode>0</returncode>",
                                "extra": {"returncode": 0, "raw_output": "1 passed"},
                            },
                        ],
                    }
                ),
                encoding="utf-8",
            )
            record = {
                "task_id": "sample__analyze__001",
                "status": "passed",
                "reward": 1.2,
                "agent_status": "LimitsExceeded",
                "changed_files": ["calc.py"],
                "policy_violations": [],
                "trajectory_path": str(trajectory_path),
                "patch_path": str(root / "patch.diff"),
                "record_path": str(root / "episode.json"),
                "metrics": {"patch_bytes": 100, "changed_file_count": 1},
                "tests": {
                    "public": {"passed": True},
                    "hidden": {"passed": True},
                },
                "metadata": {"benchmark": "sample", "difficulty": "easy"},
                "source_path": str(task_path),
            }

            analysis = analyze_record(record)

            self.assertEqual(analysis.likely_failure, "passed_but_no_submit_or_stop")
            self.assertTrue(analysis.hit_step_limit)
            self.assertEqual(analysis.trajectory.api_calls, 3)
            self.assertEqual(analysis.trajectory.command_count, 3)
            self.assertEqual(analysis.trajectory.first_edit_call, 2)
            self.assertEqual(analysis.trajectory.first_test_call, 3)

    def test_resolves_artifact_relative_trajectory_path(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            task_path = self._write_task(root)
            run_root = root / "artifact"
            trajectory_path = run_root / "outputs/local_benchmark/run/episodes/sample/raw_trajectory.json"
            trajectory_path.parent.mkdir(parents=True)
            trajectory_path.write_text(
                json.dumps(
                    {
                        "trajectory_format": "mini-swe-agent-1.1",
                        "info": {"model_stats": {"api_calls": 4}, "exit_status": "Submitted"},
                        "messages": [
                            {
                                "role": "assistant",
                                "extra": {"actions": [{"command": "echo COMPLETE_TASK_AND_SUBMIT_FINAL_OUTPUT"}]},
                            }
                        ],
                    }
                ),
                encoding="utf-8",
            )
            record = self._base_record(
                root,
                task_path,
                status="passed",
                agent_status="Submitted",
                trajectory_path="outputs/local_benchmark/run/episodes/sample/raw_trajectory.json",
            )

            analysis = analyze_record(record, search_roots=[run_root])

            self.assertEqual(analysis.trajectory.api_calls, 4)
            self.assertEqual(analysis.trajectory.command_count, 1)
            self.assertTrue(analysis.trajectory.submit_command_seen)

    def test_extracts_textbased_actions_and_combined_submit_marker(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            task_path = self._write_task(root, max_steps=10)
            trajectory_path = root / "raw_trajectory.json"
            trajectory_path.write_text(
                json.dumps(
                    {
                        "trajectory_format": "mini-swe-agent-1.1",
                        "info": {"model_stats": {"api_calls": 6}, "exit_status": "Submitted"},
                        "messages": [
                            {"role": "assistant", "extra": {"actions": [{"command": "sed -n '1,40p' calc.py"}]}},
                            {"role": "user", "extra": {"returncode": 0, "raw_output": "def add(a, b): ..."}},
                            {"role": "assistant", "extra": {"actions": [{"command": "sed -i 's/return a - b/return a + b/' calc.py"}]}},
                            {"role": "user", "extra": {"returncode": 0, "raw_output": ""}},
                            {"role": "assistant", "extra": {"actions": [{"command": "$PYTHON -m pytest tests_public"}]}},
                            {"role": "user", "extra": {"returncode": 0, "raw_output": "1 passed"}},
                            {
                                "role": "assistant",
                                "extra": {
                                    "actions": [
                                        {"command": "rm -rf /tmp/coder_scratch && echo COMPLETE_TASK_AND_SUBMIT_FINAL_OUTPUT"}
                                    ]
                                },
                            },
                            {"role": "user", "extra": {"returncode": 0, "raw_output": "COMPLETE_TASK_AND_SUBMIT_FINAL_OUTPUT"}},
                        ],
                    }
                ),
                encoding="utf-8",
            )
            record = self._base_record(
                root,
                task_path,
                status="passed",
                agent_status="Submitted",
                trajectory_path=str(trajectory_path),
            )

            analysis = analyze_record(record)

            self.assertEqual(analysis.trajectory.api_calls, 6)
            self.assertEqual(analysis.trajectory.command_count, 4)
            self.assertEqual(analysis.trajectory.read_command_count, 1)
            self.assertEqual(analysis.trajectory.edit_command_count, 1)
            self.assertEqual(analysis.trajectory.test_command_count, 1)
            self.assertTrue(analysis.trajectory.submit_command_seen)
            self.assertEqual(analysis.trajectory.first_edit_call, 2)
            self.assertEqual(analysis.trajectory.first_test_call, 3)

    def test_uses_api_call_fallback_when_trajectory_missing(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            task_path = self._write_task(root, max_steps=10)
            record = self._base_record(
                root,
                task_path,
                status="failed",
                agent_status="LimitsExceeded",
                trajectory_path=str(root / "missing.json"),
                changed_files=[],
            )
            record["trajectory_stats"] = {"api_calls": 7, "instance_cost": 0.02}

            analysis = analyze_record(record)

            self.assertEqual(analysis.trajectory.api_calls, 7)
            self.assertEqual(analysis.trajectory.instance_cost, 0.02)
            self.assertEqual(analysis.budget_ratio, 0.7)

    def test_policy_violation_wins_classification(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            task_path = self._write_task(root)
            record = {
                "task_id": "sample__analyze__001",
                "status": "policy_violation",
                "agent_status": "LimitsExceeded",
                "changed_files": ["tests_public/test_calc.py"],
                "policy_violations": ["modified_tests:tests_public/test_calc.py"],
                "trajectory_path": str(root / "missing.json"),
                "tests": {"public": {"passed": True}, "hidden": {"passed": True}},
                "metadata": {"benchmark": "sample", "difficulty": "easy"},
                "source_path": str(task_path),
            }

            analysis = analyze_record(record)

            self.assertEqual(analysis.likely_failure, "policy_violation")
            self.assertIn("modified_tests", analysis.evidence[0])

    def test_classifies_passed_unsubmitted(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            task_path = self._write_task(root)
            trajectory_path = root / "raw_trajectory.json"
            trajectory_path.write_text(
                json.dumps(
                    {
                        "trajectory_format": "mini-swe-agent-1.1",
                        "info": {"model_stats": {"api_calls": 2}, "exit_status": "LimitsExceeded"},
                        "messages": [],
                    }
                ),
                encoding="utf-8",
            )
            record = {
                "task_id": "sample__analyze__001",
                "status": "passed_unsubmitted",
                "agent_status": "LimitsExceeded",
                "changed_files": ["calc.py"],
                "policy_violations": [],
                "trajectory_path": str(trajectory_path),
                "tests": {"public": {"passed": True}, "hidden": {"passed": True}},
                "source_path": str(task_path),
            }

            analysis = analyze_record(record)

            self.assertEqual(analysis.likely_failure, "passed_but_no_submit_or_stop")

    def test_classifies_tool_format_error_status(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            task_path = self._write_task(root)
            trajectory_path = root / "raw_trajectory.json"
            trajectory_path.write_text(
                json.dumps(
                    {
                        "trajectory_format": "mini-swe-agent-1.1",
                        "info": {"model_stats": {"api_calls": 3}, "exit_status": "ToolFormatError"},
                        "messages": [
                            {
                                "role": "user",
                                "content": "Format error:\nNo tool calls found",
                                "extra": {
                                    "interrupt_type": "FormatError",
                                    "raw_format_error_response": {
                                        "assistant_message": {"content": "Plain text response without a tool call."}
                                    },
                                },
                            }
                        ],
                    }
                ),
                encoding="utf-8",
            )
            record = {
                "task_id": "sample__analyze__001",
                "status": "failed",
                "agent_status": "ToolFormatError",
                "agent": {"data": {"format_error_count": 2}},
                "changed_files": [],
                "policy_violations": [],
                "trajectory_path": str(trajectory_path),
                "tests": {"public": {"passed": False}, "hidden": {"passed": False}},
                "source_path": str(task_path),
            }

            analysis = analyze_record(record)

            self.assertEqual(analysis.likely_failure, "tool_format_error")
            self.assertEqual(analysis.trajectory.format_error_count, 2)
            self.assertEqual(analysis.trajectory.format_error_response_count, 1)
            self.assertIn("Plain text response", analysis.trajectory.last_format_error_response_excerpt)

    def test_summary_tracks_research_rates_and_task_groups(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            task_path = self._write_task(root)
            passed = self._base_record(
                root,
                task_path,
                status="passed",
                agent_status="Submitted",
                trajectory_path=str(root / "missing-passed.json"),
            )
            passed_unsubmitted = self._base_record(
                root,
                task_path,
                status="passed_unsubmitted",
                agent_status="LimitsExceeded",
                trajectory_path=str(root / "missing-unsubmitted.json"),
            )
            passed_unsubmitted["task_id"] = "local_python__medium_key_normalization__001"
            passed_unsubmitted["tests"] = {"public": {"passed": True}, "hidden": {"passed": True}}
            hidden_failed = self._base_record(
                root,
                task_path,
                status="failed",
                agent_status="Submitted",
                trajectory_path=str(root / "missing-failed.json"),
            )
            hidden_failed["task_id"] = "local_python__medium_route_specificity__001"
            hidden_failed["tests"] = {"public": {"passed": True}, "hidden": {"passed": False}}
            hidden_failed["agent"] = {"data": {"format_error_count": 1}}

            analyses = [analyze_record(record) for record in [passed, passed_unsubmitted, hidden_failed]]
            summary = build_summary(analyses)

            self.assertEqual(summary["topline"]["strict_pass_count"], 1)
            self.assertEqual(summary["topline"]["strict_pass_rate"], 1 / 3)
            self.assertEqual(summary["topline"]["code_correct_count"], 2)
            self.assertEqual(summary["topline"]["code_correct_rate"], 2 / 3)
            self.assertEqual(summary["topline"]["submitted_count"], 2)
            self.assertEqual(summary["topline"]["submitted_rate"], 2 / 3)
            self.assertEqual(summary["topline"]["public_pass_hidden_fail_count"], 1)
            self.assertEqual(summary["topline"]["format_error_with_patch_count"], 1)
            self.assertEqual(summary["by_task_group_status"]["original"]["passed"], 1)
            self.assertEqual(summary["by_task_group_status"]["capability_slice"]["passed_unsubmitted"], 1)
            self.assertEqual(summary["by_task_group_status"]["capability_slice"]["failed"], 1)

    def _base_record(
        self,
        root: Path,
        task_path: Path,
        *,
        status: str,
        agent_status: str,
        trajectory_path: str,
        changed_files: list[str] | None = None,
    ) -> dict[str, object]:
        return {
            "task_id": "sample__analyze__001",
            "status": status,
            "reward": 1.2 if status == "passed" else 0.0,
            "agent_status": agent_status,
            "changed_files": ["calc.py"] if changed_files is None else changed_files,
            "policy_violations": [],
            "trajectory_path": trajectory_path,
            "patch_path": str(root / "patch.diff"),
            "record_path": str(root / "episode.json"),
            "metrics": {"patch_bytes": 100, "changed_file_count": 1},
            "tests": {
                "public": {"passed": status == "passed"},
                "hidden": {"passed": status == "passed"},
            },
            "metadata": {"benchmark": "sample", "difficulty": "easy"},
            "source_path": str(task_path),
        }

    def _write_task(self, root: Path, *, max_steps: int = 5) -> Path:
        repo = root / "repo"
        repo.mkdir()
        (repo / "calc.py").write_text("def add(a, b):\n    return a - b\n", encoding="utf-8")
        task_path = root / "task.json"
        task_path.write_text(
            json.dumps(
                {
                    "id": "sample__analyze__001",
                    "language": "python",
                    "task_type": "bugfix",
                    "repo": {"source": "local", "path": "repo"},
                    "problem_statement": "Fix add().",
                    "workspace": {"max_steps": max_steps, "allowed_paths": ["calc.py"]},
                    "tests": {"public": "$PYTHON -m pytest tests_public"},
                    "metadata": {"benchmark": "sample", "difficulty": "easy"},
                }
            ),
            encoding="utf-8",
        )
        return task_path


if __name__ == "__main__":
    unittest.main()
