import json

from robot_state import RobotState
from tools import RobotTools


def run_test(title, function, expected, **kwargs):
    print(f"\n=== {title} ===")

    result = function(**kwargs)

    print(json.dumps(result, indent=2, ensure_ascii=False))

    assert result["success"] == expected, f"Unexpected result: {title}"

    print("[PASS]")


def main():
    state = RobotState()
    tools = RobotTools(state)

    print("===== Mock Tool Test =====")

    print(json.dumps(state.to_dict(), indent=2))

    # 1. 정상 집기
    run_test("Pick red block", tools.pick_object, True, color="red")

    assert state.held_object == "red"

    # 2. 이미 물체를 들고 있는 상태에서 집기
    run_test("Pick while holding", tools.pick_object, False, color="blue")

    assert state.held_object == "red"

    # 3. 물체를 들고 목적지 이동
    run_test("Navigate to A", tools.navigate, True, destination="A")

    assert state.location == "A"
    assert state.held_object == "red"

    # 4. 물체 내려놓기
    run_test("Place object", tools.place_object, True)

    assert state.held_object is None

    # 5. 물체가 없는 상태에서 내려놓기
    run_test("Place without object", tools.place_object, False)

    # 6. 지원하지 않는 색상
    run_test("Unsupported color", tools.pick_object, False, color="orange")

    # 7. 지원하지 않는 목적지
    run_test("Invalid destination", tools.navigate, False, destination="Z")

    assert state.location == "A"

    # 8. 출발점 복귀
    run_test("Return home", tools.navigate, True, destination="HOME")

    assert state.location == "HOME"
    assert state.held_object is None

    print("\n===== Final Robot State =====")

    print(json.dumps(state.to_dict(), indent=2))

    print("\nAll 8 tests passed.")


if __name__ == "__main__":
    main()
