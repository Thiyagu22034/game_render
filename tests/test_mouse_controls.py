"""Tests for decoupled Right-Click Katana Slash and Left-Click Cyber Gun controls."""

from __future__ import annotations

from collections import defaultdict

import pygame
import pytest

from game import config
from game.engine import GameEngine
from main import read_pygame_inputs


class _FakeKeys(defaultdict):
    """Minimal key-state mapping matching pygame ScancodeWrapper indexing."""

    def __init__(self, *pressed: int) -> None:
        super().__init__(bool)
        for key in pressed:
            self[key] = True


def _make_engine(mode: str = "solo", *, unlock_level2: bool = False) -> GameEngine:
    engine = GameEngine(mode=mode, seed=42)
    engine.start_new_run()
    if unlock_level2:
        engine.elapsed = config.WAVE_INTERVAL + 1.0
        engine.update_multiplayer(1.0 / 60.0, {})
        assert engine.players["p1"].has_gun is True
    return engine


@pytest.mark.parametrize("mode", ["solo", "local_coop"])
def test_right_click_sets_attack_only_with_aim(mode: str) -> None:
    engine = _make_engine(mode)
    p1 = engine.players["p1"]
    cursor = (int(p1.pos.x + 120), int(p1.pos.y - 45))

    inputs = read_pygame_inputs(
        engine, _FakeKeys(), (False, False, True), cursor
    )
    p1_inp = inputs["p1"]
    assert p1_inp.attack is True
    assert p1_inp.shoot is False
    assert p1_inp.aim_x == pytest.approx(cursor[0] - p1.pos.x)
    assert p1_inp.aim_y == pytest.approx(cursor[1] - p1.pos.y)

    if mode == "local_coop":
        p2_inp = inputs["p2"]
        assert p2_inp.attack is False
        assert p2_inp.shoot is False
        assert p2_inp.dash is False
        assert p2_inp.aim_x is None
        assert p2_inp.aim_y is None


@pytest.mark.parametrize("mode", ["solo", "local_coop"])
def test_left_click_sets_shoot_only_with_aim(mode: str) -> None:
    engine = _make_engine(mode)
    p1 = engine.players["p1"]
    cursor = (int(p1.pos.x - 90), int(p1.pos.y + 75))

    inputs = read_pygame_inputs(
        engine, _FakeKeys(), (True, False, False), cursor
    )
    p1_inp = inputs["p1"]
    assert p1_inp.attack is False
    assert p1_inp.shoot is True
    assert p1_inp.aim_x == pytest.approx(cursor[0] - p1.pos.x)
    assert p1_inp.aim_y == pytest.approx(cursor[1] - p1.pos.y)

    if mode == "local_coop":
        p2_inp = inputs["p2"]
        assert p2_inp.attack is False
        assert p2_inp.shoot is False
        assert p2_inp.dash is False
        assert p2_inp.aim_x is None
        assert p2_inp.aim_y is None


@pytest.mark.parametrize("mode", ["solo", "local_coop"])
def test_keyboard_f_and_g_decoupled(mode: str) -> None:
    engine = _make_engine(mode)

    f_inputs = read_pygame_inputs(
        engine, _FakeKeys(pygame.K_f), (False, False, False), (0, 0)
    )
    assert f_inputs["p1"].attack is True
    assert f_inputs["p1"].shoot is False
    assert f_inputs["p1"].aim_x is None
    assert f_inputs["p1"].aim_y is None

    g_inputs = read_pygame_inputs(
        engine, _FakeKeys(pygame.K_g), (False, False, False), (0, 0)
    )
    assert g_inputs["p1"].attack is False
    assert g_inputs["p1"].shoot is True
    assert g_inputs["p1"].aim_x is None
    assert g_inputs["p1"].aim_y is None


def test_solo_j_and_local_coop_p2_controls_intact() -> None:
    solo = _make_engine("solo")
    solo_j = read_pygame_inputs(
        solo, _FakeKeys(pygame.K_j), (False, False, False), (0, 0)
    )
    assert solo_j["p1"].attack is True
    assert solo_j["p1"].shoot is False

    coop = _make_engine("local_coop")
    coop_keys = _FakeKeys(pygame.K_j, pygame.K_m, pygame.K_SLASH, pygame.K_RSHIFT)
    coop_inp = read_pygame_inputs(coop, coop_keys, (False, False, False), (0, 0))
    assert coop_inp["p1"].attack is False
    assert coop_inp["p1"].shoot is False
    assert coop_inp["p1"].dash is False
    assert coop_inp["p2"].attack is True
    assert coop_inp["p2"].shoot is True
    assert coop_inp["p2"].dash is True


def test_engine_level1_right_and_left_click_both_slash_only() -> None:
    # Right Click at Level 1 -> slash, zero bullets
    eng_right = _make_engine("solo", unlock_level2=False)
    p1_r = eng_right.players["p1"]
    assert p1_r.has_gun is False
    cursor_r = (int(p1_r.pos.x), int(p1_r.pos.y - 100))
    inp_r = read_pygame_inputs(eng_right, _FakeKeys(), (False, False, True), cursor_r)
    evs_r = eng_right.update_multiplayer(1.0 / 60.0, inp_r)
    assert any(ev["type"] == "slash" for ev in evs_r)
    assert not any(ev["type"] == "shoot" for ev in evs_r)
    assert p1_r.is_slashing is True
    assert len(eng_right.bullets) == 0

    # Left Click at Level 1 -> falls back to Katana Slash, zero bullets
    eng_left = _make_engine("solo", unlock_level2=False)
    p1_l = eng_left.players["p1"]
    assert p1_l.has_gun is False
    cursor_l = (int(p1_l.pos.x + 100), int(p1_l.pos.y))
    inp_l = read_pygame_inputs(eng_left, _FakeKeys(), (True, False, False), cursor_l)
    evs_l = eng_left.update_multiplayer(1.0 / 60.0, inp_l)
    assert any(ev["type"] == "slash" for ev in evs_l)
    assert not any(ev["type"] == "shoot" for ev in evs_l)
    assert p1_l.is_slashing is True
    assert len(eng_left.bullets) == 0


def test_engine_level2_right_click_slashes_only_and_left_click_shoots_only() -> None:
    # Right Click at Level 2+ -> Katana Slash ONLY (0 bullets)
    eng_right = _make_engine("solo", unlock_level2=True)
    p1_r = eng_right.players["p1"]
    cursor_r = (int(p1_r.pos.x + 100), int(p1_r.pos.y))
    inp_r = read_pygame_inputs(eng_right, _FakeKeys(), (False, False, True), cursor_r)
    evs_r = eng_right.update_multiplayer(1.0 / 60.0, inp_r)
    assert any(ev["type"] == "slash" for ev in evs_r)
    assert not any(ev["type"] == "shoot" for ev in evs_r)
    assert p1_r.is_slashing is True
    assert len(eng_right.bullets) == 0

    # Left Click at Level 2+ -> Cyber Gun bullet ONLY (no slash)
    eng_left = _make_engine("solo", unlock_level2=True)
    p1_l = eng_left.players["p1"]
    cursor_l = (int(p1_l.pos.x + 100), int(p1_l.pos.y))
    inp_l = read_pygame_inputs(eng_left, _FakeKeys(), (True, False, False), cursor_l)
    evs_l = eng_left.update_multiplayer(1.0 / 60.0, inp_l)
    assert any(ev["type"] == "shoot" for ev in evs_l)
    assert not any(ev["type"] == "slash" for ev in evs_l)
    assert p1_l.is_slashing is False
    assert len(eng_left.bullets) >= 1
