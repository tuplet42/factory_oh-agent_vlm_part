
import json
import time
import readline
from vlm_client import VLMClient


PROMPT_TEMPLATE = """
You are a command parser for an industrial logistics robot.

The user speaks Korean.

Classify the user's intent into exactly one of:

- query: ask about an object or the visual environment
- pick: pick up an object
- deliver: transport an object to a destination
- move: move the robot to a destination
- return_home: return the robot to its starting point
- unknown: unsupported or unclear intent

Rules:
- Questions about objects must be classified as query.
- Never interpret a question as a physical action.
- Deliver requires an object and a destination.
- Move does not require an object.
- Preserve the target description in Korean.
- Supported destinations are A, B, P1, and HOME.
- If no destination is specified, use null.
- Never invent a missing destination.
- Never invent a missing target.
- If the intent is unclear, return unknown.

Examples:

User: "빨간색 블록을 집어줘"
Output:
{{"intent": "pick", "target": "빨간색 블록", "destination": null}}

User: "파란색 블록을 A 구역으로 옮겨줘"
Output:
{{"intent": "deliver", "target": "파란색 블록", "destination": "A"}}

User: "가장 왼쪽 블록 색깔이 뭐야?"
Output:
{{"intent": "query", "target": "가장 왼쪽 블록", "destination": null}}

User: "왼쪽에서 두 번째 블록을 집어"
Output:
{{"intent": "pick", "target": "왼쪽에서 두 번째 블록", "destination": null}}

User: "B 구역으로 이동해"
Output:
{{"intent": "move", "target": null, "destination": "B"}}

User: "원래 위치로 돌아가"
Output:
{{"intent": "return_home", "target": null, "destination": "HOME"}}

User: "오늘 날씨 어때?"
Output:
{{"intent": "unknown", "target": null, "destination": null}}

Return only JSON with the keys:
intent, target, destination.

User command: "{command}"
"""


VALID_INTENTS = {
    "query",
    "pick",
    "deliver",
    "move",
    "return_home",
    "unknown"
}

VALID_DESTINATIONS = {
    "A",
    "B",
    "P1",
    "HOME"
}


def strip_code_fence(text):
    text = text.strip()

    if text.startswith("```") and text.endswith("```"):
        return "\n".join(
            text.splitlines()[1:-1]
        ).strip()

    return text


def validate_intent(parsed):
    if not isinstance(parsed, dict):
        raise ValueError("JSON 객체가 아닙니다.")

    required = {"intent", "target", "destination"}

    if not required.issubset(parsed):
        raise ValueError("필수 필드가 누락됐습니다.")

    intent = parsed["intent"]
    target = parsed["target"]
    destination = parsed["destination"]

    if not isinstance(intent, str):
        raise ValueError("잘못된 intent 형식입니다.")

    if intent not in VALID_INTENTS:
        raise ValueError("지원하지 않는 intent입니다.")

    if target is not None:
        if not isinstance(target, str) or not target.strip():
            raise ValueError("잘못된 target 형식입니다.")

    if destination is not None:
        if not isinstance(destination, str):
            raise ValueError("잘못된 destination 형식입니다.")

        destination = destination.strip().upper()

        if destination not in VALID_DESTINATIONS:
            raise ValueError("지원하지 않는 목적지입니다.")

    if intent in {"pick", "deliver"} and target is None:
        raise ValueError("대상이 지정되지 않았습니다.")

    if intent in {"move", "deliver"} and destination is None:
        raise ValueError("목적지가 지정되지 않았습니다.")

    if intent in {"move", "return_home"} and target is not None:
        raise ValueError("이동 명령의 target이 잘못됐습니다.")

    if intent == "return_home" and destination != "HOME":
        raise ValueError("복귀 목적지가 잘못됐습니다.")

    if intent in {"query", "pick", "unknown"}:
        if destination is not None:
            raise ValueError("불필요한 목적지가 지정됐습니다.")

    return {
        "intent": intent,
        "target": target,
        "destination": destination
    }


class IntentParser:

    def __init__(self, client):
        self.client = client

    def parse(self, command):
        prompt = PROMPT_TEMPLATE.format(
            command=command
        )

        response = self.client.chat_text(
            prompt,
            max_tokens=128
        )

        content = response[
            "choices"
        ][0]["message"]["content"]

        parsed = json.loads(
            strip_code_fence(content)
        )

        return validate_intent(parsed)


def main():
    client = VLMClient()
    parser = IntentParser(client)

    print("===== Intent Parser Test =====")
    print("종료하려면 exit 또는 종료를 입력하세요.")

    while True:
        try:
            command = input(
                "\n작업 명령을 입력하세요: "
            ).strip()

            if command.lower() in {
                "exit", "quit", "종료"
            }:
                break

            if not command:
                continue

            start = time.perf_counter()

            result = parser.parse(command)

            elapsed = time.perf_counter() - start

            print("\n=== Intent Result ===")

            print(
                json.dumps(
                    result,
                    indent=2,
                    ensure_ascii=False
                )
            )

            print(f"Request time: {elapsed:.3f}s")

        except UnicodeDecodeError:
            print("입력 오류입니다. 다시 입력해 주세요.")

        except (KeyboardInterrupt, EOFError):
            print("\n프로그램을 종료합니다.")
            break

        except Exception as e:
            print(f"명령 해석 실패: {e}")


if __name__ == "__main__":
    main()
