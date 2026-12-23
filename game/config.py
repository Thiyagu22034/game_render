"""Configuration constants and anime neon palette for Neon Ronin."""

CREATOR_NAME = "Thiyagu"

WIDTH = 960
HEIGHT = 720
FPS = 60
ARENA_MARGIN = 52

# Anime Cyber-Dojo Color Palette
BG_VOID = (10, 12, 28)
CYAN = (0, 240, 255)
SAKURA_PINK = (255, 79, 163)
GOLD = (255, 209, 102)
CRIMSON = (255, 70, 95)
VIOLET = (176, 110, 255)
WHITE = (244, 247, 255)
HUD_DARK = (12, 16, 36)

PLAYER_COLORS = [CYAN, SAKURA_PINK, GOLD, VIOLET]

# Player Physics & Katana Flash Dash
PLAYER_RADIUS = 19
PLAYER_ACCEL = 2300.0
PLAYER_MAX_SPEED = 360.0
PLAYER_FRICTION = 7.5
PLAYER_MAX_HP = 3
DASH_SPEED = 860.0
DASH_DURATION = 0.16
DASH_COOLDOWN = 0.95
HIT_INVULN_DURATION = 1.15

# Katana Sword Slash
SLASH_DURATION = 0.16
SLASH_COOLDOWN = 0.28
SLASH_RANGE = 92.0
SLASH_ARC_COS = 0.15
ENEMY_KILL_SCORE = 150
PVP_HIT_SCORE = 250
PVP_KILL_LIMIT = 3
PVP_RESPAWN_DELAY = 1.8

# Waves, Leveling & Scoring
WAVE_INTERVAL = 12.0
ORB_BASE_SCORE = 100
MAX_COMBO = 8
COMBO_TIMEOUT = 4.2
# Total co-op/solo kills required to reach Level 1, 2, 3, 4, 5
LEVEL_KILL_THRESHOLDS: list[int] = [0, 3, 8, 15, 24]

# Level-Based Cyber Guns (Level 1 is Katana-Only; Guns unlock starting at Level 2!)
KATANA_ONLY_META: dict = {
    "level": 0,
    "key": "katana_only",
    "name": "Katana Only (Lv.2 Unlocks Gun)",
    "damage": 0,
    "pellets": 0,
    "cooldown": 0.0,
    "speed": 0.0,
    "piercing": False,
    "spread": 0.0,
    "color": CYAN,
}

WEAPON_TIERS: list[dict] = [
    {
        "level": 1,
        "key": "pulse_pistol",
        "name": "Pulse Pistol",
        "unlock_level": 2,
        "damage": 1,
        "pellets": 1,
        "cooldown": 0.34,
        "speed": 540.0,
        "piercing": False,
        "spread": 0.0,
        "color": CYAN,
    },
    {
        "level": 2,
        "key": "twin_sakura",
        "name": "Twin Sakura Blaster",
        "unlock_level": 3,
        "damage": 1,
        "pellets": 2,
        "cooldown": 0.30,
        "speed": 580.0,
        "piercing": False,
        "spread": 0.14,
        "color": SAKURA_PINK,
    },
    {
        "level": 3,
        "key": "tri_scatter",
        "name": "Tri-Shot Scatter Cannon",
        "unlock_level": 4,
        "damage": 1,
        "pellets": 3,
        "cooldown": 0.36,
        "speed": 600.0,
        "piercing": False,
        "spread": 0.22,
        "color": GOLD,
    },
    {
        "level": 4,
        "key": "rail_overdrive",
        "name": "Rail Katana Overdrive",
        "unlock_level": 5,
        "damage": 2,
        "pellets": 3,
        "cooldown": 0.32,
        "speed": 740.0,
        "piercing": True,
        "spread": 0.16,
        "color": VIOLET,
    },
]
WEAPON_BY_KEY: dict[str, dict] = {w["key"]: w for w in WEAPON_TIERS}
WEAPON_BY_LEVEL: dict[int, dict] = {w["level"]: w for w in WEAPON_TIERS}

# Boss Waves, Bullets & Powerups
BOSS_WAVE_INTERVAL = 4
BOSS_BASE_HP = 10
BOSS_KILL_SCORE = 1000
OVERDRIVE_DURATION = 6.0
BULLET_RADIUS = 6.0
BULLET_LIFE = 1.6
POWERUP_RADIUS = 14.0
POWERUP_LIFE = 10.0
