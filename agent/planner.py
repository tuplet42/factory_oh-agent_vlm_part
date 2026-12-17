
from intent_parser import VALID_DESTINATIONS
from simple_agent import SUPPORTED_COLORS


class Planner:

    def create_plan(self, intent_result, vision_result=None):
        intent = intent_result["intent"]
        destination = intent_result["destination"]

        # 지원하지 않는 명령
        if intent == "unknown":
            return {
                "status": "rejected",
                "reason": "unknown_intent",
                "steps": []
            }

        # 이미지 기반 대상 식별이 필요한 명령
        if intent in {"query", "pick", "deliver"}:

            if vision_result is None:
                return {
                    "status": "rejected",
                    "reason": "vision_result_missing",
                    "steps": []
                }

            if vision_result["status"] != "found":
                return {
                    "status": "rejected",
                    "reason": vision_result["status"],
                    "steps": []
                }

            color = vision_result["color"]

            if color not in SUPPORTED_COLORS:
                return {
                    "status": "rejected",
                    "reason": "invalid_color",
                    "steps": []
                }

        # 목적지 검증
        if intent in {"move", "deliver", "return_home"}:
            if destination not in VALID_DESTINATIONS:
                return {
                    "status": "rejected",
                    "reason": "invalid_destination",
                    "steps": []
                }

        # 정보 질문: 물리적인 작업 없음
        if intent == "query":
            return {
                "status": "ready",
                "intent": intent,
                "answer": {
                    "color": color
                },
                "requires_approval": False,
                "steps": []
            }

        # 물체 집기
        if intent == "pick":
            steps = [
                {
                    "tool": "pick_object",
                    "arguments": {
                        "color": color
                    }
                }
            ]

        # 물체 배송
        elif intent == "deliver":
            steps = [
                {
                    "tool": "pick_object",
                    "arguments": {
                        "color": color
                    }
                },
                {
                    "tool": "navigate",
                    "arguments": {
                        "destination": destination
                    }
                },
                {
                    "tool": "place_object",
                    "arguments": {}
                }
            ]

        # 목적지 이동
        elif intent == "move":
            steps = [
                {
                    "tool": "navigate",
                    "arguments": {
                        "destination": destination
                    }
                }
            ]

        # 출발점 복귀
        elif intent == "return_home":
            steps = [
                {
                    "tool": "navigate",
                    "arguments": {
                        "destination": "HOME"
                    }
                }
            ]

        else:
            return {
                "status": "rejected",
                "reason": "unsupported_intent",
                "steps": []
            }

        # 작업 순서 부여
        for index, step in enumerate(steps, start=1):
            step["step"] = index

        return {
            "status": "ready",
            "intent": intent,
            "requires_approval": True,
            "steps": steps
        }
