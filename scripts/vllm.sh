#!/bin/bash
# start_vllm_anthropic.sh

set -e

# ========== 配置区 ==========hdfs:///
MODEL_PATH="/mnt/hdfs/zw04mlnn01/checkpoint/llm_platform/model/Qwen/Qwen3.5-27B/main"   # 替换为你的模型路径
MODEL_NAME="Qwen3"       # 替换为你想暴露的模型名
TENSOR_PARALLEL=2                  # GPU 数量
PORT=8000
HOST="0.0.0.0"
GPU_MEM_UTIL=0.80
MAX_MODEL_LEN=262144
# ============================

CUDA_VISIBLE_DEVICES=0,1 python3 -m vllm.entrypoints.openai.api_server \
    --model ${MODEL_PATH} \
    --served-model-name ${MODEL_NAME} \
    --dtype bfloat16 \
    --tensor-parallel-size ${TENSOR_PARALLEL} \
    --gpu-memory-utilization ${GPU_MEM_UTIL} \
    --host ${HOST} \
    --port ${PORT} \
    --enable-auto-tool-choice \
    --tool-call-parser qwen3_coder \
    --reasoning-parser qwen3 \
    # --hf-overrides '{"rope_type":"yarn","factor":4.0,"original_max_position_embeddings":32768}' \
    --max-model-len ${MAX_MODEL_LEN} 

echo "vLLM 服务已启动，监听 ${HOST}:${PORT}"
echo "Anthropic 兼容端点: http://${HOST}:${PORT}/v1/messages"