# Neon Ronin — Cyber-Dojo Katana Arena

**Created by Thiyagu**

A fast-paced cyber-samurai arena action game built with Python, Streamlit (`st.App` + `st.components.v2`), Starlette WebSockets, HTML5 Canvas, Pygame, and optional Supabase persistence. Slice through waves of Oni drones and Oni Shogun bosses, deflect incoming energy bolts with your katana, unlock level-based Cyber Guns, collect Shield and Overdrive drops, and battle solo, 2-player local, or multi-user online.

---

## Game Modes

- **Solo (Wave Survival):** Battle escalating waves of Oni drones (`oni_drone`, `blade_dasher`, `orbiter`) and **Oni Shogun Boss** encounters every 4 waves, deflect enemy projectiles with timed katana slashes, unlock higher-tier Cyber Guns as waves advance, and build up to an `8x` combo multiplier.
- **2-Player Local (Co-op Survival & PvP Duel):** Share one keyboard/screen on either the browser Canvas or Desktop Pygame. Team up against drone and boss waves in Co-op, or settle the score in first-to-3-kills PvP Duel.
- **Multi-User Online (Networked Server Multiplayer):** Connect from multiple browser tabs, LAN devices, or internet clients to the same Room Code over `/ws/{room_id}` in **Co-op Survival** or **PvP Duel** with a 30 Hz authoritative server simulation (`server/rooms.py`).

---

## 3D Cyber-Dojo Arena & Level-Based Progression

- **3D Perspective Browser Arena:** The Streamlit browser canvas (`components/arena.py`) renders a tilted 3D Cyber-Dojo arena with cyber-city horizon, extruded 3D corner Torii pillars, depth-sorted entities, drop shadows, 3D floating crystal orbs/powerups, and exact 3D mouse-floor aiming (plus a **3D View: ON/OFF** toolbar toggle).
- **Level-by-Level Sword → Cyber Gun Progression:** You begin **Level 1** with **only your Katana Sword** — slice 3 enemies to unlock your first Cyber Gun at **Level 2**, then continue killing enemies and clearing waves to evolve through all 4 gun tiers (press `Q` for P1 or `,` for P2 to cycle unlocked guns):

| Arena Level | Weapon Unlocked | Key | Unlock Condition | Damage × Pellets | Speed | Cooldown | Trait |
|---|---|---|---|---|---|---|---|
| Level 1 | **Katana Only** | `katana_only` | Start | Melee Slash | — | `0.28s` | Sword Trial (kill 3 enemies for Gun) |
| Level 2 | **Pulse Pistol** | `pulse_pistol` | `3` kills (or 12s) | `1 × 1` | `540 px/s` | `0.34s` | Precision cyan bolt |
| Level 3 | **Twin Sakura Blaster** | `twin_sakura` | `8` kills (or 24s) | `1 × 2` | `580 px/s` | `0.30s` | Dual spread burst |
| Level 4 | **Tri-Shot Scatter Cannon** | `tri_scatter` | `15` kills (or 36s) | `1 × 3` | `600 px/s` | `0.36s` | Wide 3-bolt fan (+ Boss wave!) |
| Level 5+ | **Rail Katana Overdrive** | `rail_overdrive` | `24` kills (or 48s) | `2 × 3` | `740 px/s` | `0.32s` | Piercing rail beams |

### Oni Shogun Boss Waves

- Every **4th wave** (Wave 4, 8, 12, ...), an **Oni Shogun Boss** (`oni_shogun`) enters the arena with a dedicated top HUD Boss HP bar (`10` base HP, scaling by `+6` HP per boss tier).
- Defeating an Oni Shogun awards `1000` base points (multiplied by your active combo) and drops both **Shield** and **Overdrive** powerups.

### Shield & Overdrive Drops

Powerups drop from defeated Oni Shogun bosses and have a chance to drop from elite drones (`blade_dasher`, `orbiter`):

- **Shield (`heal`):** Restores `+1` HP (up to `3` max HP) and grants brief invulnerability (`1.2s`).
- **Overdrive (`overdrive`):** Doubles Cyber Gun fire rate (`2x` cooldown speed) for `6.0s` with a golden aura ring.

---

## Quick Start (Streamlit Server)

### 1. Install Dependencies

```bash
pip install -r requirements.txt
```

### 2. Optional: Configure Supabase Persistence

Neon Ronin works out of the box offline, and optionally connects to Supabase for the **Weapon Armory**, **Global Leaderboard**, and **Recent Matches** tabs plus automatic match history recording.

1. Copy `.streamlit/secrets.toml.example` to `.streamlit/secrets.toml` (already gitignored in `.gitignore`):

```toml
[supabase]
url = "https://your-project-ref.supabase.co"
key = "sb_publishable_your_publishable_key"
```

2. Or export environment variables instead of using `.streamlit/secrets.toml`:

```bash
export SUPABASE_URL="https://your-project-ref.supabase.co"
export SUPABASE_KEY="sb_publishable_your_publishable_key"
```

**Database Architecture (`neon_ronin` schema & `public.nr_*` views):**

- Core tables live in the `neon_ronin` PostgreSQL schema (`weapon_catalog`, `players`, `matches`, `match_participants`) with Row Level Security (RLS) enabled.
- PostgREST reads and writes target `security_invoker = true` views in `public`: `public.nr_weapon_catalog`, `public.nr_players`, `public.nr_matches`, and `public.nr_match_participants`.
- `db/supabase_store.py` (`SupabaseStore.from_env_or_secrets()`) communicates via `httpx` against `/rest/v1/nr_*`, merges player best scores/kills/unlocked weapon tiers, and falls back gracefully to a safe no-op mode if credentials are missing or the network is unavailable.
- Finished **Solo** / **2-Player Local** browser matches persist automatically via the `match_end` component trigger in `streamlit_app.py`, and **Multi-User Online** matches persist on a background thread in `server/rooms.py` when a room reaches `GAME_OVER`.

### 3. Launch the Multiplayer Server

```bash
streamlit run app.py --server.address 0.0.0.0 --server.port 8501
```

Open the app in your browser:

- **Local machine:** `http://localhost:8501`
- **LAN Multi-User Play:** Share `http://<YOUR_LAN_IP>:8501` with other devices on the same network. Select **Multi-User Online**, enter the same **Room code** (default: `dojo-1`), and pick a **Player name** to play together live.
- **Server Endpoints:**
  - `GET /api/health` — Server status, active room count, and connected player count
  - `GET /api/rooms` — Live JSON summary of active multiplayer rooms
  - `WS /ws/{room_id}` — Real-time WebSocket room endpoint (`player_id`, `name`, `mode` query params)

### 4. Deployment Options

#### Uvicorn (ASGI Direct)

Because `app.py` exposes `app = st.App(...)`, you can also serve it directly with Uvicorn:

```bash
uvicorn app:app --host 0.0.0.0 --port 8501
```

#### Streamlit Community Cloud

1. Push this repository to GitHub.
2. In Streamlit Community Cloud, create a new app pointing to `app.py` (or `streamlit_app.py` for single-node UI hosting; `app.py` is required for the `/ws/{room_id}` ASGI WebSocket routes).
3. Add `[supabase]` (`url` and `key`) in Streamlit Community Cloud Secrets if you want live leaderboard persistence, and ensure `requirements.txt` and `.streamlit/config.toml` are in the repository root.

#### Docker

```dockerfile
FROM python:3.11-slim

WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

EXPOSE 8501
CMD ["streamlit", "run", "app.py", "--server.address", "0.0.0.0", "--server.port", "8501"]
```

Build and run:

```bash
docker build -t neon-ronin .
docker run -p 8501:8501 neon-ronin
```

---

## Desktop Pygame Mode

Play offline in a native 60 FPS Pygame window:

```bash
# 1-Player Solo
python main.py --mode solo

# 2-Player Local Co-op Survival
python main.py --mode coop

# 2-Player Local PvP Duel
python main.py --mode pvp
```

Optional Desktop CLI flags:

- `--autoplay` — Enable the built-in AI pilot for all players
- `--headless` — Run without opening a visible window
- `--duration <seconds>` — Exit automatically after `N` seconds
- `--seed <int>` — Deterministic RNG seed

---

## Controls

Click the arena canvas once in the browser to give it keyboard focus.

### 1-Player Solo (Browser & Desktop Pygame)

| Action | Keys / Mouse |
|---|---|
| Move | `↑ Up Arrow`, `↓ Down Arrow`, `← Left Arrow`, `→ Right Arrow` (or `W A S D`) |
| Katana Slash | `Right Click` (aimed at cursor), `F`, or `J` |
| Fire Bolt (Cyber Gun) | `Left Click` (aimed at cursor; swings Katana at Lv.1) or `G` |
| Switch Unlocked Cyber Gun | `Q` |
| Flash Dash | `Space`, `Left Shift`, or `Right Shift` |
| Pause / Resume | `P` (or toolbar **Pause** button in browser) |
| Restart | `R` (or `Space` / `Enter` on Title & Game Over in Desktop Pygame) |
| Quit (Desktop Pygame) | `Esc` |

### 2-Player Local — Co-op & PvP (Browser & Desktop Pygame)

| Action | Player 1 (Cyan) | Player 2 (Sakura Pink) |
|---|---|---|
| Move | `W` (Up), `S` (Down), `A` (Left), `D` (Right) | `↑ Up Arrow`, `↓ Down Arrow`, `← Left Arrow`, `→ Right Arrow` |
| Katana Slash | `Right Click` (aimed at cursor) or `F` | `Enter` or `M` |
| Fire Bolt (Cyber Gun) | `Left Click` (aimed at cursor; swings Katana at Lv.1) or `G` | `/` or `.` |
| Switch Unlocked Cyber Gun | `Q` | `,` |
| Flash Dash | `Space` or `Left Shift` | `Right Shift` |
| Pause / Restart | `P` / `R` (shared) | `P` / `R` (shared) |

### Multi-User Online (Browser WebSocket Room)

| Action | Keys / Mouse |
|---|---|
| Move | `↑ Up Arrow`, `↓ Down Arrow`, `← Left Arrow`, `→ Right Arrow` (or `W A S D`) |
| Katana Slash | `Right Click` (aimed at cursor), `F`, `J`, or `Enter` |
| Fire Bolt (Cyber Gun) | `Left Click` (aimed at cursor; swings Katana at Lv.1) or `G` |
| Switch Unlocked Cyber Gun | `Q` |
| Flash Dash | `Space`, `Left Shift`, or `Right Shift` |
| Pause / Resume Room | `P` (or toolbar **Pause** button) |
| Reset Room Match | `R` (or toolbar **Restart** / UI **Reset** button) |

---

## Project Structure

```text
.
├── .gitignore                   # Ignores .streamlit/secrets.toml, caches, and logs
├── .streamlit/
│   ├── config.toml              # Dark neon theme and Streamlit server defaults
│   └── secrets.toml.example     # Template for [supabase] url and publishable key
├── assets/
│   ├── bg_cyber_dojo.png        # Cyber-dojo arena backdrop
│   ├── drone_enemy.png          # Oni drone sprite
│   └── hero_ronin.png           # Neon Ronin hero sprite
├── components/
│   ├── __init__.py
│   └── arena.py                 # st.components.v2 60 FPS HTML5 Canvas & WebSocket client
├── db/
│   ├── __init__.py
│   └── supabase_store.py        # httpx REST client for neon_ronin via public.nr_* views
├── game/
│   ├── __init__.py
│   ├── config.py                # Arena, weapon tiers, boss, powerup, and combat constants
│   ├── effects.py               # Sakura petals, muzzle flashes, afterimages, popups, shake
│   ├── engine.py                # Pure headless GameEngine (Solo, 2P Local, Online Co-op/PvP)
│   ├── entities.py              # Player, Enemy, Projectile, PlayerBullet, PowerUp, EnergyOrb
│   └── sound.py                 # Procedural synth SoundBank
├── server/
│   ├── __init__.py
│   └── rooms.py                 # Thread-safe RoomManager, 30 Hz WS loop & async match save
├── tests/
│   ├── test_engine.py           # Headless engine tests (guns, boss, powerups, PvP, Co-op)
│   ├── test_server_and_ui.py    # RoomManager, Starlette WS/REST & Streamlit AppTest suite
│   └── test_supabase_store.py   # MockTransport tests for SupabaseStore & offline fallback
├── app.py                       # st.App ASGI entrypoint (/ws/{room_id}, /api/health, /api/rooms)
├── main.py                      # Desktop Pygame launcher (--mode solo|coop|pvp)
├── requirements.txt             # Python dependencies
└── streamlit_app.py             # Streamlit UI, Armory, Leaderboard, Recent Matches & room lobby
```

---

## Running Automated Tests

Run the full test suite (headless engine tests, Supabase persistence tests, Starlette WebSocket/API tests, and Streamlit `AppTest`):

```bash
python -m pytest tests/ -v
```
