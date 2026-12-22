"""Neon Ronin multiplayer-ready game engine package."""

from game import config
from game.engine import (
    MODES,
    STATE_GAME_OVER,
    STATE_PAUSED,
    STATE_PLAYING,
    STATE_TITLE,
    GameEngine,
    compute_ai_actions,
    compute_ai_input,
)
from game.entities import Enemy, EnergyOrb, Player, PlayerInput, Projectile

__all__ = [
    "config",
    "MODES",
    "STATE_TITLE",
    "STATE_PLAYING",
    "STATE_PAUSED",
    "STATE_GAME_OVER",
    "GameEngine",
    "Player",
    "PlayerInput",
    "Enemy",
    "Projectile",
    "EnergyOrb",
    "compute_ai_actions",
    "compute_ai_input",
]
