"""Pure-Python procedural retro synth SFX (no external audio assets required)."""

from __future__ import annotations

import array
import math

import pygame


class SoundBank:
    """Generates lightweight retro anime arcade sounds in memory."""

    def __init__(self, enabled: bool = True) -> None:
        self.enabled = False
        self.sounds: dict[str, pygame.mixer.Sound] = {}
        if not enabled:
            return
        try:
            if not pygame.mixer.get_init():
                pygame.mixer.init(frequency=22050, size=-16, channels=1, buffer=512)
            self.sounds["dash"] = self._make_sweep(680.0, 260.0, 0.12, 0.28)
            self.sounds["slash"] = self._make_sweep(1150.0, 320.0, 0.10, 0.26)
            self.sounds["shoot"] = self._make_sweep(920.0, 380.0, 0.08, 0.22)
            self.sounds["kill"] = self._make_sweep(840.0, 140.0, 0.16, 0.34)
            self.sounds["deflect"] = self._make_sweep(980.0, 1420.0, 0.08, 0.22)
            self.sounds["orb"] = self._make_sweep(520.0, 980.0, 0.11, 0.25)
            self.sounds["hit"] = self._make_sweep(190.0, 65.0, 0.22, 0.36)
            self.sounds["wave_up"] = self._make_sweep(440.0, 880.0, 0.26, 0.28)
            self.sounds["level_up"] = self._make_sweep(520.0, 1180.0, 0.24, 0.30)
            self.sounds["powerup"] = self._make_sweep(640.0, 1280.0, 0.18, 0.28)
            self.sounds["boss"] = self._make_sweep(180.0, 75.0, 0.38, 0.35)
            self.sounds["game_over"] = self._make_sweep(340.0, 90.0, 0.45, 0.32)
            self.enabled = True
        except Exception:
            self.enabled = False

    def _make_sweep(self, f_start: float, f_end: float, duration: float, volume: float) -> pygame.mixer.Sound:
        mixer_cfg = pygame.mixer.get_init()
        if mixer_cfg is None:
            raise RuntimeError("pygame.mixer is not initialized")
        sample_rate, fmt_size, channels = mixer_cfg
        n_samples = max(1, int(sample_rate * duration))
        typecode = {-16: "h", 16: "H", -8: "b", 8: "B"}.get(fmt_size)
        if typecode is None:
            raise ValueError(f"Unsupported mixer sample format: {fmt_size}")
        buf = array.array(typecode)
        phase = 0.0
        for i in range(n_samples):
            t = i / max(1, n_samples - 1)
            freq = f_start + (f_end - f_start) * t
            phase += math.tau * freq / sample_rate
            env = (1.0 - t) ** 1.3
            val = max(-32767, min(32767, int(math.sin(phase) * env * volume * 32767)))
            if fmt_size == 16:
                sample = val + 32768
            elif fmt_size == -8:
                sample = val >> 8
            elif fmt_size == 8:
                sample = (val >> 8) + 128
            else:
                sample = val
            for _ in range(channels):
                buf.append(sample)
        return pygame.mixer.Sound(buffer=buf.tobytes())

    def play(self, event: str) -> None:
        if not self.enabled:
            return
        mapped = {
            "pvp_hit": "hit",
            "pvp_kill": "kill",
            "weapon_switch": "deflect",
        }.get(event, event)
        if mapped in self.sounds:
            self.sounds[mapped].play()
