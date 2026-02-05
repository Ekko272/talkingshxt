import time
from typing import Dict, Optional
from .types import RoomState, User

rooms: Dict[str, RoomState] = {}

def get_or_create(room_id: str) -> RoomState:
    if room_id in rooms:
        return rooms[room_id]
    rooms[room_id] = RoomState(
        room_id=room_id,
        created_at=time.time(),
        users={},
        speaker_slots=(None, None),
        votes={}
    )
    return rooms[room_id]

def size(room_id: str) -> int:
    r = rooms.get(room_id)
    return 0 if not r else len(r.users)

def remove_user(room_id: str, sid: str) -> None:
    r = rooms.get(room_id)
    if not r:
        return

    r.users.pop(sid, None)
    r.votes.pop(sid, None)

    a, b = r.speaker_slots
    if a == sid: a = None
    if b == sid: b = None
    r.speaker_slots = (a, b)

    if len(r.users) == 0:
        rooms.pop(room_id, None)

def snapshot(r: RoomState):
    a, b = r.speaker_slots
    tally = {"A": 0, "B": 0}
    for v in r.votes.values():
        tally[v] += 1

    return {
        "roomId": r.room_id,
        "users": [{"id": u.sid, "name": u.name, "role": u.role} for u in r.users.values()],
        "speaker": {"A": a, "B": b},
        "votes": tally
    }
