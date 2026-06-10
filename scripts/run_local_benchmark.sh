#!/usr/bin/env bash
set -euo pipefail

# Edit these variables for local lightweight benchmark runs.
PYTHON_BIN="python3.12"
OPENAI_API_KEY_VALUE="dummy"
OPENAI_BASE_URL_VALUE="http://127.0.0.1:8000/v1"
MSWEA_COST_TRACKING_VALUE="ignore_errors"

BENCHMARK_ROOT="tasks/benchmarks"
SUITE="smoke"
DIFFICULTY=""
LIMIT="0"
RUN_ID="local-smoke"
OUTPUT_DIR="outputs/local_benchmark"

AGENT="mini"
MODEL="openai/Qwen3"
MODEL_CLASS="litellm"
CONFIG_FILE="mini.yaml"
TEMPERATURE="0"
MODEL_MAX_TOKENS="4096"
MODEL_TIMEOUT_SECONDS="180"

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "${REPO_ROOT}"

export OPENAI_API_KEY="${OPENAI_API_KEY_VALUE}"
export OPENAI_BASE_URL="${OPENAI_BASE_URL_VALUE}"
export MSWEA_COST_TRACKING="${MSWEA_COST_TRACKING_VALUE}"

ARGS=(
  scripts/run_local_benchmark.py
  --benchmark-root "${BENCHMARK_ROOT}"
  --output-dir "${OUTPUT_DIR}"
  --run-id "${RUN_ID}"
  --agent "${AGENT}"
  --model "${MODEL}"
  --model-class "${MODEL_CLASS}"
  --config "${CONFIG_FILE}"
  --model-kwarg "temperature=${TEMPERATURE}"
  --model-kwarg "max_tokens=${MODEL_MAX_TOKENS}"
  --model-kwarg "timeout=${MODEL_TIMEOUT_SECONDS}"
)

if [[ -n "${SUITE}" ]]; then
  ARGS+=(--suite "${SUITE}")
fi

if [[ -n "${DIFFICULTY}" ]]; then
  ARGS+=(--difficulty "${DIFFICULTY}")
fi

if [[ "${LIMIT}" != "0" ]]; then
  ARGS+=(--limit "${LIMIT}")
fi

exec "${PYTHON_BIN}" "${ARGS[@]}"
