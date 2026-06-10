#!/usr/bin/env bash
set -euo pipefail

# Edit these variables for local SWE-bench Lite smoke tests.
PYTHON_BIN="python3.12"
OPENAI_API_KEY_VALUE="dummy"
OPENAI_BASE_URL_VALUE="http://127.0.0.1:8000/v1"
MSWEA_COST_TRACKING_VALUE="ignore_errors"

DATASET_PATH="data/hf"
REPO_CACHE="data/repos"
OUTPUT_DIR="outputs/swebench_lite"
RUN_ID="qwen3-lite-smoke"
START="0"
LIMIT="5"

AGENT="mini"
MODEL="openai/Qwen3"
MODEL_NAME_OR_PATH="Qwen3"
MODEL_CLASS="litellm"
CONFIG_FILE="mini.yaml"
TEMPERATURE="0"
MODEL_MAX_TOKENS="4096"
MODEL_TIMEOUT_SECONDS="180"

MAX_STEPS="30"
WALL_TIME_LIMIT_SECONDS="900"
POST_TEST_COMMAND="\$PYTHON -c \"print('SWE-bench patch generation only')\""
POST_TEST_TIMEOUT="30"

# Set to 1 if repo cache is already prepared and the run should not use network.
OFFLINE="0"

# Set to 1 to fetch existing repos before exporting base commits.
FETCH="0"

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "${REPO_ROOT}"

export OPENAI_API_KEY="${OPENAI_API_KEY_VALUE}"
export OPENAI_BASE_URL="${OPENAI_BASE_URL_VALUE}"
export MSWEA_COST_TRACKING="${MSWEA_COST_TRACKING_VALUE}"

ARGS=(
  scripts/run_swebench_subset.py
  --dataset-path "${DATASET_PATH}"
  --repo-cache "${REPO_CACHE}"
  --output-dir "${OUTPUT_DIR}"
  --run-id "${RUN_ID}"
  --start "${START}"
  --limit "${LIMIT}"
  --agent "${AGENT}"
  --model "${MODEL}"
  --model-name-or-path "${MODEL_NAME_OR_PATH}"
  --model-class "${MODEL_CLASS}"
  --config "${CONFIG_FILE}"
  --model-kwarg "temperature=${TEMPERATURE}"
  --model-kwarg "max_tokens=${MODEL_MAX_TOKENS}"
  --model-kwarg "timeout=${MODEL_TIMEOUT_SECONDS}"
  --max-steps "${MAX_STEPS}"
  --wall-time-limit-seconds "${WALL_TIME_LIMIT_SECONDS}"
  --post-test-command "${POST_TEST_COMMAND}"
  --post-test-timeout "${POST_TEST_TIMEOUT}"
)

if [[ "${OFFLINE}" == "1" ]]; then
  ARGS+=(--offline)
fi

if [[ "${FETCH}" == "1" ]]; then
  ARGS+=(--fetch)
fi

exec "${PYTHON_BIN}" "${ARGS[@]}"
