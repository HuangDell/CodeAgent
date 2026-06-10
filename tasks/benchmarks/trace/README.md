# Trace Benchmarks

This suite turns selected defects from `docs/trace.md` into local, offline
Python bugfix tasks. The goal is to reproduce agent failure modes with
deterministic public and hidden tests, not to copy real user environments.

V1 covers the cases that map cleanly to Python code tasks:

| Task | Source case | Target defect |
| --- | --- | --- |
| `trace__current_task_miss__001` | `M5W3-上下文07` | `CURRENT_TASK_MISS` |
| `trace__toolcall_format__001` | `M5W3-上下文08` | `TOOLCALL_FORMAT` |
| `trace__mode_state_error__001` | `M5W3-上下文06` | `MODE_STATE_ERROR` |
| `trace__long_context_degrade__001` | `M5W3-上下文02` | `LONG_CONTEXT_DEGRADE` |
| `trace__context_continuity_loss__001` | `M5W3-上下文03` | `CONTEXT_CONTINUITY_LOSS` |

Run the suite with the existing local benchmark runner:

```bash
./.venv/bin/python scripts/run_local_benchmark.py \
  --suite trace \
  --agent mini \
  --model <model-name>
```

For offline smoke checks, use the mock agent:

```bash
./.venv/bin/python scripts/run_local_benchmark.py \
  --suite trace \
  --agent mock \
  --run-id trace-smoke
```

Each task is self-contained and must keep:

- `metadata.benchmark` set to `trace`.
- `metadata.source_case` and `metadata.target_defect` aligned with `docs/trace.md`.
- `policy.allow_network` set to `false`.
- hidden tests under `repo/tests_hidden/` so the runner hides them during the episode.
- `reference.patch` as a reviewed patch that applies from the task's `repo/`
  root and passes both public and hidden tests.

Verify the reference patches without modifying the seed repos:

```bash
./.venv/bin/python scripts/verify_reference_patches.py --suite trace
```

Interpretation:

- Passing public and hidden tests means the patch avoided the target defect in the
  local reproduction.
- A failure is useful for model evaluation and error analysis; do not use failed
  trajectories or raw tool-call leakage as SFT positive data.
