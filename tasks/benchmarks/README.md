# Lightweight Benchmarks

This directory contains small local Python tasks for fast harness/model iteration.

Suites:

- `smoke`: easy tasks that should finish quickly and verify basic read/edit/test/submit behavior.
- `local_python`: medium and hard tasks with richer edge cases, hidden tests, and small multi-file repos.
- `trace`: offline Python reproductions of selected defects analyzed in `docs/trace.md`.

Every task is self-contained:

- `task.json`: TaskSpec consumed by `EpisodeRunner`.
- `repo/`: initial repository snapshot.
- `repo/tests_public/`: public tests available during the episode.
- `repo/tests_hidden/`: hidden tests used for local scoring.

Run examples:

```bash
bash scripts/run_local_benchmark.sh
```

```bash
python3.12 scripts/run_local_benchmark.py \
  --suite local_python \
  --difficulty medium \
  --agent mini \
  --model openai/Qwen3 \
  --model-class litellm_textbased \
  --config mini_textbased.yaml \
  --model-kwarg temperature=0 \
  --model-kwarg max_tokens=4096 \
  --model-kwarg timeout=180
```
