"""Desktop Pygame launcher for Neon Ronin supporting Solo and 2-Player Local modes."""

from __future__ import annotations

import argparse
import math
import os
from pathlib import Path

import pygame
from pygame.math import Vector2

from game import config
from game.effects import EffectsManager
from game.engine import (
    STATE_GAME_OVER,
    STATE_PAUSED,
    STATE_PLAYING,
    STATE_TITLE,
    GameEngine,
    compute_ai_player_input,
)
from game.entities import PlayerInput
from game.sound import SoundBank

ASSETS_DIR = Path(__file__).resolve().parent / "assets"


def load_sprite(filename: str, size: tuple[int, int]) -> pygame.Surface | None:
    """Load an image from assets/ and scale it cleanly, or return None if missing."""
    path = ASSETS_DIR / filename
    if not path.is_file():
        return None
    try:
        img = pygame.image.load(str(path))
        if pygame.display.get_surface() is not None:
            img = img.convert_alpha()
        return pygame.transform.smoothscale(img, size)
    except Exception:
        return None


def draw_grid_bg(surface: pygame.Surface, bg_sprite: pygame.Surface | None) -> None:
    """Render cyber-dojo backdrop or neon vector grid fallback."""
    surface.fill(config.BG_VOID)
    if bg_sprite is not None:
        bg_copy = bg_sprite.copy()
        bg_copy.set_alpha(110)
        surface.blit(bg_copy, (0, 0))
    else:
        for x in range(0, config.WIDTH + 1, 48):
            pygame.draw.line(surface, (18, 28, 60), (x, 0), (x, config.HEIGHT), 1)
        for y in range(0, config.HEIGHT + 1, 48):
            pygame.draw.line(surface, (18, 28, 60), (0, y), (config.WIDTH, y), 1)

    arena_rect = pygame.Rect(
        config.ARENA_MARGIN,
        config.ARENA_MARGIN,
        config.WIDTH - config.ARENA_MARGIN * 2,
        config.HEIGHT - config.ARENA_MARGIN * 2,
    )
    pygame.draw.rect(surface, config.CYAN, arena_rect, 2)


def draw_entities(
    surface: pygame.Surface,
    engine: GameEngine,
    effects: EffectsManager,
    hero_sprite: pygame.Surface | None,
    drone_sprite: pygame.Surface | None,
    small_font: pygame.font.Font,
) -> None:
    """Render orbs, enemies, projectiles, players, katana arcs, and nameplates."""
    # Orbs
    for orb in engine.orbs:
        pulse = 1.0 + 0.16 * math.sin(engine.elapsed * 6.0 + orb.pulse_phase)
        r = max(4, int(orb.radius * pulse))
        pos = (int(orb.pos.x), int(orb.pos.y))
        pygame.draw.circle(surface, (0, 140, 170), pos, r + 6)
        pygame.draw.circle(surface, config.CYAN, pos, r)
        pygame.draw.circle(surface, config.GOLD, pos, max(3, int(r * 0.48)))

    # Powerups (Shield / Overdrive)
    for pu in engine.powerups:
        bob_y = int(pu.pos.y + math.sin(engine.elapsed * 5.0 + pu.id) * 3.5)
        px, py = int(pu.pos.x), bob_y
        r = int(pu.radius)
        col = (92, 242, 165) if pu.kind == "heal" else config.GOLD
        pygame.draw.circle(surface, col, (px, py), r + 4, 2)
        pygame.draw.circle(surface, (18, 28, 48), (px, py), r)
        if pu.kind == "heal":
            pygame.draw.rect(surface, col, (px - 2, py - 7, 5, 14))
            pygame.draw.rect(surface, col, (px - 7, py - 2, 14, 5))
        else:
            pts = [(px + 2, py - 8), (px - 5, py + 1), (px, py + 1), (px - 2, py + 8), (px + 5, py - 1), (px, py - 1)]
            pygame.draw.polygon(surface, col, pts)

    # Cyber-Gun Bullets & Piercing Rail Trails
    for bullet in engine.bullets:
        bx, by = int(bullet.pos.x), int(bullet.pos.y)
        r = max(3, int(bullet.radius))
        if bullet.piercing and bullet.vel.length_squared() > 1e-3:
            dir_b = bullet.vel.normalize()
            tail = bullet.pos - dir_b * 34.0
            pygame.draw.line(surface, bullet.color, (int(tail.x), int(tail.y)), (bx, by), r * 2)
            pygame.draw.line(surface, config.WHITE, (int(tail.x), int(tail.y)), (bx, by), 3)
        else:
            pygame.draw.circle(surface, bullet.color, (bx, by), r + 3)
            pygame.draw.circle(surface, config.WHITE, (bx, by), max(2, r // 2))

    # Projectiles
    for proj in engine.projectiles:
        pos = (int(proj.pos.x), int(proj.pos.y))
        pygame.draw.circle(surface, config.VIOLET, pos, int(proj.radius + 4))
        pygame.draw.circle(surface, config.SAKURA_PINK, pos, int(proj.radius))

    # Enemies
    for enemy in engine.enemies:
        pos = (int(enemy.pos.x), int(enemy.pos.y))
        ring_color = (
            config.CRIMSON
            if enemy.is_boss
            else config.VIOLET
            if enemy.kind == "orbiter"
            else config.GOLD
            if enemy.kind == "blade_dasher"
            else config.CRIMSON
        )
        if enemy.is_telegraphing or enemy.is_boss:
            pygame.draw.circle(surface, config.GOLD, pos, int(enemy.radius + 10), 2)
        pygame.draw.circle(surface, ring_color, pos, int(enemy.radius + 4), 3 if enemy.is_boss else 2)
        if drone_sprite is not None:
            sprite = (
                pygame.transform.smoothscale(drone_sprite, (72, 72))
                if enemy.is_boss
                else drone_sprite
            )
            rect = sprite.get_rect(center=pos)
            surface.blit(sprite, rect)
        else:
            pygame.draw.circle(surface, (43, 12, 36) if enemy.is_boss else (28, 18, 48), pos, int(enemy.radius))
            eye_r = 5 if enemy.is_boss else 3
            pygame.draw.circle(surface, ring_color, (pos[0] - 6, pos[1] - 2), eye_r)
            pygame.draw.circle(surface, ring_color, (pos[0] + 6, pos[1] - 2), eye_r)
        if enemy.max_hp > 1 and enemy.hp < enemy.max_hp and not enemy.is_boss:
            bw, bh = 32, 4
            bx = pos[0] - bw // 2
            by = pos[1] - int(enemy.radius) - 12
            pygame.draw.rect(surface, config.HUD_DARK, (bx, by, bw, bh))
            pygame.draw.rect(surface, config.GOLD, (bx, by, int(bw * max(0.0, enemy.hp / enemy.max_hp)), bh))

    # Afterimages
    for aft in effects.afterimages:
        pygame.draw.circle(
            surface,
            aft.color,
            (int(aft.pos.x), int(aft.pos.y)),
            config.PLAYER_RADIUS + 4,
            2,
        )

    # Players
    for player in engine.players.values():
        if not player.alive:
            if engine.is_pvp and player.respawn_timer > 0.0:
                txt = small_font.render(f"Respawn {player.respawn_timer:.1f}s", True, player.color)
                surface.blit(txt, txt.get_rect(center=(int(player.pos.x), int(player.pos.y))))
            continue

        if player.is_slashing:
            progress = 1.0 - (player.slash_timer / config.SLASH_DURATION)
            effects.draw_katana_slash(
                surface, player.pos, player.slash_dir, progress, color=player.color
            )

        pos = (int(player.pos.x), int(player.pos.y))
        if player.overdrive_timer > 0.0:
            pygame.draw.circle(surface, config.GOLD, pos, int(player.radius + 10), 2)
        pygame.draw.circle(surface, player.color, pos, int(player.radius + 5), 3)

        if hero_sprite is not None:
            sprite = (
                pygame.transform.flip(hero_sprite, True, False)
                if player.facing.x < 0
                else hero_sprite
            )
            surface.blit(sprite, sprite.get_rect(center=pos))
        else:
            pygame.draw.circle(surface, (18, 25, 56), pos, int(player.radius))
            pygame.draw.rect(surface, player.color, (pos[0] - 10, pos[1] - 4, 20, 5))

        name_txt = small_font.render(player.name, True, player.color)
        surface.blit(name_txt, name_txt.get_rect(center=(pos[0], pos[1] - 34)))

        pip_w, gap = 10, 3
        total_w = config.PLAYER_MAX_HP * pip_w + (config.PLAYER_MAX_HP - 1) * gap
        start_x = pos[0] - total_w // 2
        for i in range(config.PLAYER_MAX_HP):
            pip_color = player.color if i < player.hp else (45, 52, 85)
            pygame.draw.rect(surface, pip_color, (start_x + i * (pip_w + gap), pos[1] - 26, pip_w, 4))


def draw_hud_and_overlays(
    surface: pygame.Surface,
    engine: GameEngine,
    hud_font: pygame.font.Font,
    title_font: pygame.font.Font,
    small_font: pygame.font.Font,
) -> None:
    """Render top scoreboard HUD and Title / Pause / Game Over overlays."""
    pygame.draw.rect(surface, config.HUD_DARK, (0, 0, config.WIDTH, 44))
    pygame.draw.line(surface, config.CYAN, (0, 44), (config.WIDTH, 44), 1)

    left_label = (
        f"PVP DUEL • FIRST TO {engine.pvp_kill_limit} KILLS • {engine.elapsed:.1f}s"
        if engine.is_pvp
        else f"WAVE {engine.wave} • {engine.elapsed:.1f}s"
    )
    surface.blit(hud_font.render(left_label, True, config.CYAN), (16, 11))

    rx = config.WIDTH - 16
    for player in reversed(list(engine.players.values())):
        stat = (
            f"{player.name}: {player.kills}K ({player.score}pt)"
            if engine.is_pvp
            else f"{player.name}: {player.score}pt x{player.combo}"
        )
        txt = hud_font.render(stat, True, player.color)
        rx -= txt.get_width()
        surface.blit(txt, (rx, 11))
        rx -= 20

    # Active Boss HP Bar (Oni Shogun)
    boss = next((e for e in engine.enemies if e.is_boss), None)
    if boss is not None:
        bar_w, bar_h = 360, 14
        bx, by = (config.WIDTH - bar_w) // 2, 62
        ratio = max(0.0, min(1.0, boss.hp / max(1, boss.max_hp)))
        pygame.draw.rect(surface, config.HUD_DARK, (bx - 4, by - 18, bar_w + 8, bar_h + 22))
        pygame.draw.rect(surface, config.CRIMSON, (bx - 4, by - 18, bar_w + 8, bar_h + 22), 1)
        b_lbl = small_font.render(f"ONI SHOGUN BOSS • {boss.hp}/{boss.max_hp} HP", True, config.CRIMSON)
        surface.blit(b_lbl, b_lbl.get_rect(center=(config.WIDTH // 2, by - 9)))
        pygame.draw.rect(surface, (45, 16, 28), (bx, by, bar_w, bar_h))
        pygame.draw.rect(surface, config.CRIMSON if ratio > 0.35 else config.GOLD, (bx, by, int(bar_w * ratio), bar_h))

    # Active Gun Tier HUD Badge (bottom bar)
    players_list = list(engine.players.values())
    if players_list:
        p1 = players_list[0]
        if p1.has_gun:
            tier = config.WEAPON_BY_KEY.get(p1.weapon_key, config.WEAPON_TIERS[0])
            badge_txt = f"GUN LV.{p1.weapon_level} {tier['name'].upper()}"
            badge_col = tier["color"]
        else:
            badge_txt = f"SWORD ONLY • {max(0, 3 - engine.kills)} KILLS TO UNLOCK GUN"
            badge_col = config.CYAN
        if p1.overdrive_timer > 0.0:
            badge_txt += f" • OVERDRIVE {p1.overdrive_timer:.1f}s"
        b_surf = small_font.render(badge_txt, True, badge_col)
        pygame.draw.rect(surface, config.HUD_DARK, (14, config.HEIGHT - 36, b_surf.get_width() + 16, 24))
        pygame.draw.rect(surface, badge_col, (14, config.HEIGHT - 36, b_surf.get_width() + 16, 24), 1)
        surface.blit(b_surf, (22, config.HEIGHT - 32))
        if len(players_list) > 1:
            p2 = players_list[1]
            if p2.has_gun:
                t2 = config.WEAPON_BY_KEY.get(p2.weapon_key, config.WEAPON_TIERS[0])
                p2_txt = f"P2: GUN LV.{p2.weapon_level} {t2['name'].upper()}"
                p2_col = t2["color"]
            else:
                p2_txt = "P2: SWORD ONLY"
                p2_col = config.SAKURA_PINK
            p2_surf = small_font.render(p2_txt, True, p2_col)
            rx2 = config.WIDTH - p2_surf.get_width() - 30
            pygame.draw.rect(surface, config.HUD_DARK, (rx2, config.HEIGHT - 36, p2_surf.get_width() + 16, 24))
            pygame.draw.rect(surface, p2_col, (rx2, config.HEIGHT - 36, p2_surf.get_width() + 16, 24), 1)
            surface.blit(p2_surf, (rx2 + 8, config.HEIGHT - 32))

    if engine.state == STATE_TITLE:
        overlay = pygame.Surface((config.WIDTH, config.HEIGHT), pygame.SRCALPHA)
        overlay.fill((7, 9, 22, 180))
        surface.blit(overlay, (0, 0))
        t1 = title_font.render("NEON RONIN", True, config.CYAN)
        t2 = hud_font.render(f"Mode: {engine.mode.upper()} — Press SPACE or ENTER to Start", True, config.WHITE)
        t3 = small_font.render(f"Created by {config.CREATOR_NAME}", True, config.CYAN)
        surface.blit(t1, t1.get_rect(center=(config.WIDTH // 2, config.HEIGHT // 2 - 28)))
        surface.blit(t2, t2.get_rect(center=(config.WIDTH // 2, config.HEIGHT // 2 + 24)))
        surface.blit(t3, t3.get_rect(center=(config.WIDTH // 2, config.HEIGHT // 2 + 58)))
    elif engine.state == STATE_PAUSED:
        overlay = pygame.Surface((config.WIDTH, config.HEIGHT), pygame.SRCALPHA)
        overlay.fill((7, 9, 22, 160))
        surface.blit(overlay, (0, 0))
        t1 = title_font.render("PAUSED", True, config.CYAN)
        t2 = small_font.render("Press P to resume", True, config.WHITE)
        surface.blit(t1, t1.get_rect(center=(config.WIDTH // 2, config.HEIGHT // 2 - 16)))
        surface.blit(t2, t2.get_rect(center=(config.WIDTH // 2, config.HEIGHT // 2 + 24)))
    elif engine.state == STATE_GAME_OVER:
        overlay = pygame.Surface((config.WIDTH, config.HEIGHT), pygame.SRCALPHA)
        overlay.fill((7, 9, 22, 185))
        surface.blit(overlay, (0, 0))
        if engine.winner and engine.winner in engine.players:
            msg = f"{engine.players[engine.winner].name} WINS!"
            col = config.GOLD
        else:
            msg = "GAME OVER"
            col = config.SAKURA_PINK
        t1 = title_font.render(msg, True, col)
        t2 = hud_font.render("Press R or SPACE to Play Again", True, config.CYAN)
        t3 = small_font.render(f"Created by {config.CREATOR_NAME}", True, config.WHITE)
        surface.blit(t1, t1.get_rect(center=(config.WIDTH // 2, config.HEIGHT // 2 - 22)))
        surface.blit(t2, t2.get_rect(center=(config.WIDTH // 2, config.HEIGHT // 2 + 24)))
        surface.blit(t3, t3.get_rect(center=(config.WIDTH // 2, config.HEIGHT // 2 + 58)))


def read_pygame_inputs(
    engine: GameEngine,
    keys: pygame.key.ScancodeWrapper,
    mouse_buttons: tuple[bool, bool, bool],
    mouse_pos: tuple[int, int],
    p1_cycle: bool = False,
    p2_cycle: bool = False,
) -> dict[str, PlayerInput]:
    """Build per-player PlayerInput dictionary from keyboard and mouse state."""
    is_2p = engine.mode in {"local_coop", "local_pvp"}

    p1x = float(keys[pygame.K_d]) - float(keys[pygame.K_a])
    p1y = float(keys[pygame.K_s]) - float(keys[pygame.K_w])
    if not is_2p:
        p1x += float(keys[pygame.K_RIGHT]) - float(keys[pygame.K_LEFT])
        p1y += float(keys[pygame.K_DOWN]) - float(keys[pygame.K_UP])
    p1x = max(-1.0, min(1.0, p1x))
    p1y = max(-1.0, min(1.0, p1y))

    mouse_left = bool(mouse_buttons[0])
    mouse_right = bool(mouse_buttons[2])
    p1_dash = bool(keys[pygame.K_SPACE] or keys[pygame.K_LSHIFT])
    p1_attack = bool(keys[pygame.K_f]) or mouse_right
    p1_shoot = bool(keys[pygame.K_g]) or mouse_left
    aim_x: float | None = None
    aim_y: float | None = None
    if not is_2p:
        p1_dash = p1_dash or bool(keys[pygame.K_RSHIFT])
        p1_attack = p1_attack or bool(keys[pygame.K_j])
    if (mouse_left or mouse_right) and "p1" in engine.players:
        p1 = engine.players["p1"]
        aim_x = float(mouse_pos[0]) - p1.pos.x
        aim_y = float(mouse_pos[1]) - p1.pos.y

    inputs: dict[str, PlayerInput] = {
        "p1": PlayerInput(
            move_x=p1x,
            move_y=p1y,
            dash=p1_dash,
            attack=p1_attack,
            aim_x=aim_x,
            aim_y=aim_y,
            shoot=p1_shoot,
            cycle_weapon=p1_cycle,
        )
    }

    if is_2p:
        p2x = float(keys[pygame.K_RIGHT]) - float(keys[pygame.K_LEFT])
        p2y = float(keys[pygame.K_DOWN]) - float(keys[pygame.K_UP])
        p2_dash = bool(keys[pygame.K_RSHIFT])
        p2_attack = bool(keys[pygame.K_RETURN] or keys[pygame.K_m])
        p2_shoot = bool(keys[pygame.K_SLASH] or keys[pygame.K_PERIOD])
        inputs["p2"] = PlayerInput(
            move_x=p2x,
            move_y=p2y,
            dash=p2_dash,
            attack=p2_attack,
            shoot=p2_shoot,
            cycle_weapon=p2_cycle,
        )
    return inputs


def run_game(
    mode: str = "solo",
    *,
    headless: bool = False,
    duration: float | None = None,
    autoplay: bool = False,
    seed: int | None = None,
) -> dict:
    """Run the Neon Ronin desktop Pygame loop and return final engine snapshot."""
    if headless:
        os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
        os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

    pygame.init()
    flags = 0 if headless else pygame.DOUBLEBUF
    screen = pygame.display.set_mode((config.WIDTH, config.HEIGHT), flags)
    pygame.display.set_caption(f"Neon Ronin ({mode.upper()}) — Created by {config.CREATOR_NAME}")
    world_surface = pygame.Surface((config.WIDTH, config.HEIGHT))

    clock = pygame.time.Clock()
    title_font = pygame.font.SysFont("consolas", 46, bold=True)
    hud_font = pygame.font.SysFont("consolas", 20, bold=True)
    small_font = pygame.font.SysFont("consolas", 15, bold=True)

    bg_sprite = load_sprite("bg_cyber_dojo.png", (config.WIDTH, config.HEIGHT))
    hero_sprite = load_sprite("hero_ronin.png", (50, 50))
    drone_sprite = load_sprite("drone_enemy.png", (48, 48))

    engine_mode = {"solo": "solo", "coop": "local_coop", "pvp": "local_pvp"}[mode]
    engine = GameEngine(mode=engine_mode, seed=seed)
    engine.start_new_run()
    effects = EffectsManager()
    sound = SoundBank(enabled=not headless)

    running = True
    sim_time = 0.0
    try:
        while running:
            dt = (1.0 / config.FPS) if headless else min(0.05, clock.tick(config.FPS) / 1000.0)
            sim_time += dt

            p1_cycle = False
            p2_cycle = False
            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    running = False
                elif event.type == pygame.KEYDOWN:
                    if event.key == pygame.K_ESCAPE:
                        running = False
                    elif event.key == pygame.K_p:
                        engine.toggle_pause()
                    elif event.key == pygame.K_q:
                        p1_cycle = True
                    elif event.key == pygame.K_COMMA:
                        p2_cycle = True
                    elif event.key == pygame.K_r or (
                        engine.state in {STATE_TITLE, STATE_GAME_OVER}
                        and event.key in {pygame.K_SPACE, pygame.K_RETURN}
                    ):
                        engine.start_new_run()
                        effects.reset()

            if engine.state == STATE_PLAYING:
                if autoplay:
                    inputs = {
                        pid: compute_ai_player_input(engine, player_id=pid)
                        for pid in engine.players
                    }
                else:
                    keys = pygame.key.get_pressed()
                    mouse_buttons = pygame.mouse.get_pressed(num_buttons=3)
                    mouse_pos = pygame.mouse.get_pos()
                    inputs = read_pygame_inputs(
                        engine, keys, mouse_buttons, mouse_pos,
                        p1_cycle=p1_cycle, p2_cycle=p2_cycle,
                    )

                events = engine.update_multiplayer(dt, inputs)
                for ev in events:
                    ev_type = ev["type"]
                    sound.play(ev_type)
                    if ev_type == "kill":
                        col = config.GOLD if ev.get("is_boss") else config.CRIMSON
                        effects.spawn_burst(Vector2(ev["x"], ev["y"]), col, 30 if ev.get("is_boss") else 18, 250)
                        effects.spawn_popup(Vector2(ev["x"], ev["y"] - 12), f"+{ev['points']}", config.GOLD)
                        effects.trigger_shake(10.0 if ev.get("is_boss") else 6.0, 0.22 if ev.get("is_boss") else 0.14)
                    elif ev_type == "shoot":
                        tier = config.WEAPON_BY_KEY.get(ev.get("weapon_key", ""), config.WEAPON_TIERS[0])
                        effects.spawn_muzzle_flash(
                            Vector2(ev["x"], ev["y"]),
                            Vector2(ev.get("dx", 1.0), ev.get("dy", 0.0)),
                            tier["color"],
                        )
                    elif ev_type == "enemy_hit":
                        effects.spawn_burst(Vector2(ev["x"], ev["y"]), config.GOLD, 8, 160)
                    elif ev_type == "level_up":
                        effects.spawn_burst(Vector2(ev["x"], ev["y"]), config.CYAN, 20, 260)
                        effects.spawn_popup(Vector2(ev["x"], ev["y"] - 24), f"GUN LV.{ev.get('weapon_level', 2)}!", config.CYAN)
                    elif ev_type == "powerup":
                        is_heal = ev.get("kind") == "heal"
                        col = (92, 242, 165) if is_heal else config.GOLD
                        effects.spawn_burst(Vector2(ev["x"], ev["y"]), col, 16, 210)
                        effects.spawn_popup(Vector2(ev["x"], ev["y"] - 14), "SHIELD +1" if is_heal else "OVERDRIVE x2!", col)
                    elif ev_type == "boss":
                        effects.spawn_popup(Vector2(config.WIDTH / 2, 120), "ONI SHOGUN APPROACHES!", config.CRIMSON)
                        effects.trigger_shake(8.0, 0.28)
                    elif ev_type == "wave_up":
                        effects.spawn_popup(Vector2(config.WIDTH / 2, 95), f"WAVE {ev.get('wave', engine.wave)}!", config.GOLD)
                    elif ev_type == "orb":
                        effects.spawn_burst(Vector2(ev["x"], ev["y"]), config.GOLD, 12, 180)
                        effects.spawn_popup(Vector2(ev["x"], ev["y"] - 12), f"+{ev['points']}", config.CYAN)
                    elif ev_type in {"hit", "pvp_hit"}:
                        effects.spawn_burst(Vector2(ev["x"], ev["y"]), config.CRIMSON, 18, 240)
                        effects.trigger_shake(10.0, 0.22)
                    elif ev_type == "deflect":
                        effects.spawn_burst(Vector2(ev["x"], ev["y"]), config.CYAN, 10, 170)

                for p in engine.players.values():
                    if p.is_dashing:
                        effects.spawn_afterimage(p.pos, p.facing.x >= 0, p.color)

            effects.update(dt)
            draw_grid_bg(world_surface, bg_sprite)
            effects.draw_dash_speedlines(
                world_surface, any(p.is_dashing for p in engine.players.values())
            )
            effects.draw_particles(world_surface)
            draw_entities(world_surface, engine, effects, hero_sprite, drone_sprite, small_font)
            effects.draw_popups(world_surface, small_font)
            draw_hud_and_overlays(world_surface, engine, hud_font, title_font, small_font)

            ox, oy = effects.get_shake_offset()
            screen.fill(config.BG_VOID)
            screen.blit(world_surface, (ox, oy))
            pygame.display.flip()

            if duration is not None and sim_time >= duration:
                running = False
    finally:
        pygame.quit()

    return engine.to_snapshot()


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Neon Ronin Desktop Pygame Launcher")
    parser.add_argument(
        "--mode",
        choices=["solo", "coop", "pvp"],
        default="solo",
        help="Game mode: solo (1P), coop (2P Local Co-op), or pvp (2P Local PvP).",
    )
    parser.add_argument("--headless", action="store_true", help="Run without opening a visible window.")
    parser.add_argument("--duration", type=float, default=None, help="Stop automatically after N seconds.")
    parser.add_argument("--autoplay", action="store_true", help="Enable built-in AI pilot for all players.")
    parser.add_argument("--seed", type=int, default=None, help="Optional RNG seed.")
    return parser.parse_args(argv)


if __name__ == "__main__":
    args = parse_args()
    run_game(
        mode=args.mode,
        headless=args.headless,
        duration=args.duration,
        autoplay=args.autoplay,
        seed=args.seed,
    )
