"""Small local agents used for smoke tests and offline development."""

from __future__ import annotations

import json
import time
from pathlib import Path
from typing import Any

from harness.episode import AgentRunResult
from harness.task_spec import TaskSpec


def metadata_mock_agent(task: TaskSpec, workspace: Path, trajectory_path: Path) -> AgentRunResult:
    """Apply deterministic file edits declared in `task.metadata.mock_agent`.

    This is intentionally narrow. It gives the CLI a no-network smoke-test path
    before a real model backend is configured.
    """

    config = task.metadata.get("mock_agent", {})
    edits = config.get("edits", [])
    applied: list[dict[str, Any]] = []

    for edit in edits:
        relative_path = Path(str(edit["path"]))
        target = (workspace / relative_path).resolve()
        if workspace.resolve() not in target.parents and target != workspace.resolve():
            raise ValueError(f"Mock edit escapes workspace: {relative_path}")

        old = str(edit["old"])
        new = str(edit["new"])
        count = int(edit.get("count", 1))
        content = target.read_text(encoding="utf-8")
        replaced = content.replace(old, new, count)
        if replaced == content:
            raise ValueError(f"Mock edit did not match {relative_path}: {old!r}")
        target.write_text(replaced, encoding="utf-8")
        applied.append({"path": str(relative_path), "old": old, "new": new, "count": count})

    trajectory = {
        "trajectory_format": "coder-mock-1.0",
        "info": {
            "task_id": task.id,
            "agent_type": "metadata_mock_agent",
            "timestamp": time.time(),
            "edits": applied,
        },
        "messages": [
            {"role": "system", "content": "Deterministic metadata mock agent."},
            {"role": "user", "content": task.problem_statement},
            {"role": "assistant", "content": f"Applied {len(applied)} metadata edit(s)."},
        ],
    }
    trajectory_path.write_text(json.dumps(trajectory, indent=2), encoding="utf-8")

    return AgentRunResult(
        status="Submitted",
        data={
            "exit_status": "Submitted",
            "edits_applied": len(applied),
        },
    )
