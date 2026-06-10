"""Adapter from mini-swe-agent to EpisodeRunner's agent callback interface."""

from __future__ import annotations

import json
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from harness.episode import AgentRunResult
from harness.task_spec import TaskSpec


@dataclass
class MiniSweAgentAdapter:
    """Wrap mini-swe-agent as an `EpisodeRunner` callback."""

    model_name: str | None = None
    model_class: str = "litellm"
    agent_class: str = "default"
    environment_class: str = "local"
    config_specs: list[str] = field(default_factory=lambda: ["mini.yaml"])
    step_limit: int | None = None
    cost_limit: float | None = None
    wall_time_limit_seconds: int | None = None
    model_kwargs: dict[str, Any] = field(default_factory=dict)
    mini_src_path: Path = Path("external/mini-swe-agent/src")
    format_error_limit: int = 3
    augment_task_prompt: bool = True

    def __call__(self, task: TaskSpec, workspace: Path, trajectory_path: Path) -> AgentRunResult:
        self._ensure_mini_on_path()

        try:
            from minisweagent.agents import get_agent
            from minisweagent.agents.default import DefaultAgent
            from minisweagent.config import get_config_from_spec
            from minisweagent.environments import get_environment
            from minisweagent.exceptions import FormatError, InterruptAgentFlow
            from minisweagent.models import get_model
            from minisweagent.utils.serialize import UNSET, recursive_merge
        except ModuleNotFoundError as exc:
            raise RuntimeError(
                "mini-swe-agent dependencies are not installed in the active environment. "
                "Install the submodule package with `./.venv/bin/pip install -e external/mini-swe-agent`."
            ) from exc

        configs = [get_config_from_spec(spec) for spec in self.config_specs]
        override_config = {
            "agent": {
                "agent_class": self.agent_class,
                "output_path": trajectory_path,
                "step_limit": self.step_limit if self.step_limit is not None else task.workspace.max_steps,
                "cost_limit": self.cost_limit if self.cost_limit is not None else UNSET,
                "wall_time_limit_seconds": (
                    self.wall_time_limit_seconds
                    if self.wall_time_limit_seconds is not None
                    else task.workspace.timeout_seconds
                ),
            },
            "model": {
                "model_class": self.model_class,
                "model_name": self.model_name or UNSET,
                "model_kwargs": self.model_kwargs,
            },
            "environment": {
                "environment_class": self.environment_class,
                "cwd": str(workspace),
                "env": {
                    "PYTHON": sys.executable,
                    "CODER_PYTHON": sys.executable,
                    "PYTHONDONTWRITEBYTECODE": "1",
                },
            },
        }
        config = recursive_merge(*configs, override_config)

        model = get_model(config=config.get("model", {}))
        if self.format_error_limit > 0:
            _instrument_format_errors(model, FormatError)
        env = get_environment(config.get("environment", {}), default_type=self.environment_class)
        agent_config = dict(config.get("agent", {}))
        configured_agent_class = str(agent_config.get("agent_class") or self.agent_class)
        if configured_agent_class == "default" and self.format_error_limit > 0:
            agent_config.pop("agent_class", None)
            agent = _format_limited_agent_class(DefaultAgent, FormatError, InterruptAgentFlow)(
                model,
                env,
                format_error_limit=self.format_error_limit,
                **agent_config,
            )
        else:
            agent = get_agent(model, env, config.get("agent", {}), default_type=self.agent_class)

        result = agent.run(self._task_prompt(task, workspace))
        result_data = dict(result)
        if hasattr(agent, "format_error_count"):
            result_data["format_error_count"] = getattr(agent, "format_error_count")

        return AgentRunResult(
            status=str(result_data.get("exit_status", "Submitted")),
            data=result_data,
        )

    def _task_prompt(self, task: TaskSpec, workspace: Path) -> str:
        if not self.augment_task_prompt:
            return task.problem_statement
        allowed_paths = ", ".join(task.workspace.allowed_paths) or "(no path allowlist configured)"
        return (
            f"{task.problem_statement}\n\n"
            "Harness constraints:\n"
            f"- The current working directory is the repository root: {workspace}.\n"
            "- Use relative paths from the current directory; do not assume /testbed exists.\n"
            f"- The final patch may only modify these allowed paths: {allowed_paths}.\n"
            "- Hidden tests are not present in the agent workspace. Do not try to inspect tests_hidden.\n"
            "- Use the public tests for feedback while solving.\n"
            "- For custom reproduction or edge-case checks, prefer inline commands like `python - <<'PY'` or write "
            "scratch files under `/tmp/coder_scratch`. Do not leave `test_*.py`, `*_test.py`, `test_script.py`, "
            "`test_fix.py`, or other temporary test files in the repository.\n"
            "- After you have implemented the fix and public tests pass, finish with exactly this command by itself: "
            "`echo COMPLETE_TASK_AND_SUBMIT_FINAL_OUTPUT`.\n"
        )

    def _ensure_mini_on_path(self) -> None:
        src_path = self.mini_src_path.resolve()
        if not src_path.exists():
            raise FileNotFoundError(f"mini-swe-agent source path does not exist: {src_path}")
        src = str(src_path)
        if src not in sys.path:
            sys.path.insert(0, src)


def _format_limited_agent_class(default_agent_class, format_error_class, interrupt_agent_flow_class):
    class FormatLimitedDefaultAgent(default_agent_class):
        def __init__(self, *args, format_error_limit: int, **kwargs):
            super().__init__(*args, **kwargs)
            self.format_error_limit = format_error_limit
            self.format_error_count = 0

        def run(self, task: str = "", **kwargs) -> dict:
            self.extra_template_vars |= {"task": task, **kwargs}
            self.messages = []
            self.add_messages(
                self.model.format_message(role="system", content=self._render_template(self.config.system_template)),
                self.model.format_message(role="user", content=self._render_template(self.config.instance_template)),
            )
            while True:
                try:
                    self.step()
                except format_error_class as exc:
                    self.format_error_count += 1
                    self.add_messages(*self._format_error_messages(exc))
                    if self.format_error_count >= self.format_error_limit:
                        self.add_messages(
                            self.model.format_message(
                                role="exit",
                                content="ToolFormatError",
                                extra={
                                    "exit_status": "ToolFormatError",
                                    "submission": "",
                                    "format_error_count": self.format_error_count,
                                },
                            )
                        )
                except interrupt_agent_flow_class as exc:
                    self.add_messages(*exc.messages)
                except Exception as exc:
                    self.handle_uncaught_exception(exc)
                    raise
                finally:
                    self.save(self.config.output_path)
                if self.messages[-1].get("role") == "exit":
                    break
            return self.messages[-1].get("extra", {})

        def _format_error_messages(self, exc) -> list[dict]:
            raw_response = getattr(self.model, "_coder_last_format_error_response", None)
            messages: list[dict] = []
            for message in exc.messages:
                enriched = dict(message)
                extra = dict(enriched.get("extra") or {})
                extra["format_error_index"] = self.format_error_count
                if raw_response is not None:
                    extra["raw_format_error_response"] = raw_response
                    invalid_message = raw_response.get("assistant_message") if isinstance(raw_response, dict) else None
                    if invalid_message is not None:
                        extra["invalid_assistant_message"] = invalid_message
                enriched["extra"] = extra
                messages.append(enriched)
            return messages

    return FormatLimitedDefaultAgent


def _instrument_format_errors(model, format_error_class):
    if getattr(model, "_coder_format_error_instrumented", False):
        return
    parse_actions = getattr(model, "_parse_actions", None)
    if parse_actions is None:
        return

    def observed_parse_actions(response):
        try:
            return parse_actions(response)
        except format_error_class:
            setattr(model, "_coder_last_format_error_response", _summarize_model_response(response))
            raise

    setattr(model, "_parse_actions", observed_parse_actions)
    setattr(model, "_coder_format_error_instrumented", True)


def _summarize_model_response(response) -> dict[str, Any]:
    raw_response = _json_safe(_model_dump(response))
    return {
        "model": _nested_get(raw_response, "model"),
        "finish_reason": _nested_get(raw_response, "choices", 0, "finish_reason"),
        "assistant_message": _nested_get(raw_response, "choices", 0, "message", default={}),
        "usage": _nested_get(raw_response, "usage", default={}),
        "raw_response": raw_response,
    }


def _model_dump(value):
    if hasattr(value, "model_dump"):
        return value.model_dump()
    if hasattr(value, "dict"):
        return value.dict()
    return value


def _json_safe(value, *, max_string_chars: int = 20_000):
    if value is None or isinstance(value, bool | int | float):
        return value
    if isinstance(value, str):
        if len(value) <= max_string_chars:
            return value
        return value[:max_string_chars] + f"\n...[truncated {len(value) - max_string_chars} chars]..."
    if isinstance(value, dict):
        return {str(key): _json_safe(item, max_string_chars=max_string_chars) for key, item in value.items()}
    if isinstance(value, list | tuple):
        return [_json_safe(item, max_string_chars=max_string_chars) for item in value]
    try:
        json.dumps(value)
    except TypeError:
        return repr(value)
    return value


def _nested_get(value, *keys, default=None):
    current = value
    for key in keys:
        if isinstance(current, dict):
            current = current.get(key, default)
        elif isinstance(current, list) and isinstance(key, int) and 0 <= key < len(current):
            current = current[key]
        else:
            return default
    return current
