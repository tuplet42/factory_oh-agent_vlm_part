
import json
import time
import readline

from pathlib import Path

from vlm_client import VLMClient
from intent_parser import IntentParser
from planner import Planner

from simple_agent import (
    PROMPT_TEMPLATE,
    extract_content,
    strip_code_fence,
    validate_result
)


VISION_INTENTS = {
    "query",
    "pick",
    "deliver"
}


COLOR_NAMES_KR = {
    "red": "빨간색",
    "blue": "파란색",
    "yellow": "노란색",
    "green": "초록색"
}


class RobotAgent:

    def __init__(self, image_path):
        self.client = VLMClient()
        self.intent_parser = IntentParser(self.client)
        self.planner = Planner()
        self.image_path = Path(image_path)

    @staticmethod
    def print_json(title, data):
        print(f"\n=== {title} ===")

        print(
            json.dumps(
                data,
                indent=2,
                ensure_ascii=False
            )
        )

    # 이미지 기반 대상 식별
    def identify_target(self, command):

        if not self.image_path.is_file():
            raise FileNotFoundError(
                f"이미지를 찾을 수 없습니다: "
                f"{self.image_path}"
            )

        prompt = PROMPT_TEMPLATE.format(
            command=command
        )

        response = self.client.chat_with_image(
            self.image_path,
            prompt
        )

        content = extract_content(response)

        print("\n=== VLM Raw Response ===")
        print(content)

        parsed = json.loads(
            strip_code_fence(content)
        )

        validated = validate_result(
            command,
            parsed
        )

        return validated

    # 전체 Agent 처리 흐름
    def process(self, command):

        total_start = time.perf_counter()

        # 1. 사용자 의도 해석
        start = time.perf_counter()

        intent_result = self.intent_parser.parse(
            command
        )

        intent_time = time.perf_counter() - start

        self.print_json(
            "Intent Result",
            intent_result
        )

        intent = intent_result["intent"]

        # 2. 대상 식별
        vision_result = None
        vision_time = 0.0

        if intent in VISION_INTENTS:

            start = time.perf_counter()

            vision_result = self.identify_target(
                command
            )

            vision_time = time.perf_counter() - start

            self.print_json(
                "Vision Result",
                vision_result
            )

        else:
            print("\n[VLM] 이미지 추론 생략")

        # 3. 행동 계획 생성
        start = time.perf_counter()

        plan = self.planner.create_plan(
            intent_result,
            vision_result
        )

        planning_time = time.perf_counter() - start

        self.print_json(
            "Execution Plan",
            plan
        )

        # 4. 최종 판단 출력
        self.print_decision(plan)

        # 5. 처리 시간 기록
        total_time = time.perf_counter() - total_start

        print("\n=== Processing Time ===")
        print(f"Intent:   {intent_time:.3f}s")
        print(f"Vision:   {vision_time:.3f}s")
        print(f"Planning: {planning_time:.3f}s")
        print(f"Total:    {total_time:.3f}s")

        return plan

    # 사용자에게 최종 결과 출력
    def print_decision(self, plan):

        print("\n=== Agent Decision ===")

        if plan["status"] == "rejected":

            reason = plan["reason"]

            messages = {
                "unknown_intent":
                    "지원하지 않는 명령입니다.",

                "not_found":
                    "요청한 대상을 찾지 못했습니다.",

                "ambiguous":
                    "대상이 모호합니다. "
                    "구체적으로 입력해 주세요.",

                "invalid_destination":
                    "유효하지 않은 목적지입니다.",

                "invalid_color":
                    "유효하지 않은 색상입니다.",

                "vision_result_missing":
                    "대상 식별 결과가 없습니다."
            }

            print(
                messages.get(
                    reason,
                    f"작업을 수행할 수 없습니다: {reason}"
                )
            )

            return

        # 시각 정보 질문
        if plan["intent"] == "query":

            color = plan["answer"]["color"]

            korean_color = COLOR_NAMES_KR.get(
                color,
                color
            )

            print(
                f"해당 블록은 {korean_color}입니다."
            )

            return

        # 물리 작업 계획
        print("작업 계획이 생성되었습니다.")

        for step in plan["steps"]:

            tool = step["tool"]
            arguments = step["arguments"]

            print(
                f"Step {step['step']}: "
                f"{tool}({arguments})"
            )

        if plan["requires_approval"]:
            print(
                "\n사용자 승인이 필요한 작업입니다."
            )

        print(
            "현재는 계획 생성 단계이며, "
            "실제 로봇은 동작하지 않습니다."
        )


def main():

    image_path = (
        Path(__file__).resolve().parent.parent
        / "test.jpg"
    )

    agent = RobotAgent(image_path)

    print("===== Robot Agent Started =====")
    print(f"Input image: {image_path}")
    print("Mode: Planning Only")
    print("종료하려면 exit 또는 종료를 입력하세요.")

    while True:

        try:
            command = input(
                "\n작업 명령을 입력하세요: "
            ).strip()

            if command.lower() in {
                "exit",
                "quit",
                "종료"
            }:
                print("Agent를 종료합니다.")
                break

            if not command:
                continue

            agent.process(command)

        except UnicodeDecodeError:
            print(
                "입력 인코딩 오류입니다. "
                "다시 입력해 주세요."
            )

        except (KeyboardInterrupt, EOFError):
            print("\nAgent를 종료합니다.")
            break

        except json.JSONDecodeError:
            print(
                "모델 응답이 올바른 "
                "JSON 형식이 아닙니다."
            )

        except Exception as e:
            print(f"Agent 처리 실패: {e}")


if __name__ == "__main__":
    main()
