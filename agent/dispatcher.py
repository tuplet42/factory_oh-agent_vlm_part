import inspect

from approval_policy import ApprovalPolicy
from intent_parser import VALID_DESTINATIONS
from simple_agent import SUPPORTED_COLORS


class ToolDispatcher:
    def __init__(self, tools, policy=None):
        self.tools = tools

        self.policy = policy if policy is not None else ApprovalPolicy("strict")

        self.registry = {
            "pick_object": tools.pick_object,
            "navigate": tools.navigate,
            "place_object": tools.place_object,
        }

    # 1. 개별 Tool 검증
    def validate_step(self, step, expected_index):
        if not isinstance(step, dict):
            raise ValueError("잘못된 Step 형식입니다.")

        if type(step.get("step")) is not int or step["step"] != expected_index:
            raise ValueError("잘못된 실행 순서입니다.")

        tool_name = step.get("tool")
        arguments = step.get("arguments")

        if not isinstance(tool_name, str):
            raise ValueError("잘못된 Tool 이름입니다.")

        if tool_name not in self.registry:
            raise ValueError(f"등록되지 않은 Tool: {tool_name}")

        if not isinstance(arguments, dict):
            raise ValueError("잘못된 arguments 형식입니다.")

        function = self.registry[tool_name]

        inspect.signature(function).bind(**arguments)

        if tool_name == "pick_object":
            color = arguments["color"]

            if not isinstance(color, str) or color not in SUPPORTED_COLORS:
                raise ValueError(f"지원하지 않는 색상: {color}")

        elif tool_name == "navigate":
            destination = arguments["destination"]

            if (
                not isinstance(destination, str)
                or destination not in VALID_DESTINATIONS
            ):
                raise ValueError(f"지원하지 않는 목적지: {destination}")

    # 2. 전체 작업 계획 검증
    def validate_plan(self, plan):
        if not isinstance(plan, dict):
            raise ValueError("잘못된 실행 계획입니다.")

        if plan.get("status") != "ready":
            raise ValueError("실행 가능한 계획이 아닙니다.")

        if plan.get("requires_approval") is not True:
            raise ValueError("잘못된 물리 작업 계획입니다.")

        steps = plan.get("steps")

        if not isinstance(steps, list) or not steps:
            raise ValueError("실행할 작업이 없습니다.")

        for index, step in enumerate(steps, start=1):
            self.validate_step(step, index)

        # Intent와 Tool 실행 순서 일치 확인
        expected_tools = {
            "pick": ["pick_object"],
            "deliver": ["pick_object", "navigate", "place_object"],
            "move": ["navigate"],
            "return_home": ["navigate"],
            "place": ["place_object"],
        }

        intent = plan.get("intent")
        actual_tools = [step["tool"] for step in steps]

        if actual_tools != expected_tools.get(intent):
            raise ValueError("Intent와 Tool 실행 순서가 일치하지 않습니다.")

        if intent == "return_home":
            destination = steps[0]["arguments"]["destination"]

            if destination != "HOME":
                raise ValueError("잘못된 복귀 목적지입니다.")

    # 3. 개별 Tool 호출
    def dispatch(self, step):
        tool_name = step["tool"]
        arguments = step["arguments"]

        function = self.registry[tool_name]

        print(f"\n[DISPATCHER] Step {step['step']}: {tool_name}({arguments})")

        result = function(**arguments)

        if not isinstance(result, dict):
            raise ValueError("잘못된 Tool 응답입니다.")

        if type(result.get("success")) is not bool:
            raise ValueError("잘못된 Tool 실행 결과입니다.")

        return result

    # 4. 실행 결과 생성
    def make_result(self, status, results, authorization="none", **extra):
        return {
            "status": status,
            "authorization": authorization,
            "results": results,
            "final_state": self.tools.state.to_dict(),
            **extra,
        }

    # 5. 전체 작업 순차 실행
    def execute_plan(self, plan, approved=False, automatic=False):
        results = []

        # 5.1. 전체 계획 사전 검증
        try:
            self.validate_plan(plan)

        except (ValueError, TypeError) as e:
            return self.make_result("rejected", results, reason=str(e))

        # 5.2. 실행 직전 정책 재검증
        decision = self.policy.evaluate(plan, self.tools.state)

        action = decision["action"]

        if action in {"reject", "clarify"}:
            return self.make_result(
                "rejected", results, reason=decision["reason"], policy=decision
            )

        # 5.3. 실행 권한 검증
        if approved is True and automatic is True:
            return self.make_result(
                "rejected", results, reason="conflicting_authorization"
            )

        if automatic is True:
            if action != "auto_execute":
                return self.make_result(
                    "rejected",
                    results,
                    reason="automatic_execution_not_allowed",
                    policy=decision,
                )

            authorization = "automatic"

        elif approved is True:
            authorization = "manual"

        else:
            return self.make_result(
                "cancelled", results, reason="approval_required", policy=decision
            )

        print(f"\n[DISPATCHER] Authorization: {authorization}")

        # 5.4. Tool 순차 실행
        for step in plan["steps"]:
            try:
                result = self.dispatch(step)

            except Exception as e:
                result = {
                    "success": False,
                    "message": str(e),
                    "state": self.tools.state.to_dict(),
                }

            results.append(
                {
                    "step": step["step"],
                    "tool": step["tool"],
                    "arguments": dict(step["arguments"]),
                    "result": result,
                }
            )

            # 실패 시 후속 작업 중단
            if not result["success"]:
                print(f"[DISPATCHER] Step {step['step']} failed.")

                print("[DISPATCHER] Remaining steps cancelled.")

                return self.make_result(
                    "failed",
                    results,
                    authorization=authorization,
                    failed_step=step["step"],
                    reason=result.get("message"),
                    policy=decision,
                )

        return self.make_result(
            "completed", results, authorization=authorization, policy=decision
        )
