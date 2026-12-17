
import base64
import mimetypes
import requests
from pathlib import Path


class VLMClient:

    def __init__(
        self,
        api_url="http://127.0.0.1:8080/v1/chat/completions",
        model="qwen3-vl-2b"
    ):
        self.api_url = api_url
        self.model = model

    def _request(
        self,
        messages,
        max_tokens=128,
        timeout=120
    ):
        payload = {
            "model": self.model,
            "messages": messages,
            "temperature": 0,
            "max_tokens": max_tokens,
            "stream": False
        }

        response = requests.post(
            self.api_url,
            json=payload,
            timeout=timeout
        )

        response.raise_for_status()

        return response.json()

    # 텍스트 전용 추론
    def chat_text(
        self,
        prompt,
        max_tokens=128,
        timeout=120
    ):
        messages = [
            {
                "role": "user",
                "content": prompt
            }
        ]

        return self._request(
            messages,
            max_tokens,
            timeout
        )

    # 이미지 + 텍스트 추론
    def chat_with_image(
        self,
        image_path,
        prompt,
        max_tokens=128,
        timeout=120
    ):
        image_path = Path(image_path)

        mime_type = (
            mimetypes.guess_type(str(image_path))[0]
            or "image/jpeg"
        )

        with open(image_path, "rb") as f:
            image_base64 = base64.b64encode(
                f.read()
            ).decode("utf-8")

        messages = [
            {
                "role": "user",
                "content": [
                    {
                        "type": "image_url",
                        "image_url": {
                            "url": (
                                f"data:{mime_type};base64,"
                                f"{image_base64}"
                            )
                        }
                    },
                    {
                        "type": "text",
                        "text": prompt
                    }
                ]
            }
        ]

        return self._request(
            messages,
            max_tokens,
            timeout
        )
