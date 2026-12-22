"""Unit tests for db.supabase_store using httpx.MockTransport."""

from __future__ import annotations

import json
from typing import Any

import httpx
import pytest

from db.supabase_store import SupabaseStore

TEST_URL = "https://example.supabase.co"
TEST_KEY = "sb_publishable_test_key"


def _make_store(handler) -> SupabaseStore:
    transport = httpx.MockTransport(handler)
    client = httpx.Client(transport=transport)
    return SupabaseStore(url=TEST_URL, key=TEST_KEY, client=client)


def test_unconfigured_store_is_noop() -> None:
    store = SupabaseStore(url="", key="")
    assert store.enabled is False
    assert store.is_configured is False
    assert store.fetch_weapon_catalog() == []
    assert store.fetch_leaderboard() == []
    assert store.fetch_recent_matches() == []
    assert (
        store.upsert_player(
            handle="akira",
            display_name="Akira",
            score=500,
            kills=3,
            level_reached=2,
            unlocked_weapon="twin_sakura",
            won=True,
        )
        is None
    )
    assert (
        store.record_match(
            room_code="room-1",
            mode="solo",
            wave_reached=2,
            winner_name="Akira",
            duration_sec=45.0,
            participants=[],
        )
        is None
    )


def test_from_secrets_toml(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("SUPABASE_URL", raising=False)
    monkeypatch.delenv("SUPABASE_KEY", raising=False)
    store = SupabaseStore.from_env_or_secrets()
    assert store.enabled is True
    assert store.url.startswith("https://")
    assert store.key.startswith("sb_publishable_")
    store.close()


def test_from_env_vars(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("SUPABASE_URL", "https://env.supabase.co/")
    monkeypatch.setenv("SUPABASE_KEY", "env-key-123")
    store = SupabaseStore.from_env_or_secrets()
    assert store.enabled is True
    assert store.url == "https://env.supabase.co"
    assert store.key == "env-key-123"
    store.close()


def test_fetch_weapon_catalog_and_leaderboard_and_matches() -> None:
    seen_requests: list[tuple[str, str, dict[str, str]]] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen_requests.append((request.method, request.url.path, dict(request.url.params)))
        assert request.headers["apikey"] == TEST_KEY
        assert request.headers["Authorization"] == f"Bearer {TEST_KEY}"

        if request.url.path == "/rest/v1/nr_weapon_catalog":
            return httpx.Response(
                200,
                json=[
                    {"id": 1, "level_req": 1, "weapon_key": "pulse_pistol", "display_name": "Pulse Pistol"},
                    {"id": 2, "level_req": 2, "weapon_key": "twin_sakura", "display_name": "Twin Sakura Blaster"},
                ],
            )
        if request.url.path == "/rest/v1/nr_players":
            return httpx.Response(
                200,
                json=[
                    {"id": "p1", "handle": "akira", "display_name": "Akira", "best_score": 4200, "wins": 3},
                    {"id": "p2", "handle": "kuro", "display_name": "Kuro", "best_score": 3100, "wins": 1},
                ],
            )
        if request.url.path == "/rest/v1/nr_matches":
            return httpx.Response(
                200,
                json=[
                    {"id": "m1", "room_code": "dojo-1", "mode": "online_coop", "wave_reached": 5},
                ],
            )
        return httpx.Response(404)

    with _make_store(handler) as store:
        catalog = store.fetch_weapon_catalog()
        assert len(catalog) == 2
        assert catalog[0]["weapon_key"] == "pulse_pistol"

        leaderboard = store.fetch_leaderboard(limit=15)
        assert len(leaderboard) == 2
        assert leaderboard[0]["best_score"] == 4200

        matches = store.fetch_recent_matches(limit=10)
        assert len(matches) == 1
        assert matches[0]["room_code"] == "dojo-1"

    assert seen_requests[0][1] == "/rest/v1/nr_weapon_catalog"
    assert seen_requests[0][2]["order"] == "level_req.asc"
    assert seen_requests[1][1] == "/rest/v1/nr_players"
    assert "best_score.desc" in seen_requests[1][2]["order"]
    assert seen_requests[1][2]["limit"] == "15"
    assert seen_requests[2][1] == "/rest/v1/nr_matches"
    assert seen_requests[2][2]["order"] == "created_at.desc"


def test_upsert_player_new_and_score_merge() -> None:
    db_players: dict[str, dict[str, Any]] = {}

    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path != "/rest/v1/nr_players":
            return httpx.Response(404)

        if request.method == "GET":
            handle_param = request.url.params.get("handle", "")
            handle = handle_param.removeprefix("eq.")
            row = db_players.get(handle)
            return httpx.Response(200, json=[row] if row else [])

        if request.method == "POST":
            payload = json.loads(request.content.decode("utf-8"))
            row = {"id": f"uuid-{payload['handle']}", **payload}
            db_players[payload["handle"]] = row
            return httpx.Response(201, json=[row])

        if request.method == "PATCH":
            handle = request.url.params["handle"].removeprefix("eq.")
            payload = json.loads(request.content.decode("utf-8"))
            db_players[handle] = {**db_players[handle], **payload}
            return httpx.Response(200, json=[db_players[handle]])

        return httpx.Response(405)

    with _make_store(handler) as store:
        # 1. Insert new player
        created = store.upsert_player(
            handle="akira",
            display_name="Akira",
            score=1200,
            kills=8,
            level_reached=2,
            unlocked_weapon="twin_sakura",
            won=False,
        )
        assert created is not None
        assert created["best_score"] == 1200
        assert created["total_kills"] == 8
        assert created["matches_played"] == 1
        assert created["wins"] == 0
        assert created["unlocked_weapon"] == "twin_sakura"

        # 2. Higher-score merge
        upgraded = store.upsert_player(
            handle="akira",
            display_name="Akira Prime",
            score=3500,
            kills=14,
            level_reached=4,
            unlocked_weapon="rail_overdrive",
            won=True,
        )
        assert upgraded is not None
        assert upgraded["display_name"] == "Akira Prime"
        assert upgraded["best_score"] == 3500
        assert upgraded["total_kills"] == 22
        assert upgraded["highest_level"] == 4
        assert upgraded["unlocked_weapon"] == "rail_overdrive"
        assert upgraded["matches_played"] == 2
        assert upgraded["wins"] == 1

        # 3. Lower-score match preserves higher best_score, highest_level, and rail_overdrive
        lower = store.upsert_player(
            handle="akira",
            display_name="Akira Prime",
            score=600,
            kills=3,
            level_reached=1,
            unlocked_weapon="pulse_pistol",
            won=False,
        )
        assert lower is not None
        assert lower["best_score"] == 3500
        assert lower["total_kills"] == 25
        assert lower["highest_level"] == 4
        assert lower["unlocked_weapon"] == "rail_overdrive"
        assert lower["matches_played"] == 3
        assert lower["wins"] == 1


def test_record_match_inserts_match_upserts_players_and_batch_participants() -> None:
    calls: list[tuple[str, str]] = []
    batch_payloads: list[list[dict[str, Any]]] = []
    players_by_handle: dict[str, dict[str, Any]] = {}

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append((request.method, request.url.path))
        if request.url.path == "/rest/v1/nr_matches" and request.method == "POST":
            body = json.loads(request.content.decode("utf-8"))
            return httpx.Response(201, json=[{"id": "match-99", **body}])

        if request.url.path == "/rest/v1/nr_players":
            if request.method == "GET":
                h = request.url.params["handle"].removeprefix("eq.")
                row = players_by_handle.get(h)
                return httpx.Response(200, json=[row] if row else [])
            if request.method == "POST":
                body = json.loads(request.content.decode("utf-8"))
                row = {"id": f"pid-{body['handle']}", **body}
                players_by_handle[body["handle"]] = row
                return httpx.Response(201, json=[row])

        if request.url.path == "/rest/v1/nr_match_participants" and request.method == "POST":
            rows = json.loads(request.content.decode("utf-8"))
            batch_payloads.append(rows)
            return httpx.Response(201, json=rows)

        return httpx.Response(404)

    with _make_store(handler) as store:
        result = store.record_match(
            room_code="dojo-77",
            mode="online_coop",
            wave_reached=4,
            winner_name="Akira",
            duration_sec=112.346,
            participants=[
                {
                    "handle": "akira",
                    "display_name": "Akira",
                    "score": 2800,
                    "kills": 18,
                    "level_reached": 4,
                    "weapon_used": "rail_overdrive",
                    "is_winner": True,
                },
                {
                    "handle": "kuro",
                    "display_name": "Kuro",
                    "score": 1950,
                    "kills": 11,
                    "level_reached": 3,
                    "weapon_used": "tri_scatter",
                    "is_winner": False,
                },
            ],
        )

    assert result is not None
    assert result["id"] == "match-99"
    assert result["room_code"] == "dojo-77"
    assert result["duration_sec"] == 112.35
    assert len(result["participants"]) == 2
    assert len(batch_payloads) == 1
    assert batch_payloads[0] == [
        {
            "match_id": "match-99",
            "player_id": "pid-akira",
            "player_name": "Akira",
            "score": 2800,
            "kills": 18,
            "level_reached": 4,
            "weapon_used": "rail_overdrive",
            "is_winner": True,
        },
        {
            "match_id": "match-99",
            "player_id": "pid-kuro",
            "player_name": "Kuro",
            "score": 1950,
            "kills": 11,
            "level_reached": 3,
            "weapon_used": "tri_scatter",
            "is_winner": False,
        },
    ]
    assert calls.count(("POST", "/rest/v1/nr_match_participants")) == 1


def test_graceful_offline_and_http_error_handling() -> None:
    def connect_error_handler(_request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("Network unreachable")

    with _make_store(connect_error_handler) as offline_store:
        assert offline_store.fetch_weapon_catalog() == []
        assert offline_store.last_error is not None
        assert offline_store.fetch_leaderboard() == []
        assert offline_store.fetch_recent_matches() == []
        assert (
            offline_store.upsert_player(
                handle="akira",
                display_name="Akira",
                score=100,
                kills=1,
                level_reached=1,
                unlocked_weapon="pulse_pistol",
                won=False,
            )
            is None
        )
        assert (
            offline_store.record_match(
                room_code="offline",
                mode="solo",
                wave_reached=1,
                winner_name=None,
                duration_sec=12.0,
                participants=[{"handle": "akira", "display_name": "Akira", "score": 100}],
            )
            is None
        )

    def server_error_handler(_request: httpx.Request) -> httpx.Response:
        return httpx.Response(500, json={"message": "Internal server error"})

    with _make_store(server_error_handler) as err_store:
        assert err_store.fetch_weapon_catalog() == []
        assert err_store.fetch_leaderboard() == []
        assert err_store.last_error is not None
