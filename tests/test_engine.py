"""Headless unit tests for the multiplayer-ready Neon Ronin engine."""

from __future__ import annotations

import json
from pygame.math import Vector2

from game import config
from game.effects import EffectsManager
from game.engine import (
    MODES,
    STATE_GAME_OVER,
    STATE_PAUSED,
    STATE_PLAYING,
    STATE_TITLE,
    GameEngine,
    compute_ai_actions,
    compute_ai_player_input,
)
from game.entities import Enemy, EnergyOrb, PlayerInput, PowerUp, Projectile
from game.sound import SoundBank


def test_solo_start_pause_and_bounds() -> None:
    engine = GameEngine(mode="solo", seed=7)
    assert engine.state == STATE_TITLE
    assert "p1" in engine.players

    engine.start_new_run()
    assert engine.state == STATE_PLAYING
    assert len(engine.orbs) >= 2
    assert len(engine.enemies) >= 1

    # Pause / resume
    engine.toggle_pause()
    assert engine.state == STATE_PAUSED
    assert engine.update(0.1, 1.0, 0.0, False) == []
    engine.toggle_pause()
    assert engine.state == STATE_PLAYING

    # Push player hard right against arena wall
    for _ in range(90):
        engine.update(1 / 60, 1.0, 0.0, False)
    assert engine.player.pos.x <= config.WIDTH - config.ARENA_MARGIN - engine.player.radius + 1e-4


def test_solo_slash_kill_orb_and_game_over() -> None:
    engine = GameEngine(mode="solo", seed=11)
    engine.start_new_run()
    engine.enemies = [Enemy(kind="oni_drone", pos=engine.player.pos + Vector2(56, 0))]
    engine.orbs = [EnergyOrb(pos=Vector2(engine.player.pos))]

    events = engine.update(1 / 60, 1.0, 0.0, False, attack_pressed=True, aim_dir=(1.0, 0.0))
    assert "slash" in events
    assert "kill" in events
    assert "orb" in events
    assert engine.kills == 1
    assert engine.score > 0
    assert engine.player.combo >= 2

    # Drop HP to 1 and take a lethal hit
    engine.player.hp = 1
    engine.player.invuln_timer = 0.0
    engine.player.dash_timer = 0.0
    engine.player.slash_timer = 0.0
    engine.enemies = [Enemy(kind="oni_drone", pos=Vector2(engine.player.pos))]
    events = engine.update(1 / 60, 0.0, 0.0, False)
    assert "hit" in events
    assert "game_over" in events
    assert engine.state == STATE_GAME_OVER
    assert not engine.player.alive


def test_dash_invulnerability_avoids_damage() -> None:
    engine = GameEngine(mode="solo", seed=3)
    engine.start_new_run()
    engine.enemies = [Enemy(kind="oni_drone", pos=Vector2(engine.player.pos))]
    engine.projectiles = [Projectile(pos=Vector2(engine.player.pos), vel=Vector2(0, 0))]

    events = engine.update(1 / 60, 1.0, 0.0, dash_pressed=True)
    assert "dash" in events
    assert engine.player.is_dashing
    assert engine.player.is_invulnerable
    assert "hit" not in events
    assert engine.player.hp == config.PLAYER_MAX_HP


def test_projectile_deflect() -> None:
    engine = GameEngine(mode="solo", seed=5)
    engine.start_new_run()
    engine.enemies.clear()
    proj = Projectile(pos=engine.player.pos + Vector2(58, 0), vel=Vector2(-220, 0))
    engine.projectiles = [proj]

    events = engine.update(1 / 60, 0.0, 0.0, False, attack_pressed=True, aim_dir=(1.0, 0.0))
    assert "slash" in events
    assert "deflect" in events
    assert len(engine.projectiles) == 0
    assert engine.player.hp == config.PLAYER_MAX_HP


def test_local_coop_two_players_and_shared_game_over() -> None:
    engine = GameEngine(mode="local_coop", seed=17)
    engine.start_new_run()
    assert set(engine.players.keys()) == {"p1", "p2"}
    p1 = engine.players["p1"]
    p2 = engine.players["p2"]
    assert p1.color != p2.color

    # Both players move and P2 slashes an enemy near P2
    p2_enemy = Enemy(kind="oni_drone", pos=p2.pos + Vector2(-50, 0))
    engine.enemies = [p2_enemy]
    events = engine.update_multiplayer(
        1 / 60,
        {
            "p1": PlayerInput(move_x=1.0, move_y=0.0),
            "p2": PlayerInput(move_x=-1.0, move_y=0.0, attack=True, aim_x=-1.0, aim_y=0.0),
        },
    )
    ev_types = {e["type"] for e in events}
    assert "kill" in ev_types
    assert p2.kills == 1
    assert p1.kills == 0

    # Kill P1; P2 is still alive so game must continue
    p1.hp = 1
    p1.invuln_timer = 0.0
    p1.dash_timer = 0.0
    engine.enemies = [Enemy(kind="oni_drone", pos=Vector2(p1.pos))]
    events = engine.update_multiplayer(1 / 60, {})
    assert not p1.alive
    assert p2.alive
    assert engine.state == STATE_PLAYING

    # Now kill P2; all co-op players are dead -> GAME_OVER
    p2.hp = 1
    p2.invuln_timer = 0.0
    p2.dash_timer = 0.0
    p2.slash_timer = 0.0
    engine.enemies = [Enemy(kind="oni_drone", pos=Vector2(p2.pos))]
    events = engine.update_multiplayer(1 / 60, {})
    assert not p2.alive
    assert engine.state == STATE_GAME_OVER
    assert engine.winner is None
    assert any(e["type"] == "game_over" for e in events)


def test_local_pvp_slash_damage_respawn_and_victory() -> None:
    engine = GameEngine(mode="local_pvp", seed=21, pvp_kill_limit=2)
    engine.start_new_run()
    assert engine.enemies == []
    p1 = engine.players["p1"]
    p2 = engine.players["p2"]

    # Position P2 right in front of P1's slash arc
    p1.pos = Vector2(300, 360)
    p2.pos = Vector2(355, 360)

    # First slash hits P2 once (even across multiple ticks of the same slash)
    events = engine.update_multiplayer(
        1 / 60,
        {"p1": PlayerInput(attack=True, aim_x=1.0, aim_y=0.0)},
    )
    assert any(e["type"] == "pvp_hit" and e["target_id"] == "p2" for e in events)
    assert p2.hp == config.PLAYER_MAX_HP - 1
    assert p1.score >= config.PVP_HIT_SCORE

    # Follow-up tick while still slashing must not double-hit
    events2 = engine.update_multiplayer(1 / 60, {})
    assert not any(e["type"] == "pvp_hit" for e in events2)

    # Finish off P2 for Kill #1 -> respawn timer starts
    for _ in range(2):
        p1.slash_timer = 0.0
        p1.slash_cooldown = 0.0
        p2.invuln_timer = 0.0
        p2.pos = p1.pos + Vector2(52, 0)
        engine.update_multiplayer(1 / 60, {"p1": PlayerInput(attack=True, aim_x=1.0, aim_y=0.0)})

    assert not p2.alive
    assert p1.kills == 1
    assert p2.respawn_timer > 0.0
    assert engine.state == STATE_PLAYING

    # Advance past respawn timer -> P2 respawns with full HP
    for _ in range(25):
        engine.update_multiplayer(0.1, {})
    assert p2.alive
    assert p2.hp == config.PLAYER_MAX_HP

    # Kill P2 a second time -> reaches pvp_kill_limit=2 -> P1 wins
    p2.hp = 1
    p2.invuln_timer = 0.0
    p1.slash_timer = 0.0
    p1.slash_cooldown = 0.0
    p2.pos = p1.pos + Vector2(52, 0)
    events = engine.update_multiplayer(
        1 / 60, {"p1": PlayerInput(attack=True, aim_x=1.0, aim_y=0.0)}
    )
    assert any(e["type"] == "pvp_kill" for e in events)
    assert any(e["type"] == "game_over" and e["winner"] == "p1" for e in events)
    assert engine.winner == "p1"
    assert engine.state == STATE_GAME_OVER


def test_pvp_dash_invuln_blocks_slash() -> None:
    engine = GameEngine(mode="local_pvp", seed=9)
    engine.start_new_run()
    p1 = engine.players["p1"]
    p2 = engine.players["p2"]
    p1.pos = Vector2(300, 360)
    p2.pos = Vector2(350, 360)

    events = engine.update_multiplayer(
        1 / 60,
        {
            "p1": PlayerInput(attack=True, aim_x=1.0, aim_y=0.0),
            "p2": PlayerInput(move_x=1.0, dash=True),
        },
    )
    assert p2.is_dashing
    assert p2.hp == config.PLAYER_MAX_HP
    assert not any(e["type"] == "pvp_hit" for e in events)


def test_online_add_remove_player_and_convenience_property() -> None:
    engine = GameEngine(mode="online_coop", seed=13)
    assert len(engine.players) == 0

    alice = engine.add_player("u1", "Alice")
    bob = engine.add_player("u2", "Bob")
    carol = engine.add_player("u3", "Carol")
    assert [alice.slot, bob.slot, carol.slot] == [0, 1, 2]
    assert alice.name == "Alice"

    # Re-adding updates name without duplicating
    alice_again = engine.add_player("u1", "CyberAlice")
    assert alice_again is alice
    assert alice.name == "CyberAlice"

    engine.start_new_run()
    assert engine.state == STATE_PLAYING
    assert len(engine.players) == 3

    # Removing a player frees their slot for new joiners
    engine.remove_player("u2")
    assert "u2" not in engine.players
    dave = engine.add_player("u4", "Dave")
    assert dave.slot == 1

    # .player property creates 'p1' if roster is empty
    solo_empty = GameEngine(mode="online_pvp")
    assert len(solo_empty.players) == 0
    first = solo_empty.player
    assert first.player_id == "p1"
    assert len(solo_empty.players) == 1


def test_to_snapshot_json_serializable_and_complete() -> None:
    assert MODES == {"solo", "local_coop", "local_pvp", "online_coop", "online_pvp"}
    engine = GameEngine(mode="local_coop", seed=42)
    engine.start_new_run()
    engine.update_multiplayer(
        1 / 60,
        {
            "p1": PlayerInput(move_x=1.0, attack=True, aim_x=1.0, aim_y=0.0),
            "p2": PlayerInput(move_x=-1.0, dash=True),
        },
    )
    snap = engine.to_snapshot()
    serialized = json.dumps(snap)
    decoded = json.loads(serialized)

    for key in ("mode", "state", "wave", "elapsed", "winner", "players", "enemies", "projectiles", "orbs", "events"):
        assert key in decoded
    assert decoded["mode"] == "local_coop"
    assert decoded["state"] == STATE_PLAYING
    assert len(decoded["players"]) == 2
    assert len(decoded["orbs"]) >= 2


def test_autopilot_effects_and_headless_sound() -> None:
    engine = GameEngine(mode="solo", seed=99)
    engine.start_new_run()
    for _ in range(10):
        mx, my, dash, attack = compute_ai_actions(engine)
        engine.update(1 / 60, mx, my, dash, attack)

    fx = EffectsManager()
    fx.spawn_burst(Vector2(100, 100), config.CYAN)
    fx.spawn_afterimage(Vector2(100, 100), True, color=config.SAKURA_PINK)
    fx.spawn_popup(Vector2(100, 100), "+150", config.GOLD)
    fx.trigger_shake(8.0, 0.2)
    fx.update(0.05)
    assert len(fx.particles) > 0
    assert len(fx.afterimages) == 1
    assert len(fx.popups) == 1

    sfx = SoundBank(enabled=False)
    assert not sfx.enabled
    sfx.play("slash")
    sfx.play("pvp_hit")
    sfx.play("shoot")
    sfx.play("level_up")
    sfx.play("powerup")
    sfx.play("boss")


def test_weapon_unlocking_and_cycling() -> None:
    engine = GameEngine(mode="solo", seed=101)
    engine.start_new_run()
    p = engine.player
    assert engine.wave == 1
    assert not p.has_gun
    assert p.weapon_level == 0
    assert p.weapon_key == "katana_only"

    # Level 1 firing uses Katana Sword Slash (no gun yet)
    events_l1 = engine.update(1 / 60, 0.0, 0.0, False, shoot_pressed=True, aim_dir=(1.0, 0.0))
    assert "slash" in events_l1
    assert len(engine.bullets) == 0

    # Kill 3 enemies with the sword -> Level 2 unlocks Pulse Pistol!
    p.slash_timer = 0.0
    p.slash_cooldown = 0.0
    engine.enemies = [
        Enemy(kind="oni_drone", pos=p.pos + Vector2(45, 0), id=701),
        Enemy(kind="oni_drone", pos=p.pos + Vector2(55, 10), id=702),
        Enemy(kind="oni_drone", pos=p.pos + Vector2(60, -10), id=703),
    ]
    events_unlock = engine.update(1 / 60, 0.0, 0.0, False, attack_pressed=True, aim_dir=(1.0, 0.0))
    assert p.kills == 3
    # Next tick escalates level -> Level 2 unlocks Pulse Pistol
    events_lvl2 = engine.update(1 / 60, 0.0, 0.0, False)
    assert "kill" in events_unlock
    assert engine.wave == 2
    assert "wave_up" in events_lvl2
    assert "level_up" in events_lvl2
    assert p.has_gun
    assert p.weapon_level == 1
    assert p.weapon_key == "pulse_pistol"

    # Advance to Level 3 -> auto-equips Twin Sakura Blaster
    engine.elapsed = config.WAVE_INTERVAL * 2 + 0.1
    events = engine.update(1 / 60, 0.0, 0.0, False)
    assert engine.wave == 3
    assert "level_up" in events
    assert p.weapon_level == 2
    assert p.weapon_key == "twin_sakura"

    # Manual cycle wraps within unlocked range 1..2
    events = engine.update(1 / 60, 0.0, 0.0, False, cycle_weapon=True)
    assert "weapon_switch" in events
    assert p.weapon_level == 1
    assert p.weapon_key == "pulse_pistol"

    # Reaching Level 4 after manual cycle keeps player's chosen weapon instead of overriding
    engine.elapsed = config.WAVE_INTERVAL * 3 + 0.1
    events = engine.update(1 / 60, 0.0, 0.0, False)
    assert engine.wave == 4
    assert "level_up" in events
    assert p.weapon_level == 1

    # Cycling now cycles 1 -> 2 -> 3 -> 1
    engine.update(1 / 60, 0.0, 0.0, False, cycle_weapon=True)
    assert p.weapon_level == 2
    engine.update(1 / 60, 0.0, 0.0, False, cycle_weapon=True)
    assert p.weapon_level == 3
    assert p.weapon_key == "tri_scatter"
    engine.update(1 / 60, 0.0, 0.0, False, cycle_weapon=True)
    assert p.weapon_level == 1


def test_multi_pellet_shooting_and_piercing_rail() -> None:
    engine = GameEngine(mode="solo", seed=202)
    engine.start_new_run()
    engine.enemies.clear()
    p = engine.player

    # Level 3 -> Twin Sakura: 2 pellets
    engine.elapsed = config.WAVE_INTERVAL * 2 + 0.1
    engine.update(1 / 60, 0.0, 0.0, False, shoot_pressed=True, aim_dir=(1.0, 0.0))
    assert p.weapon_key == "twin_sakura"
    assert len(engine.bullets) == 2

    # Level 4 -> Tri-Shot Scatter: 3 non-piercing pellets
    engine.bullets.clear()
    p.weapon_cooldown = 0.0
    engine.elapsed = config.WAVE_INTERVAL * 3 + 0.1
    engine.update(1 / 60, 0.0, 0.0, False, shoot_pressed=True, aim_dir=(1.0, 0.0))
    assert p.weapon_key == "tri_scatter"
    assert len(engine.bullets) == 3
    assert all(not b.piercing for b in engine.bullets)

    # Level 5 -> Rail Katana Overdrive: 3 piercing pellets with damage=2
    engine.bullets.clear()
    p.weapon_cooldown = 0.0
    engine.elapsed = config.WAVE_INTERVAL * 4 + 0.1
    # Place two aligned enemies to verify piercing hits both
    e1 = Enemy(kind="blade_dasher", pos=p.pos + Vector2(90, 0), hp=2, max_hp=2, id=901)
    e2 = Enemy(kind="blade_dasher", pos=p.pos + Vector2(150, 0), hp=2, max_hp=2, id=902)
    engine.enemies = [e1, e2]
    engine.update(1 / 60, 0.0, 0.0, False, shoot_pressed=True, aim_dir=(1.0, 0.0))
    assert p.weapon_key == "rail_overdrive"
    assert len(engine.bullets) == 3
    assert all(b.piercing and b.damage == 2 for b in engine.bullets)

    # Step simulation so center rail bullet pierces through both 2-HP enemies
    for _ in range(15):
        engine.update(1 / 60, 0.0, 0.0, False)
    assert e1 not in engine.enemies
    assert e2 not in engine.enemies
    assert p.kills >= 2


def test_bullet_kills_enemy_and_pvp_bullets() -> None:
    engine = GameEngine(mode="solo", seed=303)
    engine.start_new_run()
    p = engine.player
    # Advance to Level 2 to unlock Pulse Pistol
    engine.elapsed = config.WAVE_INTERVAL + 0.1
    engine.update(1 / 60, 0.0, 0.0, False)
    assert p.has_gun

    target = Enemy(kind="oni_drone", pos=p.pos + Vector2(75, 0), hp=1, max_hp=1, id=801)
    engine.enemies = [target]

    events = engine.update(1 / 60, 0.0, 0.0, False, shoot_pressed=True, aim_dir=(1.0, 0.0))
    assert "shoot" in events
    for _ in range(12):
        events.extend(engine.update(1 / 60, 0.0, 0.0, False))
    assert "kill" in events
    assert p.kills == 1
    assert p.score >= config.ENEMY_KILL_SCORE

    # PvP bullets damage and can eliminate opposing players
    pvp = GameEngine(mode="local_pvp", seed=304, pvp_kill_limit=1)
    pvp.start_new_run()
    p1 = pvp.players["p1"]
    p2 = pvp.players["p2"]
    p1.pos = Vector2(300, 360)
    p2.pos = Vector2(420, 360)
    p2.hp = 1
    pvp.update_multiplayer(
        1 / 60,
        {"p1": PlayerInput(shoot=True, aim_x=1.0, aim_y=0.0)},
    )
    all_events: list[dict] = []
    for _ in range(20):
        all_events.extend(pvp.update_multiplayer(1 / 60, {}))
        if pvp.state == STATE_GAME_OVER:
            break
    assert any(e["type"] == "pvp_hit" and e["target_id"] == "p2" for e in all_events)
    assert any(e["type"] == "pvp_kill" and e["target_id"] == "p2" for e in all_events)
    assert pvp.state == STATE_GAME_OVER
    assert pvp.winner == "p1"


def test_oni_shogun_boss_wave_and_drops() -> None:
    engine = GameEngine(mode="solo", seed=404)
    engine.start_new_run()
    engine.enemies.clear()
    engine.elapsed = config.WAVE_INTERVAL * (config.BOSS_WAVE_INTERVAL - 1) + 0.1

    events = engine.update(1 / 60, 0.0, 0.0, False)
    assert engine.wave == 4
    assert "boss" in events
    bosses = [e for e in engine.enemies if e.is_boss]
    assert len(bosses) == 1
    boss = bosses[0]
    assert boss.kind == "oni_shogun"
    assert boss.hp == config.BOSS_BASE_HP
    assert boss.max_hp == config.BOSS_BASE_HP

    # Kill the boss -> awards BOSS_KILL_SCORE * combo and drops PowerUps
    boss.hp = 1
    boss.pos = engine.player.pos + Vector2(75, 0)
    events = engine.update(1 / 60, 0.0, 0.0, False, attack_pressed=True, aim_dir=(1.0, 0.0))
    assert "kill" in events
    assert engine.player.score >= config.BOSS_KILL_SCORE
    assert len(engine.powerups) >= 2
    kinds = {pu.kind for pu in engine.powerups}
    assert {"heal", "overdrive"} <= kinds

    # Snapshot includes boss/gun/bullet/powerup fields and is JSON-serializable
    snap = engine.to_snapshot()
    decoded = json.loads(json.dumps(snap))
    assert "bullets" in decoded
    assert "powerups" in decoded
    assert len(decoded["powerups"]) >= 2
    assert decoded["players"][0]["weapon_key"] == "tri_scatter"
    assert decoded["players"][0]["weapon_level"] == 3


def test_shield_heal_and_overdrive_powerups() -> None:
    engine = GameEngine(mode="solo", seed=505)
    engine.start_new_run()
    engine.enemies.clear()
    # Unlock gun at Level 2 so Overdrive cooldown test runs with Pulse Pistol
    engine.elapsed = config.WAVE_INTERVAL + 0.1
    engine.update(1 / 60, 0.0, 0.0, False)
    p = engine.player
    p.hp = 1

    engine.powerups = [PowerUp(kind="heal", pos=Vector2(p.pos))]
    events = engine.update(1 / 60, 0.0, 0.0, False)
    assert "powerup" in events
    assert p.hp == 2
    assert p.is_invulnerable

    engine.powerups = [PowerUp(kind="overdrive", pos=Vector2(p.pos))]
    events = engine.update(1 / 60, 0.0, 0.0, False)
    assert "powerup" in events
    assert p.overdrive_timer > 0.0

    # Overdrive halves weapon cooldown when firing
    engine.update(1 / 60, 0.0, 0.0, False, shoot_pressed=True, aim_dir=(1.0, 0.0))
    base_cd = config.WEAPON_BY_KEY[p.weapon_key]["cooldown"]
    assert p.weapon_cooldown <= base_cd * 0.5 + 1e-4

    # AI player input helper returns valid PlayerInput
    ai_inp = compute_ai_player_input(engine)
    assert isinstance(ai_inp, PlayerInput)
