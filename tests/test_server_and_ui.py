"""Tests for RoomManager, st.App ASGI routes/WebSockets, CCv2 arena, and Streamlit UI."""

from __future__ import annotations

from pathlib import Path
import threading
import time
from typing import Any

import pytest
from starlette.testclient import TestClient
from streamlit.testing.v1 import AppTest

import app as asgi_app
from components.arena import load_sprite_data_uris
from game.entities import PlayerInput
from server.rooms import RoomManager, room_manager

ROOT_DIR = Path(__file__).resolve().parent.parent


def test_room_manager_lifecycle() -> None:
    mgr = RoomManager()
    snap1 = mgr.join("arena-test", "p1", name="Akira", mode="online_coop")
    assert snap1["state"] == "PLAYING"
    assert snap1["mode"] == "online_coop"
    assert len(snap1["players"]) == 1

    snap2 = mgr.join("arena-test", "p2", name="Kuro", mode="online_coop")
    assert len(snap2["players"]) == 2

    start_x = next(p["x"] for p in snap2["players"] if p["player_id"] == "p1")
    mgr.set_input("arena-test", "p1", PlayerInput(move_x=1.0, move_y=0.0, attack=True))
    stepped = mgr.step_room("arena-test", dt=0.1)
    assert stepped is not None
    new_x = next(p["x"] for p in stepped["players"] if p["player_id"] == "p1")
    assert new_x > start_x

    rooms = mgr.list_rooms()
    assert len(rooms) == 1
    assert rooms[0]["room_id"] == "arena-test"
    assert rooms[0]["player_count"] == 2

    reset_snap = mgr.reset_room("arena-test", mode="online_pvp")
    assert reset_snap["mode"] == "online_pvp"
    assert reset_snap["wave"] == 1

    mgr.leave("arena-test", "p1")
    mgr.leave("arena-test", "p2")
    assert mgr.list_rooms() == []


@pytest.fixture(scope="module")
def client():
    with TestClient(asgi_app.app) as test_client:
        yield test_client


def test_api_health_and_rooms(client: TestClient) -> None:
    res_health = client.get("/api/health")
    assert res_health.status_code == 200
    body = res_health.json()
    assert body["status"] == "ok"
    assert isinstance(body["rooms"], int)

    res_rooms = client.get("/api/rooms")
    assert res_rooms.status_code == 200
    assert "rooms" in res_rooms.json()


def test_websocket_multi_client_room(client: TestClient) -> None:
    with (
        client.websocket_connect("/ws/ws-room-1?player_id=p1&name=Akira&mode=online_coop") as ws1,
        client.websocket_connect("/ws/ws-room-1?player_id=p2&name=Kuro&mode=online_coop") as ws2,
    ):
        welcome1 = ws1.receive_json()
        assert welcome1["type"] == "welcome"
        assert welcome1["player_id"] == "p1"

        welcome2 = ws2.receive_json()
        assert welcome2["type"] == "welcome"
        assert welcome2["player_id"] == "p2"
        assert {p["player_id"] for p in welcome2["players"]} == {"p1", "p2"}

        rooms_resp = client.get("/api/rooms").json()
        matching = [r for r in rooms_resp["rooms"] if r["room_id"] == "ws-room-1"]
        assert len(matching) == 1
        assert matching[0]["player_count"] == 2

        initial_p1_x = next(p["x"] for p in welcome2["players"] if p["player_id"] == "p1")

        ws1.send_json({"type": "input", "move_x": 1.0, "move_y": 0.0, "attack": True})

        moved_snap = None
        for _ in range(25):
            msg = ws2.receive_json()
            if msg.get("type") == "snapshot":
                p1 = next((p for p in msg["players"] if p["player_id"] == "p1"), None)
                if p1 is not None and p1["x"] > initial_p1_x + 2.0:
                    moved_snap = msg
                    break
        assert moved_snap is not None, "Expected 30Hz broadcast reflecting p1 movement"

        ws1.send_json({"type": "reset", "mode": "online_pvp"})
        pvp_snap = None
        for _ in range(25):
            msg = ws2.receive_json()
            if msg.get("type") == "snapshot" and msg.get("mode") == "online_pvp":
                pvp_snap = msg
                break
        assert pvp_snap is not None

    assert all(r["room_id"] != "ws-room-1" for r in room_manager.list_rooms())


def test_sprite_data_uris_present() -> None:
    uris = load_sprite_data_uris()
    assert set(uris.keys()) == {"bgSrc", "heroSrc", "droneSrc"}
    for key, val in uris.items():
        assert val.startswith("data:image/png;base64,"), f"Missing sprite data URI for {key}"


def test_streamlit_app_ui_modes(monkeypatch: pytest.MonkeyPatch) -> None:
    class OfflineStubStore:
        enabled = False
        last_error = None

        @classmethod
        def from_env_or_secrets(cls, client=None):
            return cls()

        def __enter__(self):
            return self

        def __exit__(self, *_exc):
            return None

        def fetch_weapon_catalog(self):
            return []

        def fetch_leaderboard(self, limit: int = 15):
            return []

        def fetch_recent_matches(self, limit: int = 10):
            return []

        def record_match(self, **_kwargs):
            return None

    import streamlit as st
    import db.supabase_store as sb_mod

    st.cache_data.clear()
    monkeypatch.setattr(sb_mod, "SupabaseStore", OfflineStubStore)

    at = AppTest.from_file(str(ROOT_DIR / "streamlit_app.py"), default_timeout=15).run()
    assert not at.exception
    assert any("Created by **Thiyagu**" in c.value for c in at.caption)

    # Switch to 2-Player Local
    at.segmented_control(key="mode_category").set_value("2-Player Local").run()
    assert not at.exception
    assert any("Player 1" in md.value and "Player 2" in md.value for md in at.markdown)

    # Switch to Multi-User Online and reset a room
    at.segmented_control(key="mode_category").set_value("Multi-User Online").run()
    assert not at.exception
    at.text_input(key="room_code").set_value("ui-room-9").run()
    at.button(key="reset_arena_btn").click().run()
    assert not at.exception

    rooms = room_manager.list_rooms()
    assert any(r["room_id"] == "ui-room-9" for r in rooms)
    room_manager._rooms.pop("ui-room-9", None)


def test_websocket_shoot_and_cycle_weapon(client: TestClient) -> None:
    with client.websocket_connect("/ws/ws-gun-room?player_id=p1&name=Akira&mode=online_coop") as ws:
        welcome = ws.receive_json()
        assert welcome["type"] == "welcome"
        assert welcome["players"][0]["weapon_key"] == "katana_only"
        assert welcome["players"][0]["has_gun"] is False

        # Level 2 unlocks Pulse Pistol; then shoot over WebSocket fires a bullet
        with room_manager._lock:
            room = room_manager._rooms["ws-gun-room"]
            room.engine.elapsed = 13.0

        ws.send_json(
            {
                "type": "input",
                "move_x": 0.0,
                "move_y": 0.0,
                "shoot": True,
                "aim_x": 1.0,
                "aim_y": 0.0,
            }
        )

        bullet_snap = None
        for _ in range(30):
            msg = ws.receive_json()
            if msg.get("type") == "snapshot" and msg.get("bullets"):
                bullet_snap = msg
                break

        assert bullet_snap is not None, "Expected 30Hz snapshot containing fired cyber-gun bullet"
        bullet = bullet_snap["bullets"][0]
        assert bullet["owner_id"] == "p1"
        assert bullet["vx"] > 0

        # Unlock Level 3 (Twin Sakura) in the room engine and cycle via WebSocket
        with room_manager._lock:
            room = room_manager._rooms["ws-gun-room"]
            room.engine.elapsed = 25.0
        ws.send_json({"type": "input", "cycle_weapon": True})

        switched_snap = None
        for _ in range(30):
            msg = ws.receive_json()
            if msg.get("type") == "snapshot":
                p1 = next((p for p in msg["players"] if p["player_id"] == "p1"), None)
                if p1 is not None and p1["unlocked_weapon_level"] >= 2:
                    switched_snap = msg
                    break
        assert switched_snap is not None


def test_room_manager_persists_match_once_on_game_over(monkeypatch: pytest.MonkeyPatch) -> None:
    recorded_calls: list[dict[str, Any]] = []
    done_event = threading.Event()

    class RecordingStore:
        enabled = True

        @classmethod
        def from_env_or_secrets(cls, client=None):
            return cls()

        def __enter__(self):
            return self

        def __exit__(self, *_exc):
            return None

        def record_match(self, **kwargs):
            recorded_calls.append(kwargs)
            done_event.set()
            return {"id": "match-1", **kwargs}

    import server.rooms as rooms_mod

    monkeypatch.setattr(rooms_mod, "SupabaseStore", RecordingStore)

    mgr = RoomManager()
    mgr.join("persist-room", "p1", name="Akira", mode="online_coop")
    with mgr._lock:
        room = mgr._rooms["persist-room"]
        p1 = room.engine.players["p1"]
        p1.hp = 1
        p1.invuln_timer = 0.0
        p1.dash_timer = 0.0
        room.engine.enemies[0].pos = p1.pos.copy()

    snap = mgr.step_room("persist-room", dt=0.05)
    assert snap is not None
    assert snap["state"] == "GAME_OVER"
    assert done_event.wait(timeout=2.0)
    assert len(recorded_calls) == 1
    assert recorded_calls[0]["room_code"] == "persist-room"
    assert recorded_calls[0]["participants"][0]["display_name"] == "Akira"

    # Stepping again at GAME_OVER must not duplicate persistence
    mgr.step_room("persist-room", dt=0.05)
    time.sleep(0.05)
    assert len(recorded_calls) == 1

    mgr.reset_room("persist-room")
    assert mgr._rooms["persist-room"].match_persisted is False


def test_streamlit_app_armory_leaderboard_and_matches_tabs(monkeypatch: pytest.MonkeyPatch) -> None:
    class MockLiveStore:
        enabled = True
        last_error = None

        @classmethod
        def from_env_or_secrets(cls, client=None):
            return cls()

        def __enter__(self):
            return self

        def __exit__(self, *_exc):
            return None

        def fetch_weapon_catalog(self):
            return [
                {"level_req": 1, "weapon_key": "pulse_pistol", "display_name": "Pulse Pistol", "damage": 1, "pellets": 1},
                {"level_req": 2, "weapon_key": "twin_sakura", "display_name": "Twin Sakura Blaster", "damage": 1, "pellets": 2},
                {"level_req": 3, "weapon_key": "tri_scatter", "display_name": "Tri-Shot Scatter Cannon", "damage": 1, "pellets": 3},
                {"level_req": 4, "weapon_key": "rail_overdrive", "display_name": "Rail Katana Overdrive", "damage": 2, "pellets": 3, "piercing": True},
            ]

        def fetch_leaderboard(self, limit: int = 15):
            return [
                {
                    "handle": "cyberronin",
                    "display_name": "CyberRonin",
                    "best_score": 4800,
                    "total_kills": 27,
                    "highest_level": 3,
                    "unlocked_weapon": "tri_scatter",
                    "matches_played": 4,
                    "wins": 2,
                }
            ]

        def fetch_recent_matches(self, limit: int = 10):
            return [
                {
                    "room_code": "dojo-1",
                    "mode": "online_coop",
                    "wave_reached": 4,
                    "winner_name": "CyberRonin",
                    "duration_sec": 62.5,
                    "created_at": "2026-12-22T17:00:00Z",
                }
            ]

    import streamlit as st
    import db.supabase_store as sb_mod

    st.cache_data.clear()
    monkeypatch.setattr(sb_mod, "SupabaseStore", MockLiveStore)

    at = AppTest.from_file(str(ROOT_DIR / "streamlit_app.py"), default_timeout=15).run()
    assert not at.exception
    assert any("Created by **Thiyagu**" in c.value for c in at.caption)
    assert len(at.tabs) >= 3
    assert len(at.dataframe) >= 2
    all_md = "\n".join(md.value for md in at.markdown)
    assert "Pulse Pistol" in all_md
    assert "Rail Katana Overdrive" in all_md
