import base64
import requests
from pathlib import Path


class VLMClient:
    def __init__(self, api_url="http://127.0.0.1:8080/v1/chat/completions", model="qwen3-vl-2b"):
        self.api_url = api_url
        self.model = model

    def chat_with_image(self, image_path, prompt, max_tokens=128, timeout=120):
        image_path = Path(image_path)

        with open(image_path, "rb") as f:
            image_base64 = base64.b64encode(f.read()).decode("utf-8")

        payload = {
            "model": self.model,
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
                            "text": prompt
                        }
                    ]
                }
            ],
            "temperature": 0,
            "max_tokens": max_tokens,
            "stream": False
        }

        response = requests.post(self.api_url, json=payload, timeout=timeout)
        response.raise_for_status()
        return response.json()
