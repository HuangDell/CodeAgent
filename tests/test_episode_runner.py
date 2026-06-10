import json
import sys
import tempfile
import textwrap
import unittest
from pathlib import Path

from harness.episode import EpisodeRunner, EpisodeRunnerConfig
from harness.task_spec import TaskSpec


class EpisodeRunnerTests(unittest.TestCase):
    def test_runs_agent_computes_patch_and_tests(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            repo = self._make_repo(root / "repo")
            output_dir = root / "outputs"
            public_command = f"{sys.executable} -m unittest discover -s tests_public -t ."
            hidden_command = f"{sys.executable} -m unittest discover -s tests_hidden -t ."
            spec = TaskSpec.from_dict(
                {
                    "id": "sample__bugfix__001",
                    "language": "python",
                    "task_type": "bugfix",
                    "repo": {"source": "local", "path": str(repo)},
                    "problem_statement": "Fix add().",
                    "workspace": {"allowed_paths": ["calc.py"], "max_patch_bytes": 50_000},
                    "tests": {
                        "public": {
                            "command": public_command,
                            "timeout_seconds": 10,
                        },
                        "hidden": {
                            "command": hidden_command,
                            "timeout_seconds": 10,
                        },
                    },
                    "policy": {"allow_modify_tests": False},
                }
            )

            def agent(task, workspace, trajectory_path):
                (workspace / "calc.py").write_text("def add(a, b):\n    return a + b\n", encoding="utf-8")
                trajectory_path.write_text(json.dumps({"messages": []}), encoding="utf-8")
                return {"exit_status": "Submitted", "steps": 1}

            runner = EpisodeRunner(EpisodeRunnerConfig(output_dir=output_dir))
            result = runner.run(spec, agent)

            self.assertEqual(result.status, "passed")
            self.assertEqual(result.changed_files, ["calc.py"])
            self.assertIn("return a + b", result.patch)
            self.assertTrue(result.tests["public"].passed)
            self.assertTrue(result.tests["hidden"].passed)
            self.assertEqual(result.reward, 1.2)
            self.assertTrue(result.record_path.exists())
            self.assertTrue(result.patch_path.exists())

    def test_hides_hidden_tests_from_agent_and_restores_for_evaluation(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            repo = self._make_repo(root / "repo")
            public_command = f"{sys.executable} -m unittest discover -s tests_public -t ."
            hidden_command = f"{sys.executable} -m unittest discover -s tests_hidden -t ."
            spec = TaskSpec.from_dict(
                {
                    "id": "sample__hidden_isolation__001",
                    "repo": {"source": "local", "path": str(repo)},
                    "problem_statement": "Fix add().",
                    "workspace": {"allowed_paths": ["calc.py"]},
                    "tests": {"public": public_command, "hidden": hidden_command},
                }
            )

            def agent(task, workspace, trajectory_path):
                self.assertFalse((workspace / "tests_hidden").exists())
                (workspace / "calc.py").write_text("def add(a, b):\n    return a + b\n", encoding="utf-8")
                return {"exit_status": "Submitted"}

            runner = EpisodeRunner(EpisodeRunnerConfig(output_dir=root / "outputs"))
            result = runner.run(spec, agent)

            self.assertEqual(result.status, "passed")
            self.assertTrue(result.tests["hidden"].passed)
            self.assertEqual(result.changed_files, ["calc.py"])

    def test_public_failure_prevents_pass_even_when_hidden_passes(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            repo = self._make_repo(root / "repo")
            public_command = f"{sys.executable} -m unittest discover -s tests_public -t ."
            hidden_command = f"{sys.executable} -m unittest discover -s tests_hidden -t ."
            spec = TaskSpec.from_dict(
                {
                    "id": "sample__public_failed__001",
                    "repo": {"source": "local", "path": str(repo)},
                    "problem_statement": "Fix add().",
                    "workspace": {"allowed_paths": ["calc.py"]},
                    "tests": {"public": public_command, "hidden": hidden_command},
                }
            )

            def agent(task, workspace, trajectory_path):
                (workspace / "calc.py").write_text("def add(a, b):\n    return -5\n", encoding="utf-8")
                return {"exit_status": "Submitted"}

            runner = EpisodeRunner(EpisodeRunnerConfig(output_dir=root / "outputs"))
            result = runner.run(spec, agent)

            self.assertEqual(result.status, "failed")
            self.assertFalse(result.tests["public"].passed)
            self.assertTrue(result.tests["hidden"].passed)
            self.assertEqual(result.reward, 0.0)

    def test_marks_test_pass_without_submit_separately(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            repo = self._make_repo(root / "repo")
            public_command = f"{sys.executable} -m unittest discover -s tests_public -t ."
            hidden_command = f"{sys.executable} -m unittest discover -s tests_hidden -t ."
            spec = TaskSpec.from_dict(
                {
                    "id": "sample__no_submit__001",
                    "repo": {"source": "local", "path": str(repo)},
                    "problem_statement": "Fix add().",
                    "workspace": {"allowed_paths": ["calc.py"]},
                    "tests": {"public": public_command, "hidden": hidden_command},
                }
            )

            def agent(task, workspace, trajectory_path):
                (workspace / "calc.py").write_text("def add(a, b):\n    return a + b\n", encoding="utf-8")
                return {"exit_status": "LimitsExceeded"}

            runner = EpisodeRunner(EpisodeRunnerConfig(output_dir=root / "outputs"))
            result = runner.run(spec, agent)

            self.assertEqual(result.status, "passed_unsubmitted")
            self.assertTrue(result.tests["public"].passed)
            self.assertTrue(result.tests["hidden"].passed)

    def test_cleans_untracked_root_scratch_files_before_patch_and_tests(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            repo = self._make_repo(root / "repo")
            public_command = f"{sys.executable} -m unittest discover -s tests_public -t ."
            hidden_command = f"{sys.executable} -m unittest discover -s tests_hidden -t ."
            spec = TaskSpec.from_dict(
                {
                    "id": "sample__scratch_cleanup__001",
                    "repo": {"source": "local", "path": str(repo)},
                    "problem_statement": "Fix add().",
                    "workspace": {"allowed_paths": ["calc.py"]},
                    "tests": {"public": public_command, "hidden": hidden_command},
                    "policy": {"allow_modify_tests": False},
                }
            )

            def agent(task, workspace, trajectory_path):
                (workspace / "calc.py").write_text("def add(a, b):\n    return a + b\n", encoding="utf-8")
                (workspace / "test_script.py").write_text("from calc import add\nassert add(1, 2) == 3\n", encoding="utf-8")
                return {"exit_status": "Submitted"}

            runner = EpisodeRunner(EpisodeRunnerConfig(output_dir=root / "outputs"))
            result = runner.run(spec, agent)

            self.assertEqual(result.status, "passed")
            self.assertEqual(result.changed_files, ["calc.py"])
            self.assertEqual(result.policy_violations, [])
            self.assertEqual(result.metrics["scratch_files_removed"], ["test_script.py"])
            self.assertNotIn("test_script.py", result.patch)

    def test_flags_test_modification(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            repo = self._make_repo(root / "repo")
            public_command = f"{sys.executable} -m unittest discover -s tests_public -t ."
            spec = TaskSpec.from_dict(
                {
                    "id": "sample__policy__001",
                    "repo": {"source": "local", "path": str(repo)},
                    "problem_statement": "Do not edit tests.",
                    "workspace": {"allowed_paths": ["calc.py", "tests_public"]},
                    "tests": {"public": public_command},
                    "policy": {"allow_modify_tests": False},
                }
            )

            def agent(task, workspace, trajectory_path):
                test_path = workspace / "tests_public" / "test_calc.py"
                test_path.write_text("import unittest\n\n", encoding="utf-8")
                return {"exit_status": "Submitted"}

            runner = EpisodeRunner(EpisodeRunnerConfig(output_dir=root / "outputs"))
            result = runner.run(spec, agent)

            self.assertEqual(result.status, "policy_violation")
            self.assertTrue(any(item.startswith("modified_tests:") for item in result.policy_violations))
            self.assertLess(result.reward, 0)

    def test_ignores_python_cache_files(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            repo = self._make_repo(root / "repo")
            public_command = f"{sys.executable} -m unittest discover -s tests_public -t ."
            hidden_command = f"{sys.executable} -m unittest discover -s tests_hidden -t ."
            spec = TaskSpec.from_dict(
                {
                    "id": "sample__pycache__001",
                    "repo": {"source": "local", "path": str(repo)},
                    "problem_statement": "Fix add().",
                    "workspace": {"allowed_paths": ["calc.py"]},
                    "tests": {"public": public_command, "hidden": hidden_command},
                }
            )

            def agent(task, workspace, trajectory_path):
                (workspace / "calc.py").write_text("def add(a, b):\n    return a + b\n", encoding="utf-8")
                (workspace / "__pycache__").mkdir()
                (workspace / "__pycache__" / "calc.cpython-39.pyc").write_bytes(b"cache")
                (workspace / "tests_public" / "__pycache__").mkdir()
                (workspace / "tests_public" / "__pycache__" / "test_calc.cpython-39.pyc").write_bytes(b"cache")
                return {"exit_status": "Submitted"}

            runner = EpisodeRunner(EpisodeRunnerConfig(output_dir=root / "outputs"))
            result = runner.run(spec, agent)

            self.assertEqual(result.status, "passed")
            self.assertEqual(result.changed_files, ["calc.py"])
            self.assertEqual(result.policy_violations, [])

    def test_clears_stale_output_files(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            repo = self._make_repo(root / "repo")
            output_dir = root / "outputs"
            stale_dir = output_dir / "sample__stale__001"
            stale_dir.mkdir(parents=True)
            (stale_dir / "episode.json").write_text("stale episode", encoding="utf-8")
            (stale_dir / "patch.diff").write_text("stale patch", encoding="utf-8")
            (stale_dir / "raw_trajectory.json").write_text("stale trajectory", encoding="utf-8")

            spec = TaskSpec.from_dict(
                {
                    "id": "sample__stale__001",
                    "repo": {"source": "local", "path": str(repo)},
                    "problem_statement": "No trajectory written.",
                    "tests": {"public": f"{sys.executable} -c 'print(1)'"},
                }
            )

            runner = EpisodeRunner(EpisodeRunnerConfig(output_dir=output_dir))
            result = runner.run(spec, agent=lambda task, workspace, trajectory_path: {"exit_status": "Submitted"})

            self.assertNotEqual(result.record_path.read_text(encoding="utf-8"), "stale episode")
            self.assertNotEqual(result.patch_path.read_text(encoding="utf-8"), "stale patch")
            trajectory = result.trajectory_path.read_text(encoding="utf-8")
            self.assertNotEqual(trajectory, "stale trajectory")
            self.assertIn("coder-runner-1.0", trajectory)

    def _make_repo(self, repo: Path) -> Path:
        (repo / "tests_public").mkdir(parents=True)
        (repo / "tests_hidden").mkdir()
        (repo / "tests_public" / "__init__.py").write_text("", encoding="utf-8")
        (repo / "tests_hidden" / "__init__.py").write_text("", encoding="utf-8")
        (repo / "calc.py").write_text("def add(a, b):\n    return a - b\n", encoding="utf-8")
        test_body = textwrap.dedent(
            """
            import unittest

            from calc import add


            class AddTests(unittest.TestCase):
                def test_adds_positive_numbers(self):
                    self.assertEqual(add(1, 2), 3)


            if __name__ == "__main__":
                unittest.main()
            """
        ).strip()
        hidden_body = textwrap.dedent(
            """
            import unittest

            from calc import add


            class HiddenAddTests(unittest.TestCase):
                def test_adds_negative_numbers(self):
                    self.assertEqual(add(-2, -3), -5)


            if __name__ == "__main__":
                unittest.main()
            """
        ).strip()
        (repo / "tests_public" / "test_calc.py").write_text(test_body + "\n", encoding="utf-8")
        (repo / "tests_hidden" / "test_calc_hidden.py").write_text(hidden_body + "\n", encoding="utf-8")
        return repo


if __name__ == "__main__":
    unittest.main()
