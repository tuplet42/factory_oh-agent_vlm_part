from intent_parser import VALID_DESTINATIONS
from simple_agent import SUPPORTED_COLORS


class RobotTools:
    def __init__(self, state):
        self.state = state

    def success(self, message):
        return {"success": True, "message": message, "state": self.state.to_dict()}

    def failure(self, message):
        return {"success": False, "message": message, "state": self.state.to_dict()}

    # Tool 1. 물체 집기 - pick_object
    def pick_object(self, color):
        if not isinstance(color, str):
            return self.failure("잘못된 색상 형식입니다.")

        if color not in SUPPORTED_COLORS:
            return self.failure(f"지원하지 않는 색상: {color}")

        if self.state.is_holding():
            return self.failure(f"이미 물체를 들고 있습니다: {self.state.held_object}")

        print(f"[MOCK] Picking {color} object")

        self.state.held_object = color
        self.state.last_action = "pick_object"

        return self.success(f"{color} 블록 집기 성공")

    # Tool 2. 목적지 이동
    def navigate(self, destination):
        if not isinstance(destination, str):
            return self.failure("잘못된 목적지 형식입니다.")

        if destination not in VALID_DESTINATIONS:
            return self.failure(f"지원하지 않는 목적지: {destination}")

        previous_location = self.state.location

        print(f"[MOCK] Navigating {previous_location} -> {destination}")

        self.state.location = destination
        self.state.last_action = "navigate"

        return self.success(f"{destination} 구역 이동 성공")

    # Tool 3. 물체 내려놓기
    def place_object(self):
        if not self.state.is_holding():
            return self.failure("현재 들고 있는 물체가 없습니다.")

        color = self.state.held_object

        print(f"[MOCK] Placing {color} object at {self.state.location}")

        self.state.held_object = None
        self.state.last_action = "place_object"

        return self.success(f"{self.state.location} 구역에 {color} 블록 내려놓기 성공")
