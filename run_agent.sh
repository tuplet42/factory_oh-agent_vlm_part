
#!/bin/bash

set -e

source "$HOME/venvs/jetson_ai/bin/activate"

cd "$HOME/ssafy_ws/vlm_ws"

export LANG=C.UTF-8
export LC_ALL=C.UTF-8
export PYTHONUTF8=1
export PYTHONIOENCODING=utf-8

echo "Checking VLM server..."

if ! curl -fsS --max-time 5 \
    http://127.0.0.1:8080/health > /dev/null; then

    echo "VLM server is not ready."
    echo "Please run run_server.sh first."
    exit 1
fi

echo "VLM server is ready."

python -u agent/agent_main.py
