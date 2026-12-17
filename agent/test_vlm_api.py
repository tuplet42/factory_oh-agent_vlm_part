
import base64
import time
import json
import requests
from pathlib import Path

API_URL = "http://127.0.0.1:8080/v1/chat/completions"
MODEL_NAME = "qwen3-vl-2b"

IMAGE_PATH = Path(__file__).resolve().parent.parent / "test.jpg"

# 이미지 Base64 인코딩
with open(IMAGE_PATH, "rb") as f:
    image_base64 = base64.b64encode(f.read()).decode("utf-8")

# API 요청 구성
payload = {
    "model": MODEL_NAME,
    "messages": [
        {
            "role": "user",
            "content": [
                {
                    "type": "image_url",
                    "image_url": {
                        "url": f"data:image/jpeg;base64,{image_base64}"
                    }
                },
                {
                    "type": "text",
                    "text": (
                        "Count the colored blocks and identify their colors. "
                        "Return only JSON with keys count and colors."
                    )
                }
            ]
        }
    ],
    "temperature": 0,
    "max_tokens": 128,
    "stream": False
}

# API 요청 및 시간 측정
print("[1] Sending request...", flush=True)

start = time.perf_counter()

response = requests.post(
    API_URL,
    json=payload,
    timeout=120
)

elapsed = time.perf_counter() - start

response.raise_for_status()
result = response.json()

# 결과 출력
print("\n===== VLM API Result =====")
print("HTTP Status:", response.status_code)
print("Response:", result["choices"][0]["message"]["content"])
print(f"Request time: {elapsed:.3f}s")
print("Usage:", json.dumps(result.get("usage", {}), indent=2))
print("Timings:", json.dumps(result.get("timings", {}), indent=2))
print("==========================")
