"""Streamlit Components v2 (CCv2) 60 FPS HTML5 Canvas arena for Neon Ronin."""

from __future__ import annotations

import base64
import functools
from pathlib import Path
from typing import Any
from weakref import WeakKeyDictionary

import streamlit as st

try:
    from streamlit.components.v2.get_bidi_component_manager import (
        get_bidi_component_manager,
    )
except ImportError:  # pragma: no cover - fallback for future Streamlit internals
    def get_bidi_component_manager() -> Any:
        return None

ASSETS_DIR = Path(__file__).resolve().parent.parent / "assets"

ARENA_HTML = """
<div class="nr-shell">
  <div class="nr-toolbar">
    <div class="nr-status-group">
      <span id="nr-mode-badge" class="nr-badge">SOLO</span>
      <span id="nr-net-badge" class="nr-badge nr-badge-muted">LOCAL 60FPS</span>
    </div>
    <div class="nr-btn-group">
      <button id="nr-btn-cam" type="button" class="nr-btn nr-btn-primary">3D View: ON</button>
      <button id="nr-btn-sound" type="button" class="nr-btn">SFX: ON</button>
      <button id="nr-btn-pause" type="button" class="nr-btn">Pause (P)</button>
      <button id="nr-btn-restart" type="button" class="nr-btn nr-btn-primary">Restart (R)</button>
    </div>
  </div>
  <div class="nr-canvas-wrap">
    <canvas id="nr-canvas" width="960" height="720" tabindex="0" aria-label="Neon Ronin Arena"></canvas>
  </div>
  <div class="nr-footer">
    <div id="nr-controls-hint" class="nr-hint"></div>
    <div id="nr-creator" class="nr-creator">Created by Thiyagu</div>
  </div>
</div>
"""

ARENA_CSS = """
:host {
  display: block;
  width: 100%;
  font-family: var(--st-font, "Inter", system-ui, -apple-system, sans-serif);
  color: var(--st-text-color, #f4f7ff);
}
.nr-shell {
  display: flex;
  flex-direction: column;
  gap: 8px;
  width: 100%;
  background: #070916;
  border: 1px solid #1f2a52;
  border-radius: 12px;
  padding: 10px;
  box-sizing: border-box;
  box-shadow: 0 0 28px rgba(0, 240, 255, 0.08);
}
.nr-toolbar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  flex-wrap: wrap;
  gap: 8px;
}
.nr-status-group, .nr-btn-group {
  display: flex;
  align-items: center;
  gap: 8px;
}
.nr-badge {
  font-size: 12px;
  font-weight: 700;
  letter-spacing: 0.06em;
  padding: 4px 10px;
  border-radius: 999px;
  background: rgba(0, 240, 255, 0.14);
  border: 1px solid rgba(0, 240, 255, 0.45);
  color: #00f0ff;
}
.nr-badge-muted {
  background: rgba(244, 247, 255, 0.08);
  border-color: rgba(244, 247, 255, 0.2);
  color: #c8d2f2;
}
.nr-badge-ok {
  background: rgba(38, 222, 129, 0.15);
  border-color: rgba(38, 222, 129, 0.55);
  color: #5cf2a5;
}
.nr-badge-warn {
  background: rgba(255, 79, 163, 0.16);
  border-color: rgba(255, 79, 163, 0.55);
  color: #ff6fb5;
}
.nr-btn {
  appearance: none;
  background: #0e132c;
  color: #f4f7ff;
  border: 1px solid #273566;
  border-radius: 8px;
  padding: 5px 12px;
  font-size: 12px;
  font-weight: 600;
  cursor: pointer;
  transition: border-color 0.15s, background 0.15s;
}
.nr-btn:hover {
  border-color: #00f0ff;
  background: #141b3d;
}
.nr-btn-primary {
  border-color: rgba(0, 240, 255, 0.65);
  color: #00f0ff;
}
.nr-canvas-wrap {
  width: 100%;
  display: flex;
  justify-content: center;
  background: #050711;
  border-radius: 10px;
  overflow: hidden;
  border: 1px solid #182145;
}
#nr-canvas {
  width: 100%;
  max-width: 960px;
  aspect-ratio: 4 / 3;
  display: block;
  outline: none;
  cursor: crosshair;
}
#nr-canvas:focus {
  box-shadow: inset 0 0 0 2px rgba(0, 240, 255, 0.65);
}
.nr-footer {
  display: flex;
  flex-direction: column;
  gap: 3px;
  align-items: center;
}
.nr-hint {
  font-size: 12px;
  color: #9fb0de;
  text-align: center;
  line-height: 1.4;
}
.nr-creator {
  font-size: 11px;
  font-weight: 600;
  letter-spacing: 0.04em;
  color: rgba(0, 240, 255, 0.78);
  text-align: center;
}
"""

ARENA_JS = r"""
const CONTROLLERS = new WeakMap();

const CFG = {
  WIDTH: 960,
  HEIGHT: 720,
  MARGIN: 52,
  PLAYER_RADIUS: 19,
  PLAYER_ACCEL: 2300.0,
  PLAYER_MAX_SPEED: 360.0,
  PLAYER_FRICTION: 7.5,
  PLAYER_MAX_HP: 3,
  DASH_SPEED: 860.0,
  DASH_DURATION: 0.16,
  DASH_COOLDOWN: 0.95,
  HIT_INVULN_DURATION: 1.15,
  SLASH_DURATION: 0.16,
  SLASH_COOLDOWN: 0.28,
  SLASH_RANGE: 92.0,
  SLASH_ARC_COS: 0.15,
  ENEMY_KILL_SCORE: 150,
  BOSS_WAVE_INTERVAL: 4,
  BOSS_BASE_HP: 10,
  BOSS_KILL_SCORE: 1000,
  OVERDRIVE_DURATION: 6.0,
  BULLET_RADIUS: 6.0,
  BULLET_LIFE: 1.6,
  POWERUP_RADIUS: 14.0,
  POWERUP_LIFE: 10.0,
  PVP_HIT_SCORE: 250,
  PVP_KILL_LIMIT: 3,
  PVP_RESPAWN_DELAY: 1.8,
  WAVE_INTERVAL: 12.0,
  ORB_BASE_SCORE: 100,
  MAX_COMBO: 8,
  COMBO_TIMEOUT: 4.2,
  LEVEL_KILL_THRESHOLDS: [0, 3, 8, 15, 24],
  COLORS: ["#00f0ff", "#ff4fa3", "#ffd166", "#b06eff"],
};

const WEAPON_TIERS = [
  { level: 1, key: "pulse_pistol", name: "Pulse Pistol", damage: 1, pellets: 1, cooldown: 0.34, speed: 540, piercing: false, spread: 0.0, color: "#00f0ff" },
  { level: 2, key: "twin_sakura", name: "Twin Sakura Blaster", damage: 1, pellets: 2, cooldown: 0.30, speed: 580, piercing: false, spread: 0.14, color: "#ff4fa3" },
  { level: 3, key: "tri_scatter", name: "Tri-Shot Scatter Cannon", damage: 1, pellets: 3, cooldown: 0.36, speed: 600, piercing: false, spread: 0.22, color: "#ffd166" },
  { level: 4, key: "rail_overdrive", name: "Rail Katana Overdrive", damage: 2, pellets: 3, cooldown: 0.32, speed: 740, piercing: true, spread: 0.16, color: "#b06eff" },
];

function cssColor(c, fallback = "#00f0ff") {
  if (Array.isArray(c)) return `rgb(${c.join(",")})`;
  return c || fallback;
}

function createSynth() {
  let ctx = null;
  let enabled = true;
  function ensureCtx() {
    if (!enabled) return null;
    if (!ctx) {
      const AC = window.AudioContext || window.webkitAudioContext;
      if (AC) ctx = new AC();
    }
    if (ctx && ctx.state === "suspended") {
      ctx.resume().catch(() => {});
    }
    return ctx;
  }
  function sweep(fStart, fEnd, dur, vol) {
    const c = ensureCtx();
    if (!c) return;
    try {
      const now = c.currentTime;
      const osc = c.createOscillator();
      const gain = c.createGain();
      osc.type = "triangle";
      osc.frequency.setValueAtTime(fStart, now);
      osc.frequency.exponentialRampToValueAtTime(Math.max(25, fEnd), now + dur);
      gain.gain.setValueAtTime(vol, now);
      gain.gain.exponentialRampToValueAtTime(0.001, now + dur);
      osc.connect(gain);
      gain.connect(c.destination);
      osc.start(now);
      osc.stop(now + dur + 0.01);
    } catch (_) {}
  }
  return {
    setEnabled(val) { enabled = !!val; },
    isEnabled() { return enabled; },
    play(ev) {
      if (!enabled) return;
      if (ev === "slash") sweep(1100, 320, 0.10, 0.10);
      else if (ev === "shoot") sweep(920, 380, 0.08, 0.08);
      else if (ev === "dash") sweep(680, 260, 0.12, 0.11);
      else if (ev === "kill" || ev === "pvp_kill") sweep(840, 140, 0.16, 0.14);
      else if (ev === "deflect" || ev === "weapon_switch") sweep(980, 1420, 0.08, 0.09);
      else if (ev === "orb") sweep(520, 980, 0.11, 0.10);
      else if (ev === "powerup") sweep(640, 1280, 0.18, 0.11);
      else if (ev === "level_up") sweep(520, 1180, 0.24, 0.12);
      else if (ev === "boss") sweep(180, 75, 0.36, 0.16);
      else if (ev === "hit" || ev === "pvp_hit") sweep(190, 65, 0.20, 0.16);
      else if (ev === "wave_up") sweep(440, 880, 0.24, 0.12);
      else if (ev === "game_over") sweep(340, 90, 0.40, 0.15);
    },
  };
}

function loadImage(src) {
  if (!src) return null;
  const img = new Image();
  img.src = src;
  return img;
}

function makeController(root) {
  const canvas = root.querySelector("#nr-canvas");
  const ctx = canvas.getContext("2d");
  const modeBadge = root.querySelector("#nr-mode-badge");
  const netBadge = root.querySelector("#nr-net-badge");
  const hintEl = root.querySelector("#nr-controls-hint");
  const creatorEl = root.querySelector("#nr-creator");
  const btnCam = root.querySelector("#nr-btn-cam");
  const btnSound = root.querySelector("#nr-btn-sound");
  const btnPause = root.querySelector("#nr-btn-pause");
  const btnRestart = root.querySelector("#nr-btn-restart");

  const synth = createSynth();
  const keys = new Set();
  const cycleQueues = { p1: false, p2: false };
  const mouse = { x: CFG.WIDTH / 2, y: CFG.HEIGHT / 2, left: false, right: false };
  let view3D = true;
  let bannerText = "";
  let bannerColor = "#00f0ff";
  let bannerTimer = 0;

  let triggerFn = null;
  let sprites = { bg: null, hero: null, drone: null, bgSrc: "", heroSrc: "", droneSrc: "" };
  let config = {
    mode: "solo",
    roomId: "dojo-1",
    playerId: "p1",
    playerName: "Ronin 1",
    creatorName: "Thiyagu",
    resetNonce: 0,
  };

  let rafId = 0;
  let lastTime = performance.now();
  let ws = null;
  let reconnectTimer = null;
  let lastNetSend = 0;
  let destroyed = false;

  // Client visual FX state (particles, afterimages, popups, shake)
  const fx = {
    particles: [],
    afterimages: [],
    popups: [],
    shakeTimer: 0,
    shakeStrength: 0,
    petalTimer: 0,
    seenEventCount: 0,
  };

  // Online snapshot + local simulation state
  let onlineSnap = null;
  let netStatus = "LOCAL";
  let local = null;

  function resetFx() {
    fx.particles = [];
    fx.afterimages = [];
    fx.popups = [];
    fx.shakeTimer = 0;
    fx.shakeStrength = 0;
    fx.petalTimer = 0;
  }

  function spawnBurst(x, y, color, count = 16, speed = 240) {
    for (let i = 0; i < count; i++) {
      const ang = Math.random() * Math.PI * 2;
      const spd = speed * (0.35 + Math.random() * 0.65);
      const life = 0.24 + Math.random() * 0.30;
      fx.particles.push({
        x, y,
        vx: Math.cos(ang) * spd,
        vy: Math.sin(ang) * spd,
        color,
        life,
        maxLife: life,
        radius: 2.5 + Math.random() * 3.0,
      });
    }
  }

  function spawnPopup(x, y, text, color) {
    fx.popups.push({ x, y, text, color, life: 0.85, maxLife: 0.85 });
  }

  function spawnAfterimage(x, y, facingRight, color) {
    fx.afterimages.push({ x, y, facingRight, color, life: 0.22, maxLife: 0.22 });
  }

  function triggerShake(strength = 9, duration = 0.2) {
    fx.shakeStrength = Math.max(fx.shakeStrength, strength);
    fx.shakeTimer = Math.max(fx.shakeTimer, duration);
  }

  function triggerBanner(text, color = "#00f0ff", duration = 2.4) {
    bannerText = text;
    bannerColor = color;
    bannerTimer = duration;
  }

  function updateFx(dt) {
    if (bannerTimer > 0) {
      bannerTimer = Math.max(0, bannerTimer - dt);
    }
    if (fx.shakeTimer > 0) {
      fx.shakeTimer = Math.max(0, fx.shakeTimer - dt);
      if (fx.shakeTimer === 0) fx.shakeStrength = 0;
    }
    fx.petalTimer -= dt;
    if (fx.petalTimer <= 0) {
      fx.petalTimer = 0.16;
      fx.particles.push({
        x: 40 + Math.random() * (CFG.WIDTH - 80),
        y: CFG.MARGIN,
        vx: -35 + Math.random() * 60,
        vy: 45 + Math.random() * 40,
        color: "#ff4fa3",
        life: 3.0,
        maxLife: 3.0,
        radius: 2.2 + Math.random() * 1.6,
      });
    }
    for (const p of fx.particles) {
      p.x += p.vx * dt;
      p.y += p.vy * dt;
      p.life -= dt;
    }
    fx.particles = fx.particles.filter((p) => p.life > 0);
    for (const a of fx.afterimages) a.life -= dt;
    fx.afterimages = fx.afterimages.filter((a) => a.life > 0);
    for (const pop of fx.popups) {
      pop.y -= 42 * dt;
      pop.life -= dt;
    }
    fx.popups = fx.popups.filter((pop) => pop.life > 0);
  }

  function isOnlineMode(m) {
    return m === "online_coop" || m === "online_pvp";
  }

  function isPvpMode(m) {
    return m === "local_pvp" || m === "online_pvp";
  }

  function makeLocalPlayer(id, name, slot, x, y, fxDir, fyDir) {
    return {
      player_id: id,
      name,
      slot,
      color: CFG.COLORS[slot % CFG.COLORS.length],
      x, y,
      vx: 0, vy: 0,
      fx: fxDir, fy: fyDir,
      radius: CFG.PLAYER_RADIUS,
      hp: CFG.PLAYER_MAX_HP,
      max_hp: CFG.PLAYER_MAX_HP,
      score: 0,
      kills: 0,
      combo: 1,
      combo_timer: 0,
      dash_timer: 0,
      dash_cooldown: 0,
      invuln_timer: 0,
      slash_timer: 0,
      slash_cooldown: 0,
      slash_dx: fxDir,
      slash_dy: fyDir,
      respawn_timer: 0,
      has_gun: isPvpMode(config.mode),
      weapon_level: isPvpMode(config.mode) ? 1 : 0,
      weapon_key: isPvpMode(config.mode) ? WEAPON_TIERS[0].key : "katana_only",
      weapon_name: isPvpMode(config.mode) ? WEAPON_TIERS[0].name : "Katana Only",
      weapon_cooldown: 0,
      overdrive_timer: 0,
      unlocked_weapon_level: isPvpMode(config.mode) ? 1 : 0,
      _manual_weapon: false,
      slash_hits: new Set(),
    };
  }

  function initLocalGame() {
    resetFx();
    bannerTimer = 0;
    const m = config.mode;
    const isPvp = m === "local_pvp";
    const players = [];
    if (m === "solo") {
      players.push(makeLocalPlayer("p1", config.playerName || "Ronin 1", 0, CFG.WIDTH / 2, CFG.HEIGHT / 2, 1, 0));
      triggerBanner("LEVEL 1: SWORD TRIAL — KILL 3 ENEMIES TO UNLOCK GUN!", "#00f0ff", 2.8);
    } else {
      players.push(makeLocalPlayer("p1", "Ronin 1", 0, CFG.WIDTH * 0.28, CFG.HEIGHT * 0.5, 1, 0));
      players.push(makeLocalPlayer("p2", "Ronin 2", 1, CFG.WIDTH * 0.72, CFG.HEIGHT * 0.5, -1, 0));
      triggerBanner(
        isPvp ? "PVP DUEL — SLASH & SHOOT TO 3 KILLS!" : "2P CO-OP: LV.1 SWORD TRIAL (3 KILLS = GUN!)",
        "#ffd166",
        2.8
      );
    }
    local = {
      mode: m,
      state: "PLAYING",
      wave: 1,
      elapsed: 0,
      winner: null,
      pvp_kill_limit: CFG.PVP_KILL_LIMIT,
      players,
      enemies: [],
      projectiles: [],
      bullets: [],
      powerups: [],
      orbs: [],
      bossSpawnedWaves: new Set(),
      spawnTimer: 0.4,
      nextId: 1,
      isPvp,
      matchSent: false,
    };
    spawnLocalOrb();
    spawnLocalOrb();
    if (!isPvp) spawnLocalEnemy();
  }

  function emitLocalMatchEnd(snap) {
    if (!triggerFn || !snap || snap.matchSent) return;
    snap.matchSent = true;
    let winnerName = null;
    if (snap.winner) {
      const wp = snap.players.find((p) => p.player_id === snap.winner);
      winnerName = wp ? wp.name : snap.winner;
    }
    const maxUnlockedLvl = isPvpMode(snap.mode)
      ? Math.min(WEAPON_TIERS.length, Math.max(1, snap.wave || 1))
      : Math.min(WEAPON_TIERS.length, Math.max(1, (snap.wave || 1) - 1));
    const unlockedKey = WEAPON_TIERS[maxUnlockedLvl - 1].key;
    const seenHandles = new Set();
    const participants = snap.players.map((p) => {
      let handle = (p.name || p.player_id).trim().toLowerCase().replace(/[^a-z0-9_-]+/g, "_").replace(/^_+|_+$/g, "");
      if (!handle) handle = p.player_id;
      if (seenHandles.has(handle)) handle = `${handle}_${p.player_id}`;
      seenHandles.add(handle);
      return {
        handle,
        display_name: p.name,
        score: p.score,
        kills: p.kills,
        level_reached: Math.max(p.weapon_level || 1, maxUnlockedLvl),
        weapon_used: p.weapon_key || "pulse_pistol",
        unlocked_weapon: unlockedKey,
        is_winner: snap.winner ? snap.winner === p.player_id : false,
      };
    });
    triggerFn("match_end", {
      match_id: `${Date.now()}-${Math.random().toString(36).slice(2, 7)}`,
      room_code: "local",
      mode: snap.mode,
      wave_reached: snap.wave,
      winner_name: winnerName,
      duration_sec: Number((snap.elapsed || 0).toFixed(2)),
      participants,
    });
  }

  function spawnLocalOrb() {
    const pad = CFG.MARGIN + 42;
    const x = pad + Math.random() * (CFG.WIDTH - pad * 2);
    const y = pad + Math.random() * (CFG.HEIGHT - pad * 2);
    local.orbs.push({ id: local.nextId++, x, y, radius: 13, pulse_phase: Math.random() * Math.PI * 2 });
  }

  function randomEdgePos(padExtra = 22) {
    const pad = CFG.MARGIN + padExtra;
    const side = Math.floor(Math.random() * 4);
    if (side === 0) return [pad + Math.random() * (CFG.WIDTH - pad * 2), pad];
    if (side === 1) return [pad + Math.random() * (CFG.WIDTH - pad * 2), CFG.HEIGHT - pad];
    if (side === 2) return [pad, pad + Math.random() * (CFG.HEIGHT - pad * 2)];
    return [CFG.WIDTH - pad, pad + Math.random() * (CFG.HEIGHT - pad * 2)];
  }

  function spawnLocalBoss() {
    const [x, y] = randomEdgePos(36);
    const tier = Math.max(1, Math.floor(local.wave / CFG.BOSS_WAVE_INTERVAL));
    const bossHp = CFG.BOSS_BASE_HP + (tier - 1) * 6;
    local.enemies.push({
      id: local.nextId++,
      kind: "oni_shogun",
      x, y,
      vx: 0, vy: 0,
      radius: 34,
      speed: 88 + local.wave * 3,
      hp: bossHp,
      max_hp: bossHp,
      is_boss: true,
      stateTimer: 1.5,
      lungeX: 0, lungeY: 0,
      is_telegraphing: false,
      is_lunging: false,
    });
    synth.play("boss");
    spawnPopup(CFG.WIDTH / 2, 136, "ONI SHOGUN APPROACHES!", "#ff465f");
    triggerShake(9, 0.28);
  }

  function spawnLocalEnemy() {
    const [x, y] = randomEdgePos(22);

    const roll = Math.random();
    let kind = "oni_drone";
    let speed = 128 + local.wave * 11;
    let hp = 1;
    if (local.wave >= 3 && roll > 0.72) {
      kind = "orbiter";
      speed = 90 + local.wave * 6;
      hp = 2;
    } else if (local.wave >= 2 && roll > 0.42) {
      kind = "blade_dasher";
      speed = 115 + local.wave * 8;
      hp = 2;
    }
    local.enemies.push({
      id: local.nextId++,
      kind,
      x, y,
      vx: 0, vy: 0,
      radius: 20,
      speed,
      hp,
      max_hp: hp,
      is_boss: false,
      stateTimer: 1.4,
      lungeX: 0, lungeY: 0,
      is_telegraphing: false,
      is_lunging: false,
    });
  }

  function readLocalInputs() {
    const is2P = config.mode === "local_coop" || config.mode === "local_pvp";
    // Player 1
    let p1x = (keys.has("KeyD") ? 1 : 0) - (keys.has("KeyA") ? 1 : 0);
    let p1y = (keys.has("KeyS") ? 1 : 0) - (keys.has("KeyW") ? 1 : 0);
    if (!is2P) {
      p1x += (keys.has("ArrowRight") ? 1 : 0) - (keys.has("ArrowLeft") ? 1 : 0);
      p1y += (keys.has("ArrowDown") ? 1 : 0) - (keys.has("ArrowUp") ? 1 : 0);
    }
    p1x = Math.max(-1, Math.min(1, p1x));
    p1y = Math.max(-1, Math.min(1, p1y));
    const p1Dash = keys.has("Space") || keys.has("ShiftLeft") || (!is2P && keys.has("ShiftRight"));
    const p1Attack = keys.has("KeyF") || (!is2P && keys.has("KeyJ")) || mouse.right;
    const p1Shoot = keys.has("KeyG") || mouse.left;
    const p1MouseAim = mouse.left || mouse.right;
    const p1Cycle = cycleQueues.p1;
    cycleQueues.p1 = false;

    let p1AimX = null, p1AimY = null;
    if (p1MouseAim && local && local.players[0]) {
      const p = local.players[0];
      p1AimX = mouse.x - p.x;
      p1AimY = mouse.y - p.y;
    }

    const inputs = {
      p1: { move_x: p1x, move_y: p1y, dash: p1Dash, attack: p1Attack, shoot: p1Shoot, cycle_weapon: p1Cycle, aim_x: p1AimX, aim_y: p1AimY },
    };

    if (is2P) {
      const p2x = (keys.has("ArrowRight") ? 1 : 0) - (keys.has("ArrowLeft") ? 1 : 0);
      const p2y = (keys.has("ArrowDown") ? 1 : 0) - (keys.has("ArrowUp") ? 1 : 0);
      const p2Dash = keys.has("ShiftRight");
      const p2Attack = keys.has("Enter") || keys.has("NumpadEnter") || keys.has("KeyM");
      const p2Shoot = keys.has("Slash") || keys.has("Period");
      const p2Cycle = cycleQueues.p2;
      cycleQueues.p2 = false;
      inputs.p2 = { move_x: p2x, move_y: p2y, dash: p2Dash, attack: p2Attack, shoot: p2Shoot, cycle_weapon: p2Cycle, aim_x: null, aim_y: null };
    }
    return inputs;
  }

  function inSlashArc(attacker, tx, ty, tr) {
    const dx = tx - attacker.x;
    const dy = ty - attacker.y;
    const dist = Math.hypot(dx, dy);
    if (dist > CFG.SLASH_RANGE + tr) return false;
    if (dist <= attacker.radius + tr + 14) return true;
    const dot = (dx / dist) * attacker.slash_dx + (dy / dist) * attacker.slash_dy;
    return dot >= CFG.SLASH_ARC_COS;
  }

  function stepLocalGame(dt) {
    if (!local || local.state !== "PLAYING" || dt <= 0) return;
    local.elapsed += dt;
    let killLevel = 1;
    if (!local.isPvp) {
      const totalKills = local.players.reduce((acc, pl) => acc + (pl.kills || 0), 0);
      CFG.LEVEL_KILL_THRESHOLDS.forEach((req, idx) => {
        if (totalKills >= req) killLevel = idx + 1;
      });
    }
    const timeWave = 1 + Math.floor(local.elapsed / CFG.WAVE_INTERVAL);
    const targetWave = Math.max(local.wave, killLevel, timeWave);
    if (targetWave > local.wave) {
      local.wave = targetWave;
      synth.play("wave_up");
      spawnPopup(CFG.WIDTH / 2, 110, `LEVEL ${local.wave}!`, "#ffd166");
    }

    const inputs = readLocalInputs();
    for (const p of local.players) {
      if (p.hp <= 0) {
        if (local.isPvp && p.respawn_timer > 0) {
          p.respawn_timer = Math.max(0, p.respawn_timer - dt);
          if (p.respawn_timer === 0) {
            p.hp = CFG.PLAYER_MAX_HP;
            p.invuln_timer = CFG.HIT_INVULN_DURATION;
            p.vx = 0; p.vy = 0;
            const corners = [
              [CFG.WIDTH * 0.22, CFG.HEIGHT * 0.25],
              [CFG.WIDTH * 0.78, CFG.HEIGHT * 0.75],
              [CFG.WIDTH * 0.78, CFG.HEIGHT * 0.25],
              [CFG.WIDTH * 0.22, CFG.HEIGHT * 0.75],
            ];
            const others = local.players.filter((o) => o.player_id !== p.player_id && o.hp > 0);
            let best = corners[p.slot % corners.length];
            if (others.length) {
              best = corners.reduce((acc, c) => {
                const dAcc = Math.min(...others.map((o) => (acc[0] - o.x) ** 2 + (acc[1] - o.y) ** 2));
                const dC = Math.min(...others.map((o) => (c[0] - o.x) ** 2 + (c[1] - o.y) ** 2));
                return dC > dAcc ? c : acc;
              }, best);
            }
            p.x = best[0];
            p.y = best[1];
            spawnBurst(p.x, p.y, p.color, 18, 220);
          }
        }
        continue;
      }

      const inp = inputs[p.player_id] || { move_x: 0, move_y: 0, dash: false, attack: false };
      if (p.combo > 1) {
        p.combo_timer -= dt;
        if (p.combo_timer <= 0) {
          p.combo = 1;
          p.combo_timer = 0;
        }
      }
      p.dash_cooldown = Math.max(0, p.dash_cooldown - dt);
      p.slash_cooldown = Math.max(0, p.slash_cooldown - dt);
      p.weapon_cooldown = Math.max(0, p.weapon_cooldown - dt);
      p.overdrive_timer = Math.max(0, p.overdrive_timer - dt);
      p.invuln_timer = Math.max(0, p.invuln_timer - dt);
      p.slash_timer = Math.max(0, p.slash_timer - dt);

      // Level-based Cyber Gun unlock (Level 1 Solo/Co-op = Sword Only; Level 2+ unlocks Guns!)
      const maxUnlocked = local.isPvp
        ? Math.min(WEAPON_TIERS.length, Math.max(1, local.wave))
        : Math.min(WEAPON_TIERS.length, Math.max(0, local.wave - 1));
      if (maxUnlocked > p.unlocked_weapon_level) {
        p.unlocked_weapon_level = maxUnlocked;
        if (!p._manual_weapon || !p.has_gun) {
          const nextTier = WEAPON_TIERS[maxUnlocked - 1];
          p.has_gun = true;
          p.weapon_level = nextTier.level;
          p.weapon_key = nextTier.key;
          p.weapon_name = nextTier.name;
        }
        synth.play("level_up");
        spawnBurst(p.x, p.y, "#00f0ff", 22, 250);
        const unlockTier = WEAPON_TIERS[maxUnlocked - 1];
        const msg = maxUnlocked === 1
          ? `LEVEL ${local.wave}! ${unlockTier.name.toUpperCase()} UNLOCKED!`
          : `LEVEL ${local.wave}! UPGRADED TO ${unlockTier.name.toUpperCase()}!`;
        triggerBanner(msg, unlockTier.color, 2.8);
        spawnPopup(p.x, p.y - 26, `${unlockTier.name}!`, unlockTier.color);
      }
      if (inp.cycle_weapon && maxUnlocked > 1) {
        p.weapon_level = (p.weapon_level % maxUnlocked) + 1;
        const tier = WEAPON_TIERS[p.weapon_level - 1];
        p.has_gun = true;
        p.weapon_key = tier.key;
        p.weapon_name = tier.name;
        p._manual_weapon = true;
        synth.play("weapon_switch");
        spawnPopup(p.x, p.y - 26, tier.name, tier.color);
      }

      let mx = inp.move_x, my = inp.move_y;
      const mLen = Math.hypot(mx, my);
      if (mLen > 0) {
        mx /= mLen;
        my /= mLen;
        p.fx = mx;
        p.fy = my;
      }

      let aimDx = p.fx, aimDy = p.fy;
      if (inp.aim_x != null && inp.aim_y != null) {
        const al = Math.hypot(inp.aim_x, inp.aim_y);
        if (al > 1e-3) { aimDx = inp.aim_x / al; aimDy = inp.aim_y / al; }
      }

      // In Level 1 (before gun unlocks), shooting triggers a Katana Sword Slash!
      const wantsSword = inp.attack || (inp.shoot && !p.has_gun);
      if (wantsSword && p.slash_cooldown <= 0 && p.slash_timer <= 0) {
        p.slash_dx = aimDx;
        p.slash_dy = aimDy;
        p.fx = aimDx;
        p.fy = aimDy;
        p.slash_timer = CFG.SLASH_DURATION;
        p.slash_cooldown = CFG.SLASH_COOLDOWN;
        p.slash_hits.clear();
        synth.play("slash");
      }

      if (inp.shoot && p.has_gun && p.weapon_cooldown <= 0) {
        const tier = WEAPON_TIERS.find((w) => w.key === p.weapon_key) || WEAPON_TIERS[0];
        p.fx = aimDx;
        p.fy = aimDy;
        p.weapon_cooldown = tier.cooldown * (p.overdrive_timer > 0 ? 0.5 : 1.0);
        const baseAng = Math.atan2(aimDy, aimDx);
        for (let bi = 0; bi < tier.pellets; bi++) {
          const off = tier.pellets > 1 ? (bi - (tier.pellets - 1) * 0.5) * tier.spread : 0;
          const ang = baseAng + off;
          const bdx = Math.cos(ang), bdy = Math.sin(ang);
          local.bullets.push({
            id: local.nextId++,
            owner_id: p.player_id,
            x: p.x + bdx * (p.radius + 4),
            y: p.y + bdy * (p.radius + 4),
            vx: bdx * tier.speed,
            vy: bdy * tier.speed,
            radius: tier.piercing ? 7.5 : CFG.BULLET_RADIUS,
            damage: tier.damage,
            piercing: tier.piercing,
            color: tier.color,
            life: CFG.BULLET_LIFE,
            hitIds: new Set(),
          });
        }
        synth.play("shoot");
      }

      if (inp.dash && p.dash_cooldown <= 0 && p.dash_timer <= 0) {
        const dx = mLen > 0 ? mx : p.fx;
        const dy = mLen > 0 ? my : p.fy;
        p.vx = dx * CFG.DASH_SPEED;
        p.vy = dy * CFG.DASH_SPEED;
        p.dash_timer = CFG.DASH_DURATION;
        p.dash_cooldown = CFG.DASH_COOLDOWN;
        synth.play("dash");
        spawnBurst(p.x, p.y, p.color, 10, 180);
      }

      if (p.dash_timer > 0) {
        p.dash_timer = Math.max(0, p.dash_timer - dt);
        spawnAfterimage(p.x, p.y, p.fx >= 0, p.color);
      } else {
        p.vx += mx * CFG.PLAYER_ACCEL * dt;
        p.vy += my * CFG.PLAYER_ACCEL * dt;
        const drag = Math.min(1, CFG.PLAYER_FRICTION * dt);
        p.vx -= p.vx * drag;
        p.vy -= p.vy * drag;
        const spd = Math.hypot(p.vx, p.vy);
        if (spd > CFG.PLAYER_MAX_SPEED) {
          p.vx = (p.vx / spd) * CFG.PLAYER_MAX_SPEED;
          p.vy = (p.vy / spd) * CFG.PLAYER_MAX_SPEED;
        }
      }

      p.x += p.vx * dt;
      p.y += p.vy * dt;
      const margin = CFG.MARGIN + p.radius;
      p.x = Math.max(margin, Math.min(CFG.WIDTH - margin, p.x));
      p.y = Math.max(margin, Math.min(CFG.HEIGHT - margin, p.y));
    }

    // Spawning
    if (!local.isPvp) {
      if (
        local.wave >= CFG.BOSS_WAVE_INTERVAL &&
        local.wave % CFG.BOSS_WAVE_INTERVAL === 0 &&
        !local.bossSpawnedWaves.has(local.wave) &&
        !local.enemies.some((e) => e.is_boss)
      ) {
        spawnLocalBoss();
        local.bossSpawnedWaves.add(local.wave);
      }
      local.spawnTimer -= dt;
      const extraPlayers = Math.max(0, local.players.length - 1);
      const maxEnemies = Math.min(18, 3 + local.wave * 2 + extraPlayers * 2);
      if (local.spawnTimer <= 0 && local.enemies.length < maxEnemies) {
        spawnLocalEnemy();
        local.spawnTimer = Math.max(0.55, 2.3 - local.wave * 0.18);
      }
    }
    while (local.orbs.length < 2) spawnLocalOrb();

    // Update bullets & powerups
    local.bullets = local.bullets.filter((b) => {
      b.x += b.vx * dt;
      b.y += b.vy * dt;
      b.life -= dt;
      return (
        b.life > 0 &&
        b.x >= CFG.MARGIN && b.x <= CFG.WIDTH - CFG.MARGIN &&
        b.y >= CFG.MARGIN && b.y <= CFG.HEIGHT - CFG.MARGIN
      );
    });
    local.powerups = local.powerups.filter((pu) => {
      pu.life -= dt;
      return pu.life > 0;
    });

    // Enemies & projectiles
    if (!local.isPvp) {
      const alivePlayers = local.players.filter((p) => p.hp > 0);
      for (const e of local.enemies) {
        let target = local.players[0];
        if (alivePlayers.length) {
          target = alivePlayers.reduce((best, p) => {
            const db = (best.x - e.x) ** 2 + (best.y - e.y) ** 2;
            const dp = (p.x - e.x) ** 2 + (p.y - e.y) ** 2;
            return dp < db ? p : best;
          }, alivePlayers[0]);
        }
        const dx = target.x - e.x;
        const dy = target.y - e.y;
        const dist = Math.hypot(dx, dy);
        const dirX = dist > 1e-3 ? dx / dist : 1;
        const dirY = dist > 1e-3 ? dy / dist : 0;

        if (e.kind === "oni_drone") {
          e.vx = dirX * e.speed;
          e.vy = dirY * e.speed;
          e.x += e.vx * dt;
          e.y += e.vy * dt;
        } else if (e.kind === "blade_dasher") {
          e.stateTimer -= dt;
          if (!e.is_telegraphing && !e.is_lunging) {
            e.vx = dirX * e.speed;
            e.vy = dirY * e.speed;
            e.x += e.vx * dt;
            e.y += e.vy * dt;
            if (e.stateTimer <= 0 && dist < 340) {
              e.is_telegraphing = true;
              e.stateTimer = 0.52;
              e.lungeX = dirX;
              e.lungeY = dirY;
            }
          } else if (e.is_telegraphing) {
            if (e.stateTimer <= 0) {
              e.is_telegraphing = false;
              e.is_lunging = true;
              e.stateTimer = 0.34;
            }
          } else if (e.is_lunging) {
            e.x += e.lungeX * 470 * dt;
            e.y += e.lungeY * 470 * dt;
            if (e.stateTimer <= 0) {
              e.is_lunging = false;
              e.stateTimer = 1.65;
            }
          }
        } else if (e.kind === "orbiter") {
          const tx = -dirY, ty = dirX;
          const rx = dist > 230 ? dirX : (dist < 150 ? -dirX : 0);
          const ry = dist > 230 ? dirY : (dist < 150 ? -dirY : 0);
          let mx = tx * 0.85 + rx * 0.65;
          let my = ty * 0.85 + ry * 0.65;
          const ml = Math.hypot(mx, my) || 1;
          e.vx = (mx / ml) * e.speed;
          e.vy = (my / ml) * e.speed;
          e.x += e.vx * dt;
          e.y += e.vy * dt;
          e.stateTimer -= dt;
          if (e.stateTimer <= 0) {
            e.stateTimer = Math.max(1.4, 2.5 - local.wave * 0.08);
            local.projectiles.push({
              id: local.nextId++,
              x: e.x, y: e.y,
              vx: dirX * 235, vy: dirY * 235,
              radius: 7,
            });
          }
        } else if (e.kind === "oni_shogun") {
          e.vx = dirX * e.speed;
          e.vy = dirY * e.speed;
          e.x += e.vx * dt;
          e.y += e.vy * dt;
          e.stateTimer -= dt;
          if (e.stateTimer <= 0) {
            e.stateTimer = Math.max(1.1, 2.0 - local.wave * 0.05);
            const baseAng = Math.atan2(dirY, dirX);
            for (const off of [-0.34, 0, 0.34]) {
              const ang = baseAng + off;
              local.projectiles.push({
                id: local.nextId++,
                x: e.x, y: e.y,
                vx: Math.cos(ang) * 250,
                vy: Math.sin(ang) * 250,
                radius: 8.5,
              });
            }
          }
        }
        const epad = CFG.MARGIN + e.radius;
        e.x = Math.max(epad, Math.min(CFG.WIDTH - epad, e.x));
        e.y = Math.max(epad, Math.min(CFG.HEIGHT - epad, e.y));
      }

      local.projectiles = local.projectiles.filter((pr) => {
        pr.x += pr.vx * dt;
        pr.y += pr.vy * dt;
        return (
          pr.x >= CFG.MARGIN && pr.x <= CFG.WIDTH - CFG.MARGIN &&
          pr.y >= CFG.MARGIN && pr.y <= CFG.HEIGHT - CFG.MARGIN
        );
      });
    }

    function awardLocalEnemyKill(killer, e) {
      const baseScore = e.is_boss ? CFG.BOSS_KILL_SCORE : CFG.ENEMY_KILL_SCORE;
      let pts = 0;
      if (killer) {
        pts = baseScore * killer.combo;
        killer.kills += 1;
        killer.score += pts;
        killer.combo = Math.min(CFG.MAX_COMBO, killer.combo + 1);
        killer.combo_timer = CFG.COMBO_TIMEOUT;
      }
      synth.play("kill");
      spawnBurst(e.x, e.y, e.is_boss ? "#ffd166" : "#ff465f", e.is_boss ? 34 : 20, e.is_boss ? 340 : 270);
      spawnPopup(e.x, e.y - 14, `+${pts}`, "#ffd166");
      triggerShake(e.is_boss ? 12 : 6, e.is_boss ? 0.28 : 0.14);
      if (e.is_boss) {
        local.powerups.push({ id: local.nextId++, kind: "heal", x: e.x - 20, y: e.y, radius: CFG.POWERUP_RADIUS, life: CFG.POWERUP_LIFE });
        local.powerups.push({ id: local.nextId++, kind: "overdrive", x: e.x + 20, y: e.y, radius: CFG.POWERUP_RADIUS, life: CFG.POWERUP_LIFE });
      } else if (e.kind !== "oni_drone" && Math.random() < 0.45) {
        const kind = Math.random() < 0.5 ? "heal" : "overdrive";
        local.powerups.push({ id: local.nextId++, kind, x: e.x, y: e.y, radius: CFG.POWERUP_RADIUS, life: CFG.POWERUP_LIFE });
      }
    }

    function applyLocalPvpHit(attacker, defender, damage, kx, ky, kSpeed) {
      defender.hp = Math.max(0, defender.hp - damage);
      defender.invuln_timer = CFG.HIT_INVULN_DURATION;
      defender.combo = 1;
      defender.combo_timer = 0;
      const kl = Math.hypot(kx, ky);
      if (kl > 1e-3) {
        defender.vx += (kx / kl) * kSpeed;
        defender.vy += (ky / kl) * kSpeed;
      }
      let pts = 0;
      if (attacker) {
        pts = CFG.PVP_HIT_SCORE * attacker.combo;
        attacker.score += pts;
        attacker.combo = Math.min(CFG.MAX_COMBO, attacker.combo + 1);
        attacker.combo_timer = CFG.COMBO_TIMEOUT;
      }
      synth.play("pvp_hit");
      spawnBurst(defender.x, defender.y, "#ff465f", 18, 250);
      spawnPopup(defender.x, defender.y - 16, `HIT +${pts}`, attacker ? attacker.color : "#ff465f");
      triggerShake(9, 0.2);
      if (defender.hp <= 0) {
        if (attacker) attacker.kills += 1;
        synth.play("pvp_kill");
        spawnBurst(defender.x, defender.y, defender.color, 26, 320);
        if (attacker && attacker.kills >= local.pvp_kill_limit) {
          local.winner = attacker.player_id;
          local.state = "GAME_OVER";
          synth.play("game_over");
          emitLocalMatchEnd(local);
        } else {
          defender.respawn_timer = CFG.PVP_RESPAWN_DELAY;
        }
      }
    }

    // Sword slashes
    const slashing = local.players.filter((p) => p.hp > 0 && p.slash_timer > 0);
    if (slashing.length) {
      if (!local.isPvp) {
        for (const e of local.enemies) {
          const targetKey = `enemy:${e.id}`;
          for (const p of slashing) {
            if (p.slash_hits.has(targetKey)) continue;
            if (inSlashArc(p, e.x, e.y, e.radius)) {
              p.slash_hits.add(targetKey);
              e.hp -= 2;
              if (e.hp <= 0) {
                awardLocalEnemyKill(p, e);
                break;
              }
              spawnBurst(e.x, e.y, "#ffd166", 8, 160);
            }
          }
        }
        local.enemies = local.enemies.filter((e) => e.hp > 0);

        const keptProj = [];
        for (const pr of local.projectiles) {
          const deflector = slashing.find((p) => inSlashArc(p, pr.x, pr.y, pr.radius));
          if (deflector) {
            synth.play("deflect");
            spawnBurst(pr.x, pr.y, "#00f0ff", 10, 180);
            spawnPopup(pr.x, pr.y - 10, "PARRY!", "#00f0ff");
          } else {
            keptProj.push(pr);
          }
        }
        local.projectiles = keptProj;
      } else {
        for (const atk of slashing) {
          if (local.state !== "PLAYING") break;
          for (const def of local.players) {
            if (
              def.player_id === atk.player_id ||
              def.hp <= 0 ||
              def.dash_timer > 0 ||
              def.invuln_timer > 0 ||
              atk.slash_hits.has(def.player_id)
            ) continue;
            if (inSlashArc(atk, def.x, def.y, def.radius)) {
              atk.slash_hits.add(def.player_id);
              applyLocalPvpHit(atk, def, 1, atk.slash_dx, atk.slash_dy, 320);
              if (local.state !== "PLAYING") break;
            }
          }
        }
      }
    }

    // Cyber-gun bullets
    if (local.bullets.length) {
      if (!local.isPvp) {
        local.bullets = local.bullets.filter((b) => {
          const owner = local.players.find((p) => p.player_id === b.owner_id);
          for (const e of local.enemies) {
            if (e.hp <= 0 || b.hitIds.has(e.id)) continue;
            if (Math.hypot(b.x - e.x, b.y - e.y) <= b.radius + e.radius) {
              b.hitIds.add(e.id);
              e.hp -= b.damage;
              if (e.hp <= 0) {
                awardLocalEnemyKill(owner, e);
              } else {
                spawnBurst(e.x, e.y, b.color, 7, 150);
              }
              if (!b.piercing) return false;
            }
          }
          return true;
        });
        local.enemies = local.enemies.filter((e) => e.hp > 0);
      } else {
        local.bullets = local.bullets.filter((b) => {
          if (local.state !== "PLAYING") return true;
          const atk = local.players.find((p) => p.player_id === b.owner_id);
          for (const def of local.players) {
            if (def.player_id === b.owner_id || def.hp <= 0 || def.dash_timer > 0 || def.invuln_timer > 0 || b.hitIds.has(def.player_id)) continue;
            if (Math.hypot(b.x - def.x, b.y - def.y) <= b.radius + def.radius) {
              b.hitIds.add(def.player_id);
              applyLocalPvpHit(atk, def, b.damage, b.vx, b.vy, 220);
              if (!b.piercing) return false;
              if (local.state !== "PLAYING") break;
            }
          }
          return true;
        });
      }
    }

    // Orbs & damage collisions
    const alive = local.players.filter((p) => p.hp > 0);
    local.orbs = local.orbs.filter((orb) => {
      const collector = alive.find((p) => Math.hypot(p.x - orb.x, p.y - orb.y) <= p.radius + orb.radius + 4);
      if (collector) {
        const pts = CFG.ORB_BASE_SCORE * collector.combo;
        collector.score += pts;
        collector.combo = Math.min(CFG.MAX_COMBO, collector.combo + 1);
        collector.combo_timer = CFG.COMBO_TIMEOUT;
        synth.play("orb");
        spawnBurst(orb.x, orb.y, "#ffd166", 14, 200);
        spawnPopup(orb.x, orb.y - 12, `+${pts}`, "#00f0ff");
        return false;
      }
      return true;
    });

    // Powerups collection
    local.powerups = local.powerups.filter((pu) => {
      const collector = alive.find((p) => Math.hypot(p.x - pu.x, p.y - pu.y) <= p.radius + pu.radius + 4);
      if (collector) {
        if (pu.kind === "heal") {
          collector.hp = Math.min(CFG.PLAYER_MAX_HP, collector.hp + 1);
          collector.invuln_timer = Math.max(collector.invuln_timer, 1.2);
          spawnPopup(pu.x, pu.y - 14, "SHIELD +1", "#5cf2a5");
        } else {
          collector.overdrive_timer = CFG.OVERDRIVE_DURATION;
          spawnPopup(pu.x, pu.y - 14, "OVERDRIVE x2!", "#ffd166");
        }
        synth.play("powerup");
        spawnBurst(pu.x, pu.y, pu.kind === "heal" ? "#5cf2a5" : "#ffd166", 16, 210);
        return false;
      }
      return true;
    });

    if (!local.isPvp) {
      for (const p of alive) {
        if (p.dash_timer > 0 || p.invuln_timer > 0) continue;
        let hit = local.enemies.some((e) => Math.hypot(p.x - e.x, p.y - e.y) <= p.radius + e.radius - 5);
        if (!hit) {
          const idx = local.projectiles.findIndex((pr) => Math.hypot(p.x - pr.x, p.y - pr.y) <= p.radius + pr.radius - 2);
          if (idx >= 0) {
            hit = true;
            local.projectiles.splice(idx, 1);
          }
        }
        if (hit) {
          p.hp = Math.max(0, p.hp - 1);
          p.invuln_timer = CFG.HIT_INVULN_DURATION;
          p.combo = 1;
          p.combo_timer = 0;
          synth.play("hit");
          spawnBurst(p.x, p.y, "#ff465f", 20, 250);
          spawnPopup(p.x, p.y - 16, "-1 HP", "#ff465f");
          triggerShake(11, 0.24);
        }
      }
      if (local.players.length && local.players.every((p) => p.hp <= 0)) {
        local.state = "GAME_OVER";
        local.winner = null;
        synth.play("game_over");
        emitLocalMatchEnd(local);
      }
    }
  }

  function applyOnlineEvents(snap) {
    if (!snap || !Array.isArray(snap.events)) return;
    for (const ev of snap.events) {
      if (ev.type === "slash") {
        synth.play("slash");
      } else if (ev.type === "shoot") {
        synth.play("shoot");
      } else if (ev.type === "dash") {
        synth.play("dash");
        spawnBurst(ev.x, ev.y, "#00f0ff", 10, 170);
      } else if (ev.type === "kill") {
        synth.play("kill");
        spawnBurst(ev.x, ev.y, ev.is_boss ? "#ffd166" : "#ff465f", ev.is_boss ? 32 : 18, ev.is_boss ? 320 : 260);
        spawnPopup(ev.x, ev.y - 12, `+${ev.points || 150}`, "#ffd166");
        triggerShake(ev.is_boss ? 12 : 6, ev.is_boss ? 0.28 : 0.14);
      } else if (ev.type === "enemy_hit") {
        spawnBurst(ev.x, ev.y, "#ffd166", 7, 150);
      } else if (ev.type === "deflect") {
        synth.play("deflect");
        spawnBurst(ev.x, ev.y, "#00f0ff", 10, 180);
        spawnPopup(ev.x, ev.y - 10, "PARRY!", "#00f0ff");
      } else if (ev.type === "orb") {
        synth.play("orb");
        spawnBurst(ev.x, ev.y, "#ffd166", 12, 190);
        spawnPopup(ev.x, ev.y - 12, `+${ev.points || 100}`, "#00f0ff");
      } else if (ev.type === "powerup") {
        synth.play("powerup");
        const isHeal = ev.kind === "heal";
        spawnBurst(ev.x, ev.y, isHeal ? "#5cf2a5" : "#ffd166", 15, 200);
        spawnPopup(ev.x, ev.y - 14, isHeal ? "SHIELD +1" : "OVERDRIVE x2!", isHeal ? "#5cf2a5" : "#ffd166");
      } else if (ev.type === "level_up") {
        synth.play("level_up");
        spawnBurst(ev.x, ev.y, "#00f0ff", 22, 250);
        const tier = WEAPON_TIERS[(ev.unlocked_level || ev.weapon_level || 1) - 1] || WEAPON_TIERS[0];
        const msg = ev.gun_unlocked
          ? `GUN UNLOCKED: ${tier.name.toUpperCase()}!`
          : `UPGRADED: ${tier.name.toUpperCase()}!`;
        triggerBanner(msg, tier.color, 2.8);
        spawnPopup(ev.x, ev.y - 24, `${tier.name}!`, tier.color);
      } else if (ev.type === "weapon_switch") {
        synth.play("weapon_switch");
        spawnPopup(CFG.WIDTH / 2, 100, `${ev.weapon_name || ev.weapon_key}`, "#00f0ff");
      } else if (ev.type === "boss") {
        synth.play("boss");
        spawnPopup(CFG.WIDTH / 2, 136, "ONI SHOGUN APPROACHES!", "#ff465f");
        triggerShake(9, 0.28);
      } else if (ev.type === "hit" || ev.type === "pvp_hit") {
        synth.play("hit");
        spawnBurst(ev.x, ev.y, "#ff465f", 18, 240);
        spawnPopup(ev.x, ev.y - 14, ev.type === "pvp_hit" ? `HIT +${ev.points}` : "-1 HP", "#ff465f");
        triggerShake(10, 0.22);
      } else if (ev.type === "pvp_kill") {
        synth.play("pvp_kill");
        spawnBurst(ev.x, ev.y, "#ff4fa3", 26, 300);
      } else if (ev.type === "wave_up") {
        synth.play("wave_up");
        spawnPopup(CFG.WIDTH / 2, 110, `WAVE ${ev.wave}!`, "#ffd166");
      } else if (ev.type === "game_over") {
        synth.play("game_over");
      }
    }
    for (const p of snap.players || []) {
      if (p.is_dashing) {
        const col = Array.isArray(p.color) ? `rgb(${p.color.join(",")})` : "#00f0ff";
        spawnAfterimage(p.x, p.y, (p.fx ?? 1) >= 0, col);
      }
    }
  }

  function closeWs() {
    if (reconnectTimer) {
      clearTimeout(reconnectTimer);
      reconnectTimer = null;
    }
    if (ws) {
      try { ws.onopen = ws.onmessage = ws.onclose = ws.onerror = null; ws.close(); } catch (_) {}
      ws = null;
    }
  }

  function setNetBadge(text, kind) {
    netBadge.textContent = text;
    netBadge.className = "nr-badge " + (kind === "ok" ? "nr-badge-ok" : kind === "warn" ? "nr-badge-warn" : "nr-badge-muted");
  }

  function connectWs() {
    closeWs();
    if (destroyed || !isOnlineMode(config.mode)) return;
    const proto = window.location.protocol === "https:" ? "wss:" : "ws:";
    const host = window.location.host;
    if (!host) {
      setNetBadge("NO SERVER HOST", "warn");
      return;
    }
    const url =
      `${proto}//${host}/ws/${encodeURIComponent(config.roomId)}` +
      `?player_id=${encodeURIComponent(config.playerId)}` +
      `&name=${encodeURIComponent(config.playerName)}` +
      `&mode=${encodeURIComponent(config.mode)}`;

    netStatus = "CONNECTING";
    setNetBadge(`ROOM ${config.roomId} • CONNECTING...`, "muted");
    try {
      ws = new WebSocket(url);
    } catch (_) {
      setNetBadge("WS ERROR", "warn");
      return;
    }

    ws.onopen = () => {
      netStatus = "CONNECTED";
      setNetBadge(`ROOM ${config.roomId} • LIVE`, "ok");
    };
    ws.onmessage = (evt) => {
      try {
        const msg = JSON.parse(evt.data);
        if (msg.type === "welcome" || msg.type === "snapshot") {
          onlineSnap = msg;
          if (msg.type === "snapshot") applyOnlineEvents(msg);
        }
      } catch (_) {}
    };
    ws.onclose = () => {
      if (destroyed || !isOnlineMode(config.mode)) return;
      netStatus = "RECONNECTING";
      setNetBadge(`ROOM ${config.roomId} • RECONNECTING`, "warn");
      reconnectTimer = setTimeout(connectWs, 1500);
    };
    ws.onerror = () => {
      netStatus = "ERROR";
      setNetBadge(`ROOM ${config.roomId} • ERROR`, "warn");
    };
  }

  function sendOnlineInput(now) {
    if (!ws || ws.readyState !== WebSocket.OPEN) return;
    if (now - lastNetSend < 32) return;
    lastNetSend = now;
    const mx = (keys.has("KeyD") || keys.has("ArrowRight") ? 1 : 0) - (keys.has("KeyA") || keys.has("ArrowLeft") ? 1 : 0);
    const my = (keys.has("KeyS") || keys.has("ArrowDown") ? 1 : 0) - (keys.has("KeyW") || keys.has("ArrowUp") ? 1 : 0);
    const dash = keys.has("Space") || keys.has("ShiftLeft") || keys.has("ShiftRight");
    const attack = keys.has("KeyF") || keys.has("KeyJ") || keys.has("Enter") || mouse.right;
    const shoot = keys.has("KeyG") || mouse.left;
    const mouseAim = mouse.left || mouse.right;
    const cycle_weapon = cycleQueues.p1;
    cycleQueues.p1 = false;

    let aim_x = null, aim_y = null;
    if (mouseAim && onlineSnap && Array.isArray(onlineSnap.players)) {
      const me = onlineSnap.players.find((p) => p.player_id === config.playerId);
      if (me) {
        aim_x = mouse.x - me.x;
        aim_y = mouse.y - me.y;
      }
    }
    ws.send(JSON.stringify({ type: "input", move_x: mx, move_y: my, dash, attack, shoot, cycle_weapon, aim_x, aim_y }));
  }

  function project3D(wx, wy, wz = 0) {
    if (!view3D) {
      return { x: wx, y: wy - wz * 0.65, scale: 1.0 };
    }
    const ny = Math.max(-0.08, Math.min(1.08, wy / CFG.HEIGHT));
    const zDepth = 1.0 + (1.0 - ny) * 0.68;
    const scale = 1.0 / zDepth;
    return {
      x: CFG.WIDTH * 0.5 + (wx - CFG.WIDTH * 0.5) * scale * 0.98,
      y: 698 - (CFG.HEIGHT - wy) * scale * 0.78 - wz * scale * 0.85,
      scale,
    };
  }

  function unprojectMouse3D(sx, sy) {
    if (!view3D) return { x: sx, y: sy };
    const u = (698 - sy) / (CFG.HEIGHT * 0.78);
    const denom = 1.0 - 0.68 * u;
    const ny = Math.max(0.0, Math.min(1.0, Math.abs(denom) > 1e-4 ? (1.0 - 1.68 * u) / denom : 0.5));
    const zDepth = 1.68 - 0.68 * ny;
    const scale = 1.0 / zDepth;
    const wx = CFG.WIDTH * 0.5 + (sx - CFG.WIDTH * 0.5) / (scale * 0.98);
    const wy = ny * CFG.HEIGHT;
    return {
      x: Math.max(0, Math.min(CFG.WIDTH, wx)),
      y: Math.max(0, Math.min(CFG.HEIGHT, wy)),
    };
  }

  function draw3DBoxPillar(wx, wy, halfW, halfD, heightZ, col) {
    const b0 = project3D(wx - halfW, wy - halfD, 0);
    const b1 = project3D(wx + halfW, wy - halfD, 0);
    const b2 = project3D(wx + halfW, wy + halfD, 0);
    const b3 = project3D(wx - halfW, wy + halfD, 0);
    const t0 = project3D(wx - halfW, wy - halfD, heightZ);
    const t1 = project3D(wx + halfW, wy - halfD, heightZ);
    const t2 = project3D(wx + halfW, wy + halfD, heightZ);
    const t3 = project3D(wx - halfW, wy + halfD, heightZ);

    ctx.save();
    ctx.fillStyle = "#101737";
    ctx.beginPath();
    ctx.moveTo(b3.x, b3.y); ctx.lineTo(b2.x, b2.y); ctx.lineTo(t2.x, t2.y); ctx.lineTo(t3.x, t3.y);
    ctx.closePath(); ctx.fill();
    ctx.strokeStyle = col; ctx.lineWidth = 1.5; ctx.stroke();

    const sideA = wx < CFG.WIDTH * 0.5 ? [b1, b2, t2, t1] : [b0, b3, t3, t0];
    ctx.fillStyle = "#0a0e24";
    ctx.beginPath();
    ctx.moveTo(sideA[0].x, sideA[0].y); ctx.lineTo(sideA[1].x, sideA[1].y);
    ctx.lineTo(sideA[2].x, sideA[2].y); ctx.lineTo(sideA[3].x, sideA[3].y);
    ctx.closePath(); ctx.fill(); ctx.stroke();

    ctx.fillStyle = col;
    ctx.globalAlpha = 0.75;
    ctx.beginPath();
    ctx.moveTo(t0.x, t0.y); ctx.lineTo(t1.x, t1.y); ctx.lineTo(t2.x, t2.y); ctx.lineTo(t3.x, t3.y);
    ctx.closePath(); ctx.fill();
    ctx.restore();
  }

  function draw3DCrystal(wx, wy, wz, radius, colA, colB, spin) {
    const cTop = project3D(wx, wy, wz + radius * 1.45);
    const cBot = project3D(wx, wy, Math.max(2, wz - radius * 0.9));
    const cL = project3D(wx - radius * 0.9 * Math.cos(spin), wy, wz);
    const cR = project3D(wx + radius * 0.9 * Math.cos(spin), wy, wz);
    const cMid = project3D(wx, wy, wz + radius * 0.15);

    const gnd = project3D(wx, wy, 0);
    ctx.save();
    ctx.fillStyle = "rgba(0,0,0,0.45)";
    ctx.beginPath();
    ctx.ellipse(gnd.x, gnd.y, radius * 0.85 * gnd.scale, radius * 0.4 * gnd.scale, 0, 0, Math.PI * 2);
    ctx.fill();

    const beamGrad = ctx.createLinearGradient(gnd.x, gnd.y, cTop.x, cTop.y);
    beamGrad.addColorStop(0, "rgba(0,240,255,0.22)");
    beamGrad.addColorStop(1, "rgba(0,240,255,0)");
    ctx.fillStyle = beamGrad;
    ctx.fillRect(gnd.x - radius * 0.45 * gnd.scale, cTop.y, radius * 0.9 * gnd.scale, gnd.y - cTop.y);

    ctx.fillStyle = colA;
    ctx.beginPath();
    ctx.moveTo(cTop.x, cTop.y); ctx.lineTo(cL.x, cL.y); ctx.lineTo(cBot.x, cBot.y); ctx.lineTo(cMid.x, cMid.y);
    ctx.closePath(); ctx.fill();
    ctx.fillStyle = colB;
    ctx.beginPath();
    ctx.moveTo(cTop.x, cTop.y); ctx.lineTo(cR.x, cR.y); ctx.lineTo(cBot.x, cBot.y); ctx.lineTo(cMid.x, cMid.y);
    ctx.closePath(); ctx.fill();
    ctx.restore();
  }

  function drawSlashArc(x, y, dx, dy, progress, color) {
    const baseAngle = Math.atan2(dy, dx);
    const sweep = 2.2;
    const startA = baseAngle - sweep * 0.5;
    const endA = baseAngle + sweep * 0.5;
    const radius = CFG.SLASH_RANGE * (0.88 + 0.14 * progress);
    const steps = 14;
    const wz = view3D ? 22 : 0;
    ctx.save();
    ctx.beginPath();
    for (let i = 0; i <= steps; i++) {
      const t = i / steps;
      const ang = startA + (endA - startA) * t;
      const pt = project3D(x + Math.cos(ang) * radius, y + Math.sin(ang) * radius, wz + Math.sin(t * Math.PI) * 10);
      if (i === 0) ctx.moveTo(pt.x, pt.y);
      else ctx.lineTo(pt.x, pt.y);
    }
    for (let i = steps; i >= 0; i--) {
      const t = i / steps;
      const ang = startA + (endA - startA) * t;
      const thickness = Math.sin(t * Math.PI) * (24 * (1 - 0.35 * progress));
      const rIn = Math.max(16, radius - thickness);
      const pt = project3D(x + Math.cos(ang) * rIn, y + Math.sin(ang) * rIn, wz - 4);
      ctx.lineTo(pt.x, pt.y);
    }
    ctx.closePath();
    ctx.fillStyle = color || "#00f0ff";
    ctx.globalAlpha = 0.85 * (1 - 0.25 * progress);
    ctx.fill();
    ctx.globalAlpha = 1.0;
    ctx.lineWidth = 2.5;
    ctx.strokeStyle = "#f4f7ff";
    ctx.stroke();
    ctx.restore();
  }

  function renderSnapshot(snap, nowSec) {
    ctx.save();
    if (fx.shakeTimer > 0 && fx.shakeStrength > 0) {
      const sx = (Math.random() * 2 - 1) * fx.shakeStrength;
      const sy = (Math.random() * 2 - 1) * fx.shakeStrength;
      ctx.translate(sx, sy);
    }

    if (view3D) {
      const skyGrad = ctx.createLinearGradient(0, 0, 0, 380);
      skyGrad.addColorStop(0, "#040612");
      skyGrad.addColorStop(0.65, "#110b2b");
      skyGrad.addColorStop(1, "#1e1042");
      ctx.fillStyle = skyGrad;
      ctx.fillRect(0, 0, CFG.WIDTH, CFG.HEIGHT);

      ctx.save();
      ctx.fillStyle = "rgba(255, 79, 163, 0.16)";
      ctx.beginPath(); ctx.arc(740, 160, 74, 0, Math.PI * 2); ctx.fill();
      ctx.strokeStyle = "rgba(0, 240, 255, 0.35)";
      ctx.lineWidth = 2;
      ctx.beginPath(); ctx.arc(740, 160, 74, 0, Math.PI * 2); ctx.stroke();

      for (let bi = 0; bi < 18; bi++) {
        const bx = bi * 56 - 10;
        const bh = 85 + ((bi * 47) % 140);
        const by = 365 - bh;
        ctx.fillStyle = bi % 2 === 0 ? "#090d22" : "#0d112d";
        ctx.fillRect(bx, by, 48, bh);
        ctx.fillStyle = bi % 3 === 0 ? "rgba(0, 240, 255, 0.25)" : "rgba(255, 79, 163, 0.22)";
        ctx.fillRect(bx + 8, by + 12, 8, 18);
        ctx.fillRect(bx + 26, by + 28, 10, 14);
      }
      ctx.restore();

      const cTL = project3D(0, 0, 0);
      const cTR = project3D(CFG.WIDTH, 0, 0);
      const cBR = project3D(CFG.WIDTH, CFG.HEIGHT, 0);
      const cBL = project3D(0, CFG.HEIGHT, 0);

      ctx.save();
      ctx.beginPath();
      ctx.moveTo(cTL.x, cTL.y); ctx.lineTo(cTR.x, cTR.y); ctx.lineTo(cBR.x, cBR.y); ctx.lineTo(cBL.x, cBL.y);
      ctx.closePath();
      ctx.clip();

      const floorGrad = ctx.createLinearGradient(0, cTL.y, 0, cBL.y);
      floorGrad.addColorStop(0, "#0b1026");
      floorGrad.addColorStop(1, "#121a3c");
      ctx.fillStyle = floorGrad;
      ctx.fillRect(0, cTL.y, CFG.WIDTH, cBL.y - cTL.y + 4);

      if (sprites.bg && sprites.bg.complete && sprites.bg.naturalWidth > 0) {
        ctx.globalAlpha = 0.24;
        ctx.drawImage(sprites.bg, cTL.x - 160, cTL.y, (cBR.x - cBL.x) + 320, cBL.y - cTL.y);
        ctx.globalAlpha = 1.0;
      }

      ctx.strokeStyle = "rgba(0, 240, 255, 0.16)";
      ctx.lineWidth = 1;
      for (let gx = 0; gx <= CFG.WIDTH; gx += 64) {
        const p0 = project3D(gx, 0, 0);
        const p1 = project3D(gx, CFG.HEIGHT, 0);
        ctx.beginPath(); ctx.moveTo(p0.x, p0.y); ctx.lineTo(p1.x, p1.y); ctx.stroke();
      }
      for (let gy = 0; gy <= CFG.HEIGHT; gy += 60) {
        const p0 = project3D(0, gy, 0);
        const p1 = project3D(CFG.WIDTH, gy, 0);
        ctx.beginPath(); ctx.moveTo(p0.x, p0.y); ctx.lineTo(p1.x, p1.y); ctx.stroke();
      }
      ctx.restore();

      const aTL = project3D(CFG.MARGIN, CFG.MARGIN, 0);
      const aTR = project3D(CFG.WIDTH - CFG.MARGIN, CFG.MARGIN, 0);
      const aBR = project3D(CFG.WIDTH - CFG.MARGIN, CFG.HEIGHT - CFG.MARGIN, 0);
      const aBL = project3D(CFG.MARGIN, CFG.HEIGHT - CFG.MARGIN, 0);
      const aTLh = project3D(CFG.MARGIN, CFG.MARGIN, 18);
      const aTRh = project3D(CFG.WIDTH - CFG.MARGIN, CFG.MARGIN, 18);

      ctx.save();
      ctx.fillStyle = "rgba(18, 28, 66, 0.85)";
      ctx.beginPath();
      ctx.moveTo(aTL.x, aTL.y); ctx.lineTo(aTR.x, aTR.y); ctx.lineTo(aTRh.x, aTRh.y); ctx.lineTo(aTLh.x, aTLh.y);
      ctx.closePath(); ctx.fill();
      ctx.strokeStyle = "rgba(0, 240, 255, 0.65)";
      ctx.lineWidth = 2;
      ctx.beginPath();
      ctx.moveTo(aTL.x, aTL.y); ctx.lineTo(aTR.x, aTR.y); ctx.lineTo(aBR.x, aBR.y); ctx.lineTo(aBL.x, aBL.y);
      ctx.closePath(); ctx.stroke();
      ctx.restore();

      draw3DBoxPillar(CFG.MARGIN - 12, CFG.MARGIN - 12, 14, 14, 88, "#00f0ff");
      draw3DBoxPillar(CFG.WIDTH - CFG.MARGIN + 12, CFG.MARGIN - 12, 14, 14, 88, "#ff4fa3");
      draw3DBoxPillar(CFG.MARGIN - 12, CFG.HEIGHT - CFG.MARGIN + 12, 16, 16, 72, "#ff4fa3");
      draw3DBoxPillar(CFG.WIDTH - CFG.MARGIN + 12, CFG.HEIGHT - CFG.MARGIN + 12, 16, 16, 72, "#00f0ff");
    } else {
      ctx.fillStyle = "#070916";
      ctx.fillRect(0, 0, CFG.WIDTH, CFG.HEIGHT);
      if (sprites.bg && sprites.bg.complete && sprites.bg.naturalWidth > 0) {
        ctx.globalAlpha = 0.42;
        ctx.drawImage(sprites.bg, 0, 0, CFG.WIDTH, CFG.HEIGHT);
        ctx.globalAlpha = 1.0;
      } else {
        ctx.strokeStyle = "rgba(0, 240, 255, 0.08)";
        ctx.lineWidth = 1;
        for (let x = 0; x <= CFG.WIDTH; x += 48) {
          ctx.beginPath(); ctx.moveTo(x, 0); ctx.lineTo(x, CFG.HEIGHT); ctx.stroke();
        }
        for (let y = 0; y <= CFG.HEIGHT; y += 48) {
          ctx.beginPath(); ctx.moveTo(0, y); ctx.lineTo(CFG.WIDTH, y); ctx.stroke();
        }
      }
      ctx.strokeStyle = "rgba(0, 240, 255, 0.42)";
      ctx.lineWidth = 2;
      ctx.strokeRect(CFG.MARGIN, CFG.MARGIN, CFG.WIDTH - CFG.MARGIN * 2, CFG.HEIGHT - CFG.MARGIN * 2);
    }

    // Speedlines when any player is dashing
    const players = snap.players || [];
    const anyDashing = players.some((p) => p.is_dashing || p.dash_timer > 0);
    if (anyDashing) {
      const cx = CFG.WIDTH / 2, cy = CFG.HEIGHT / 2;
      for (let i = 0; i < 18; i++) {
        const ang = (i / 18) * Math.PI * 2;
        ctx.strokeStyle = i % 2 === 0 ? "rgba(0,240,255,0.45)" : "rgba(255,79,163,0.45)";
        ctx.lineWidth = 2;
        ctx.beginPath();
        ctx.moveTo(cx + Math.cos(ang) * 270, cy + Math.sin(ang) * 270);
        ctx.lineTo(cx + Math.cos(ang) * 560, cy + Math.sin(ang) * 560);
        ctx.stroke();
      }
    }

    // Particles
    for (const pt of fx.particles) {
      const ratio = pt.maxLife > 0 ? Math.max(0, pt.life / pt.maxLife) : 0;
      const p3 = project3D(pt.x, pt.y, view3D ? (1 - ratio) * 24 + 8 : 0);
      ctx.fillStyle = pt.color;
      ctx.globalAlpha = Math.max(0.15, ratio);
      ctx.beginPath();
      ctx.arc(p3.x, p3.y, Math.max(1.2, pt.radius * ratio * p3.scale), 0, Math.PI * 2);
      ctx.fill();
    }
    ctx.globalAlpha = 1.0;

    // Afterimages
    for (const a of fx.afterimages) {
      const p3 = project3D(a.x, a.y, view3D ? 16 : 0);
      ctx.save();
      ctx.globalAlpha = 0.45 * (a.life / a.maxLife);
      ctx.strokeStyle = a.color;
      ctx.lineWidth = 3 * p3.scale;
      ctx.beginPath();
      ctx.arc(p3.x, p3.y, (CFG.PLAYER_RADIUS + 4) * p3.scale, 0, Math.PI * 2);
      ctx.stroke();
      ctx.restore();
    }

    // Depth-sorted 3D render queue
    const drawQueue = [];
    for (const orb of snap.orbs || []) drawQueue.push({ y: orb.y, kind: "orb", obj: orb });
    for (const pu of snap.powerups || []) drawQueue.push({ y: pu.y, kind: "powerup", obj: pu });
    for (const b of snap.bullets || []) drawQueue.push({ y: b.y, kind: "bullet", obj: b });
    for (const pr of snap.projectiles || []) drawQueue.push({ y: pr.y, kind: "proj", obj: pr });
    for (const e of snap.enemies || []) drawQueue.push({ y: e.y, kind: "enemy", obj: e });
    for (const p of players) drawQueue.push({ y: p.y, kind: "player", obj: p });
    drawQueue.sort((a, b) => a.y - b.y);

    for (const item of drawQueue) {
      if (item.kind === "orb") {
        const orb = item.obj;
        const bob = Math.sin(nowSec * 5.5 + (orb.pulse_phase || 0)) * 5;
        const r = orb.radius || 13;
        if (view3D) {
          draw3DCrystal(orb.x, orb.y, 16 + bob, r, "#00f0ff", "#ffd166", nowSec * 2.4 + (orb.pulse_phase || 0));
        } else {
          const pulse = 1 + 0.16 * Math.sin(nowSec * 6 + (orb.pulse_phase || 0));
          ctx.save();
          ctx.fillStyle = "rgba(0, 240, 255, 0.25)";
          ctx.beginPath(); ctx.arc(orb.x, orb.y, r * pulse + 7, 0, Math.PI * 2); ctx.fill();
          ctx.fillStyle = "#00f0ff";
          ctx.beginPath(); ctx.arc(orb.x, orb.y, r * pulse, 0, Math.PI * 2); ctx.fill();
          ctx.fillStyle = "#ffd166";
          ctx.beginPath(); ctx.arc(orb.x, orb.y, r * pulse * 0.48, 0, Math.PI * 2); ctx.fill();
          ctx.restore();
        }
      } else if (item.kind === "powerup") {
        const pu = item.obj;
        const isHeal = pu.kind === "heal";
        const colA = isHeal ? "#26de81" : "#f7b731";
        const colB = isHeal ? "#88ffbe" : "#fff1a8";
        if (view3D) {
          draw3DCrystal(pu.x, pu.y, 20 + Math.sin(nowSec * 5 + (pu.id || 0)) * 5, 16, colA, colB, nowSec * 3.2);
        } else {
          const bobY = pu.y + Math.sin(nowSec * 5 + (pu.id || 0)) * 3.5;
          const r = pu.radius || CFG.POWERUP_RADIUS;
          ctx.save();
          ctx.strokeStyle = colA; ctx.lineWidth = 2;
          ctx.beginPath(); ctx.arc(pu.x, bobY, r + 4, 0, Math.PI * 2); ctx.stroke();
          ctx.fillStyle = colB;
          ctx.beginPath(); ctx.arc(pu.x, bobY, r * 0.65, 0, Math.PI * 2); ctx.fill();
          ctx.restore();
        }
      } else if (item.kind === "bullet") {
        const b = item.obj;
        const col = cssColor(b.color, "#00f0ff");
        const wz = view3D ? 22 : 0;
        const p3 = project3D(b.x, b.y, wz);
        const g3 = project3D(b.x, b.y, 0);
        const r = (b.radius || CFG.BULLET_RADIUS) * p3.scale;
        ctx.save();
        if (view3D) {
          ctx.fillStyle = col;
          ctx.globalAlpha = 0.22;
          ctx.beginPath(); ctx.ellipse(g3.x, g3.y, r * 1.4, r * 0.6, 0, 0, Math.PI * 2); ctx.fill();
        }
        const spd = Math.hypot(b.vx || 0, b.vy || 0) || 1;
        const nx = (b.vx || 0) / spd;
        const ny = (b.vy || 0) / spd;
        if (b.piercing) {
          const tail = project3D(b.x - nx * 42, b.y - ny * 42, wz);
          ctx.strokeStyle = col; ctx.lineWidth = r * 1.8; ctx.lineCap = "round"; ctx.globalAlpha = 0.6;
          ctx.beginPath(); ctx.moveTo(tail.x, tail.y); ctx.lineTo(p3.x, p3.y); ctx.stroke();
          ctx.globalAlpha = 1; ctx.strokeStyle = "#f4f7ff"; ctx.lineWidth = 3 * p3.scale;
          ctx.beginPath(); ctx.moveTo(tail.x, tail.y); ctx.lineTo(p3.x, p3.y); ctx.stroke();
        } else {
          ctx.fillStyle = col; ctx.globalAlpha = 0.42;
          ctx.beginPath(); ctx.arc(p3.x, p3.y, r + 4 * p3.scale, 0, Math.PI * 2); ctx.fill();
          ctx.globalAlpha = 1;
          ctx.beginPath(); ctx.arc(p3.x, p3.y, r, 0, Math.PI * 2); ctx.fill();
          ctx.fillStyle = "#f4f7ff";
          ctx.beginPath(); ctx.arc(p3.x, p3.y, Math.max(2, r * 0.45), 0, Math.PI * 2); ctx.fill();
        }
        ctx.restore();
      } else if (item.kind === "proj") {
        const pr = item.obj;
        const p3 = project3D(pr.x, pr.y, view3D ? 20 : 0);
        const r = (pr.radius || 7) * p3.scale;
        ctx.save();
        ctx.fillStyle = "rgba(176, 110, 255, 0.35)";
        ctx.beginPath(); ctx.arc(p3.x, p3.y, r + 5 * p3.scale, 0, Math.PI * 2); ctx.fill();
        ctx.fillStyle = "#ff4fa3";
        ctx.beginPath(); ctx.arc(p3.x, p3.y, r, 0, Math.PI * 2); ctx.fill();
        ctx.restore();
      } else if (item.kind === "enemy") {
        const e = item.obj;
        const r = e.radius || 20;
        const hover = view3D ? (e.is_boss ? 28 : 18) + Math.sin(nowSec * 4.5 + (e.id || 0)) * 5 : 0;
        const g3 = project3D(e.x, e.y, 0);
        const p3 = project3D(e.x, e.y, hover);
        const ringColor = e.is_boss ? "#ff465f" : e.kind === "orbiter" ? "#b06eff" : e.kind === "blade_dasher" ? "#ffd166" : "#ff465f";
        ctx.save();
        if (view3D) {
          ctx.fillStyle = "rgba(0,0,0,0.48)";
          ctx.beginPath();
          ctx.ellipse(g3.x, g3.y, r * 1.1 * g3.scale, r * 0.5 * g3.scale, 0, 0, Math.PI * 2);
          ctx.fill();
          ctx.strokeStyle = ringColor;
          ctx.lineWidth = (e.is_boss ? 3 : 2) * g3.scale;
          ctx.beginPath();
          ctx.ellipse(g3.x, g3.y, (r + 5) * g3.scale, (r + 5) * 0.45 * g3.scale, 0, 0, Math.PI * 2);
          ctx.stroke();
        } else {
          ctx.strokeStyle = ringColor;
          ctx.lineWidth = e.is_boss ? 3.5 : 2.5;
          ctx.beginPath(); ctx.arc(p3.x, p3.y, r + 4, 0, Math.PI * 2); ctx.stroke();
        }
        if (e.is_telegraphing) {
          ctx.strokeStyle = "#ffd166"; ctx.lineWidth = 3 * p3.scale; ctx.setLineDash([6, 4]);
          ctx.beginPath(); ctx.arc(p3.x, p3.y, (r + 10) * p3.scale, 0, Math.PI * 2); ctx.stroke();
          ctx.setLineDash([]);
        }
        if (e.is_boss) {
          ctx.strokeStyle = "#ffd166"; ctx.lineWidth = 3 * p3.scale; ctx.setLineDash([8, 5]);
          ctx.beginPath();
          ctx.ellipse(p3.x, p3.y, (r + 12) * p3.scale, (r + 12) * (view3D ? 0.55 : 1) * p3.scale, nowSec * 1.8, 0, Math.PI * 2);
          ctx.stroke();
          ctx.setLineDash([]);
        }
        if (sprites.drone && sprites.drone.complete && sprites.drone.naturalWidth > 0) {
          const size = (e.is_boss ? 76 : 50) * p3.scale;
          ctx.drawImage(sprites.drone, p3.x - size / 2, p3.y - size / 2, size, size);
        } else {
          ctx.fillStyle = e.is_boss ? "#2b0c24" : "#1a1030";
          ctx.beginPath(); ctx.arc(p3.x, p3.y, r * p3.scale, 0, Math.PI * 2); ctx.fill();
        }
        if ((e.max_hp || 1) > 1 && e.hp < e.max_hp && !e.is_boss) {
          const bw = 36 * p3.scale, bh = 4.5 * p3.scale;
          ctx.fillStyle = "rgba(7, 9, 22, 0.85)";
          ctx.fillRect(p3.x - bw / 2, p3.y - (r + 14) * p3.scale, bw, bh);
          ctx.fillStyle = "#ffd166";
          ctx.fillRect(p3.x - bw / 2, p3.y - (r + 14) * p3.scale, bw * Math.max(0, e.hp / e.max_hp), bh);
        }
        ctx.restore();
      } else if (item.kind === "player") {
        const p = item.obj;
        const col = Array.isArray(p.color) ? `rgb(${p.color.join(",")})` : (p.color || CFG.COLORS[p.slot % CFG.COLORS.length]);
        const alive = p.alive !== undefined ? p.alive : p.hp > 0;
        const g3 = project3D(p.x, p.y, 0);
        const bob = view3D ? 10 + Math.sin(nowSec * 5 + p.slot) * 3 : 0;
        const p3 = project3D(p.x, p.y, bob);
        if (!alive) {
          if ((snap.mode || "").includes("pvp") && p.respawn_timer > 0) {
            ctx.fillStyle = col;
            ctx.font = "700 12px Inter, sans-serif";
            ctx.textAlign = "center";
            ctx.fillText(`Respawn ${p.respawn_timer.toFixed(1)}s`, p3.x, p3.y);
          }
          continue;
        }

        const isSlashing = p.is_slashing || p.slash_timer > 0;
        const slashProg = p.slash_progress !== undefined
          ? p.slash_progress
          : (p.slash_timer > 0 ? 1 - p.slash_timer / CFG.SLASH_DURATION : 0);
        if (isSlashing) {
          drawSlashArc(p.x, p.y, p.slash_dx ?? 1, p.slash_dy ?? 0, slashProg, col);
        }

        const isInvuln = p.is_invulnerable || p.dash_timer > 0 || p.invuln_timer > 0;
        const blinkSkip = isInvuln && !(p.is_dashing || p.dash_timer > 0) && Math.floor(nowSec * 18) % 2 === 0;
        ctx.save();
        if (blinkSkip) ctx.globalAlpha = 0.45;

        if (view3D) {
          ctx.fillStyle = "rgba(0,0,0,0.48)";
          ctx.beginPath();
          ctx.ellipse(g3.x, g3.y, 22 * g3.scale, 10 * g3.scale, 0, 0, Math.PI * 2);
          ctx.fill();
          ctx.strokeStyle = col;
          ctx.lineWidth = 2.5 * g3.scale;
          ctx.beginPath();
          ctx.ellipse(g3.x, g3.y, 26 * g3.scale, 12 * g3.scale, 0, 0, Math.PI * 2);
          ctx.stroke();
        } else {
          ctx.strokeStyle = col;
          ctx.lineWidth = 3;
          ctx.beginPath();
          ctx.arc(p3.x, p3.y, (p.radius || CFG.PLAYER_RADIUS) + 5, 0, Math.PI * 2);
          ctx.stroke();
        }

        if ((p.overdrive_timer || 0) > 0) {
          ctx.save();
          ctx.strokeStyle = "#ffd166"; ctx.lineWidth = 2.5 * p3.scale; ctx.setLineDash([5, 4]);
          ctx.beginPath();
          ctx.ellipse(g3.x, g3.y, 32 * g3.scale, (view3D ? 15 : 32) * g3.scale, 0, 0, Math.PI * 2);
          ctx.stroke();
          ctx.restore();
        }

        const hasGun = p.has_gun !== undefined ? p.has_gun : (p.weapon_level || 0) >= 1;
        if (hasGun) {
          const tier = WEAPON_TIERS.find((w) => w.key === p.weapon_key) || WEAPON_TIERS[0];
          const muzzle = project3D(p.x + (p.fx ?? 1) * 32, p.y + (p.fy ?? 0) * 32, bob + 8);
          ctx.strokeStyle = tier.color;
          ctx.lineWidth = 4.5 * p3.scale;
          ctx.lineCap = "round";
          ctx.beginPath(); ctx.moveTo(p3.x, p3.y - 4 * p3.scale); ctx.lineTo(muzzle.x, muzzle.y); ctx.stroke();
        }

        if (sprites.hero && sprites.hero.complete && sprites.hero.naturalWidth > 0) {
          const sz = 54 * p3.scale;
          ctx.save();
          ctx.translate(p3.x, p3.y);
          if ((p.fx ?? 1) < 0) ctx.scale(-1, 1);
          ctx.drawImage(sprites.hero, -sz / 2, -sz / 2, sz, sz);
          ctx.restore();
        } else {
          ctx.fillStyle = "#111938";
          ctx.beginPath(); ctx.arc(p3.x, p3.y, (p.radius || CFG.PLAYER_RADIUS) * p3.scale, 0, Math.PI * 2); ctx.fill();
        }

        const isMe = isOnlineMode(config.mode) && p.player_id === config.playerId;
        const label = isMe ? `${p.name} (YOU)` : (p.name || p.player_id);
        ctx.font = "700 12px Inter, sans-serif";
        ctx.textAlign = "center";
        ctx.fillStyle = col;
        ctx.fillText(label, p3.x, p3.y - 36 * p3.scale);

        const maxHp = p.max_hp || CFG.PLAYER_MAX_HP;
        const pipW = 10 * p3.scale, gap = 3 * p3.scale;
        const totalW = maxHp * pipW + (maxHp - 1) * gap;
        const startX = p3.x - totalW / 2;
        for (let i = 0; i < maxHp; i++) {
          ctx.fillStyle = i < p.hp ? col : "rgba(255,255,255,0.16)";
          ctx.fillRect(startX + i * (pipW + gap), p3.y - 30 * p3.scale, pipW, 4 * p3.scale);
        }
        ctx.restore();
      }
    }

    // Popups
    ctx.font = "700 14px Inter, sans-serif";
    ctx.textAlign = "center";
    for (const pop of fx.popups) {
      const p3 = project3D(pop.x, pop.y, view3D ? 36 : 0);
      ctx.globalAlpha = Math.max(0, pop.life / pop.maxLife);
      ctx.fillStyle = pop.color;
      ctx.fillText(pop.text, p3.x, p3.y);
    }
    ctx.globalAlpha = 1.0;

    // Top Scoreboard HUD bar
    ctx.fillStyle = "rgba(7, 9, 22, 0.84)";
    ctx.fillRect(0, 0, CFG.WIDTH, 44);
    ctx.strokeStyle = "rgba(0, 240, 255, 0.3)";
    ctx.lineWidth = 1;
    ctx.beginPath(); ctx.moveTo(0, 44); ctx.lineTo(CFG.WIDTH, 44); ctx.stroke();

    ctx.textAlign = "left";
    ctx.font = "700 14px Inter, sans-serif";
    ctx.fillStyle = "#00f0ff";
    const isPvp = (snap.mode || "").includes("pvp");
    const totalKills = players.reduce((acc, pl) => acc + (pl.kills || 0), 0);
    const curWave = snap.wave || 1;
    const nextReq = !isPvp && curWave < CFG.LEVEL_KILL_THRESHOLDS.length ? CFG.LEVEL_KILL_THRESHOLDS[curWave] : null;
    const headerLeft = isPvp
      ? `PVP DUEL • FIRST TO ${snap.pvp_kill_limit || 3} KILLS • ${(snap.elapsed || 0).toFixed(1)}s`
      : nextReq !== null
        ? `LVL ${curWave} • KILLS ${totalKills}/${nextReq} TO UPGRADE • ${(snap.elapsed || 0).toFixed(1)}s`
        : `LVL ${curWave} MAX • KILLS ${totalKills} • ${(snap.elapsed || 0).toFixed(1)}s`;
    ctx.fillText(headerLeft, 16, 27);

    let px = CFG.WIDTH - 16;
    ctx.textAlign = "right";
    for (let i = players.length - 1; i >= 0; i--) {
      const p = players[i];
      const col = cssColor(p.color, CFG.COLORS[p.slot % CFG.COLORS.length]);
      const statText = isPvp
        ? `${p.name}: ${p.kills}K (${p.score}pt)`
        : `${p.name}: ${p.score}pt x${p.combo}`;
      ctx.fillStyle = col;
      ctx.fillText(statText, px, 27);
      px -= ctx.measureText(statText).width + 20;
    }

    if (bannerTimer > 0 && bannerText) {
      ctx.save();
      ctx.globalAlpha = Math.min(1, bannerTimer * 1.4);
      ctx.font = "800 18px Inter, sans-serif";
      const bw = Math.min(CFG.WIDTH - 80, ctx.measureText(bannerText).width + 44);
      const bx = (CFG.WIDTH - bw) / 2, by = 92;
      ctx.fillStyle = "rgba(7, 9, 22, 0.88)";
      ctx.fillRect(bx, by, bw, 36);
      ctx.strokeStyle = bannerColor;
      ctx.lineWidth = 2;
      ctx.strokeRect(bx, by, bw, 36);
      ctx.fillStyle = bannerColor;
      ctx.textAlign = "center";
      ctx.fillText(bannerText, CFG.WIDTH / 2, by + 24);
      ctx.restore();
    }

    const activeBoss = (snap.enemies || []).find((e) => e.is_boss);
    if (activeBoss) {
      const barW = 380, barH = 14;
      const bx = (CFG.WIDTH - barW) / 2, by = 56;
      const ratio = Math.max(0, Math.min(1, (activeBoss.hp || 0) / Math.max(1, activeBoss.max_hp || 10)));
      ctx.fillStyle = "rgba(7, 9, 22, 0.85)";
      ctx.fillRect(bx - 4, by - 16, barW + 8, barH + 22);
      ctx.strokeStyle = "rgba(255, 70, 95, 0.7)";
      ctx.lineWidth = 1.5;
      ctx.strokeRect(bx - 4, by - 16, barW + 8, barH + 22);
      ctx.fillStyle = "#ff465f";
      ctx.font = "800 11px Inter, sans-serif";
      ctx.textAlign = "center";
      ctx.fillText(`ONI SHOGUN BOSS • ${activeBoss.hp}/${activeBoss.max_hp} HP`, CFG.WIDTH / 2, by - 4);
      ctx.fillStyle = "rgba(255, 70, 95, 0.22)";
      ctx.fillRect(bx, by, barW, barH);
      ctx.fillStyle = ratio > 0.35 ? "#ff465f" : "#ffd166";
      ctx.fillRect(bx, by, barW * ratio, barH);
    }

    const hudPlayer = isOnlineMode(config.mode)
      ? (players.find((p) => p.player_id === config.playerId) || players[0])
      : players[0];
    if (hudPlayer) {
      const hasGun = hudPlayer.has_gun !== undefined ? hudPlayer.has_gun : (hudPlayer.weapon_level || 0) >= 1;
      const tier = hasGun ? (WEAPON_TIERS.find((w) => w.key === hudPlayer.weapon_key) || WEAPON_TIERS[0]) : null;
      const badgeColor = tier ? tier.color : "#00f0ff";
      const badgeLabel = hasGun
        ? `GUN LV.${hudPlayer.weapon_level || tier.level} ${(hudPlayer.weapon_name || tier.name).toUpperCase()}`
        : `SWORD ONLY • KILL ${Math.max(0, 3 - totalKills)} MORE TO UNLOCK GUN`;
      ctx.save();
      ctx.font = "700 12px Inter, sans-serif";
      const pillW = ctx.measureText(badgeLabel).width + 24;
      ctx.fillStyle = "rgba(7, 9, 22, 0.84)";
      ctx.fillRect(14, CFG.HEIGHT - 36, pillW, 24);
      ctx.strokeStyle = badgeColor;
      ctx.lineWidth = 1.5;
      ctx.strokeRect(14, CFG.HEIGHT - 36, pillW, 24);
      ctx.fillStyle = badgeColor;
      ctx.textAlign = "left";
      ctx.fillText(badgeLabel, 26, CFG.HEIGHT - 20);
      if ((hudPlayer.overdrive_timer || 0) > 0) {
        const odText = `OVERDRIVE ${hudPlayer.overdrive_timer.toFixed(1)}s`;
        const odW = ctx.measureText(odText).width + 18;
        ctx.fillStyle = "rgba(255, 209, 102, 0.2)";
        ctx.fillRect(22 + pillW, CFG.HEIGHT - 36, odW, 24);
        ctx.strokeStyle = "#ffd166";
        ctx.strokeRect(22 + pillW, CFG.HEIGHT - 36, odW, 24);
        ctx.fillStyle = "#ffd166";
        ctx.fillText(odText, 31 + pillW, CFG.HEIGHT - 20);
      }
      if (players.length > 1 && !isOnlineMode(config.mode)) {
        const p2 = players[1];
        const p2HasGun = p2.has_gun !== undefined ? p2.has_gun : (p2.weapon_level || 0) >= 1;
        const t2 = p2HasGun ? (WEAPON_TIERS.find((w) => w.key === p2.weapon_key) || WEAPON_TIERS[0]) : null;
        const p2Col = t2 ? t2.color : "#ff4fa3";
        const p2Text = p2HasGun ? `P2: GUN LV.${p2.weapon_level} ${(p2.weapon_name || t2.name).toUpperCase()}` : "P2: SWORD ONLY";
        const p2W = ctx.measureText(p2Text).width + 22;
        ctx.fillStyle = "rgba(7, 9, 22, 0.84)";
        ctx.fillRect(CFG.WIDTH - p2W - 14, CFG.HEIGHT - 36, p2W, 24);
        ctx.strokeStyle = p2Col;
        ctx.strokeRect(CFG.WIDTH - p2W - 14, CFG.HEIGHT - 36, p2W, 24);
        ctx.fillStyle = p2Col;
        ctx.textAlign = "right";
        ctx.fillText(p2Text, CFG.WIDTH - 25, CFG.HEIGHT - 20);
      }
      ctx.restore();
    }

    // Pause / Game Over overlays
    if (snap.state === "PAUSED") {
      ctx.fillStyle = "rgba(7, 9, 22, 0.68)";
      ctx.fillRect(0, 0, CFG.WIDTH, CFG.HEIGHT);
      ctx.textAlign = "center";
      ctx.fillStyle = "#00f0ff";
      ctx.font = "800 42px Inter, sans-serif";
      ctx.fillText("PAUSED", CFG.WIDTH / 2, CFG.HEIGHT / 2 - 12);
      ctx.fillStyle = "#f4f7ff";
      ctx.font = "500 16px Inter, sans-serif";
      ctx.fillText("Press P to resume", CFG.WIDTH / 2, CFG.HEIGHT / 2 + 24);
    } else if (snap.state === "GAME_OVER") {
      ctx.fillStyle = "rgba(7, 9, 22, 0.76)";
      ctx.fillRect(0, 0, CFG.WIDTH, CFG.HEIGHT);
      ctx.textAlign = "center";
      ctx.fillStyle = "#ff4fa3";
      ctx.font = "800 44px Inter, sans-serif";
      let title = "GAME OVER";
      if (snap.winner) {
        const winP = players.find((p) => p.player_id === snap.winner);
        title = `${winP ? winP.name : snap.winner} WINS!`;
        ctx.fillStyle = "#ffd166";
      }
      ctx.fillText(title, CFG.WIDTH / 2, CFG.HEIGHT / 2 - 22);
      const totalScore = players.reduce((s, p) => s + (p.score || 0), 0);
      ctx.fillStyle = "#f4f7ff";
      ctx.font = "600 18px Inter, sans-serif";
      ctx.fillText(`Wave ${snap.wave || 1} • Total Score ${totalScore}`, CFG.WIDTH / 2, CFG.HEIGHT / 2 + 16);
      ctx.fillStyle = "#00f0ff";
      ctx.font = "600 15px Inter, sans-serif";
      ctx.fillText("Press R or click Restart to play again", CFG.WIDTH / 2, CFG.HEIGHT / 2 + 48);
      ctx.fillStyle = "rgba(244, 247, 255, 0.72)";
      ctx.font = "600 13px Inter, sans-serif";
      ctx.fillText(`Created by ${config.creatorName || "Thiyagu"}`, CFG.WIDTH / 2, CFG.HEIGHT / 2 + 80);
    }

    ctx.restore();
  }

  function loop(now) {
    if (destroyed) return;
    const dt = Math.min(0.05, Math.max(0.001, (now - lastTime) / 1000));
    lastTime = now;
    updateFx(dt);

    if (isOnlineMode(config.mode)) {
      sendOnlineInput(now);
      if (onlineSnap) {
        renderSnapshot(onlineSnap, now / 1000);
      } else {
        renderSnapshot(
          {
            mode: config.mode,
            state: "PLAYING",
            wave: 1,
            elapsed: 0,
            players: [],
            enemies: [],
            projectiles: [],
            orbs: [],
          },
          now / 1000
        );
        ctx.fillStyle = "#00f0ff";
        ctx.font = "700 20px Inter, sans-serif";
        ctx.textAlign = "center";
        ctx.fillText(`Connecting to Room "${config.roomId}"...`, CFG.WIDTH / 2, CFG.HEIGHT / 2);
      }
    } else {
      stepLocalGame(dt);
      if (local) renderSnapshot(local, now / 1000);
    }

    rafId = requestAnimationFrame(loop);
  }

  function triggerRestart() {
    if (isOnlineMode(config.mode)) {
      if (ws && ws.readyState === WebSocket.OPEN) {
        ws.send(JSON.stringify({ type: "reset", mode: config.mode }));
      }
    } else {
      initLocalGame();
    }
    canvas.focus();
  }

  function triggerPause() {
    if (isOnlineMode(config.mode)) {
      if (ws && ws.readyState === WebSocket.OPEN) {
        ws.send(JSON.stringify({ type: "pause" }));
      }
    } else if (local) {
      if (local.state === "PLAYING") local.state = "PAUSED";
      else if (local.state === "PAUSED") local.state = "PLAYING";
    }
    canvas.focus();
  }

  function onKeyDown(e) {
    const active = root.activeElement === canvas || document.activeElement === canvas || keys.size > 0;
    const gameCodes = [
      "KeyW", "KeyA", "KeyS", "KeyD", "KeyF", "KeyG", "KeyJ", "KeyM", "KeyQ",
      "ArrowUp", "ArrowDown", "ArrowLeft", "ArrowRight",
      "Space", "ShiftLeft", "ShiftRight", "Enter", "Slash", "Period", "Comma",
    ];
    if (active && gameCodes.includes(e.code)) {
      e.preventDefault();
    }
    if (e.repeat) return;
    keys.add(e.code);
    if (e.code === "KeyQ") cycleQueues.p1 = true;
    if (e.code === "Comma" && (config.mode === "local_coop" || config.mode === "local_pvp")) cycleQueues.p2 = true;
    if (active || e.code === "KeyP" || e.code === "KeyR") {
      if (e.code === "KeyP" && active) triggerPause();
      if (e.code === "KeyR" && active) triggerRestart();
    }
  }

  function onKeyUp(e) {
    keys.delete(e.code);
  }

  function updateMousePos(e) {
    const rect = canvas.getBoundingClientRect();
    if (!rect.width || !rect.height) return;
    const sx = ((e.clientX - rect.left) / rect.width) * CFG.WIDTH;
    const sy = ((e.clientY - rect.top) / rect.height) * CFG.HEIGHT;
    const worldPt = unprojectMouse3D(sx, sy);
    mouse.x = worldPt.x;
    mouse.y = worldPt.y;
  }

  function onMouseDown(e) {
    if (e.button === 2 || e.button === 1) e.preventDefault();
    canvas.focus();
    updateMousePos(e);
    if (e.button === 0) mouse.left = true;
    if (e.button === 2) mouse.right = true;
  }

  function onMouseUp(e) {
    if (e.button === 0) mouse.left = false;
    if (e.button === 2) mouse.right = false;
  }

  function onAuxClick(e) {
    if (e.button === 2) e.preventDefault();
  }

  function onWindowBlur() {
    mouse.left = false;
    mouse.right = false;
    keys.clear();
  }

  function onContextMenu(e) {
    e.preventDefault();
  }

  window.addEventListener("keydown", onKeyDown);
  window.addEventListener("keyup", onKeyUp);
  window.addEventListener("blur", onWindowBlur);
  canvas.addEventListener("mousemove", updateMousePos);
  canvas.addEventListener("mousedown", onMouseDown);
  canvas.addEventListener("auxclick", onAuxClick);
  window.addEventListener("mouseup", onMouseUp);
  canvas.addEventListener("contextmenu", onContextMenu);

  btnCam.onclick = () => {
    view3D = !view3D;
    btnCam.textContent = view3D ? "3D View: ON" : "3D View: OFF";
    btnCam.className = view3D ? "nr-btn nr-btn-primary" : "nr-btn";
    canvas.focus();
  };
  btnSound.onclick = () => {
    synth.setEnabled(!synth.isEnabled());
    btnSound.textContent = synth.isEnabled() ? "SFX: ON" : "SFX: OFF";
    canvas.focus();
  };
  btnPause.onclick = triggerPause;
  btnRestart.onclick = triggerRestart;

  function refreshHints() {
    const labels = {
      solo: "SOLO",
      local_coop: "2P LOCAL CO-OP",
      local_pvp: "2P LOCAL PVP",
      online_coop: "ONLINE CO-OP",
      online_pvp: "ONLINE PVP",
    };
    modeBadge.textContent = labels[config.mode] || config.mode.toUpperCase();

    if (config.mode === "solo") {
      setNetBadge("LOCAL 60FPS", "muted");
      hintEl.textContent = "Click arena to focus • Move: ↑↓←→ Arrow Keys / WASD • Katana Slash: Right Click / F / J • Fire Bolt: Left Click / G (Lv.1 slashes) • Switch Gun: Q • Dash: Space / Shift • P: Pause • R: Restart";
    } else if (config.mode === "local_coop" || config.mode === "local_pvp") {
      setNetBadge("2-PLAYER LOCAL 60FPS", "muted");
      hintEl.textContent = "P1: WASD + Right Click / F (Katana Slash) + Left Click / G (Fire Bolt, Lv.1 slashes) + Q (Switch) + Space / LShift (Dash)  |  P2: ↑↓←→ Arrows + Enter / M (Katana Slash) + / or . (Fire Bolt) + , (Switch) + RShift (Dash)";
    } else {
      hintEl.textContent = `Room "${config.roomId}" • Move: ↑↓←→ Arrow Keys / WASD • Katana Slash: Right Click / F / J • Fire Bolt: Left Click / G (Lv.1 slashes) • Switch Gun: Q • Dash: Space / Shift • P: Pause • R: Reset`;
    }
  }

  function updateConfig(nextData, nextTriggerFn) {
    if (typeof nextTriggerFn === "function") triggerFn = nextTriggerFn;
    if (!nextData) return;
    if (nextData.bgSrc && nextData.bgSrc !== sprites.bgSrc) {
      sprites.bgSrc = nextData.bgSrc;
      sprites.bg = loadImage(nextData.bgSrc);
    }
    if (nextData.heroSrc && nextData.heroSrc !== sprites.heroSrc) {
      sprites.heroSrc = nextData.heroSrc;
      sprites.hero = loadImage(nextData.heroSrc);
    }
    if (nextData.droneSrc && nextData.droneSrc !== sprites.droneSrc) {
      sprites.droneSrc = nextData.droneSrc;
      sprites.drone = loadImage(nextData.droneSrc);
    }

    const nextMode = nextData.mode || "solo";
    const nextRoom = nextData.room_id || "dojo-1";
    const nextPlayerId = nextData.player_id || "p1";
    const nextPlayerName = nextData.player_name || "Ronin 1";
    const nextCreatorName = nextData.creator_name || "Thiyagu";
    const nextReset = nextData.reset_nonce || 0;

    const changedMode = nextMode !== config.mode;
    const changedRoom = nextRoom !== config.roomId || nextPlayerId !== config.playerId || nextPlayerName !== config.playerName;
    const changedReset = nextReset !== config.resetNonce;

    config = {
      mode: nextMode,
      roomId: nextRoom,
      playerId: nextPlayerId,
      playerName: nextPlayerName,
      creatorName: nextCreatorName,
      resetNonce: nextReset,
    };
    if (creatorEl) {
      creatorEl.textContent = `Created by ${config.creatorName}`;
    }

    refreshHints();

    if (isOnlineMode(config.mode)) {
      local = null;
      if (changedMode || changedRoom || !ws) {
        onlineSnap = null;
        connectWs();
      } else if (changedReset && ws && ws.readyState === WebSocket.OPEN) {
        ws.send(JSON.stringify({ type: "reset", mode: config.mode }));
      }
    } else {
      closeWs();
      if (!local || changedMode || changedReset || (config.mode === "solo" && changedRoom)) {
        initLocalGame();
      }
    }
  }

  refreshHints();
  rafId = requestAnimationFrame(loop);

  function destroy() {
    destroyed = true;
    if (rafId) cancelAnimationFrame(rafId);
    closeWs();
    window.removeEventListener("keydown", onKeyDown);
    window.removeEventListener("keyup", onKeyUp);
    window.removeEventListener("blur", onWindowBlur);
    canvas.removeEventListener("mousemove", updateMousePos);
    canvas.removeEventListener("mousedown", onMouseDown);
    canvas.removeEventListener("auxclick", onAuxClick);
    window.removeEventListener("mouseup", onMouseUp);
    canvas.removeEventListener("contextmenu", onContextMenu);
  }

  return { updateConfig, destroy };
}

export default function (component) {
  const { data, parentElement, setTriggerValue } = component;
  let ctrl = CONTROLLERS.get(parentElement);
  if (!ctrl) {
    ctrl = makeController(parentElement);
    CONTROLLERS.set(parentElement, ctrl);
  }
  ctrl.updateConfig(data, setTriggerValue);
  return () => {
    const existing = CONTROLLERS.get(parentElement);
    if (existing) {
      existing.destroy();
      CONTROLLERS.delete(parentElement);
    }
  };
}
"""


@functools.lru_cache(maxsize=1)
def load_sprite_data_uris() -> dict[str, str]:
    """Load PNG assets as base64 data URIs with empty-string fallback if missing."""
    files = {
        "bgSrc": ASSETS_DIR / "bg_cyber_dojo.png",
        "heroSrc": ASSETS_DIR / "hero_ronin.png",
        "droneSrc": ASSETS_DIR / "drone_enemy.png",
    }
    encoded: dict[str, str] = {}
    for key, path in files.items():
        if path.is_file():
            raw = base64.b64encode(path.read_bytes()).decode("ascii")
            encoded[key] = f"data:image/png;base64,{raw}"
        else:
            encoded[key] = ""
    return encoded


_COMPONENT_CACHE: WeakKeyDictionary[Any, Any] = WeakKeyDictionary()


def _get_arena_component() -> Any:
    """Return the CCv2 component callable registered on the active component manager."""
    manager = get_bidi_component_manager()
    if manager is not None and manager in _COMPONENT_CACHE:
        return _COMPONENT_CACHE[manager]
    comp = st.components.v2.component(
        "neon_ronin_arena",
        html=ARENA_HTML,
        css=ARENA_CSS,
        js=ARENA_JS,
    )
    if manager is not None:
        _COMPONENT_CACHE[manager] = comp
    return comp


def render_arena(
    *,
    mode: str,
    room_id: str = "dojo-1",
    player_id: str = "p1",
    player_name: str = "Ronin 1",
    reset_nonce: int = 0,
    creator_name: str = "Thiyagu",
    key: str = "neon_ronin_arena_view",
    on_match_end_change: Any = None,
) -> Any:
    """Mount the CCv2 60 FPS HTML5 Canvas arena for Local or Online play."""
    sprites = load_sprite_data_uris()
    payload = {
        "mode": mode,
        "room_id": room_id,
        "player_id": player_id,
        "player_name": player_name,
        "reset_nonce": reset_nonce,
        "creator_name": creator_name,
        **sprites,
    }
    component = _get_arena_component()
    return component(
        data=payload,
        key=key,
        width="stretch",
        on_match_end_change=on_match_end_change or (lambda: None),
    )
