"""Streamlit UI for Neon Ronin: Solo, 2-Player Local, and Multi-User Online Arena."""

from __future__ import annotations

import re
from typing import Any
from uuid import uuid4

import streamlit as st

from components.arena import render_arena
from db.supabase_store import SupabaseStore
from game import config
from server.rooms import room_manager

st.set_page_config(
    page_title="Neon Ronin — Cyber-Dojo Arena",
    page_icon=":material/swords:",
    layout="wide",
)

if "player_id" not in st.session_state:
    st.session_state.player_id = f"ronin-{uuid4().hex[:6]}"
if "player_name" not in st.session_state:
    st.session_state.player_name = "CyberRonin"
if "room_code" not in st.session_state:
    st.session_state.room_code = "dojo-1"
if "reset_nonce" not in st.session_state:
    st.session_state.reset_nonce = 0
if "saved_local_match_ids" not in st.session_state:
    st.session_state.saved_local_match_ids = set()


@st.cache_data(ttl=15, show_spinner=False)
def load_supabase_dashboard_data() -> dict[str, Any]:
    """Fetch weapon catalog, leaderboard, and recent matches from Supabase with offline fallback."""
    with SupabaseStore.from_env_or_secrets() as store:
        catalog = store.fetch_weapon_catalog()
        leaderboard = store.fetch_leaderboard(limit=15)
        recent_matches = store.fetch_recent_matches(limit=10)
        return {
            "enabled": store.enabled,
            "error": store.last_error,
            "catalog": catalog,
            "leaderboard": leaderboard,
            "recent_matches": recent_matches,
        }


def persist_local_match(payload: dict[str, Any]) -> bool:
    """Save a finished local match trigger payload to Supabase once per match_id."""
    match_id = str(payload.get("match_id") or "")
    saved_ids: set[str] = st.session_state.saved_local_match_ids
    if match_id and match_id in saved_ids:
        return False
    if match_id:
        saved_ids.add(match_id)

    with SupabaseStore.from_env_or_secrets() as store:
        if not store.enabled:
            return False
        res = store.record_match(
            room_code=str(payload.get("room_code") or "local"),
            mode=str(payload.get("mode") or "solo"),
            wave_reached=int(payload.get("wave_reached") or 1),
            winner_name=payload.get("winner_name"),
            duration_sec=float(payload.get("duration_sec") or 0.0),
            participants=list(payload.get("participants") or []),
        )
    if res is not None:
        load_supabase_dashboard_data.clear()
        return True
    return False


def build_armory_entries(catalog_rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Merge Supabase weapon catalog rows with local config.WEAPON_TIERS fallback."""
    by_key = {row.get("weapon_key") or row.get("key"): row for row in catalog_rows}
    entries: list[dict[str, Any]] = []
    for tier in config.WEAPON_TIERS:
        db_row = by_key.get(tier["key"], {})
        entries.append(
            {
                "level": int(db_row.get("level_req") or tier["level"]),
                "key": tier["key"],
                "name": str(db_row.get("display_name") or db_row.get("name") or tier["name"]),
                "damage": int(db_row.get("damage") or tier["damage"]),
                "pellets": int(db_row.get("pellets") or tier["pellets"]),
                "cooldown": float(db_row.get("cooldown_sec") or db_row.get("cooldown") or tier["cooldown"]),
                "speed": float(db_row.get("bullet_speed") or db_row.get("speed") or tier["speed"]),
                "piercing": bool(db_row.get("piercing") if "piercing" in db_row else tier["piercing"]),
                "description": str(db_row.get("description") or ""),
            }
        )
    return entries


def resolve_player_unlocked_level(player_name: str, leaderboard: list[dict[str, Any]]) -> int:
    """Find the highest unlocked weapon level for the active player handle/name."""
    slug = re.sub(r"[^a-z0-9_-]+", "_", (player_name or "").strip().lower()).strip("_")
    for row in leaderboard:
        row_handle = str(row.get("handle") or "").strip().lower()
        row_name = str(row.get("display_name") or "").strip().lower()
        if (slug and row_handle == slug) or (player_name and row_name == player_name.strip().lower()):
            return max(1, int(row.get("highest_level") or 1))
    return 1


def resolve_engine_mode(category: str, duel_style: str) -> str:
    """Map UI mode selectors into GameEngine mode strings."""
    if category == "Solo":
        return "solo"
    is_pvp = duel_style == "PvP Duel"
    if category == "2-Player Local":
        return "local_pvp" if is_pvp else "local_coop"
    return "online_pvp" if is_pvp else "online_coop"


@st.fragment(run_every=2)
def render_live_lobby(active_room_code: str, active_mode: str) -> None:
    """Auto-refreshing live room lobby status panel."""
    with st.container(border=True):
        header_cols = st.columns([3, 1], vertical_alignment="center")
        with header_cols[0]:
            st.markdown("#### :material/public: Live Multiplayer Rooms")
        with header_cols[1]:
            if st.button(
                "Refresh",
                icon=":material/refresh:",
                key="lobby_refresh_btn",
                width="stretch",
            ):
                st.rerun(scope="fragment")

        rooms = room_manager.list_rooms()
        if not rooms:
            st.caption(
                f"No active online rooms yet. Select Multi-User Online and join room `{active_room_code}` to open one."
            )
            return

        for room in rooms:
            with st.container(border=True):
                top_row = st.columns([2, 1, 1], vertical_alignment="center")
                with top_row[0]:
                    mode_label = "PvP Duel" if "pvp" in room["mode"] else "Co-op Survival"
                    st.markdown(f"**Room `{room['room_id']}`** • {mode_label} • `{room['state']}`")
                with top_row[1]:
                    st.caption(f":material/group: {room['player_count']} players • Wave {room['wave']}")
                with top_row[2]:
                    if st.button(
                        "Join",
                        key=f"join_room_{room['room_id']}",
                        icon=":material/login:",
                        width="stretch",
                    ):
                        st.session_state.room_code = room["room_id"]
                        st.session_state.mode_category = "Multi-User Online"
                        st.session_state.duel_style = (
                            "PvP Duel" if "pvp" in room["mode"] else "Co-op Survival"
                        )
                        st.rerun()

                if room["players"]:
                    scoreboard = " | ".join(
                        f"**{p['name']}**: {p['score']} pts ({p['kills']}K, {p['hp']} HP)"
                        for p in room["players"]
                    )
                    st.caption(scoreboard)


# --- Header ---
title_row = st.container(horizontal=True, vertical_alignment="center")
with title_row:
    st.title(":material/swords: Neon Ronin")
    st.caption(
        f"Cyber-Dojo Katana Arena — Solo, 2-Player Local & Multi-User Server Multiplayer • Created by **{config.CREATOR_NAME}**"
    )

# --- Match Configuration ---
with st.container(border=True):
    cfg_cols = st.columns([2.2, 1.8, 1.5, 1.5, 1.0], vertical_alignment="bottom")

    with cfg_cols[0]:
        picked_category = st.segmented_control(
            "Play mode",
            options=["Solo", "2-Player Local", "Multi-User Online"],
            default="Solo",
            key="mode_category",
            width="stretch",
        )
        mode_category = picked_category or "Solo"

    with cfg_cols[1]:
        if mode_category == "Solo":
            st.segmented_control(
                "Arena style",
                options=["Wave Survival"],
                default="Wave Survival",
                key="solo_style_display",
                disabled=True,
                width="stretch",
            )
            duel_style = "Co-op Survival"
        else:
            picked_style = st.segmented_control(
                "Match type",
                options=["Co-op Survival", "PvP Duel"],
                default="Co-op Survival",
                key="duel_style",
                width="stretch",
            )
            duel_style = picked_style or "Co-op Survival"

    engine_mode = resolve_engine_mode(mode_category, duel_style)

    with cfg_cols[2]:
        player_name = st.text_input(
            "Player name",
            key="player_name",
            max_chars=18,
            disabled=(mode_category == "2-Player Local"),
        ).strip() or "CyberRonin"

    with cfg_cols[3]:
        room_code = st.text_input(
            "Room code",
            key="room_code",
            max_chars=24,
            disabled=(mode_category != "Multi-User Online"),
        ).strip() or "dojo-1"

    with cfg_cols[4]:
        if st.button(
            "Reset",
            icon=":material/restart_alt:",
            type="primary",
            width="stretch",
            key="reset_arena_btn",
        ):
            if mode_category == "Multi-User Online":
                room_manager.reset_room(room_code, mode=engine_mode)
            st.session_state.reset_nonce += 1

# --- Main Arena Canvas + Controls ---
arena_col, side_col = st.columns([3.2, 1.2], gap="medium", vertical_alignment="top")

with arena_col:
    with st.container(border=True):
        arena_result = render_arena(
            mode=engine_mode,
            room_id=room_code,
            player_id=st.session_state.player_id,
            player_name=player_name,
            reset_nonce=st.session_state.reset_nonce,
            creator_name=config.CREATOR_NAME,
            key="neon_ronin_arena",
        )
        match_end_payload = getattr(arena_result, "match_end", None)
        if isinstance(match_end_payload, dict) and persist_local_match(match_end_payload):
            st.toast("Match saved to Supabase Leaderboard!", icon=":material/cloud_done:")

with side_col:
    with st.container(border=True):
        st.markdown("#### :material/sports_esports: Controls")
        if mode_category == "Solo":
            st.markdown(
                "- **Move:** `↑ Up`, `↓ Down`, `← Left`, `→ Right` Arrow Keys (or `W A S D`)\n"
                "- **Katana Slash:** `Right Click` (aimed at cursor), `F`, or `J`\n"
                "- **Fire Bolt (Cyber Gun):** `Left Click` (aimed at cursor; swings Katana at Lv.1) or `G`\n"
                "- **Switch Gun:** `Q`\n"
                "- **Flash Dash:** `Space` or `Shift`\n"
                "- **Pause / Restart:** `P` / `R`"
            )
        elif mode_category == "2-Player Local":
            st.markdown(
                "**Player 1 (Cyan)**\n"
                "- Move: `W` (Up), `S` (Down), `A` (Left), `D` (Right)\n"
                "- Katana Slash: `Right Click` (aimed at cursor) or `F`\n"
                "- Fire Bolt (Cyber Gun): `Left Click` (aimed at cursor; swings Katana at Lv.1) or `G`\n"
                "- Switch Gun: `Q`\n"
                "- Flash Dash: `Space` or `Left Shift`\n\n"
                "**Player 2 (Sakura Pink)**\n"
                "- Move: `↑ Up Arrow`, `↓ Down Arrow`, `← Left Arrow`, `→ Right Arrow`\n"
                "- Katana Slash: `Enter` or `M` • Fire Bolt: `/` or `.`\n"
                "- Switch Gun: `,`\n"
                "- Flash Dash: `Right Shift`"
            )
        else:
            st.markdown(
                f"**Room:** `{room_code}`  \n"
                f"**Your ID:** `{st.session_state.player_id}`\n\n"
                "- **Move:** `↑ Up`, `↓ Down`, `← Left`, `→ Right` Arrow Keys (or `W A S D`)\n"
                "- **Katana Slash:** `Right Click` (aimed at cursor), `F`, `J`, or `Enter`\n"
                "- **Fire Bolt (Cyber Gun):** `Left Click` (aimed at cursor; swings Katana at Lv.1) or `G`\n"
                "- **Switch Gun:** `Q`\n"
                "- **Flash Dash:** `Space` or `Shift`\n"
                "- **Share URL:** Open this same app URL in another browser or LAN device and enter the same Room code!"
            )

    render_live_lobby(room_code, engine_mode)

# --- Armory, Leaderboard & Recent Matches (Supabase) ---
dashboard = load_supabase_dashboard_data()
armory_entries = build_armory_entries(dashboard["catalog"])
unlocked_level = resolve_player_unlocked_level(player_name, dashboard["leaderboard"])

tab_armory, tab_leaderboard, tab_matches = st.tabs(
    [
        ":material/military_tech: Weapon Armory",
        ":material/leaderboard: Global Leaderboard",
        ":material/history: Recent Matches",
    ]
)

with tab_armory:
    st.caption(
        f"**Level 1 starts with Katana Sword only** — slice 3 enemies to unlock your first Cyber Gun at **Level 2**, "
        f"then keep leveling up (highest recorded for **{player_name}**: **Lv.{unlocked_level}**). Press `Q` in-game to cycle unlocked guns."
    )
    armory_cols = st.columns(len(armory_entries), gap="small")
    kill_reqs = {1: 3, 2: 8, 3: 15, 4: 24}
    for col, weapon in zip(armory_cols, armory_entries):
        unlock_arena_lvl = int(weapon.get("unlock_level") or (weapon["level"] + 1))
        is_unlocked = unlock_arena_lvl <= unlocked_level
        req_kills = kill_reqs.get(weapon["level"], weapon["level"] * 5)
        status_label = "UNLOCKED" if is_unlocked else f"LVL {unlock_arena_lvl} ({req_kills} KILLS)"
        trait = "Piercing Rail" if weapon["piercing"] else ("Spread" if weapon["pellets"] > 1 else "Pulse")
        with col:
            with st.container(border=True):
                st.markdown(f"**GUN TIER {weapon['level']} — {weapon['name']}**")
                st.caption(f"Status: `{status_label}` • Trait: `{trait}`")
                st.markdown(
                    f"- Damage: **{weapon['damage']}** × **{weapon['pellets']}** pellet(s)\n"
                    f"- Speed: **{int(weapon['speed'])}** px/s • CD: **{weapon['cooldown']:.2f}s**"
                )
                if weapon["description"]:
                    st.caption(weapon["description"])

with tab_leaderboard:
    lb_head = st.columns([3, 1], vertical_alignment="center")
    with lb_head[0]:
        source_note = "Supabase Live (`public.nr_players`)" if dashboard["enabled"] else "Offline Mode (configure `.streamlit/secrets.toml`)"
        st.caption(f"Data source: {source_note}")
    with lb_head[1]:
        if st.button("Refresh Stats", icon=":material/refresh:", key="refresh_supabase_btn", width="stretch"):
            load_supabase_dashboard_data.clear()
            st.rerun()

    lb_rows = dashboard["leaderboard"]
    if lb_rows:
        display_lb = [
            {
                "Rank": idx + 1,
                "Ronin": row.get("display_name") or row.get("handle") or "Ronin",
                "Best Score": int(row.get("best_score") or 0),
                "Total Kills": int(row.get("total_kills") or 0),
                "Max Level": int(row.get("highest_level") or 1),
                "Weapon": config.WEAPON_BY_KEY.get(str(row.get("unlocked_weapon") or ""), {}).get(
                    "name", row.get("unlocked_weapon") or "Pulse Pistol"
                ),
                "Matches": int(row.get("matches_played") or 0),
                "Wins": int(row.get("wins") or 0),
            }
            for idx, row in enumerate(lb_rows)
        ]
        st.dataframe(display_lb, width="stretch", hide_index=True)
    else:
        st.info("No leaderboard records yet. Finish a match in Solo, 2-Player Local, or Online mode to post your score!")

with tab_matches:
    recent_rows = dashboard["recent_matches"]
    if recent_rows:
        display_matches = [
            {
                "Room": row.get("room_code") or "local",
                "Mode": row.get("mode") or "solo",
                "Wave": int(row.get("wave_reached") or 1),
                "Winner": row.get("winner_name") or "—",
                "Duration (s)": round(float(row.get("duration_sec") or 0.0), 1),
                "Played At": str(row.get("created_at") or "")[:19].replace("T", " "),
            }
            for row in recent_rows
        ]
        st.dataframe(display_matches, width="stretch", hide_index=True)
    else:
        st.info("No recent matches recorded yet.")

st.divider()
st.caption(f":material/code: **Neon Ronin** — Created by **{config.CREATOR_NAME}**")
