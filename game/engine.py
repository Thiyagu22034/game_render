"""Headless multiplayer-ready simulation engine and AutoPilot AI for Neon Ronin."""

from __future__ import annotations

import math
import random
from pygame.math import Vector2

from game import config
from game.entities import (
    Enemy,
    EnergyOrb,
    Player,
    PlayerBullet,
    PlayerInput,
    PowerUp,
    Projectile,
)


STATE_TITLE = "TITLE"
STATE_PLAYING = "PLAYING"
STATE_PAUSED = "PAUSED"
STATE_GAME_OVER = "GAME_OVER"

MODES = {"solo", "local_coop", "local_pvp", "online_coop", "online_pvp"}


class GameEngine:
    """Pure simulation state machine supporting Solo, 2P Local, and Multi-User Server modes."""

    def __init__(
        self,
        mode: str = "solo",
        seed: int | None = None,
        pvp_kill_limit: int = config.PVP_KILL_LIMIT,
    ) -> None:
        if mode not in MODES:
            raise ValueError(f"Unsupported mode: {mode!r}. Expected one of {sorted(MODES)}")
        self.mode = mode
        self.rng = random.Random(seed)
        self.pvp_kill_limit = max(1, int(pvp_kill_limit))
        self.state = STATE_TITLE
        self.players: dict[str, Player] = {}
        self.enemies: list[Enemy] = []
        self.projectiles: list[Projectile] = []
        self.bullets: list[PlayerBullet] = []
        self.powerups: list[PowerUp] = []
        self.orbs: list[EnergyOrb] = []
        self.high_score = 0
        self.elapsed = 0.0
        self.wave = 1
        self.winner: str | None = None
        self.last_orb_points: list[int] = []
        self.last_kills: list[tuple[Vector2, int]] = []
        self.last_events: list[dict] = []
        self._spawn_timer = 0.6
        self._next_entity_id = 1
        self._boss_spawned_waves: set[int] = set()

        self._init_default_roster()

    @property
    def is_pvp(self) -> bool:
        return self.mode in {"local_pvp", "online_pvp"}

    @property
    def is_coop(self) -> bool:
        return self.mode in {"solo", "local_coop", "online_coop"}

    @property
    def player(self) -> Player:
        """Return first player (creating 'p1' if empty) for 1P convenience."""
        if not self.players:
            return self.add_player("p1", "Ronin 1")
        return next(iter(self.players.values()))

    @property
    def score(self) -> int:
        if not self.players:
            return 0
        if self.is_pvp:
            return max(p.score for p in self.players.values())
        return sum(p.score for p in self.players.values())

    @property
    def kills(self) -> int:
        if not self.players:
            return 0
        return sum(p.kills for p in self.players.values())

    @property
    def combo(self) -> int:
        if not self.players:
            return 1
        return next(iter(self.players.values())).combo

    @property
    def combo_timer(self) -> float:
        if not self.players:
            return 0.0
        return next(iter(self.players.values())).combo_timer

    def _alloc_id(self) -> int:
        eid = self._next_entity_id
        self._next_entity_id += 1
        return eid

    def _spawn_pose_for_slot(self, slot: int) -> tuple[Vector2, Vector2]:
        if self.mode == "solo" and slot == 0:
            return Vector2(config.WIDTH / 2, config.HEIGHT / 2), Vector2(1, 0)
        presets = [
            (Vector2(config.WIDTH * 0.28, config.HEIGHT * 0.5), Vector2(1, 0)),
            (Vector2(config.WIDTH * 0.72, config.HEIGHT * 0.5), Vector2(-1, 0)),
            (Vector2(config.WIDTH * 0.5, config.HEIGHT * 0.28), Vector2(0, 1)),
            (Vector2(config.WIDTH * 0.5, config.HEIGHT * 0.72), Vector2(0, -1)),
        ]
        if slot < len(presets):
            pos, facing = presets[slot]
            return Vector2(pos), Vector2(facing)
        angle = (slot / 6.0) * math.tau
        center = Vector2(config.WIDTH / 2, config.HEIGHT / 2)
        offset = Vector2(math.cos(angle), math.sin(angle)) * 180.0
        facing = (-offset).normalize() if offset.length_squared() > 0 else Vector2(1, 0)
        return center + offset, facing

    def _init_default_roster(self) -> None:
        if self.mode == "solo":
            self.add_player("p1", "Ronin 1")
        elif self.mode in {"local_coop", "local_pvp"}:
            self.add_player("p1", "Ronin 1")
            self.add_player("p2", "Ronin 2")

    def add_player(self, player_id: str, name: str | None = None) -> Player:
        """Register or update a player in the simulation."""
        if player_id in self.players:
            existing = self.players[player_id]
            if name:
                existing.name = name
            return existing
        used_slots = {p.slot for p in self.players.values()}
        slot = 0
        while slot in used_slots:
            slot += 1
        pos, facing = self._spawn_pose_for_slot(slot)
        start_gun_lvl = 1 if self.is_pvp else 0
        start_gun_key = "pulse_pistol" if self.is_pvp else "katana_only"
        player = Player(
            player_id=player_id,
            name=name or f"Ronin {slot + 1}",
            slot=slot,
            pos=pos,
            facing=facing,
            slash_dir=Vector2(facing),
            weapon_level=start_gun_lvl,
            weapon_key=start_gun_key,
            _unlocked_weapon_level=start_gun_lvl,
        )
        self.players[player_id] = player
        return player

    def remove_player(self, player_id: str) -> None:
        """Remove a player from the simulation."""
        self.players.pop(player_id, None)

    def _reset_player(self, player: Player) -> None:
        pos, facing = self._spawn_pose_for_slot(player.slot)
        player.pos = pos
        player.vel = Vector2()
        player.facing = facing
        player.hp = config.PLAYER_MAX_HP
        player.score = 0
        player.kills = 0
        player.combo = 1
        player.combo_timer = 0.0
        player.dash_timer = 0.0
        player.dash_cooldown = 0.0
        player.invuln_timer = 0.0
        player.slash_timer = 0.0
        player.slash_cooldown = 0.0
        player.slash_dir = Vector2(facing)
        player.respawn_timer = 0.0
        start_gun_lvl = 1 if self.is_pvp else 0
        start_gun_key = "pulse_pistol" if self.is_pvp else "katana_only"
        player.weapon_level = start_gun_lvl
        player.weapon_key = start_gun_key
        player.weapon_cooldown = 0.0
        player.overdrive_timer = 0.0
        player._unlocked_weapon_level = start_gun_lvl
        player._manual_weapon = False
        player._slash_hit_targets.clear()

    def start_new_run(self, mode: str | None = None) -> None:
        """Reset entities and players and start an active run."""
        if mode is not None:
            if mode not in MODES:
                raise ValueError(f"Unsupported mode: {mode!r}. Expected one of {sorted(MODES)}")
            self.mode = mode

        if self.mode == "solo":
            p1_name = self.players["p1"].name if "p1" in self.players else "Ronin 1"
            self.players = {}
            self.add_player("p1", p1_name)
        elif self.mode in {"local_coop", "local_pvp"}:
            p1_name = self.players["p1"].name if "p1" in self.players else "Ronin 1"
            p2_name = self.players["p2"].name if "p2" in self.players else "Ronin 2"
            self.players = {}
            self.add_player("p1", p1_name)
            self.add_player("p2", p2_name)
        else:
            for player in self.players.values():
                self._reset_player(player)

        self.state = STATE_PLAYING
        self.enemies.clear()
        self.projectiles.clear()
        self.bullets.clear()
        self.powerups.clear()
        self.orbs.clear()
        self.elapsed = 0.0
        self.wave = 1
        self.winner = None
        self.last_orb_points.clear()
        self.last_kills.clear()
        self.last_events.clear()
        self._spawn_timer = 0.35
        self._boss_spawned_waves.clear()

        self._spawn_orb()
        self._spawn_orb()
        if not self.is_pvp:
            self._spawn_enemy()

    def toggle_pause(self) -> None:
        if self.state == STATE_PLAYING:
            self.state = STATE_PAUSED
        elif self.state == STATE_PAUSED:
            self.state = STATE_PLAYING

    def update(
        self,
        dt: float,
        move_x: float,
        move_y: float,
        dash_pressed: bool,
        attack_pressed: bool = False,
        aim_dir: tuple[float, float] | None = None,
        shoot_pressed: bool = False,
        cycle_weapon: bool = False,
    ) -> list[str]:
        """Single-player convenience update delegating to update_multiplayer."""
        p = self.player
        inp = PlayerInput(
            move_x=move_x,
            move_y=move_y,
            dash=dash_pressed,
            attack=attack_pressed,
            aim_x=aim_dir[0] if aim_dir is not None else None,
            aim_y=aim_dir[1] if aim_dir is not None else None,
            shoot=shoot_pressed,
            cycle_weapon=cycle_weapon,
        )
        events = self.update_multiplayer(dt, {p.player_id: inp})
        return [ev["type"] for ev in events]

    def update_multiplayer(self, dt: float, inputs: dict[str, PlayerInput]) -> list[dict]:
        """Advance all players, AI, slashes, bullets, projectiles, and collisions by dt seconds."""
        self.last_orb_points.clear()
        self.last_kills.clear()
        self.last_events.clear()
        if self.state != STATE_PLAYING or dt <= 0.0:
            return []

        events: list[dict] = []
        self.elapsed += dt

        # Wave / Level escalation (sword kills accelerate leveling, time advances waves too)
        kill_level = 1
        if not self.is_pvp:
            total_kills = self.kills
            for idx, req in enumerate(config.LEVEL_KILL_THRESHOLDS, start=1):
                if total_kills >= req:
                    kill_level = idx
        time_wave = 1 + int(self.elapsed // config.WAVE_INTERVAL)
        target_wave = max(self.wave, kill_level, time_wave)
        if target_wave > self.wave:
            self.wave = target_wave
            events.append({"type": "wave_up", "wave": self.wave})

        for player in self.players.values():
            inp = inputs.get(player.player_id, PlayerInput())
            self._update_player(player, dt, inp, events)

        self._update_spawning(dt, events)
        if not self.is_pvp:
            self._update_enemies(dt)
            self._update_projectiles(dt)
        self._update_bullets(dt)
        self._update_powerups(dt)

        self._resolve_sword_slashes(events)
        self._resolve_bullets(events)
        self._handle_collisions(events)

        self.last_events = events
        return events

    def _pvp_respawn_pos(self, player: Player) -> Vector2:
        candidates = [
            Vector2(config.WIDTH * 0.22, config.HEIGHT * 0.25),
            Vector2(config.WIDTH * 0.78, config.HEIGHT * 0.75),
            Vector2(config.WIDTH * 0.78, config.HEIGHT * 0.25),
            Vector2(config.WIDTH * 0.22, config.HEIGHT * 0.75),
        ]
        others = [p.pos for p in self.players.values() if p.player_id != player.player_id and p.alive]
        if not others:
            pos, _ = self._spawn_pose_for_slot(player.slot)
            return pos
        return max(
            candidates,
            key=lambda c: min(c.distance_squared_to(op) for op in others),
        )

    def _update_player(
        self,
        p: Player,
        dt: float,
        inp: PlayerInput,
        events: list[dict],
    ) -> None:
        if not p.alive:
            if self.is_pvp and p.respawn_timer > 0.0:
                p.respawn_timer = max(0.0, p.respawn_timer - dt)
                if p.respawn_timer == 0.0:
                    p.hp = config.PLAYER_MAX_HP
                    p.invuln_timer = config.HIT_INVULN_DURATION
                    p.vel = Vector2()
                    p.pos = self._pvp_respawn_pos(p)
                    events.append(
                        {
                            "type": "respawn",
                            "player_id": p.player_id,
                            "x": round(p.pos.x, 2),
                            "y": round(p.pos.y, 2),
                        }
                    )
            return

        if p.combo > 1:
            p.combo_timer -= dt
            if p.combo_timer <= 0.0:
                p.combo = 1
                p.combo_timer = 0.0

        p.dash_cooldown = max(0.0, p.dash_cooldown - dt)
        p.slash_cooldown = max(0.0, p.slash_cooldown - dt)
        p.weapon_cooldown = max(0.0, p.weapon_cooldown - dt)
        p.overdrive_timer = max(0.0, p.overdrive_timer - dt)
        p.invuln_timer = max(0.0, p.invuln_timer - dt)
        p.slash_timer = max(0.0, p.slash_timer - dt)

        # Level-based cyber gun unlocking (Level 1 Solo/Co-op = Sword Only; Level 2+ unlocks Cyber Guns!)
        max_unlocked = (
            min(len(config.WEAPON_TIERS), max(1, self.wave))
            if self.is_pvp
            else min(len(config.WEAPON_TIERS), max(0, self.wave - 1))
        )
        if max_unlocked > p._unlocked_weapon_level:
            p._unlocked_weapon_level = max_unlocked
            if not p._manual_weapon or not p.has_gun:
                p.weapon_level = max_unlocked
                p.weapon_key = config.WEAPON_BY_LEVEL[max_unlocked]["key"]
            events.append(
                {
                    "type": "level_up",
                    "player_id": p.player_id,
                    "weapon_level": p.weapon_level,
                    "weapon_key": p.weapon_key,
                    "unlocked_level": max_unlocked,
                    "gun_unlocked": max_unlocked == 1,
                    "x": round(p.pos.x, 2),
                    "y": round(p.pos.y, 2),
                }
            )

        if inp.cycle_weapon and max_unlocked > 1:
            p.weapon_level = (p.weapon_level % max_unlocked) + 1
            tier = config.WEAPON_BY_LEVEL[p.weapon_level]
            p.weapon_key = tier["key"]
            p._manual_weapon = True
            events.append(
                {
                    "type": "weapon_switch",
                    "player_id": p.player_id,
                    "weapon_level": p.weapon_level,
                    "weapon_key": p.weapon_key,
                    "weapon_name": tier["name"],
                }
            )

        move_vec = Vector2(inp.move_x, inp.move_y)
        if move_vec.length_squared() > 0:
            move_vec = move_vec.normalize()
            p.facing = Vector2(move_vec)

        if inp.aim_x is not None and inp.aim_y is not None:
            aim_vec = Vector2(inp.aim_x, inp.aim_y)
            resolved_aim = aim_vec.normalize() if aim_vec.length_squared() > 1e-6 else Vector2(p.facing)
        else:
            resolved_aim = Vector2(p.facing)

        # In Level 1 (before Gun unlocks), firing falls back to a Katana Sword Slash!
        wants_sword = inp.attack or (inp.shoot and not p.has_gun)
        if wants_sword and p.slash_cooldown <= 0.0 and not p.is_slashing:
            slash_vec = Vector2(resolved_aim)
            p.slash_dir = slash_vec
            p.facing = Vector2(slash_vec)
            p.slash_timer = config.SLASH_DURATION
            p.slash_cooldown = config.SLASH_COOLDOWN
            p._slash_hit_targets.clear()
            events.append(
                {
                    "type": "slash",
                    "player_id": p.player_id,
                    "x": round(p.pos.x, 2),
                    "y": round(p.pos.y, 2),
                    "dx": round(slash_vec.x, 3),
                    "dy": round(slash_vec.y, 3),
                }
            )

        if inp.shoot and p.has_gun and p.weapon_cooldown <= 0.0:
            self._fire_player_weapon(p, Vector2(resolved_aim), events)

        if inp.dash and p.dash_cooldown <= 0.0 and not p.is_dashing:
            dash_dir = move_vec if move_vec.length_squared() > 0 else p.facing
            p.vel = dash_dir * config.DASH_SPEED
            p.dash_timer = config.DASH_DURATION
            p.dash_cooldown = config.DASH_COOLDOWN
            events.append(
                {
                    "type": "dash",
                    "player_id": p.player_id,
                    "x": round(p.pos.x, 2),
                    "y": round(p.pos.y, 2),
                }
            )

        if p.is_dashing:
            p.dash_timer = max(0.0, p.dash_timer - dt)
        else:
            p.vel += move_vec * config.PLAYER_ACCEL * dt
            p.vel -= p.vel * min(1.0, config.PLAYER_FRICTION * dt)
            if p.vel.length() > config.PLAYER_MAX_SPEED:
                p.vel.scale_to_length(config.PLAYER_MAX_SPEED)

        p.pos += p.vel * dt
        margin = config.ARENA_MARGIN + p.radius
        p.pos.x = max(margin, min(config.WIDTH - margin, p.pos.x))
        p.pos.y = max(margin, min(config.HEIGHT - margin, p.pos.y))

    def _fire_player_weapon(self, p: Player, shoot_dir: Vector2, events: list[dict]) -> None:
        """Spawn cyber-gun projectiles according to the player's equipped weapon tier."""
        tier = config.WEAPON_BY_KEY.get(p.weapon_key, config.WEAPON_TIERS[0])
        p.facing = Vector2(shoot_dir)
        cooldown_scale = 0.5 if p.overdrive_timer > 0.0 else 1.0
        p.weapon_cooldown = float(tier["cooldown"]) * cooldown_scale

        pellets = int(tier["pellets"])
        spread = float(tier["spread"])
        speed = float(tier["speed"])
        damage = int(tier["damage"])
        piercing = bool(tier["piercing"])
        color = tuple(tier["color"])
        base_angle = math.atan2(shoot_dir.y, shoot_dir.x)

        for i in range(pellets):
            offset_angle = (i - (pellets - 1) * 0.5) * spread if pellets > 1 else 0.0
            ang = base_angle + offset_angle
            dir_i = Vector2(math.cos(ang), math.sin(ang))
            self.bullets.append(
                PlayerBullet(
                    owner_id=p.player_id,
                    pos=p.pos + dir_i * (p.radius + 4.0),
                    vel=dir_i * speed,
                    radius=7.5 if piercing else config.BULLET_RADIUS,
                    damage=damage,
                    piercing=piercing,
                    color=color,
                    life=config.BULLET_LIFE,
                    id=self._alloc_id(),
                )
            )

        events.append(
            {
                "type": "shoot",
                "player_id": p.player_id,
                "weapon_key": p.weapon_key,
                "weapon_level": p.weapon_level,
                "pellets": pellets,
                "x": round(p.pos.x, 2),
                "y": round(p.pos.y, 2),
                "dx": round(shoot_dir.x, 3),
                "dy": round(shoot_dir.y, 3),
            }
        )

    def _update_spawning(self, dt: float, events: list[dict] | None = None) -> None:
        if not self.is_pvp:
            if (
                self.wave >= config.BOSS_WAVE_INTERVAL
                and self.wave % config.BOSS_WAVE_INTERVAL == 0
                and self.wave not in self._boss_spawned_waves
                and not any(e.is_boss for e in self.enemies)
            ):
                self._spawn_boss(events)
                self._boss_spawned_waves.add(self.wave)

            self._spawn_timer -= dt
            extra_players = max(0, len(self.players) - 1)
            max_enemies = min(18, 3 + self.wave * 2 + extra_players * 2)
            if self._spawn_timer <= 0.0 and len(self.enemies) < max_enemies:
                self._spawn_enemy()
                self._spawn_timer = max(0.55, 2.3 - self.wave * 0.18)

        while len(self.orbs) < 2:
            self._spawn_orb()

    def _random_edge_pos(self, pad_extra: float = 22.0) -> Vector2:
        side = self.rng.choice(("top", "bottom", "left", "right"))
        pad = config.ARENA_MARGIN + pad_extra
        if side == "top":
            return Vector2(self.rng.uniform(pad, config.WIDTH - pad), pad)
        if side == "bottom":
            return Vector2(self.rng.uniform(pad, config.WIDTH - pad), config.HEIGHT - pad)
        if side == "left":
            return Vector2(pad, self.rng.uniform(pad, config.HEIGHT - pad))
        return Vector2(config.WIDTH - pad, self.rng.uniform(pad, config.HEIGHT - pad))

    def _spawn_boss(self, events: list[dict] | None = None) -> None:
        pos = self._random_edge_pos(pad_extra=36.0)
        tier = max(1, self.wave // config.BOSS_WAVE_INTERVAL)
        boss_hp = config.BOSS_BASE_HP + (tier - 1) * 6
        boss = Enemy(
            kind="oni_shogun",
            pos=pos,
            radius=34.0,
            speed=88.0 + self.wave * 3.0,
            state_timer=1.5,
            id=self._alloc_id(),
            hp=boss_hp,
            max_hp=boss_hp,
            is_boss=True,
        )
        self.enemies.append(boss)
        if events is not None:
            events.append(
                {
                    "type": "boss",
                    "wave": self.wave,
                    "x": round(boss.pos.x, 2),
                    "y": round(boss.pos.y, 2),
                    "hp": boss.hp,
                }
            )

    def _spawn_enemy(self) -> None:
        pos = self._random_edge_pos(pad_extra=22.0)

        roll = self.rng.random()
        if self.wave >= 3 and roll > 0.72:
            kind = "orbiter"
            speed = 90.0 + self.wave * 6.0
            hp = 2
        elif self.wave >= 2 and roll > 0.42:
            kind = "blade_dasher"
            speed = 115.0 + self.wave * 8.0
            hp = 2
        else:
            kind = "oni_drone"
            speed = 128.0 + self.wave * 11.0
            hp = 1

        self.enemies.append(
            Enemy(kind=kind, pos=pos, speed=speed, state_timer=1.4, id=self._alloc_id(), hp=hp, max_hp=hp)
        )

    def _spawn_orb(self) -> None:
        pad = config.ARENA_MARGIN + 42
        active_positions = [p.pos for p in self.players.values() if p.alive]
        for _ in range(10):
            candidate = Vector2(
                self.rng.uniform(pad, config.WIDTH - pad),
                self.rng.uniform(pad, config.HEIGHT - pad),
            )
            if not active_positions or all(candidate.distance_to(pos) > 95 for pos in active_positions):
                self.orbs.append(
                    EnergyOrb(pos=candidate, pulse_phase=self.rng.uniform(0, math.tau), id=self._alloc_id())
                )
                return
        self.orbs.append(EnergyOrb(pos=Vector2(config.WIDTH * 0.25, config.HEIGHT * 0.25), id=self._alloc_id()))

    def _nearest_target_pos(self, origin: Vector2) -> Vector2:
        alive_players = [p for p in self.players.values() if p.alive]
        if alive_players:
            nearest = min(alive_players, key=lambda p: origin.distance_squared_to(p.pos))
            return nearest.pos
        if self.players:
            return next(iter(self.players.values())).pos
        return Vector2(config.WIDTH / 2, config.HEIGHT / 2)

    def _update_enemies(self, dt: float) -> None:
        for enemy in self.enemies:
            target = self._nearest_target_pos(enemy.pos)
            to_player = target - enemy.pos
            dist = to_player.length()
            dir_vec = to_player / dist if dist > 1e-4 else Vector2(1, 0)

            if enemy.kind == "oni_drone":
                enemy.vel = dir_vec * enemy.speed
                enemy.pos += enemy.vel * dt
            elif enemy.kind == "blade_dasher":
                enemy.state_timer -= dt
                if not enemy.is_telegraphing and not enemy.is_lunging:
                    enemy.vel = dir_vec * enemy.speed
                    enemy.pos += enemy.vel * dt
                    if enemy.state_timer <= 0.0 and dist < 340:
                        enemy.is_telegraphing = True
                        enemy.state_timer = 0.52
                        enemy.lunge_dir = dir_vec
                elif enemy.is_telegraphing:
                    if enemy.state_timer <= 0.0:
                        enemy.is_telegraphing = False
                        enemy.is_lunging = True
                        enemy.state_timer = 0.34
                elif enemy.is_lunging:
                    enemy.pos += enemy.lunge_dir * 470.0 * dt
                    if enemy.state_timer <= 0.0:
                        enemy.is_lunging = False
                        enemy.state_timer = 1.65
            elif enemy.kind == "orbiter":
                tangent = Vector2(-dir_vec.y, dir_vec.x)
                radial = dir_vec if dist > 230 else (-dir_vec if dist < 150 else Vector2())
                move_sum = tangent * 0.85 + radial * 0.65
                enemy.vel = (move_sum.normalize() if move_sum.length_squared() > 1e-6 else tangent) * enemy.speed
                enemy.pos += enemy.vel * dt
                enemy.state_timer -= dt
                if enemy.state_timer <= 0.0:
                    enemy.state_timer = max(1.4, 2.5 - self.wave * 0.08)
                    self.projectiles.append(
                        Projectile(pos=Vector2(enemy.pos), vel=dir_vec * 235.0, id=self._alloc_id())
                    )
            elif enemy.kind == "oni_shogun":
                enemy.vel = dir_vec * enemy.speed
                enemy.pos += enemy.vel * dt
                enemy.state_timer -= dt
                if enemy.state_timer <= 0.0:
                    enemy.state_timer = max(1.1, 2.0 - self.wave * 0.05)
                    base_ang = math.atan2(dir_vec.y, dir_vec.x)
                    for offset in (-0.34, 0.0, 0.34):
                        ang = base_ang + offset
                        bolt_dir = Vector2(math.cos(ang), math.sin(ang))
                        self.projectiles.append(
                            Projectile(pos=Vector2(enemy.pos), vel=bolt_dir * 250.0, radius=8.5, id=self._alloc_id())
                        )

            pad = config.ARENA_MARGIN + enemy.radius
            enemy.pos.x = max(pad, min(config.WIDTH - pad, enemy.pos.x))
            enemy.pos.y = max(pad, min(config.HEIGHT - pad, enemy.pos.y))

    def _update_projectiles(self, dt: float) -> None:
        kept: list[Projectile] = []
        for proj in self.projectiles:
            proj.pos += proj.vel * dt
            if (
                config.ARENA_MARGIN <= proj.pos.x <= config.WIDTH - config.ARENA_MARGIN
                and config.ARENA_MARGIN <= proj.pos.y <= config.HEIGHT - config.ARENA_MARGIN
            ):
                kept.append(proj)
        self.projectiles = kept

    def _update_bullets(self, dt: float) -> None:
        kept: list[PlayerBullet] = []
        for bullet in self.bullets:
            bullet.pos += bullet.vel * dt
            bullet.life -= dt
            if (
                bullet.life > 0.0
                and config.ARENA_MARGIN <= bullet.pos.x <= config.WIDTH - config.ARENA_MARGIN
                and config.ARENA_MARGIN <= bullet.pos.y <= config.HEIGHT - config.ARENA_MARGIN
            ):
                kept.append(bullet)
        self.bullets = kept

    def _update_powerups(self, dt: float) -> None:
        kept: list[PowerUp] = []
        for pu in self.powerups:
            pu.life -= dt
            if pu.life > 0.0:
                kept.append(pu)
        self.powerups = kept

    def _in_slash_arc(self, attacker: Player, target_pos: Vector2, target_radius: float) -> bool:
        offset = target_pos - attacker.pos
        dist = offset.length()
        if dist > config.SLASH_RANGE + target_radius:
            return False
        if dist <= attacker.radius + target_radius + 14.0:
            return True
        return offset.normalize().dot(attacker.slash_dir) >= config.SLASH_ARC_COS

    def _award_enemy_kill(self, killer: Player | None, enemy: Enemy, events: list[dict]) -> None:
        base_score = config.BOSS_KILL_SCORE if enemy.is_boss else config.ENEMY_KILL_SCORE
        points = 0
        if killer is not None:
            points = base_score * killer.combo
            killer.kills += 1
            killer.score += points
            killer.combo = min(config.MAX_COMBO, killer.combo + 1)
            killer.combo_timer = config.COMBO_TIMEOUT
            self.high_score = max(self.high_score, self.score)
            self.last_kills.append((Vector2(enemy.pos), points))
        events.append(
            {
                "type": "kill",
                "player_id": killer.player_id if killer is not None else None,
                "kind": enemy.kind,
                "is_boss": enemy.is_boss,
                "x": round(enemy.pos.x, 2),
                "y": round(enemy.pos.y, 2),
                "points": points,
            }
        )
        if enemy.is_boss:
            self.powerups.append(
                PowerUp(kind="heal", pos=enemy.pos + Vector2(-20, 0), id=self._alloc_id())
            )
            self.powerups.append(
                PowerUp(kind="overdrive", pos=enemy.pos + Vector2(20, 0), id=self._alloc_id())
            )
        elif enemy.kind != "oni_drone" and self.rng.random() < 0.45:
            kind = self.rng.choice(("heal", "overdrive"))
            self.powerups.append(PowerUp(kind=kind, pos=Vector2(enemy.pos), id=self._alloc_id()))

    def _apply_pvp_hit(
        self,
        attacker: Player | None,
        defender: Player,
        damage: int,
        knockback_dir: Vector2,
        knockback_speed: float,
        events: list[dict],
    ) -> None:
        defender.hp = max(0, defender.hp - damage)
        defender.invuln_timer = config.HIT_INVULN_DURATION
        defender.combo = 1
        defender.combo_timer = 0.0
        if knockback_dir.length_squared() > 1e-6:
            defender.vel += knockback_dir.normalize() * knockback_speed

        points = 0
        if attacker is not None:
            points = config.PVP_HIT_SCORE * attacker.combo
            attacker.score += points
            attacker.combo = min(config.MAX_COMBO, attacker.combo + 1)
            attacker.combo_timer = config.COMBO_TIMEOUT
            self.high_score = max(self.high_score, self.score)

        events.append(
            {
                "type": "pvp_hit",
                "player_id": attacker.player_id if attacker is not None else None,
                "target_id": defender.player_id,
                "x": round(defender.pos.x, 2),
                "y": round(defender.pos.y, 2),
                "points": points,
                "hp": defender.hp,
            }
        )
        if defender.hp <= 0:
            if attacker is not None:
                attacker.kills += 1
            events.append(
                {
                    "type": "pvp_kill",
                    "player_id": attacker.player_id if attacker is not None else None,
                    "target_id": defender.player_id,
                    "x": round(defender.pos.x, 2),
                    "y": round(defender.pos.y, 2),
                }
            )
            if attacker is not None and attacker.kills >= self.pvp_kill_limit:
                self.winner = attacker.player_id
                self.state = STATE_GAME_OVER
                events.append({"type": "game_over", "winner": self.winner})
            else:
                defender.respawn_timer = config.PVP_RESPAWN_DELAY

    def _resolve_sword_slashes(self, events: list[dict]) -> None:
        slashing_players = [p for p in self.players.values() if p.alive and p.is_slashing]
        if not slashing_players:
            return

        if not self.is_pvp:
            surviving_enemies: list[Enemy] = []
            for enemy in self.enemies:
                target_key = f"enemy:{enemy.id if enemy.id != 0 else id(enemy)}"
                for p in slashing_players:
                    if target_key in p._slash_hit_targets:
                        continue
                    if self._in_slash_arc(p, enemy.pos, enemy.radius):
                        p._slash_hit_targets.add(target_key)
                        enemy.hp -= 2
                        if enemy.hp <= 0:
                            self._award_enemy_kill(p, enemy, events)
                            break
                        events.append(
                            {
                                "type": "enemy_hit",
                                "player_id": p.player_id,
                                "enemy_id": enemy.id,
                                "hp": enemy.hp,
                                "x": round(enemy.pos.x, 2),
                                "y": round(enemy.pos.y, 2),
                            }
                        )
                if enemy.hp > 0:
                    surviving_enemies.append(enemy)
            self.enemies = surviving_enemies

            surviving_proj: list[Projectile] = []
            for proj in self.projectiles:
                deflector: Player | None = None
                for p in slashing_players:
                    if self._in_slash_arc(p, proj.pos, proj.radius):
                        deflector = p
                        break
                if deflector is not None:
                    events.append(
                        {
                            "type": "deflect",
                            "player_id": deflector.player_id,
                            "x": round(proj.pos.x, 2),
                            "y": round(proj.pos.y, 2),
                        }
                    )
                else:
                    surviving_proj.append(proj)
            self.projectiles = surviving_proj
            return

        # PvP mode: resolve katana slashes against opposing players
        for attacker in slashing_players:
            if self.state != STATE_PLAYING:
                break
            for defender in self.players.values():
                if (
                    defender.player_id == attacker.player_id
                    or not defender.alive
                    or defender.is_invulnerable
                    or defender.player_id in attacker._slash_hit_targets
                ):
                    continue
                if self._in_slash_arc(attacker, defender.pos, defender.radius):
                    attacker._slash_hit_targets.add(defender.player_id)
                    self._apply_pvp_hit(attacker, defender, 1, attacker.slash_dir, 320.0, events)
                    if self.state != STATE_PLAYING:
                        break

    def _resolve_bullets(self, events: list[dict]) -> None:
        if not self.bullets:
            return
        surviving_bullets: list[PlayerBullet] = []

        if not self.is_pvp:
            for bullet in self.bullets:
                consumed = False
                owner = self.players.get(bullet.owner_id)
                for enemy in self.enemies:
                    if enemy.hp <= 0:
                        continue
                    target_key = enemy.id if enemy.id != 0 else id(enemy)
                    if target_key in bullet.hit_ids:
                        continue
                    if bullet.pos.distance_to(enemy.pos) <= bullet.radius + enemy.radius:
                        bullet.hit_ids.add(target_key)
                        enemy.hp -= bullet.damage
                        if enemy.hp <= 0:
                            self._award_enemy_kill(owner, enemy, events)
                        else:
                            events.append(
                                {
                                    "type": "enemy_hit",
                                    "player_id": bullet.owner_id,
                                    "enemy_id": enemy.id,
                                    "hp": enemy.hp,
                                    "x": round(enemy.pos.x, 2),
                                    "y": round(enemy.pos.y, 2),
                                }
                            )
                        if not bullet.piercing:
                            consumed = True
                            break
                if not consumed:
                    surviving_bullets.append(bullet)
            self.enemies = [e for e in self.enemies if e.hp > 0]
            self.bullets = surviving_bullets
            return

        # PvP mode: resolve cyber-gun bullets against opposing players
        for bullet in self.bullets:
            if self.state != STATE_PLAYING:
                surviving_bullets.append(bullet)
                continue
            consumed = False
            attacker = self.players.get(bullet.owner_id)
            for defender in self.players.values():
                if (
                    defender.player_id == bullet.owner_id
                    or not defender.alive
                    or defender.is_invulnerable
                    or id(defender) in bullet.hit_ids
                ):
                    continue
                if bullet.pos.distance_to(defender.pos) <= bullet.radius + defender.radius:
                    bullet.hit_ids.add(id(defender))
                    self._apply_pvp_hit(attacker, defender, bullet.damage, bullet.vel, 220.0, events)
                    if not bullet.piercing:
                        consumed = True
                        break
                    if self.state != STATE_PLAYING:
                        break
            if not consumed:
                surviving_bullets.append(bullet)
        self.bullets = surviving_bullets

    def _handle_collisions(self, events: list[dict]) -> None:
        alive_players = [p for p in self.players.values() if p.alive]

        # Collect energy orbs
        remaining_orbs: list[EnergyOrb] = []
        for orb in self.orbs:
            collector: Player | None = None
            for p in alive_players:
                if p.pos.distance_to(orb.pos) <= p.radius + orb.radius + 4:
                    collector = p
                    break
            if collector is not None:
                points = config.ORB_BASE_SCORE * collector.combo
                collector.score += points
                collector.combo = min(config.MAX_COMBO, collector.combo + 1)
                collector.combo_timer = config.COMBO_TIMEOUT
                self.high_score = max(self.high_score, self.score)
                self.last_orb_points.append(points)
                events.append(
                    {
                        "type": "orb",
                        "player_id": collector.player_id,
                        "x": round(orb.pos.x, 2),
                        "y": round(orb.pos.y, 2),
                        "points": points,
                    }
                )
            else:
                remaining_orbs.append(orb)
        self.orbs = remaining_orbs

        # Collect powerup drops (heal / overdrive)
        remaining_powerups: list[PowerUp] = []
        for pu in self.powerups:
            collector: Player | None = None
            for p in alive_players:
                if p.pos.distance_to(pu.pos) <= p.radius + pu.radius + 4:
                    collector = p
                    break
            if collector is not None:
                if pu.kind == "heal":
                    collector.hp = min(config.PLAYER_MAX_HP, collector.hp + 1)
                    collector.invuln_timer = max(collector.invuln_timer, 1.2)
                elif pu.kind == "overdrive":
                    collector.overdrive_timer = config.OVERDRIVE_DURATION
                events.append(
                    {
                        "type": "powerup",
                        "kind": pu.kind,
                        "player_id": collector.player_id,
                        "x": round(pu.pos.x, 2),
                        "y": round(pu.pos.y, 2),
                    }
                )
            else:
                remaining_powerups.append(pu)
        self.powerups = remaining_powerups

        if self.is_pvp:
            return

        # Enemy & projectile hits in solo/co-op
        for p in alive_players:
            if p.is_invulnerable:
                continue
            hit = False
            for enemy in self.enemies:
                if p.pos.distance_to(enemy.pos) <= (p.radius + enemy.radius - 5):
                    hit = True
                    break
            if not hit:
                for idx, proj in enumerate(self.projectiles):
                    if p.pos.distance_to(proj.pos) <= (p.radius + proj.radius - 2):
                        hit = True
                        del self.projectiles[idx]
                        break
            if hit:
                p.hp = max(0, p.hp - 1)
                p.invuln_timer = config.HIT_INVULN_DURATION
                p.combo = 1
                p.combo_timer = 0.0
                events.append(
                    {
                        "type": "hit",
                        "player_id": p.player_id,
                        "x": round(p.pos.x, 2),
                        "y": round(p.pos.y, 2),
                        "hp": p.hp,
                    }
                )

        if self.players and all(not p.alive for p in self.players.values()):
            self.high_score = max(self.high_score, self.score)
            self.state = STATE_GAME_OVER
            self.winner = None
            events.append({"type": "game_over", "winner": None})

    def _next_level_kills(self) -> int | None:
        if self.is_pvp:
            return None
        if self.wave < len(config.LEVEL_KILL_THRESHOLDS):
            return config.LEVEL_KILL_THRESHOLDS[self.wave]
        return None

    def to_snapshot(self) -> dict:
        """Return a JSON-serializable snapshot of the full arena state."""
        max_unlocked_gun = (
            min(len(config.WEAPON_TIERS), max(1, self.wave))
            if self.is_pvp
            else min(len(config.WEAPON_TIERS), max(0, self.wave - 1))
        )
        return {
            "mode": self.mode,
            "state": self.state,
            "wave": self.wave,
            "level": self.wave,
            "kills_total": self.kills,
            "next_level_kills": self._next_level_kills(),
            "elapsed": round(self.elapsed, 3),
            "winner": self.winner,
            "pvp_kill_limit": self.pvp_kill_limit,
            "high_score": self.high_score,
            "players": [
                {
                    "player_id": p.player_id,
                    "name": p.name,
                    "slot": p.slot,
                    "color": list(p.color),
                    "x": round(p.pos.x, 2),
                    "y": round(p.pos.y, 2),
                    "vx": round(p.vel.x, 2),
                    "vy": round(p.vel.y, 2),
                    "fx": round(p.facing.x, 3),
                    "fy": round(p.facing.y, 3),
                    "radius": p.radius,
                    "hp": p.hp,
                    "max_hp": config.PLAYER_MAX_HP,
                    "alive": p.alive,
                    "score": p.score,
                    "kills": p.kills,
                    "combo": p.combo,
                    "is_dashing": p.is_dashing,
                    "is_slashing": p.is_slashing,
                    "is_invulnerable": p.is_invulnerable,
                    "slash_dx": round(p.slash_dir.x, 3),
                    "slash_dy": round(p.slash_dir.y, 3),
                    "slash_progress": round(1.0 - (p.slash_timer / config.SLASH_DURATION), 3)
                    if p.is_slashing
                    else 0.0,
                    "respawn_timer": round(p.respawn_timer, 2),
                    "has_gun": p.has_gun,
                    "weapon_key": p.weapon_key,
                    "weapon_name": config.WEAPON_BY_KEY.get(p.weapon_key, config.KATANA_ONLY_META)["name"],
                    "weapon_level": p.weapon_level,
                    "unlocked_weapon_level": max_unlocked_gun,
                    "overdrive_timer": round(p.overdrive_timer, 2),
                }
                for p in self.players.values()
            ],
            "enemies": [
                {
                    "id": e.id,
                    "kind": e.kind,
                    "x": round(e.pos.x, 2),
                    "y": round(e.pos.y, 2),
                    "vx": round(e.vel.x, 2),
                    "vy": round(e.vel.y, 2),
                    "radius": e.radius,
                    "hp": e.hp,
                    "max_hp": e.max_hp,
                    "is_boss": e.is_boss,
                    "is_telegraphing": e.is_telegraphing,
                    "is_lunging": e.is_lunging,
                }
                for e in self.enemies
            ],
            "projectiles": [
                {
                    "id": pr.id,
                    "x": round(pr.pos.x, 2),
                    "y": round(pr.pos.y, 2),
                    "vx": round(pr.vel.x, 2),
                    "vy": round(pr.vel.y, 2),
                    "radius": pr.radius,
                }
                for pr in self.projectiles
            ],
            "bullets": [
                {
                    "id": b.id,
                    "owner_id": b.owner_id,
                    "x": round(b.pos.x, 2),
                    "y": round(b.pos.y, 2),
                    "vx": round(b.vel.x, 2),
                    "vy": round(b.vel.y, 2),
                    "radius": b.radius,
                    "damage": b.damage,
                    "piercing": b.piercing,
                    "color": list(b.color),
                }
                for b in self.bullets
            ],
            "powerups": [
                {
                    "id": pu.id,
                    "kind": pu.kind,
                    "x": round(pu.pos.x, 2),
                    "y": round(pu.pos.y, 2),
                    "radius": pu.radius,
                    "life": round(pu.life, 2),
                }
                for pu in self.powerups
            ],
            "orbs": [
                {
                    "id": o.id,
                    "x": round(o.pos.x, 2),
                    "y": round(o.pos.y, 2),
                    "radius": o.radius,
                    "pulse_phase": round(o.pulse_phase, 3),
                }
                for o in self.orbs
            ],
            "events": list(self.last_events),
        }


def compute_ai_actions(engine: GameEngine, player_id: str | None = None) -> tuple[float, float, bool, bool]:
    """Compute movement, dash, and katana slash inputs for AutoPilot bot."""
    mx, my, dash = compute_ai_input(engine, player_id=player_id)
    p = engine.players.get(player_id) if player_id else engine.player
    if p is None or not p.alive:
        return 0.0, 0.0, False, False
    attack = False
    if p.slash_cooldown <= 0.0:
        for enemy in engine.enemies:
            if p.pos.distance_to(enemy.pos) <= config.SLASH_RANGE + enemy.radius - 6.0:
                attack = True
                break
        if not attack and engine.is_pvp:
            for other in engine.players.values():
                if other.player_id != p.player_id and other.alive:
                    if p.pos.distance_to(other.pos) <= config.SLASH_RANGE + other.radius - 6.0:
                        attack = True
                        break
    return mx, my, dash, attack


def compute_ai_player_input(engine: GameEngine, player_id: str | None = None) -> PlayerInput:
    """Compute full PlayerInput (including ranged Cyber Gun aiming) for AutoPilot bot."""
    mx, my, dash, attack = compute_ai_actions(engine, player_id=player_id)
    p = engine.players.get(player_id) if player_id else engine.player
    if p is None or not p.alive:
        return PlayerInput()

    targets: list[Vector2] = [e.pos for e in engine.enemies]
    if engine.is_pvp:
        targets.extend(op.pos for op in engine.players.values() if op.player_id != p.player_id and op.alive)

    shoot = False
    aim_x: float | None = None
    aim_y: float | None = None
    if targets:
        nearest = min(targets, key=lambda pos: p.pos.distance_squared_to(pos))
        delta = nearest - p.pos
        if delta.length_squared() > 1e-6:
            aim_vec = delta.normalize()
            aim_x, aim_y = aim_vec.x, aim_vec.y
            shoot = p.weapon_cooldown <= 0.0

    return PlayerInput(
        move_x=mx,
        move_y=my,
        dash=dash,
        attack=attack,
        aim_x=aim_x,
        aim_y=aim_y,
        shoot=shoot,
    )


def compute_ai_input(engine: GameEngine, player_id: str | None = None) -> tuple[float, float, bool]:
    """Compute agile dodging + orb-chasing inputs for AutoPilot bot."""
    p = engine.players.get(player_id) if player_id else engine.player
    if p is None or not p.alive:
        return 0.0, 0.0, False
    steer = Vector2()

    if engine.orbs:
        nearest_orb = min(engine.orbs, key=lambda o: p.pos.distance_squared_to(o.pos))
        to_orb = nearest_orb.pos - p.pos
        if to_orb.length_squared() > 1:
            steer += to_orb.normalize() * 1.15

    dash = False
    threats: list[Vector2] = [e.pos for e in engine.enemies] + [pr.pos for pr in engine.projectiles]
    for t_pos in threats:
        away = p.pos - t_pos
        dist = away.length()
        if 0.1 < dist < 190.0:
            weight = ((190.0 - dist) / 190.0) ** 2 * 4.2
            steer += away.normalize() * weight
        if dist < 76.0 and p.dash_cooldown <= 0.0:
            dash = True

    center = Vector2(config.WIDTH / 2, config.HEIGHT / 2)
    margin = config.ARENA_MARGIN + 90
    if p.pos.x < margin or p.pos.x > config.WIDTH - margin or p.pos.y < margin or p.pos.y > config.HEIGHT - margin:
        to_center = center - p.pos
        if to_center.length_squared() > 1e-6:
            steer += to_center.normalize() * 1.6

    if steer.length_squared() < 1e-4:
        return 0.0, 0.0, dash
    steer = steer.normalize()
    return steer.x, steer.y, dash
