"""Game entity and input data models for Neon Ronin."""

from __future__ import annotations

from dataclasses import dataclass, field
from pygame.math import Vector2

from game import config


@dataclass
class PlayerInput:
    """Normalized per-tick control input for one player."""

    move_x: float = 0.0
    move_y: float = 0.0
    dash: bool = False
    attack: bool = False
    aim_x: float | None = None
    aim_y: float | None = None
    shoot: bool = False
    cycle_weapon: bool = False


@dataclass
class Player:
    """Cyber-ronin player controlled by movement, Katana Slash, Cyber Guns, and Flash Dash."""

    player_id: str = "p1"
    name: str = "Ronin 1"
    slot: int = 0
    pos: Vector2 = field(default_factory=lambda: Vector2(config.WIDTH / 2, config.HEIGHT / 2))
    vel: Vector2 = field(default_factory=Vector2)
    facing: Vector2 = field(default_factory=lambda: Vector2(1, 0))
    radius: float = config.PLAYER_RADIUS
    hp: int = config.PLAYER_MAX_HP
    score: int = 0
    kills: int = 0
    combo: int = 1
    combo_timer: float = 0.0
    dash_timer: float = 0.0
    dash_cooldown: float = 0.0
    invuln_timer: float = 0.0
    slash_timer: float = 0.0
    slash_cooldown: float = 0.0
    slash_dir: Vector2 = field(default_factory=lambda: Vector2(1, 0))
    respawn_timer: float = 0.0
    weapon_level: int = 0
    weapon_key: str = "katana_only"
    weapon_cooldown: float = 0.0
    overdrive_timer: float = 0.0
    _unlocked_weapon_level: int = field(default=0, repr=False, compare=False)
    _manual_weapon: bool = field(default=False, repr=False, compare=False)
    _slash_hit_targets: set[str] = field(default_factory=set, repr=False, compare=False)

    @property
    def has_gun(self) -> bool:
        return self.weapon_level >= 1 and self.weapon_key != "katana_only"

    @property
    def color(self) -> tuple[int, int, int]:
        return config.PLAYER_COLORS[self.slot % len(config.PLAYER_COLORS)]

    @property
    def alive(self) -> bool:
        return self.hp > 0

    @property
    def is_dashing(self) -> bool:
        return self.dash_timer > 0.0

    @property
    def is_slashing(self) -> bool:
        return self.slash_timer > 0.0

    @property
    def is_invulnerable(self) -> bool:
        return self.dash_timer > 0.0 or self.invuln_timer > 0.0


@dataclass
class Enemy:
    """Mecha-Oni enemy archetype: oni_drone, blade_dasher, orbiter, or oni_shogun boss."""

    kind: str
    pos: Vector2
    vel: Vector2 = field(default_factory=Vector2)
    radius: float = 20.0
    speed: float = 135.0
    state_timer: float = 0.0
    lunge_dir: Vector2 = field(default_factory=Vector2)
    is_lunging: bool = False
    is_telegraphing: bool = False
    id: int = 0
    hp: int = 1
    max_hp: int = 1
    is_boss: bool = False


@dataclass
class Projectile:
    """Enemy energy bolt fired by Orbiter drones and Oni Shogun bosses."""

    pos: Vector2
    vel: Vector2
    radius: float = 7.0
    id: int = 0


@dataclass
class PlayerBullet:
    """Cyber-gun projectile fired by a player."""

    owner_id: str
    pos: Vector2
    vel: Vector2
    radius: float = config.BULLET_RADIUS
    damage: int = 1
    piercing: bool = False
    color: tuple[int, int, int] = config.CYAN
    life: float = config.BULLET_LIFE
    hit_ids: set[int] = field(default_factory=set, repr=False, compare=False)
    id: int = 0


@dataclass
class PowerUp:
    """Field powerup drop: 'heal' (Shield/HP) or 'overdrive' (2x fire rate)."""

    kind: str
    pos: Vector2
    radius: float = config.POWERUP_RADIUS
    life: float = config.POWERUP_LIFE
    id: int = 0


@dataclass
class EnergyOrb:
    """Collectible cyan-gold spirit orb that builds the combo multiplier."""

    pos: Vector2
    radius: float = 13.0
    pulse_phase: float = 0.0
    id: int = 0
