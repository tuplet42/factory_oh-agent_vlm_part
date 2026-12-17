class ApprovalManager:
    def __init__(self, require_approval=True):
        self.require_approval = require_approval

    def request_approval(self, plan):
        if plan.get("status") != "ready":
            return False

        if plan.get("requires_approval") is not True:
            return False

        if not self.require_approval:
            print("[APPROVAL] Mock automatic approval")
            return True

        print("\n===== User Approval =====")
        print("다음 작업을 실행하시겠습니까?")

        for step in plan["steps"]:
            print(f"Step {step['step']}: {step['tool']} {step['arguments']}")

        while True:
            try:
                answer = input("\n실행 승인 (y/n): ").strip().lower()

            except UnicodeDecodeError:
                print("입력 오류입니다. 다시 입력해 주세요.")
                continue

            except (KeyboardInterrupt, EOFError):
                print("\n작업이 취소되었습니다.")
                return False

            if answer in {"y", "yes", "승인"}:
                print("[APPROVAL] 작업 승인")
                return True

            if answer in {"n", "no", "취소", "거부"}:
                print("[APPROVAL] 작업 취소")
                return False

            print("y 또는 n을 입력해 주세요.")
