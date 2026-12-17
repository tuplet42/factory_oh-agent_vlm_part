from dataclasses import asdict, dataclass
from typing import Optional


@dataclass
class RobotState:
    # 로봇의 현재 위치
    location: str = "HOME"

    # 현재 들고 있는 물체의 색상
    held_object: Optional[str] = None

    # 마지막으로 수행한 작업
    last_action: Optional[str] = None

    def is_holding(self):
        return self.held_object is not None

    def to_dict(self):
        return asdict(self)
