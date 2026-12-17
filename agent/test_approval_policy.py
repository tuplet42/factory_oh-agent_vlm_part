from approval_policy import ApprovalPolicy
from robot_state import RobotState


def create_plan(intent, steps):
    return {
        "status": "ready",
        "intent": intent,
        "requires_approval": intent != "query",
        "steps": [
            {"step": index, "tool": tool, "arguments": arguments}
            for index, (tool, arguments) in enumerate(steps, start=1)
        ],
    }


def main():
    strict = ApprovalPolicy("strict")
    conditional = ApprovalPolicy("conditional")

    empty = RobotState()

    holding = RobotState(held_object="red")

    move = create_plan("move", [("navigate", {"destination": "A"})])

    home = create_plan("return_home", [("navigate", {"destination": "HOME"})])

    pick = create_plan("pick", [("pick_object", {"color": "blue"})])

    deliver = create_plan(
        "deliver",
        [
            ("pick_object", {"color": "blue"}),
            ("navigate", {"destination": "A"}),
            ("place_object", {}),
        ],
    )

    place = create_plan("place", [("place_object", {})])

    query = create_plan("query", [])

    ambiguous = {"status": "rejected", "reason": "ambiguous", "steps": []}

    not_found = {"status": "rejected", "reason": "not_found", "steps": []}

    missing_destination = {
        "status": "rejected",
        "reason": "missing_destination",
        "steps": [],
    }

    tests = [
        ("Strict empty move", strict, move, empty, "require_approval"),
        ("Conditional empty move", conditional, move, empty, "auto_execute"),
        ("Conditional empty return", conditional, home, empty, "auto_execute"),
        ("Conditional loaded move", conditional, move, holding, "require_approval"),
        ("Conditional loaded return", conditional, home, holding, "require_approval"),
        ("Pick object", conditional, pick, empty, "require_approval"),
        ("Deliver object", conditional, deliver, empty, "require_approval"),
        ("Pick while holding", conditional, pick, holding, "reject"),
        ("Deliver while holding", conditional, deliver, holding, "reject"),
        ("Place without object", conditional, place, empty, "reject"),
        ("Place with object", conditional, place, holding, "require_approval"),
        ("Query in strict mode", strict, query, empty, "auto_execute"),
        ("Ambiguous target", conditional, ambiguous, empty, "clarify"),
        ("Unsupported target", conditional, not_found, empty, "reject"),
        ("Missing destination", conditional, missing_destination, empty, "clarify"),
    ]

    print("===== Approval Policy Test =====")

    for title, policy, plan, state, expected in tests:
        before = state.to_dict()

        result = policy.evaluate(plan, state)

        print(f"\n=== {title} ===")
        print(f"Action: {result['action']}")
        print(f"Reason: {result['reason']}")
        print(f"Expected: {expected}")

        assert result["action"] == expected, title

        # 정책 판단 과정에서 실제 상태 변경 방지
        assert state.to_dict() == before, "Robot state was modified"

        print("[PASS]")

    print("\n===== Test Completed =====")
    print(f"All {len(tests)} approval policy tests passed.")


if __name__ == "__main__":
    main()
