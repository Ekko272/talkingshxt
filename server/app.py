from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
import socketio
from pydantic import BaseModel

from .rooms import get_or_create, remove_user, size, snapshot
from .types import User

# Socket.IO server (ASGI)
sio = socketio.AsyncServer(async_mode="asgi", cors_allowed_origins="*")
fastapi_app = FastAPI()

# Serve static frontend
fastapi_app.mount("/", StaticFiles(directory="server/static", html=True), name="static")

app = socketio.ASGIApp(sio, other_asgi_app=fastapi_app)

class JoinPayload(BaseModel):
    roomId: str
    name: str

@sio.event
async def connect(sid, environ):
    # You can store sid->room mapping in session
    await sio.save_session(sid, {"roomId": None})

@sio.event
async def disconnect(sid):
    sess = await sio.get_session(sid)
    room_id = sess.get("roomId")
    if room_id:
        r = get_or_create(room_id)
        remove_user(room_id, sid)
        await sio.emit("room:state", snapshot(r), room=room_id)

@sio.on("room:join")
async def room_join(sid, data):
    payload = JoinPayload(**data)

    if size(payload.roomId) >= 12:
        await sio.emit("room:error", {"code": "ROOM_FULL", "message": "Room is full (12/12)."}, to=sid)
        return

    r = get_or_create(payload.roomId)
    r.users[sid] = User(sid=sid, name=payload.name, role="watcher")

    await sio.enter_room(sid, payload.roomId)
    await sio.save_session(sid, {"roomId": payload.roomId})

    await sio.emit("room:state", snapshot(r), room=payload.roomId)

@sio.on("speaker:request")
async def speaker_request(sid):
    sess = await sio.get_session(sid)
    room_id = sess.get("roomId")
    if not room_id: return

    r = get_or_create(room_id)
    if sid in r.speaker_slots:
        return

    a, b = r.speaker_slots
    if a is None:
        a = sid
    elif b is None:
        b = sid
    else:
        await sio.emit("room:error", {"code": "NO_SPEAKER_SLOT", "message": "Both speaker slots are taken."}, to=sid)
        return

    r.speaker_slots = (a, b)
    if sid in r.users:
        r.users[sid].role = "speaker"

    await sio.emit("room:state", snapshot(r), room=room_id)

@sio.on("speaker:leave")
async def speaker_leave(sid):
    sess = await sio.get_session(sid)
    room_id = sess.get("roomId")
    if not room_id: return

    r = get_or_create(room_id)
    a, b = r.speaker_slots
    if a == sid: a = None
    if b == sid: b = None
    r.speaker_slots = (a, b)

    if sid in r.users:
        r.users[sid].role = "watcher"

    await sio.emit("room:state", snapshot(r), room=room_id)

@sio.on("vote:cast")
async def vote_cast(sid, data):
    sess = await sio.get_session(sid)
    room_id = sess.get("roomId")
    if not room_id: return

    vote = data.get("vote")
    if vote not in ("A", "B"): return

    r = get_or_create(room_id)
    # optional: watchers only
    if r.users.get(sid) and r.users[sid].role != "watcher":
        return

    r.votes[sid] = vote
    await sio.emit("room:state", snapshot(r), room=room_id)

@sio.on("rtc:signal")
async def rtc_signal(sid, data):
    """
    data: { to: <targetSid>, data: <offer/answer/candidate> }
    Relay only between speakers in same room.
    """
    sess = await sio.get_session(sid)
    room_id = sess.get("roomId")
    if not room_id: return

    r = get_or_create(room_id)
    to = data.get("to")
    payload = data.get("data")

    if sid not in r.speaker_slots or to not in r.speaker_slots:
        return

    await sio.emit("rtc:signal", {"from": sid, "data": payload}, to=to)
