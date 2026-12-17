import json

from dispatcher import ToolDispatcher
from robot_state import RobotState
from tools import RobotTools


def create_delivery_plan(color="red", destination="A"):
    return {
        "status": "ready",
        "intent": "deliver",
        "requires_approval": True,
        "steps": [
            {"step": 1, "tool": "pick_object", "arguments": {"color": color}},
            {"step": 2, "tool": "navigate", "arguments": {"destination": destination}},
            {"step": 3, "tool": "place_object", "arguments": {}},
        ],
    }


def create_dispatcher():
    state = RobotState()
    tools = RobotTools(state)
    dispatcher = ToolDispatcher(tools)

    return state, tools, dispatcher


def print_result(result):
    print(json.dumps(result, indent=2, ensure_ascii=False))


def main():
    print("===== Tool Dispatcher Test =====")

    # Test 1. 정상적인 배송 계획 실행
    print("\n=== Test 1: Normal delivery ===")

    state, tools, dispatcher = create_dispatcher()

    plan = create_delivery_plan(color="red", destination="A")

    result = dispatcher.execute_plan(plan, approved=True)

    print_result(result)

    assert result["status"] == "completed"
    assert len(result["results"]) == 3
    assert state.location == "A"
    assert state.held_object is None

    print("[PASS]")

    # Test 2. 사용자 승인 없음
    print("\n=== Test 2: No approval ===")

    state, tools, dispatcher = create_dispatcher()

    result = dispatcher.execute_plan(create_delivery_plan())

    print_result(result)

    assert result["status"] == "cancelled"
    assert len(result["results"]) == 0
    assert state.location == "HOME"
    assert state.held_object is None

    print("[PASS]")

    # Test 3. 집기 실패 시 후속 작업 차단
    print("\n=== Test 3: Pick failure ===")

    state, tools, dispatcher = create_dispatcher()

    # 이미 파란색 블록을 들고 있는 상태
    tools.pick_object("blue")

    result = dispatcher.execute_plan(create_delivery_plan(), approved=True)

    print_result(result)

    assert result["status"] == "rejected"
    assert result["reason"] == "already_holding"
    assert len(result["results"]) == 0
    assert state.location == "HOME"
    assert state.held_object == "blue"

    print("[PASS]")

    # Test 4. 등록되지 않은 Tool 차단
    print("\n=== Test 4: Unknown tool ===")

    state, tools, dispatcher = create_dispatcher()

    plan = create_delivery_plan()

    plan["steps"][1]["tool"] = "unknown_tool"

    result = dispatcher.execute_plan(plan, approved=True)

    print_result(result)

    assert result["status"] == "rejected"
    assert len(result["results"]) == 0
    assert state.location == "HOME"
    assert state.held_object is None

    print("[PASS]")

    # Test 5. 필수 인자 누락
    print("\n=== Test 5: Missing argument ===")

    state, tools, dispatcher = create_dispatcher()

    plan = create_delivery_plan()

    plan["steps"][0]["arguments"] = {}

    result = dispatcher.execute_plan(plan, approved=True)

    print_result(result)

    assert result["status"] == "rejected"
    assert len(result["results"]) == 0
    assert state.held_object is None

    print("[PASS]")

    # Test 6. 잘못된 목적지 사전 차단
    print("\n=== Test 6: Invalid destination ===")

    state, tools, dispatcher = create_dispatcher()

    plan = create_delivery_plan(destination="Z")

    result = dispatcher.execute_plan(plan, approved=True)

    print_result(result)

    assert result["status"] == "rejected"
    assert len(result["results"]) == 0
    assert state.location == "HOME"
    assert state.held_object is None

    print("[PASS]")

    # Test 7. 실행 순서 오류
    print("\n=== Test 7: Invalid step order ===")

    state, tools, dispatcher = create_dispatcher()

    plan = create_delivery_plan()

    plan["steps"][1]["step"] = 3

    result = dispatcher.execute_plan(plan, approved=True)

    print_result(result)

    assert result["status"] == "rejected"
    assert len(result["results"]) == 0
    assert state.held_object is None

    print("[PASS]")

    # Test 8. 이동 실패 시 내려놓기 차단
    print("\n=== Test 8: Navigation failure ===")

    state, tools, dispatcher = create_dispatcher()

    # 이동 실패 상황을 강제로 재현
    def failed_navigation(destination):
        return tools.failure("Mock navigation failure")

    dispatcher.registry["navigate"] = failed_navigation

    result = dispatcher.execute_plan(create_delivery_plan(), approved=True)

    print_result(result)

    assert result["status"] == "failed"
    assert result["failed_step"] == 2
    assert len(result["results"]) == 2
    assert state.location == "HOME"
    assert state.held_object == "red"

    print("[PASS]")

    print("\n===== Test Completed =====")
    print("All 8 dispatcher tests passed.")


if __name__ == "__main__":
    main()
