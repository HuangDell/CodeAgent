import json
import tempfile
import unittest
from pathlib import Path

from harness.task_spec import TaskSpec


class TaskSpecTests(unittest.TestCase):
    def test_loads_json_spec_and_resolves_repo_path(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            repo = root / "repo"
            repo.mkdir()
            spec_path = root / "task.json"
            spec_path.write_text(
                json.dumps(
                    {
                        "id": "sample__bugfix__001",
                        "language": "python",
                        "task_type": "bugfix",
                        "repo": {"source": "local", "path": "repo"},
                        "problem_statement": "Fix add().",
                        "tests": {"public": {"command": "python -m unittest"}},
                    }
                ),
                encoding="utf-8",
            )

            spec = TaskSpec.from_file(spec_path)

            self.assertEqual(spec.id, "sample__bugfix__001")
            self.assertEqual(spec.repo.path, repo.resolve())
            self.assertEqual(spec.tests.public.command, "python -m unittest")
            self.assertFalse(spec.policy.allow_shell)

    def test_requires_public_test(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            repo = root / "repo"
            repo.mkdir()

            with self.assertRaises(ValueError):
                TaskSpec.from_dict(
                    {
                        "id": "bad",
                        "repo": {"source": "local", "path": str(repo)},
                        "problem_statement": "No public tests.",
                    }
                )


if __name__ == "__main__":
    unittest.main()
