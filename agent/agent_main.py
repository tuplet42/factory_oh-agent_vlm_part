import json
import time
from pathlib import Path

from approval import ApprovalManager
from approval_policy import ApprovalPolicy
from dispatcher import ToolDispatcher
from intent_parser import IntentParser
from planner import Planner
from robot_state import RobotState
from simple_agent import (
    PROMPT_TEMPLATE,
    extract_content,
    strip_code_fence,
    validate_result,
)
from tools import RobotTools
from vlm_client import VLMClient

# 1. Configuration
APPROVAL_MODE = "strict"

VISION_INTENTS = {"query", "pick", "deliver"}

COLOR_NAMES_KR = {
    "red": "빨간색",
    "blue": "파란색",
    "yellow": "노란색",
    "green": "초록색",
}


# 2. Robot Agent
class RobotAgent:
    def __init__(self, image_path):
        self.client = VLMClient()

        self.intent_parser = IntentParser(self.client)
        self.planner = Planner()

        self.image_path = Path(image_path)

        # Robot State
        self.state = RobotState()

        # Approval Policy
        self.policy = ApprovalPolicy(mode=APPROVAL_MODE)

        # Robot Tools
        self.tools = RobotTools(self.state)

        # Tool Dispatcher
        self.dispatcher = ToolDispatcher(self.tools, policy=self.policy)

        # Manual Approval
        self.approval = ApprovalManager(require_approval=True)

    @staticmethod
    def print_json(title, data):
        print(f"\n=== {title} ===")
        print(json.dumps(data, indent=2, ensure_ascii=False))

    # 이미지 기반 대상 식별
    def identify_target(self, command):
        if not self.image_path.is_file():
            raise FileNotFoundError(f"이미지를 찾을 수 없습니다: {self.image_path}")

        prompt = PROMPT_TEMPLATE.format(command=command)

        response = self.client.chat_with_image(self.image_path, prompt)

        content = extract_content(response)

        print("\n=== VLM Raw Response ===")
        print(content)

        parsed = json.loads(strip_code_fence(content))

        return validate_result(command, parsed)

    # 전체 Agent 처리 흐름
    def process(self, command, *, execute=False):
        """
        execute=False:
            팀원 시스템 연동용.
            실행 계획만 반환하며 승인 및 Tool 실행은 수행하지 않는다.

        execute=True:
            기존 로컬 Mock 실행용.
            승인 정책과 Tool Dispatcher를 사용한다.
        """

        total_start = time.perf_counter()

        if execute:
            self.print_json("Current Robot State", self.state.to_dict())

        # 1. 사용자 의도 해석
        start = time.perf_counter()

        try:
            intent_result = self.intent_parser.parse(command)

        except json.JSONDecodeError:
            raise

        except ValueError as e:
            missing_fields = {
                "목적지가 지정되지 않았습니다.": ("missing_destination"),
                "대상이 지정되지 않았습니다.": ("missing_target"),
            }

            reason = missing_fields.get(str(e))

            if reason is None:
                raise

            plan = {
                "status": "rejected",
                "reason": reason,
                "steps": [],
            }

            # 팀원 연동 모드에서는 계획 거부 결과만 반환
            if not execute:
                return plan

            decision = self.policy.evaluate(plan, self.state)

            self.print_json("Approval Policy", decision)

            self.print_policy_message(decision)

            return {"status": "clarification_required", "policy": decision}

        intent_time = time.perf_counter() - start

        self.print_json("Intent Result", intent_result)

        intent = intent_result["intent"]

        # 2. 이미지 기반 대상 식별
        vision_result = None
        vision_time = 0.0

        if intent in VISION_INTENTS:
            start = time.perf_counter()

            vision_result = self.identify_target(command)

            vision_time = time.perf_counter() - start

            self.print_json("Vision Result", vision_result)

        else:
            print("\n[VLM] 이미지 추론 생략")

        # 3. 행동 계획 생성
        start = time.perf_counter()

        plan = self.planner.create_plan(intent_result, vision_result)

        planning_time = time.perf_counter() - start

        self.print_json("Execution Plan", plan)

        # 4. 물리 작업 계획 사전 검증
        if plan["status"] == "ready" and plan.get("intent") != "query":
            try:
                self.dispatcher.validate_plan(plan)

            except (ValueError, TypeError) as e:
                # 팀원 연동용 거부 응답
                if not execute:
                    return {
                        "status": "rejected",
                        "reason": str(e),
                        "steps": [],
                    }

                result = {
                    "status": "rejected",
                    "reason": str(e),
                    "authorization": "none",
                    "results": [],
                    "final_state": self.state.to_dict(),
                }

                self.print_json("Execution Result", result)

                return result

        # 5. 팀원 시스템 연동 모드
        if not execute:
            # 외부 시스템에서 모든 물리 작업 승인
            if plan["status"] == "ready" and plan.get("intent") != "query":
                plan = {**plan, "requires_approval": True}

            preparation_time = time.perf_counter() - total_start

            print("\n=== Processing Time ===")
            print(f"Intent:   {intent_time:.3f}s")
            print(f"Vision:   {vision_time:.3f}s")
            print(f"Planning: {planning_time:.3f}s")
            print(f"Total:    {preparation_time:.3f}s")

            # 승인 및 실제 실행은 외부 시스템에서 담당
            return plan

        # ==========================================
        # 이후는 기존 로컬 Mock 실행 모드
        # ==========================================

        # 6. 승인 정책 판단
        start = time.perf_counter()

        decision = self.policy.evaluate(plan, self.state)

        policy_time = time.perf_counter() - start

        self.print_json("Approval Policy", decision)

        action = decision["action"]

        preparation_time = time.perf_counter() - total_start

        print("\n=== Processing Time ===")
        print(f"Intent:   {intent_time:.3f}s")
        print(f"Vision:   {vision_time:.3f}s")
        print(f"Planning: {planning_time:.3f}s")
        print(f"Policy:   {policy_time:.3f}s")
        print(f"Total:    {preparation_time:.3f}s")

        # 7. 실행 거부 및 추가 정보 요청
        if action in {"reject", "clarify"}:
            self.print_policy_message(decision)

            result = {
                "status": (
                    "clarification_required" if action == "clarify" else "rejected"
                ),
                "reason": decision["reason"],
                "authorization": "none",
                "results": [],
                "final_state": self.state.to_dict(),
            }

            self.print_json("Execution Result", result)

            return result

        # 8. 정보 질문
        if plan["intent"] == "query":
            color = plan["answer"]["color"]

            korean_color = COLOR_NAMES_KR.get(color, color)

            print("\n=== Agent Decision ===")
            print(f"해당 블록은 {korean_color}입니다.")

            return plan

        # 9. 작업 승인 판단
        approved = False
        automatic = False

        start = time.perf_counter()

        if action == "require_approval":
            print("\n[POLICY] 사용자 승인 필요")

            approved = self.approval.request_approval(plan)

        elif action == "auto_execute":
            print("\n[POLICY] 자동 실행 허용")
            print(decision["message"])

            automatic = True

        else:
            raise ValueError(f"알 수 없는 실행 정책: {action}")

        approval_time = time.perf_counter() - start

        # 10. Tool 실행
        start = time.perf_counter()

        result = self.dispatcher.execute_plan(
            plan, approved=approved, automatic=automatic
        )

        execution_time = time.perf_counter() - start

        # 11. 최종 결과
        self.print_json("Execution Result", result)

        self.print_execution_summary(result)

        self.print_json("Final Robot State", self.state.to_dict())

        total_time = time.perf_counter() - total_start

        print("\n=== Execution Time ===")
        print(f"Preparation: {preparation_time:.3f}s")
        print(f"Approval:    {approval_time:.3f}s")
        print(f"Execution:   {execution_time:.3f}s")
        print(f"Total:       {total_time:.3f}s")

        return result

    # 실행 정책 메시지
    def print_policy_message(self, decision):
        print("\n=== Agent Decision ===")

        messages = {
            "ambiguous": (
                "대상이 모호합니다. 색상이나 위치를 구체적으로 입력해 주세요."
            ),
            "missing_destination": ("목적지를 지정해 주세요."),
            "missing_target": ("대상 물체를 지정해 주세요."),
            "not_found": ("요청한 대상을 찾지 못했습니다."),
            "unknown_intent": ("지원하지 않는 명령입니다."),
        }

        print(messages.get(decision["reason"], decision["message"]))

        print("작업을 실행하지 않습니다.")

    # 실행 결과 요약
    def print_execution_summary(self, result):
        print("\n=== Execution Summary ===")

        status = result["status"]

        if status == "completed":
            print("모든 작업이 완료되었습니다.")
            print(f"Authorization: {result['authorization']}")

        elif status == "cancelled":
            print("작업이 취소되었습니다.")

        elif status == "failed":
            print(f"Step {result['failed_step']}에서 작업이 실패했습니다.")

            print(f"실패 원인: {result.get('reason')}")

            print("후속 작업은 실행하지 않습니다.")

        elif status == "rejected":
            print(f"작업이 차단되었습니다: {result.get('reason')}")


# 3. Main Loop
def main():
    image_path = Path(__file__).resolve().parent.parent / "test.jpg"

    agent = RobotAgent(image_path)

    print("===== Robot Agent Started =====")
    print(f"Input image: {image_path}")
    print("Mode: Mock Tool Execution")
    print(f"Approval mode: {agent.policy.mode}")

    print("\n사용 가능한 시스템 명령:")
    print("  status : 현재 로봇 상태 확인")
    print("  policy : 현재 승인 정책 확인")
    print("  exit   : Agent 종료")

    while True:
        try:
            command = input("\n작업 명령을 입력하세요: ").strip()

            if command.lower() in {"exit", "quit", "종료"}:
                print("Agent를 종료합니다.")
                break

            if not command:
                continue

            if command.lower() in {"status", "상태"}:
                agent.print_json("Current Robot State", agent.state.to_dict())

                continue

            if command.lower() in {"policy", "정책"}:
                print(f"Approval mode: {agent.policy.mode}")

                continue

            # 독립 실행에서는 기존 Mock 동작 유지
            agent.process(command, execute=True)

        except UnicodeDecodeError:
            print("입력 인코딩 오류입니다. 다시 입력해 주세요.")

        except (KeyboardInterrupt, EOFError):
            print("\nAgent를 종료합니다.")
            break

        except json.JSONDecodeError:
            print("모델 응답이 올바른 JSON 형식이 아닙니다.")

        except Exception as e:
            print(f"Agent 처리 실패: {e}")


if __name__ == "__main__":
    main()
