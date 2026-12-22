"""Thread-safe multiplayer room manager and 30Hz async simulation loop."""

from __future__ import annotations

import asyncio
import logging
import re
import threading
import time
from dataclasses import dataclass, field
from typing import Any

from db.supabase_store import SupabaseStore
from game import config
from game.engine import (
    MODES,
    STATE_GAME_OVER,
    STATE_PLAYING,
    STATE_TITLE,
    GameEngine,
)
from game.entities import PlayerInput

logger = logging.getLogger(__name__)

TICK_HZ = 30
TICK_DT = 1.0 / TICK_HZ

MODE_ALIASES = {
    "coop": "online_coop",
    "pvp": "online_pvp",
    "online_coop": "online_coop",
    "online_pvp": "online_pvp",
    "solo": "solo",
    "local_coop": "local_coop",
    "local_pvp": "local_pvp",
}


def normalize_room_mode(mode: str | None) -> str:
    """Normalize shorthand room modes into valid GameEngine modes."""
    if mode is None:
        return "online_coop"
    key = mode.strip().lower()
    normalized = MODE_ALIASES.get(key, key)
    if normalized not in MODES:
        raise ValueError(f"Unsupported mode: {mode!r}. Expected one of {sorted(MODES)}")
    return normalized


@dataclass
class RoomState:
    """Holds one live GameEngine instance, pending player inputs, and sockets."""

    room_id: str
    engine: GameEngine
    inputs: dict[str, PlayerInput] = field(default_factory=dict)
    sockets: dict[Any, str] = field(default_factory=dict)
    last_activity: float = field(default_factory=time.monotonic)
    match_persisted: bool = False


def _slugify_handle(name: str, fallback: str) -> str:
    slug = re.sub(r"[^a-z0-9_-]+", "_", (name or "").strip().lower()).strip("_")
    return slug or fallback


def build_match_record_payload(room_id: str, engine: GameEngine) -> dict[str, Any]:
    """Build a SupabaseStore.record_match payload from a finished GameEngine."""
    winner_name: str | None = None
    if engine.winner and engine.winner in engine.players:
        winner_name = engine.players[engine.winner].name

    unlocked_lvl = min(len(config.WEAPON_TIERS), max(1, engine.wave))
    unlocked_key = config.WEAPON_BY_LEVEL.get(unlocked_lvl, config.WEAPON_TIERS[0])["key"]

    seen_handles: set[str] = set()
    participants: list[dict[str, Any]] = []
    for p in engine.players.values():
        handle = _slugify_handle(p.name, p.player_id)
        if handle in seen_handles:
            handle = f"{handle}_{p.player_id}"
        seen_handles.add(handle)
        participants.append(
            {
                "handle": handle,
                "display_name": p.name,
                "score": p.score,
                "kills": p.kills,
                "level_reached": max(p.weapon_level, unlocked_lvl),
                "weapon_used": p.weapon_key,
                "unlocked_weapon": unlocked_key,
                "is_winner": (engine.winner == p.player_id) if engine.winner else False,
            }
        )

    return {
        "room_code": room_id,
        "mode": engine.mode,
        "wave_reached": engine.wave,
        "winner_name": winner_name,
        "duration_sec": engine.elapsed,
        "participants": participants,
    }


class RoomManager:
    """Manages active multiplayer rooms and drives the 30Hz simulation tick."""

    def __init__(self, tick_hz: int = TICK_HZ) -> None:
        self.tick_hz = max(1, int(tick_hz))
        self.tick_dt = 1.0 / self.tick_hz
        self._rooms: dict[str, RoomState] = {}
        self._lock = threading.RLock()
        self._task: asyncio.Task[None] | None = None
        self._running = False

    def join(
        self,
        room_id: str,
        player_id: str,
        name: str | None = None,
        mode: str = "online_coop",
    ) -> dict[str, Any]:
        """Join (or create) a room, add the player, and return the room snapshot."""
        clean_room = (room_id or "dojo-1").strip() or "dojo-1"
        normalized_mode = normalize_room_mode(mode)
        with self._lock:
            room = self._rooms.get(clean_room)
            if room is None:
                engine = GameEngine(mode=normalized_mode)
                room = RoomState(room_id=clean_room, engine=engine)
                self._rooms[clean_room] = room

            room.engine.add_player(player_id, name=name)
            room.inputs.setdefault(player_id, PlayerInput())
            if room.engine.state == STATE_TITLE:
                room.engine.start_new_run(mode=room.engine.mode)
                room.match_persisted = False
            room.last_activity = time.monotonic()
            return room.engine.to_snapshot()

    def leave(self, room_id: str, player_id: str) -> None:
        """Remove a player from a room and prune empty rooms without sockets."""
        with self._lock:
            room = self._rooms.get(room_id)
            if room is None:
                return
            room.engine.remove_player(player_id)
            room.inputs.pop(player_id, None)
            room.last_activity = time.monotonic()
            if not room.engine.players and not room.sockets:
                self._rooms.pop(room_id, None)

    def set_input(self, room_id: str, player_id: str, player_input: PlayerInput) -> None:
        """Update the latest control input for a player in a room."""
        with self._lock:
            room = self._rooms.get(room_id)
            if room is None:
                return
            if player_id not in room.engine.players:
                return
            prev = room.inputs.get(player_id)
            if prev is not None and prev.cycle_weapon and not player_input.cycle_weapon:
                player_input.cycle_weapon = True
            room.inputs[player_id] = player_input
            room.last_activity = time.monotonic()

    def reset_room(self, room_id: str, mode: str | None = None) -> dict[str, Any]:
        """Restart the room's match, optionally switching mode."""
        clean_room = (room_id or "dojo-1").strip() or "dojo-1"
        with self._lock:
            room = self._rooms.get(clean_room)
            if room is None:
                target_mode = normalize_room_mode(mode)
                engine = GameEngine(mode=target_mode)
                engine.start_new_run(mode=target_mode)
                room = RoomState(room_id=clean_room, engine=engine)
                self._rooms[clean_room] = room
            else:
                target_mode = (
                    normalize_room_mode(mode) if mode is not None else room.engine.mode
                )
                room.engine.start_new_run(mode=target_mode)
                room.inputs.clear()
                room.match_persisted = False
            room.last_activity = time.monotonic()
            return room.engine.to_snapshot()

    def toggle_pause(self, room_id: str) -> dict[str, Any] | None:
        """Toggle pause state on a room and return its updated snapshot."""
        with self._lock:
            room = self._rooms.get(room_id)
            if room is None:
                return None
            room.engine.toggle_pause()
            room.last_activity = time.monotonic()
            return room.engine.to_snapshot()

    def get_snapshot(self, room_id: str) -> dict[str, Any] | None:
        """Return the latest JSON snapshot for a room, or None if not found."""
        with self._lock:
            room = self._rooms.get(room_id)
            if room is None:
                return None
            return room.engine.to_snapshot()

    def list_rooms(self) -> list[dict[str, Any]]:
        """Return metadata and player scoreboards for all active rooms."""
        with self._lock:
            summaries: list[dict[str, Any]] = []
            for room_id in sorted(self._rooms):
                room = self._rooms[room_id]
                eng = room.engine
                summaries.append(
                    {
                        "room_id": room.room_id,
                        "mode": eng.mode,
                        "state": eng.state,
                        "wave": eng.wave,
                        "elapsed": round(eng.elapsed, 1),
                        "player_count": len(eng.players),
                        "connected_clients": len(room.sockets),
                        "players": [
                            {
                                "player_id": p.player_id,
                                "name": p.name,
                                "slot": p.slot,
                                "hp": p.hp,
                                "score": p.score,
                                "kills": p.kills,
                                "alive": p.alive,
                            }
                            for p in eng.players.values()
                        ],
                    }
                )
            return summaries

    def attach_socket(self, room_id: str, player_id: str, websocket: Any) -> None:
        """Register an active WebSocket connection on a room."""
        with self._lock:
            room = self._rooms.get(room_id)
            if room is None:
                return
            room.sockets[websocket] = player_id

    def detach_socket(self, room_id: str, websocket: Any) -> str | None:
        """Unregister a WebSocket connection from a room."""
        with self._lock:
            room = self._rooms.get(room_id)
            if room is None:
                return None
            return room.sockets.pop(websocket, None)

    def _persist_match_in_background(self, payload: dict[str, Any]) -> None:
        """Persist finished match to Supabase in a daemon thread so the 30Hz loop never blocks."""
        def _worker() -> None:
            try:
                with SupabaseStore.from_env_or_secrets() as store:
                    store.record_match(**payload)
            except Exception:
                logger.exception("Background Supabase match persistence failed")

        thread = threading.Thread(
            target=_worker,
            name=f"nr-persist-{payload.get('room_code', 'room')}",
            daemon=True,
        )
        thread.start()

    def step_room(self, room_id: str, dt: float | None = None) -> dict[str, Any] | None:
        """Advance a single room's simulation by dt seconds and return its snapshot."""
        step_dt = self.tick_dt if dt is None else dt
        persist_payload: dict[str, Any] | None = None
        with self._lock:
            room = self._rooms.get(room_id)
            if room is None:
                return None
            prev_state = room.engine.state
            if prev_state == STATE_PLAYING:
                room.engine.update_multiplayer(step_dt, room.inputs)
                for inp in room.inputs.values():
                    inp.cycle_weapon = False
                if (
                    room.engine.state == STATE_GAME_OVER
                    and not room.match_persisted
                    and room.engine.players
                ):
                    room.match_persisted = True
                    persist_payload = build_match_record_payload(room.room_id, room.engine)
            snapshot = room.engine.to_snapshot()

        if persist_payload is not None:
            self._persist_match_in_background(persist_payload)
        return snapshot

    async def broadcast_snapshot(self, room_id: str, snapshot: dict[str, Any]) -> None:
        """Send a snapshot payload to all connected WebSockets in a room."""
        with self._lock:
            room = self._rooms.get(room_id)
            if room is None or not room.sockets:
                return
            sockets = list(room.sockets.keys())

        payload = {"type": "snapshot", "room_id": room_id, **snapshot}
        dead: list[Any] = []
        for ws in sockets:
            try:
                await ws.send_json(payload)
            except Exception:
                dead.append(ws)

        if dead:
            with self._lock:
                room = self._rooms.get(room_id)
                if room is not None:
                    for ws in dead:
                        pid = room.sockets.pop(ws, None)
                        if pid is not None and pid not in room.sockets.values():
                            room.engine.remove_player(pid)
                            room.inputs.pop(pid, None)
                    if not room.engine.players and not room.sockets:
                        self._rooms.pop(room_id, None)

    async def _tick_loop(self) -> None:
        """Background 30Hz loop advancing active rooms and broadcasting snapshots."""
        self._running = True
        last_time = time.perf_counter()
        try:
            while self._running:
                await asyncio.sleep(self.tick_dt)
                now = time.perf_counter()
                dt = min(0.1, max(0.001, now - last_time))
                last_time = now

                with self._lock:
                    active_rooms = [
                        room_id
                        for room_id, room in self._rooms.items()
                        if room.sockets
                    ]

                for room_id in active_rooms:
                    snap = self.step_room(room_id, dt)
                    if snap is not None:
                        await self.broadcast_snapshot(room_id, snap)
        except asyncio.CancelledError:
            raise
        except Exception:
            logger.exception("RoomManager tick loop failed")
        finally:
            self._running = False

    def ensure_loop_running(self) -> None:
        """Start the 30Hz async simulation loop on the running event loop if needed."""
        try:
            loop = asyncio.get_running_loop()
        except RuntimeError:
            return
        if self._task is not None and not self._task.done():
            return
        self._task = loop.create_task(self._tick_loop())

    async def stop(self) -> None:
        """Stop the background simulation loop cleanly."""
        self._running = False
        task = self._task
        self._task = None
        if task is not None and not task.done():
            task.cancel()
            try:
                await task
            except asyncio.CancelledError:
                pass


room_manager = RoomManager()
