"""Anime visual effects: particles, dash afterimages, speed lines, and screen shake."""

from __future__ import annotations

import math
import random
from dataclasses import dataclass

import pygame
from pygame.math import Vector2

from game import config


@dataclass
class Particle:
    pos: Vector2
    vel: Vector2
    color: tuple[int, int, int]
    life: float
    max_life: float
    radius: float


@dataclass
class Afterimage:
    pos: Vector2
    facing_right: bool
    life: float
    max_life: float
    color: tuple[int, int, int] = config.CYAN


@dataclass
class FloatingPopup:
    pos: Vector2
    text: str
    color: tuple[int, int, int]
    life: float
    max_life: float


class EffectsManager:
    """Manages anime speed lines, sakura/neon particles, popups, and camera shake."""

    def __init__(self) -> None:
        self.rng = random.Random(42)
        self.particles: list[Particle] = []
        self.afterimages: list[Afterimage] = []
        self.popups: list[FloatingPopup] = []
        self.shake_timer = 0.0
        self.shake_strength = 0.0
        self._petal_timer = 0.0

    def reset(self) -> None:
        self.particles.clear()
        self.afterimages.clear()
        self.popups.clear()
        self.shake_timer = 0.0
        self.shake_strength = 0.0
        self._petal_timer = 0.0

    def trigger_shake(self, strength: float = 10.0, duration: float = 0.22) -> None:
        self.shake_strength = max(self.shake_strength, strength)
        self.shake_timer = max(self.shake_timer, duration)

    def spawn_burst(
        self,
        pos: Vector2,
        color: tuple[int, int, int],
        count: int = 16,
        speed: float = 240.0,
    ) -> None:
        for _ in range(count):
            angle = self.rng.uniform(0, math.tau)
            spd = self.rng.uniform(speed * 0.35, speed)
            vel = Vector2(math.cos(angle) * spd, math.sin(angle) * spd)
            life = self.rng.uniform(0.24, 0.55)
            self.particles.append(
                Particle(Vector2(pos), vel, color, life, life, self.rng.uniform(2.5, 5.5))
            )

    def spawn_afterimage(
        self,
        pos: Vector2,
        facing_right: bool,
        color: tuple[int, int, int] = config.CYAN,
    ) -> None:
        self.afterimages.append(Afterimage(Vector2(pos), facing_right, 0.22, 0.22, color))

    def spawn_muzzle_flash(
        self,
        pos: Vector2,
        direction: Vector2,
        color: tuple[int, int, int] = config.CYAN,
    ) -> None:
        """Spawn directional muzzle sparks when firing a cyber gun."""
        base_angle = math.atan2(direction.y, direction.x)
        for _ in range(5):
            ang = base_angle + self.rng.uniform(-0.45, 0.45)
            spd = self.rng.uniform(120.0, 260.0)
            vel = Vector2(math.cos(ang) * spd, math.sin(ang) * spd)
            life = self.rng.uniform(0.10, 0.22)
            self.particles.append(Particle(Vector2(pos), vel, color, life, life, self.rng.uniform(2.0, 4.0)))

    def spawn_popup(self, pos: Vector2, text: str, color: tuple[int, int, int]) -> None:
        self.popups.append(FloatingPopup(Vector2(pos), text, color, 0.85, 0.85))

    def update(self, dt: float) -> None:
        if dt <= 0.0:
            return
        self.shake_timer = max(0.0, self.shake_timer - dt)
        if self.shake_timer == 0.0:
            self.shake_strength = 0.0

        # Ambient sakura petals drifting across the rooftop dojo
        self._petal_timer -= dt
        if self._petal_timer <= 0.0:
            self._petal_timer = 0.16
            pos = Vector2(self.rng.uniform(40, config.WIDTH - 40), config.ARENA_MARGIN)
            vel = Vector2(self.rng.uniform(-35, 25), self.rng.uniform(45, 85))
            self.particles.append(
                Particle(pos, vel, config.SAKURA_PINK, 3.2, 3.2, self.rng.uniform(2.2, 3.8))
            )

        for p in self.particles:
            p.pos += p.vel * dt
            p.life -= dt
        self.particles = [p for p in self.particles if p.life > 0.0]

        for a in self.afterimages:
            a.life -= dt
        self.afterimages = [a for a in self.afterimages if a.life > 0.0]

        for pop in self.popups:
            pop.pos.y -= 42.0 * dt
            pop.life -= dt
        self.popups = [pop for pop in self.popups if pop.life > 0.0]

    def get_shake_offset(self) -> tuple[int, int]:
        if self.shake_timer <= 0.0:
            return 0, 0
        s = max(0, int(self.shake_strength))
        return self.rng.randint(-s, s), self.rng.randint(-s, s)

    def draw_particles(self, surface: pygame.Surface) -> None:
        for p in self.particles:
            ratio = max(0.0, p.life / p.max_life) if p.max_life > 0.0 else 0.0
            radius = max(1, int(p.radius * ratio))
            pygame.draw.circle(surface, p.color, (int(p.pos.x), int(p.pos.y)), radius)

    def draw_dash_speedlines(self, surface: pygame.Surface, active: bool) -> None:
        if not active:
            return
        center = Vector2(config.WIDTH / 2, config.HEIGHT / 2)
        for i in range(18):
            angle = (i / 18.0) * math.tau
            inner = center + Vector2(math.cos(angle), math.sin(angle)) * 270
            outer = center + Vector2(math.cos(angle), math.sin(angle)) * 560
            color = config.CYAN if i % 2 == 0 else config.SAKURA_PINK
            pygame.draw.line(surface, color, inner, outer, 2)

    def draw_katana_slash(
        self,
        surface: pygame.Surface,
        origin: Vector2,
        slash_dir: Vector2,
        progress: float,
        color: tuple[int, int, int] = config.CYAN,
    ) -> None:
        """Draw a glowing anime crescent katana arc along slash_dir."""
        base_angle = math.atan2(slash_dir.y, slash_dir.x)
        sweep = 2.2
        start_a = base_angle - sweep * 0.5
        end_a = base_angle + sweep * 0.5
        radius = config.SLASH_RANGE * (0.88 + 0.14 * progress)
        steps = 14
        outer_pts: list[tuple[float, float]] = []
        inner_pts: list[tuple[float, float]] = []
        for i in range(steps + 1):
            t = i / steps
            ang = start_a + (end_a - start_a) * t
            thickness = math.sin(t * math.pi) * (24.0 * (1.0 - 0.35 * progress))
            outer_pts.append((origin.x + math.cos(ang) * radius, origin.y + math.sin(ang) * radius))
            inner_pts.append(
                (
                    origin.x + math.cos(ang) * max(16.0, radius - thickness),
                    origin.y + math.sin(ang) * max(16.0, radius - thickness),
                )
            )
        poly = outer_pts + list(reversed(inner_pts))
        if len(poly) >= 3:
            pygame.draw.polygon(surface, color, poly)
            pygame.draw.lines(surface, config.WHITE, False, outer_pts, 3)

    def draw_popups(self, surface: pygame.Surface, font: pygame.font.Font) -> None:
        for pop in self.popups:
            txt = font.render(pop.text, True, pop.color)
            rect = txt.get_rect(center=(int(pop.pos.x), int(pop.pos.y)))
            surface.blit(txt, rect)
