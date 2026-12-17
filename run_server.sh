#!/bin/bash

set -eo pipefail

source "$HOME/venvs/jetson_ai/bin/activate"

cd "$HOME/ssafy_ws/vlm_ws"

unset GGML_CUDA_ENABLE_UNIFIED_MEMORY

./llama.cpp/build/bin/llama-server \
    -m models/Qwen3-VL-2B-Instruct-GGUF/Qwen3VL-2B-Instruct-Q4_K_M.gguf \
    --mmproj models/Qwen3-VL-2B-Instruct-GGUF/mmproj-Qwen3VL-2B-Instruct-F16.gguf \
    --mmproj-offload \
    -ngl 99 \
    -c 4096 \
    -np 1 \
    --host 127.0.0.1 \
    --port 8080 \
    --alias qwen3-vl-2b \
    2>&1 | tee -a results/agent/llama_server.log
