from dataclasses import dataclass
from typing import Dict, Literal, Optional, Tuple

Role = Literal["speaker", "watcher"]
Vote = Literal["A", "B"]

@dataclass
class User:
    sid: str
    name: str
    role: Role = "watcher"

@dataclass
class RoomState:
    room_id: str
    created_at: float
    users: Dict[str, User]
    speaker_slots: Tuple[Optional[str], Optional[str]]  # (A_sid, B_sid)
    votes: Dict[str, Vote]  # voter_sid -> A/B
