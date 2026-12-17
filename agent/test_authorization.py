from approval_policy import ApprovalPolicy
from dispatcher import ToolDispatcher
from robot_state import RobotState
from tools import RobotTools


def create_dispatcher(mode, held_object=None):
    state = RobotState(held_object=held_object)

    tools = RobotTools(state)

    policy = ApprovalPolicy(mode)

    dispatcher = ToolDispatcher(tools, policy=policy)

    return state, dispatcher


def create_move_plan():
    return {
        "status": "ready",
        "intent": "move",
        "requires_approval": True,
        "steps": [{"step": 1, "tool": "navigate", "arguments": {"destination": "A"}}],
    }


def create_pick_plan():
    return {
        "status": "ready",
        "intent": "pick",
        "requires_approval": True,
        "steps": [{"step": 1, "tool": "pick_object", "arguments": {"color": "blue"}}],
    }


def main():
    tests = [
        (
            "Conditional automatic move",
            "conditional",
            None,
            create_move_plan(),
            False,
            True,
            "completed",
            "automatic",
        ),
        (
            "Strict automatic move blocked",
            "strict",
            None,
            create_move_plan(),
            False,
            True,
            "rejected",
            "none",
        ),
        (
            "Loaded automatic move blocked",
            "conditional",
            "red",
            create_move_plan(),
            False,
            True,
            "rejected",
            "none",
        ),
        (
            "Automatic pick blocked",
            "conditional",
            None,
            create_pick_plan(),
            False,
            True,
            "rejected",
            "none",
        ),
        (
            "Manual pick approved",
            "conditional",
            None,
            create_pick_plan(),
            True,
            False,
            "completed",
            "manual",
        ),
        (
            "No authorization",
            "conditional",
            None,
            create_move_plan(),
            False,
            False,
            "cancelled",
            "none",
        ),
        (
            "Conflicting authorization",
            "conditional",
            None,
            create_move_plan(),
            True,
            True,
            "rejected",
            "none",
        ),
        (
            "Manual pick while holding",
            "conditional",
            "red",
            create_pick_plan(),
            True,
            False,
            "rejected",
            "none",
        ),
    ]

    print("===== Authorization Test =====")

    for test in tests:
        (
            title,
            mode,
            held,
            plan,
            approved,
            automatic,
            expected_status,
            expected_auth,
        ) = test

        state, dispatcher = create_dispatcher(mode, held)

        before = state.to_dict()

        result = dispatcher.execute_plan(plan, approved=approved, automatic=automatic)

        print(f"\n=== {title} ===")

        print(f"Status: {result['status']}")

        print(f"Authorization: {result['authorization']}")

        assert result["status"] == expected_status

        assert result["authorization"] == expected_auth

        if expected_status != "completed":
            assert state.to_dict() == before
            assert len(result["results"]) == 0

        elif plan["intent"] == "move":
            assert state.location == "A"

        elif plan["intent"] == "pick":
            assert state.held_object == "blue"

        print("[PASS]")

    print("\n===== Test Completed =====")
    print(f"All {len(tests)} authorization tests passed.")


if __name__ == "__main__":
    main()
