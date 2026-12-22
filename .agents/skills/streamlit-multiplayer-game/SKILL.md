---
name: streamlit-multiplayer-game
description: >-
  Build, test, and run a real-time 2-Player Local and Multi-User Networked game
  deployed on a Streamlit server using st.App WebSockets and st.components.v2.
  Use when adding game modes, multiplayer networking, level-based guns, or Supabase persistence.
---

# Streamlit Multiplayer Game Workflow

## Architecture
1. **Shared Simulation (`game/engine.py`)**: Pure Python tick loop supporting multiple `Player` instances (`p1`, `p2`, or dynamic `players[id]`), Co-op Survival and PvP Arena Duel modes, Katana Sword Slash, Katana Flash Dash, 4 **Level-Based Cyber Guns** (`pulse_pistol`, `twin_sakura`, `tri_scatter`, `rail_overdrive`), **Oni Shogun Boss** waves, and Shield/Overdrive powerups.
2. **Real-Time Server (`app.py` via `st.App`)**: Uses Streamlit's ASGI `st.App("streamlit_app.py", routes=[WebSocketRoute("/ws/{room_id}", ...), Route("/api/health", ...)])` so `streamlit run app.py` serves both the Streamlit UI and low-latency WebSocket rooms on port `8501`.
3. **60 FPS Browser Arena (`components/arena.py`)**: Uses `st.components.v2.component` (HTML5 Canvas + keyboard/mouse input) — never `st.components.v1`.
   - **2-Player Local**: Single client runs both P1 (`WASD` + `F` slash + `G` gun + `Space` dash) and P2 (`Arrow Keys` + `Enter` slash + `/` gun + `Right Shift` dash).
   - **Multi-User Room**: Each browser user connects over WebSocket to `/ws/{room_id}` with their player name and mode.
4. **Supabase Persistence (`db/supabase_store.py`)**: Syncs player stats, weapon unlocks, and match history to the `neon_ronin` Supabase schema via `public.nr_*` views over `httpx` REST (with graceful offline fallback).

## Verification
1. Run `python -m pytest tests/ -v` (engine + DB store + WebSocket room + `st.testing.v1.AppTest`).
2. Launch with `streamlit run app.py --server.address 0.0.0.0 --server.port 8501`.
