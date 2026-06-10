import unittest

from harness.agents.mini_swe_agent import _format_limited_agent_class, _instrument_format_errors


class MiniSweAgentAdapterTests(unittest.TestCase):
    def test_format_limited_agent_stops_after_limit(self):
        class FakeFormatError(Exception):
            def __init__(self, *messages):
                self.messages = messages
                super().__init__()

        class FakeInterrupt(Exception):
            def __init__(self, *messages):
                self.messages = messages
                super().__init__()

        class FakeConfig:
            system_template = "system"
            instance_template = "task"
            output_path = None

        class FakeModel:
            def format_message(self, **kwargs):
                return kwargs

        class FakeDefaultAgent:
            def __init__(self, model, env):
                self.model = model
                self.env = env
                self.config = FakeConfig()
                self.extra_template_vars = {}
                self.messages = []
                self.step_count = 0

            def _render_template(self, template):
                return template

            def add_messages(self, *messages):
                self.messages.extend(messages)
                return list(messages)

            def step(self):
                self.step_count += 1
                self.model._coder_last_format_error_response = {
                    "assistant_message": {"content": "I should inspect the file next.", "tool_calls": []}
                }
                raise FakeFormatError({"role": "user", "extra": {"interrupt_type": "FormatError"}})

            def save(self, path):
                return {}

            def handle_uncaught_exception(self, exc):
                raise exc

        agent_class = _format_limited_agent_class(FakeDefaultAgent, FakeFormatError, FakeInterrupt)
        agent = agent_class(FakeModel(), None, format_error_limit=2)

        result = agent.run("Fix the issue.")

        self.assertEqual(result["exit_status"], "ToolFormatError")
        self.assertEqual(result["format_error_count"], 2)
        self.assertEqual(agent.step_count, 2)
        format_errors = [
            message for message in agent.messages if message.get("extra", {}).get("interrupt_type") == "FormatError"
        ]
        self.assertEqual(len(format_errors), 2)
        self.assertEqual(
            format_errors[-1]["extra"]["invalid_assistant_message"]["content"],
            "I should inspect the file next.",
        )

    def test_instrument_format_errors_captures_raw_response(self):
        class FakeFormatError(Exception):
            def __init__(self, *messages):
                self.messages = messages
                super().__init__()

        class FakeResponse:
            def model_dump(self):
                return {
                    "model": "fake-model",
                    "choices": [
                        {
                            "finish_reason": "stop",
                            "message": {"role": "assistant", "content": "Only text, no action."},
                        }
                    ],
                    "usage": {"total_tokens": 12},
                }

        class FakeModel:
            def _parse_actions(self, response):
                raise FakeFormatError({"role": "user", "extra": {"interrupt_type": "FormatError"}})

        model = FakeModel()
        _instrument_format_errors(model, FakeFormatError)

        with self.assertRaises(FakeFormatError):
            model._parse_actions(FakeResponse())

        captured = model._coder_last_format_error_response
        self.assertEqual(captured["model"], "fake-model")
        self.assertEqual(captured["finish_reason"], "stop")
        self.assertEqual(captured["assistant_message"]["content"], "Only text, no action.")


if __name__ == "__main__":
    unittest.main()
