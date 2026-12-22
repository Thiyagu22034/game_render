"""Supabase REST persistence store for Neon Ronin (`neon_ronin` via `public.nr_*` views).

Uses `httpx` directly against PostgREST `/rest/v1/nr_*` endpoints and falls back
gracefully to no-op mode whenever credentials are absent or network requests fail,
ensuring gameplay never crashes offline.
"""

from __future__ import annotations

import logging
import os
from typing import Any

import httpx

logger = logging.getLogger(__name__)

WEAPON_ORDER: dict[str, int] = {
    "pulse_pistol": 1,
    "twin_sakura": 2,
    "tri_scatter": 3,
    "rail_overdrive": 4,
}


def _read_streamlit_supabase_secret(field: str) -> str:
    """Safely read `[supabase]` field from `st.secrets` if Streamlit secrets are available."""
    try:
        import streamlit as st

        secrets_section = st.secrets.get("supabase")
        if secrets_section is not None:
            value = secrets_section.get(field, "")
            return str(value).strip() if value else ""
    except Exception:
        return ""
    return ""


def _normalize_db_weapon(weapon: str | None) -> str:
    """Normalize runtime weapon keys (including Level-1 katana_only) to catalog FKs."""
    cleaned = (weapon or "").strip()
    if not cleaned or cleaned == "katana_only" or cleaned not in WEAPON_ORDER:
        return "pulse_pistol"
    return cleaned


def _pick_higher_weapon(existing: str | None, incoming: str | None) -> str:
    """Return whichever weapon key has the higher tier rank."""
    cur = (existing or "").strip()
    nxt = (incoming or "").strip()
    if not cur:
        return nxt or "pulse_pistol"
    if not nxt:
        return cur
    cur_rank = WEAPON_ORDER.get(cur, 0)
    nxt_rank = WEAPON_ORDER.get(nxt, 0)
    if nxt_rank >= cur_rank:
        return nxt
    return cur


class SupabaseStore:
    """Lightweight `httpx` client for Neon Ronin's `public.nr_*` Supabase views."""

    def __init__(
        self,
        url: str | None = None,
        key: str | None = None,
        client: httpx.Client | None = None,
        timeout: float = 5.0,
    ) -> None:
        resolved_url = url
        if resolved_url is None:
            resolved_url = os.environ.get("SUPABASE_URL") or _read_streamlit_supabase_secret("url")

        resolved_key = key
        if resolved_key is None:
            resolved_key = os.environ.get("SUPABASE_KEY") or _read_streamlit_supabase_secret("key")

        self.url: str = (resolved_url or "").strip().rstrip("/")
        self.key: str = (resolved_key or "").strip()
        self.enabled: bool = bool(self.url and self.key)
        self.timeout: float = timeout
        self.last_error: str | None = None
        self._client: httpx.Client | None = client
        self._owns_client: bool = client is None

    @classmethod
    def from_env_or_secrets(cls, client: httpx.Client | None = None) -> SupabaseStore:
        """Construct a `SupabaseStore` from environment variables or `st.secrets`."""
        return cls(client=client)

    @property
    def is_configured(self) -> bool:
        """Whether both Supabase URL and key are present."""
        return self.enabled

    def close(self) -> None:
        """Close the internally managed `httpx.Client` if one was created."""
        if self._owns_client and self._client is not None:
            try:
                self._client.close()
            except Exception:
                pass
            self._client = None

    def __enter__(self) -> SupabaseStore:
        return self

    def __exit__(self, *_exc: object) -> None:
        self.close()

    def _get_client(self) -> httpx.Client:
        if self._client is None:
            self._client = httpx.Client(timeout=self.timeout)
        return self._client

    def _headers(self, extra: dict[str, str] | None = None) -> dict[str, str]:
        headers = {
            "apikey": self.key,
            "Authorization": f"Bearer {self.key}",
            "Content-Type": "application/json",
            "Accept": "application/json",
        }
        if extra:
            headers.update(extra)
        return headers

    def _endpoint(self, view_name: str) -> str:
        return f"{self.url}/rest/v1/{view_name}"

    def _request_json(
        self,
        method: str,
        view_name: str,
        *,
        params: dict[str, str] | None = None,
        json_body: Any = None,
        prefer: str | None = None,
    ) -> Any:
        if not self.enabled:
            return None

        extra_headers = {"Prefer": prefer} if prefer else None
        try:
            response = self._get_client().request(
                method,
                self._endpoint(view_name),
                params=params,
                json=json_body,
                headers=self._headers(extra_headers),
            )
            response.raise_for_status()
            self.last_error = None
            if response.status_code == 204 or not response.content:
                return []
            return response.json()
        except Exception as exc:
            self.last_error = str(exc)
            logger.warning("Supabase %s %s failed: %s", method, view_name, exc)
            return None

    def fetch_weapon_catalog(self) -> list[dict[str, Any]]:
        """Fetch the 4 level-based cyber guns from `public.nr_weapon_catalog`."""
        data = self._request_json(
            "GET",
            "nr_weapon_catalog",
            params={"select": "*", "order": "level_req.asc"},
        )
        return data if isinstance(data, list) else []

    def fetch_leaderboard(self, limit: int = 15) -> list[dict[str, Any]]:
        """Fetch top players ordered by `best_score desc` from `public.nr_players`."""
        safe_limit = max(1, int(limit))
        data = self._request_json(
            "GET",
            "nr_players",
            params={
                "select": "*",
                "order": "best_score.desc,wins.desc",
                "limit": str(safe_limit),
            },
        )
        return data if isinstance(data, list) else []

    def fetch_recent_matches(self, limit: int = 10) -> list[dict[str, Any]]:
        """Fetch recent matches ordered newest-first from `public.nr_matches`."""
        safe_limit = max(1, int(limit))
        data = self._request_json(
            "GET",
            "nr_matches",
            params={
                "select": "*",
                "order": "created_at.desc",
                "limit": str(safe_limit),
            },
        )
        return data if isinstance(data, list) else []

    def upsert_player(
        self,
        handle: str,
        display_name: str,
        score: int,
        kills: int,
        level_reached: int,
        unlocked_weapon: str,
        won: bool,
    ) -> dict[str, Any] | None:
        """Create or update a player row in `nr_players`, merging best score and totals."""
        if not self.enabled:
            return None

        clean_handle = (handle or display_name or "ronin").strip()
        if not clean_handle:
            clean_handle = "ronin"
        clean_display = (display_name or clean_handle).strip() or clean_handle

        safe_score = max(0, int(score))
        safe_kills = max(0, int(kills))
        safe_level = max(1, int(level_reached))
        safe_weapon = _normalize_db_weapon(unlocked_weapon)
        win_inc = 1 if won else 0

        existing_rows = self._request_json(
            "GET",
            "nr_players",
            params={"select": "*", "handle": f"eq.{clean_handle}", "limit": "1"},
        )
        if existing_rows is None:
            return None

        if isinstance(existing_rows, list) and existing_rows:
            existing = existing_rows[0]
            merged_payload = {
                "display_name": clean_display,
                "best_score": max(int(existing.get("best_score") or 0), safe_score),
                "total_kills": int(existing.get("total_kills") or 0) + safe_kills,
                "highest_level": max(int(existing.get("highest_level") or 1), safe_level),
                "unlocked_weapon": _pick_higher_weapon(
                    existing.get("unlocked_weapon"),
                    safe_weapon,
                ),
                "matches_played": int(existing.get("matches_played") or 0) + 1,
                "wins": int(existing.get("wins") or 0) + win_inc,
            }
            updated = self._request_json(
                "PATCH",
                "nr_players",
                params={"handle": f"eq.{clean_handle}"},
                json_body=merged_payload,
                prefer="return=representation",
            )
            if isinstance(updated, list) and updated:
                return updated[0]
            if updated is not None:
                return {**existing, **merged_payload}
            return None

        insert_payload = {
            "handle": clean_handle,
            "display_name": clean_display,
            "best_score": safe_score,
            "total_kills": safe_kills,
            "highest_level": safe_level,
            "unlocked_weapon": safe_weapon,
            "matches_played": 1,
            "wins": win_inc,
        }
        inserted = self._request_json(
            "POST",
            "nr_players",
            json_body=insert_payload,
            prefer="return=representation",
        )
        if isinstance(inserted, list) and inserted:
            return inserted[0]
        if inserted is not None:
            return insert_payload
        return None

    def record_match(
        self,
        room_code: str,
        mode: str,
        wave_reached: int,
        winner_name: str | None,
        duration_sec: float,
        participants: list[dict[str, Any]],
    ) -> dict[str, Any] | None:
        """Insert match into `nr_matches`, upsert each player, and batch insert `nr_match_participants`."""
        if not self.enabled:
            return None

        match_payload = {
            "room_code": (room_code or "local").strip() or "local",
            "mode": (mode or "solo").strip() or "solo",
            "wave_reached": max(1, int(wave_reached)),
            "winner_name": winner_name,
            "duration_sec": round(max(0.0, float(duration_sec)), 2),
        }
        inserted_matches = self._request_json(
            "POST",
            "nr_matches",
            json_body=match_payload,
            prefer="return=representation",
        )
        if not isinstance(inserted_matches, list) or not inserted_matches:
            return None

        match_row = inserted_matches[0]
        match_id = match_row.get("id")
        if match_id is None:
            return match_row

        participant_rows: list[dict[str, Any]] = []
        for entry in participants:
            display_name = str(
                entry.get("display_name") or entry.get("name") or entry.get("handle") or "Ronin"
            ).strip()
            handle = str(
                entry.get("handle") or entry.get("player_id") or display_name
            ).strip()
            p_score = max(0, int(entry.get("score") or 0))
            p_kills = max(0, int(entry.get("kills") or 0))
            p_level = max(1, int(entry.get("level_reached") or entry.get("weapon_level") or wave_reached or 1))
            p_weapon = _normalize_db_weapon(
                str(
                    entry.get("weapon_used")
                    or entry.get("unlocked_weapon")
                    or entry.get("weapon_key")
                    or "pulse_pistol"
                )
            )
            if "is_winner" in entry:
                p_won = bool(entry["is_winner"])
            elif "won" in entry:
                p_won = bool(entry["won"])
            else:
                p_won = bool(winner_name and display_name and winner_name == display_name)

            player_row = self.upsert_player(
                handle=handle,
                display_name=display_name,
                score=p_score,
                kills=p_kills,
                level_reached=p_level,
                unlocked_weapon=str(entry.get("unlocked_weapon") or p_weapon),
                won=p_won,
            )
            if not player_row or player_row.get("id") is None:
                continue

            participant_rows.append(
                {
                    "match_id": match_id,
                    "player_id": player_row["id"],
                    "player_name": display_name,
                    "score": p_score,
                    "kills": p_kills,
                    "level_reached": p_level,
                    "weapon_used": p_weapon,
                    "is_winner": p_won,
                }
            )

        inserted_participants: list[dict[str, Any]] = []
        if participant_rows:
            batch_res = self._request_json(
                "POST",
                "nr_match_participants",
                json_body=participant_rows,
                prefer="return=representation",
            )
            if isinstance(batch_res, list):
                inserted_participants = batch_res

        return {**match_row, "participants": inserted_participants}
