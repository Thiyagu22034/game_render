---
description: Workspace scope and multiplayer Streamlit game build rules for Neon Ronin.
---

# Game-Only Workspace Rules

- **Game Build Only (No Video / YouTube Tooling)**: Do NOT create, re-introduce, or reference video recording (`--record`), TTS narration, animated code-explainer videos, or YouTube scripts/roadmaps in this workspace.
- **Multiplayer-First Architecture**: Keep core game simulation (`game/engine.py`) pure and headless-testable supporting:
  1. **2-Player Local Mode** (Player 1 + Player 2 on the same screen/keyboard).
  2. **Multi-User Server Mode** (multiple browser clients in a live shared room over the Streamlit server).
- **Level-Based Combat Progression**: Keep melee (**Katana Slash**) and ranged (**Level-Based Cyber Guns**) synchronized across `game/engine.py`, the `st.components.v2` Canvas (`components/arena.py`), and Desktop Pygame (`main.py`).
- **Supabase Persistence (`neon_ronin` schema)**: Store leaderboard, match history, weapon catalog, and player stats in the `neon_ronin` Supabase schema (exposed via `public.nr_*` `security_invoker` views) with RLS enabled; keep secrets/keys out of client JS and read via `st.secrets` or environment variables.
- **Streamlit 1.57+ Best Practices**: Use `st.components.v2.component` (never deprecated `st.components.v1`) and `st.App` ASGI WebSocket routes for real-time multiplayer state sync, with `width="stretch"` instead of deprecated `use_container_width`.
- **Verification**: Run `pytest` (including headless engine tests and Streamlit `AppTest`) after every code change.
