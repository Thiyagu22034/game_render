"""ASGI entrypoint serving the Streamlit UI, REST lobby APIs, and WebSocket rooms."""

from __future__ import annotations

from contextlib import asynccontextmanager
from pathlib import Path
from uuid import uuid4

import streamlit as st
from starlette.requests import Request
from starlette.responses import JSONResponse
from starlette.routing import Route, WebSocketRoute
from starlette.websockets import WebSocket, WebSocketDisconnect

from game.entities import PlayerInput
from server.rooms import room_manager

STREAMLIT_SCRIPT = Path(__file__).resolve().parent / "streamlit_app.py"


@asynccontextmanager
async def lifespan(_app: st.App):
    """Start and cleanly stop the 30Hz multiplayer room simulation loop."""
    room_manager.ensure_loop_running()
    try:
        yield {"room_manager": room_manager}
    finally:
        await room_manager.stop()


async def health(_request: Request) -> JSONResponse:
    """Health check endpoint reporting server readiness and active room count."""
    rooms = room_manager.list_rooms()
    return JSONResponse(
        {
            "status": "ok",
            "rooms": len(rooms),
            "players": sum(r["player_count"] for r in rooms),
        }
    )


async def rooms_endpoint(_request: Request) -> JSONResponse:
    """Return live multiplayer room summaries."""
    return JSONResponse({"rooms": room_manager.list_rooms()})


async def ws_endpoint(websocket: WebSocket) -> None:
    """Real-time WebSocket endpoint for multiplayer room input and snapshots."""
    await websocket.accept()
    room_manager.ensure_loop_running()

    room_id = str(websocket.path_params.get("room_id") or "dojo-1")
    player_id = websocket.query_params.get("player_id") or f"p_{uuid4().hex[:8]}"
    name = websocket.query_params.get("name") or player_id
    mode = websocket.query_params.get("mode") or "online_coop"

    snapshot = room_manager.join(room_id, player_id, name=name, mode=mode)
    room_manager.attach_socket(room_id, player_id, websocket)

    await websocket.send_json(
        {
            "type": "welcome",
            "player_id": player_id,
            "room_id": room_id,
            **snapshot,
        }
    )
    await room_manager.broadcast_snapshot(room_id, snapshot)

    try:
        while True:
            data = await websocket.receive_json()
            if not isinstance(data, dict):
                continue

            msg_type = data.get("type", "input")
            if msg_type == "ping":
                await websocket.send_json({"type": "pong"})
            elif msg_type == "join":
                new_name = data.get("name") or name
                new_mode = data.get("mode") or mode
                snap = room_manager.join(room_id, player_id, name=new_name, mode=new_mode)
                await websocket.send_json(
                    {
                        "type": "welcome",
                        "player_id": player_id,
                        "room_id": room_id,
                        **snap,
                    }
                )
                await room_manager.broadcast_snapshot(room_id, snap)
            elif msg_type == "reset":
                snap = room_manager.reset_room(room_id, mode=data.get("mode"))
                await room_manager.broadcast_snapshot(room_id, snap)
            elif msg_type == "pause":
                snap = room_manager.toggle_pause(room_id)
                if snap is not None:
                    await room_manager.broadcast_snapshot(room_id, snap)
            elif msg_type == "input":
                aim_x = data.get("aim_x")
                aim_y = data.get("aim_y")
                inp = PlayerInput(
                    move_x=float(data.get("move_x", 0.0)),
                    move_y=float(data.get("move_y", 0.0)),
                    dash=bool(data.get("dash", False)),
                    attack=bool(data.get("attack", False)),
                    aim_x=float(aim_x) if aim_x is not None else None,
                    aim_y=float(aim_y) if aim_y is not None else None,
                    shoot=bool(data.get("shoot", False)),
                    cycle_weapon=bool(data.get("cycle_weapon", False)),
                )
                room_manager.set_input(room_id, player_id, inp)
    except WebSocketDisconnect:
        pass
    finally:
        room_manager.detach_socket(room_id, websocket)
        room_manager.leave(room_id, player_id)
        snap = room_manager.get_snapshot(room_id)
        if snap is not None:
            await room_manager.broadcast_snapshot(room_id, snap)


app = st.App(
    STREAMLIT_SCRIPT,
    lifespan=lifespan,
    routes=[
        WebSocketRoute("/ws/{room_id}", ws_endpoint),
        Route("/api/health", health),
        Route("/api/rooms", rooms_endpoint),
    ],
)

if __name__ == "__main__":
    app.run()
