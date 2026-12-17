class ApprovalPolicy:
    VALID_MODES = {"strict", "conditional"}

    def __init__(self, mode="strict"):
        if mode not in self.VALID_MODES:
            raise ValueError(f"Invalid approval mode: {mode}")

        self.mode = mode

    def decision(self, action, reason, message):
        return {
            "action": action,
            "reason": reason,
            "message": message,
            "mode": self.mode,
        }

    def evaluate(self, plan, state):
        # 1. 이미 거부된 작업 처리
        if plan["status"] != "ready":
            reason = plan.get("reason", "invalid_plan")

            if reason in {"ambiguous", "missing_target", "missing_destination"}:
                return self.decision(
                    "clarify", reason, "명령을 구체적으로 입력해 주세요."
                )

            return self.decision("reject", reason, "실행할 수 없는 작업입니다.")

        intent = plan.get("intent")
        steps = plan.get("steps", [])

        # 2. 정보 조회는 승인 불필요
        if intent == "query" and not steps:
            return self.decision(
                "auto_execute", "read_only", "정보 조회는 승인이 필요하지 않습니다."
            )

        # 3. 실행 가능한 작업 확인
        if not steps:
            return self.decision("reject", "empty_plan", "실행할 작업이 없습니다.")

        if plan.get("requires_approval") is not True:
            return self.decision(
                "reject", "invalid_plan", "잘못된 물리 작업 계획입니다."
            )

        # 4. 작업 수행 가능 여부 사전 검사
        # 실제 상태를 변경하지 않고 가상 상태만 사용
        simulated_held = state.held_object

        for step in steps:
            tool = step["tool"]

            if tool == "pick_object":
                if simulated_held is not None:
                    return self.decision(
                        "reject",
                        "already_holding",
                        f"이미 물체를 들고 있습니다: {simulated_held}",
                    )

                simulated_held = step["arguments"]["color"]

            elif tool == "place_object":
                if simulated_held is None:
                    return self.decision(
                        "reject", "nothing_to_place", "현재 들고 있는 물체가 없습니다."
                    )

                simulated_held = None

            elif tool == "navigate":
                pass

            else:
                return self.decision(
                    "reject", "unknown_tool", f"지원하지 않는 Tool: {tool}"
                )

        # 5. Strict 모드
        if self.mode == "strict":
            return self.decision(
                "require_approval", "strict_mode", "모든 물리 작업에 승인이 필요합니다."
            )

        # 6. Conditional 모드
        # 빈 상태의 단일 이동 작업만 자동 허용
        if (
            intent in {"move", "return_home"}
            and not state.is_holding()
            and len(steps) == 1
            and steps[0]["tool"] == "navigate"
        ):
            return self.decision(
                "auto_execute",
                "empty_robot_navigation",
                "빈 상태의 이동 작업을 자동 허용합니다.",
            )

        # 7. 나머지 물리 작업은 승인 필요
        return self.decision(
            "require_approval",
            "physical_manipulation_or_loaded_motion",
            "물체 조작 또는 물체 보유 이동은 사용자 승인이 필요합니다.",
        )
