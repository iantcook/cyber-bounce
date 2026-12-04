"""CYBER BOUNCE - a sci-fi brick breaker for Pygame Zero.

Rogue drones have built fortresses in orbit. Aim your plasma orb, launch it
off your hover-paddle, and bounce it through their defences. A sector is
cleared when every drone is destroyed. Break more of the blocks before the
last drone falls to earn more stars.

Controls
    Left-Right / A-D   move the paddle
    Mouse position             aim (while the orb is docked)
    Click / Space              launch the orb
    Space (as the orb lands)   PERFECT BOUNCE - charges the orb: a bit faster
                               and double damage until it next hits the paddle
    Click / Up / W / Enter     fire the beam (once you've caught one)
    P                          pause
    Esc                        quit to title

Run with:  python3 cyber_bounce.py
"""

import json
import math
import os
import random
import threading

# Must come before "import pgzrun", which overwrites __file__.
HIGH_SCORE_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                               "high_score.json")

import pygame
import pgzrun
from pygame import Rect
try:
    import numpy as np             # for composing the music
except ImportError:
    np = None

WIDTH = 960
HEIGHT = 720
TITLE = "Cyber Bounce"

# ---------------------------------------------------------------- palette ---
BG = (6, 4, 18)
CYAN = (0, 235, 255)
PINK = (255, 50, 180)
PURPLE = (150, 70, 255)
YELLOW = (255, 220, 60)
ORANGE = (255, 130, 30)
GREEN = (60, 255, 140)
WHITE = (240, 240, 255)
GREY = (120, 125, 150)
RED = (255, 60, 70)

# ------------------------------------------------------------------ grid ---
COLS = 12
CELL_W = 72
CELL_H = 34
GRID_LEFT = (WIDTH - COLS * CELL_W) // 2
GRID_TOP = 90

# ---------------------------------------------------------------- tuning ---
PADDLE_Y = HEIGHT - 52
PADDLE_W = 124
PADDLE_W_WIDE = 300
PADDLE_H = 16
PADDLE_SPEED = 720
BALL_R = 9
BALL_SPEED = 430
BALL_SPEED_MAX = 660
MAX_AIM = math.radians(72)        # launch angle limit either side of vertical
POWERUP_CHANCE = 0.20

# Perfect bounce: tap Space within this many seconds of the orb hitting the
# paddle (before or after) to charge it. A charged orb is a little faster and
# deals double damage until it next touches the paddle. Blocks it destroys are
# also more likely to drop a capsule.
PERFECT_WINDOW = 0.05
PERFECT_LOCKOUT = 0.35            # mashing penalty after a mistimed tap
PERFECT_SPEED_BOOST = 1.05
PERFECT_SPEED_MAX = BALL_SPEED_MAX * PERFECT_SPEED_BOOST
PERFECT_DAMAGE = 2
PERFECT_POWERUP_CHANCE = 0.40     # capsule chance for blocks it destroys
PERFECT_BONUS = 30
PERFECT_CHIME_NOTES = ("G4", "E5")
PERFECT_CHIME_TIME = 0.12
PERFECT_CHIME_VOLUME = 0.3        # 0 is silent, 1 is as loud as other sounds
START_LIVES = 3
STUCK_TIME = 8.0                  # an orb that achieves nothing for this long is nudged

# Beam power-up: a beam straight up from the paddle that follows it while it
# lasts. It passes through everything and destroys every block it touches
# except armour and drones. Orbs in play pause only while the beam is firing.
BEAM_WIDTH = 30
BEAM_TIME = 0.5                   # how many seconds the beam lasts
BEAM_FADE = 0.15                  # it fades out over the end of that time
BEAM_MAX_SHOTS = 3

# Drones take turns firing at the paddle. A hit jams (shrinks) it for a moment.
DRONE_FIRE_GAP = (5.0, 2.8)       # seconds between shots: first sector, last
DRONE_CHARGE = 0.7                # the drone's eye flares this long beforehand
DRONE_BOLT_SPEED = 200
DRONE_JAM_TIME = 2.0

# Gravitator power-up: orbs fall upwards, so few of them reach the paddle.
GRAVITY = 700                     # upward pull, in pixels per second squared
GRAVITY_TIME = 10.0

# The Eye Of Chaos: the boss of the last sector. It sweeps from side to side, speeds
# up and fires more as it loses health, and its bolts jam (shrink) the paddle.
BOSS_HP = 40
BOSS_POINTS = 1000
BOSS_W, BOSS_H = 200, 76
BOSS_TOP = 92
BOSS_SWAY = 300                   # how far it moves either side of centre
BOSS_HIT_GAP = 0.1                # shortest time between two hits
# one entry per phase: sway speed, seconds between volleys, bolts per volley
BOSS_PHASES = ((0.45, 3.0, 1), (0.6, 2.4, 2), (0.8, 2.0, 3))
# attacks it picks from in each phase (it uses each once before repeating)
#   volley  bolts aimed at the paddle      seeker  homing orb you can shoot down
#   rain    falling bolts with a safe gap  warp    beam that teleports orbs
#   shield  soaks up the next few hits
BOSS_ATTACKS = (("volley", "volley", "seeker"),
                ("volley", "seeker", "rain", "warp"),
                ("volley", "seeker", "rain", "warp", "shield"))
BOLT_SPEED = 250
RAIN_SPEED = 220
RAIN_COLUMNS = 8                  # two neighbouring columns are left safe
SEEKER_SPEED = 150
SEEKER_R = 12
SEEKER_POINTS = 50
WARP_W = 70                       # warp beams also jam the paddle
WARP_WARN = 1.1                   # seconds of warning before it fires
WARP_FIRE = 0.5
SHIELD_HITS = 2
SHIELD_TIME = 5.0
JAM_GUARD = 2.0                   # can't be jammed again for this long after
JAM_TIME = 4.0
JAM_PADDLE_W = 50

# Dread Borax: a big ball that bounces around the stage and jams the paddle if
# it hits it. Hit the weak spot on its back to hurt it a little and stun it. While
# it's stunned, it can be hurt from anywhere, and by much more.
BORAX_HP = 12
BORAX_POINTS = 600
BORAX_R = 48
BORAX_SPEED = (120, 140, 160)     # one for each phase
BORAX_SPIN = (1.0, 1.15, 1.3)     # how fast it spins, in radians a second
BORAX_WEAK = math.radians(80)     # half the width of the weak spot
BORAX_BACK_DAMAGE = 1             # damage from the hit that stuns it
BORAX_STUN_DAMAGE = 2             # each hit on it counts this many times
BORAX_STUN = 15.0
BORAX_JAM_TIME = 1.5              # how long hitting the paddle jams it
BORAX_FIRE_GAP = (0, 4.0, 3.4)    # seconds between shots; it doesn't in phase 1
BORAX_SEEKER = 0.2                # chance a phase 3 shot is a seeker

# Mechanoth: a giant spider with a shield that stops everything while it's on a
# wall, where it crawls up and down. It jumps to the other wall every so often,
# and can be hurt on the way.
# In phase 3 every jump also starts a rain attack.
MECH_HP = 15
MECH_POINTS = 800
MECH_JUMP_DAMAGE = 2              # each hit on it counts this many times
MECH_R = 56
MECH_SHIELD_R = 72
MECH_JUMP_GAP = 7.0               # seconds from one jump to the next
MECH_CROUCH = 1.0                 # it crouches this long before jumping
MECH_JUMP = 2.8                   # how long a jump lasts
MECH_CRAWL = (60, 80, 100)        # how fast it crawls up and down a wall, per phase
MECH_CRAWL_RANGE = (150, 420)     # the highest and lowest it goes on a wall
MECH_STEP = 34                    # how far it crawls with each step of its legs
MECH_FIRE_GAP = (2.4, 2.1, 1.8)   # seconds between attacks, for each phase
MECH_ATTACKS = (("bolt",),
                ("bolt", "bolt", "seeker"),
                ("bolt", "bolt", "seeker", "warp"))

# Stars for clearing a sector, by the share of breakable blocks destroyed
# (armour doesn't count). Below the lowest threshold you still get 1 star.
STAR_THRESHOLDS = ((3, 0.90), (2, 0.60))

# Block legend for level maps:
#   .  empty      g  glass (1 hit)      s  steel (3 hits)
#   x  armour (unbreakable)             c  plasma core (explodes)
#   D  drone - the targets you must destroy to clear the sector
BLOCK_TYPES = {
    "g": {"hp": 1, "points": 10, "color": CYAN},
    "s": {"hp": 3, "points": 30, "color": PURPLE},
    "x": {"hp": -1, "points": 0, "color": GREY},
    "c": {"hp": 1, "points": 25, "color": ORANGE},
    "D": {"hp": 2, "points": 100, "color": PINK},
}

LEVELS = [
    {
        "name": "SECTOR 1 // OUTPOST",
        "map": [
            "............",
            "....gggg....",
            "...gDggggD..",
            "...gggggggg.",
            "............",
            "..gg..gg..gg",
        ],
    },
    {
        "name": "SECTOR 2 // BARRICADE",
        "map": [
            "....D..D....",
            "s..........s",
            "s.D..DD..D.s",
            "sssscsscssss",
            "..sggggggs..",
        ]
    },
    {
        "name": "SECTOR 3 // STEEL GRID",
        "map": [
            "ssssssssssss",
            "g.D.g..g.D.g",
            "gggggggggggg",
            "..c......c..",
            "gg.gg..gg.gg",
        ],
    },
    {
        "name": "SECTOR 4 // RELAY STATION",
        "map": [
            "..D......D..",
            ".ggg....ggg.",
            ".gsg.DD.gsg.",
            ".gsggggggsg.",
            ".ggg.cc.ggg.",
            "..s......s..",
        ],
    },
    {
        "name": "SECTOR 5 // COMMAND CENTER",
        "map": [
            "x..DssssD..x",
            "x.sggccggs.x",
            "..sgDggDgs..",
            "..sggssggs..",
            "...ssxxss...",
            "gg........gg",
        ],
    },
    {
        "name": "SECTOR 6 // DREAD BORAX",
        "boss": "borax",
        "map": [
            "gg.s....s.gg",
            "g..x....x..g",
            "............",
            ".sg......gs.",
            "xc........cx",
            "............",
            "x..gg..gg..x",
        ],
    },
    {
        "name": "SECTOR 7 // CROSSFIRE",
        "map": [
            "D....cc....D",
            ".ss.gggg.ss.",
            "..ssgDDgss..",
            "...gsccsg...",
            "..ssggggss..",
            ".gg......gg.",
        ],
    },
    {
        "name": "SECTOR 8 // O.S. CORE",
        "map": [
            ".Dc......cD.",
            "ggxxssssxxgg",
            "..xgD..Dgx..",
            "...cssssc...",
            ".xxx....xxx.",
            "..ss....ss..",
        ],
    },
    {
        "name": "SECTOR 9 // REACTOR",
        "map": [
            "............",
            ".x..xxxx..x.",
            ".x.gcDDcg.x.",
            ".x.gssssg.x.",
            "....gggg....",
            "D..........D",
        ],
    },
    {
        "name": "SECTOR 10 // MINEFIELD",
        "map": [
            "g.cDg..gDc.g",
            ".s.s.ss.s.s.",
            "D.g.s..s.g.D",
            ".s.D.ss.D.s.",
            "g.c.gccg.c.g",
            "..x......x..",
        ],
    },
    {
        "name": "SECTOR 11 // ARMADA",
        "map": [
            "x.D.D..D.D.x",
            "ssggggggggss",
            "ssgD....Dgss",
            "scggD..Dggcs",
            "sss.gggg.sss",
            ".x........x.",
            ".x........x.",
            ".x........x.",
        ],
    },
    {
        "name": "SECTOR 12 // MECHANOTH",
        "boss": "mechanoth",
        "map": [
            "..xgssssgx..",
            "...sgccgs...",
            "...xggggx...",
            "............",
            "............",
            "............",
            "............",
            "...ggxxgg...",
        ],
    },
    {
        "name": "SECTOR 13 // THE HIVE",
        "map": [
            "D.D.D..D.D.D",
            "cgcgcgcgcgcg",
            "ssssssssssss",
            "............",
            "xxx..xx..xxx",
        ],
    },
    {
        "name": "SECTOR 14 // GEMINI",
        "map": [
            "..ss....ss..",
            ".sggs..sggs.",
            "xgDDgccgDDgx",
            ".scgs..sgcs.",
            "..ss.DD.ss..",
            ".x..x..x..x.",
        ],
    },
    {
        "name": "SECTOR 15 // BULWARK",
        "map": [
            "..gDggggDg..",
            ".xx..cc..xx.",
            ".xDgg..ggDx.",
            ".xggs..sggx.",
            ".x..g..g..x.",
            "s..gggggg..s",
        ],
    },
    {
        "name": "SECTOR 16 // DRONE FACTORY",
        "map": [
            ".D.D.D.D.D..",
            "xxssssssxx..",
            "............",
            "...D.D.D.D.D",
            "ggxxsssssxxx",
            "ggxggggggxgg",
        ],
    },
    {
        "name": "SECTOR 17 // MOTHERSHIP",
        "map": [
            "....xDDx....",
            "...xscsscx..",
            "..ssgDggDss.",
            ".cgggggggggc",
            "x..x..x..x..",
            "..g..gg..g..",
        ],
    },
    {
        "name": "SECTOR 18 // THE EYE OF CHAOS",
        "boss": "eye",
        "map": [
            "............",
            "............",
            "............",
            "gs.gc..cg.sg",
            "x..gg..gg..x",
            "..gs.gg.sg..",
            "gg.xc..cx.gg",
            "xsg..gg..gsx",
        ],
    },
]

POWERUPS = {
    "multi": {"label": "OOO", "color": GREEN},
    "wide": {"label": "<>", "color": CYAN},
    "pierce": {"label": "^", "color": ORANGE},
    "life": {"label": "+1", "color": PINK},
    "beam": {"label": "||", "color": RED},
    "gravity": {"label": "G", "color": PURPLE},
}


# ================================================================ helpers ===
def sfx(note, duration=0.06):
    """Play a synthesised tone; silently skip if audio is unavailable."""
    try:
        tone.play(note, duration)
    except Exception:
        pass


def perfect_chime():
    """A quiet chord that sits on top of the paddle's C4 bounce note.

    Nothing else plays these notes at this length, so turning them down
    doesn't affect any other sound.
    """
    try:
        for note in PERFECT_CHIME_NOTES:
            sound = tone.create(note, PERFECT_CHIME_TIME)
            sound.set_volume(PERFECT_CHIME_VOLUME)
            sound.play()
    except Exception:
        pass


def clamp(value, low, high):
    return max(low, min(high, value))


def load_high_score():
    """Read the saved high score, or 0 if there isn't a usable one."""
    try:
        with open(HIGH_SCORE_PATH, encoding="utf-8") as score_file:
            value = json.load(score_file)["high_score"]
    except FileNotFoundError:
        save_high_score(0)
        return 0
    except (OSError, ValueError, KeyError, TypeError):
        return 0
    return value if type(value) is int and value > 0 else 0


def save_high_score(value):
    """Write via a temporary file so a crash can't leave a half-written save."""
    temp_path = HIGH_SCORE_PATH + ".tmp"
    try:
        with open(temp_path, "w", encoding="utf-8") as score_file:
            json.dump({"high_score": value}, score_file)
        os.replace(temp_path, HIGH_SCORE_PATH)
    except OSError:
        pass                       # the game still works if it can't save


_glow_cache = {}


def glow_surface(radius, color):
    """A soft radial glow, cached, for additive blending."""
    key = (radius, color)
    if key not in _glow_cache:
        # Additive blending ignores alpha, so fade the colour itself to black.
        surf = pygame.Surface((radius * 2, radius * 2))
        surf.fill((0, 0, 0))
        for r in range(radius, 0, -1):
            strength = 0.6 * (1 - r / radius) ** 2
            pygame.draw.circle(surf, shade(color, strength), (radius, radius), r)
        _glow_cache[key] = surf
    return _glow_cache[key]


def draw_glow(pos, radius, color):
    surf = glow_surface(radius, color)
    screen.surface.blit(surf, (pos[0] - radius, pos[1] - radius),
                        special_flags=pygame.BLEND_RGB_ADD)


def shade(color, factor):
    return tuple(clamp(int(c * factor), 0, 255) for c in color)


_drone_cache = {}


def drone_body(hurt):
    """The drone's armoured pod, arms and antenna, drawn at double size and
    smoothly scaled down. The eye and rotors are added on top."""
    if hurt in _drone_cache:
        return _drone_cache[hurt]
    half_w, half_h, scale = 40, 22, 2
    layer = pygame.Surface((half_w * 2 * scale, half_h * 2 * scale), pygame.SRCALPHA)

    def at(x, y):
        return (half_w + x) * scale, (half_h + y) * scale

    def poly(points, fill, edge=None, width=1):
        points = [at(*point) for point in points]
        pygame.draw.polygon(layer, fill, points)
        if edge:
            pygame.draw.polygon(layer, edge, points, width * scale)

    def line(start, end, color, width=1):
        pygame.draw.line(layer, color, at(*start), at(*end), width * scale)

    steel, dark, light = (74, 56, 108), (26, 18, 44), (140, 118, 184)
    trim = shade(PINK, 0.6 if hurt else 1.0)
    # arms out to the rotor housings
    for side in (-1, 1):
        poly([(side * 12, -4), (side * 28, -7), (side * 28, -3), (side * 12, 3)], steel, dark)
        line((side * 14, -3), (side * 26, -6), light)
        poly([(side * 26, -8), (side * 34, -8), (side * 33, 0), (side * 27, 0)], steel, trim)
        line((side * 30, -8), (side * 30, -11), light)
    # the pod
    pod = [(-17, -3), (-11, -11), (11, -11), (17, -3), (15, 6), (8, 11), (-8, 11), (-15, 6)]
    poly(pod, steel, dark, 2)
    poly([(-11, -11), (11, -11), (14, -6), (-14, -6)], light)          # a lit top plate
    poly([(-15, 6), (15, 6), (8, 11), (-8, 11)], dark)                 # its shadowed belly
    for x in (-5, -2, 1, 4):
        line((x, 8), (x + 1, 10), trim)                                  # cooling vents
    line((-17, -3), (-11, -11), trim)
    line((17, -3), (11, -11), trim)
    pygame.draw.circle(layer, dark, at(0, 0), 9 * scale)               # the eye socket
    pygame.draw.circle(layer, trim, at(0, 0), 9 * scale, scale)
    # its antenna
    line((5, -11), (7, -17), light)
    if hurt:                           # a cracked, scorched side panel
        poly([(-17, -3), (-12, -5), (-14, 2), (-15, 6)], dark)
        for points in (((-12, -9), (-9, -5), (-11, -1), (-8, 3)), ((-9, -5), (-5, -7))):
            for a, z in zip(points, points[1:]):
                line(a, z, (8, 2, 18), 2)
                line(a, z, ORANGE)
    body = pygame.transform.smoothscale(layer, (half_w * 2, half_h * 2))
    _drone_cache[hurt] = body
    return body


# ================================================================ classes ===
class Block:
    def __init__(self, kind, col, row):
        self.kind = kind
        spec = BLOCK_TYPES[kind]
        self.hp = spec["hp"]
        self.max_hp = spec["hp"]
        self.points = spec["points"]
        self.color = spec["color"]
        self.rect = Rect(GRID_LEFT + col * CELL_W + 3,
                         GRID_TOP + row * CELL_H + 2,
                         CELL_W - 6, CELL_H - 4)
        self.flash = 0.0
        self.charge = 0.0              # seconds until it fires, for drones
        self.phase = random.uniform(0, math.tau)
        if kind == "s":
            self.make_cracks(random.Random(col * 31 + row * 977 + 5))

    def make_cracks(self, rng):
        """Build this block's own crack pattern once, so it never flickers.

        cracks[0] shows after the first hit; cracks[1] is added after the
        second, along with chips knocked out of the edges.
        """
        r = self.rect
        self.cracks = ([], [])
        self.chips = []

        def jagged(start, end, wobble):
            (x0, y0), (x1, y1) = start, end
            length = math.hypot(x1 - x0, y1 - y0) or 1
            nx, ny = -(y1 - y0) / length, (x1 - x0) / length
            count = max(2, int(length / 5))
            points = [start]
            for i in range(1, count):
                t, off = i / count, rng.uniform(-wobble, wobble)
                points.append((clamp(x0 + (x1 - x0) * t + nx * off, r.left + 2, r.right - 3),
                               clamp(y0 + (y1 - y0) * t + ny * off, r.top + 2, r.bottom - 3)))
            points.append(end)
            return points

        # first hit: a fracture from edge to edge through an impact point
        hit = (r.centerx + rng.uniform(-12, 4), r.centery + rng.uniform(-4, 4))
        tilt = rng.choice((-1, 1)) * rng.uniform(6, 14)
        top = (hit[0] + tilt, r.top + 1)
        bottom = (hit[0] - tilt, r.bottom - 2)
        self.cracks[0].append(jagged(hit, top, 3.5))
        self.cracks[0].append(jagged(hit, bottom, 3.5))
        stub = rng.choice((-1, 1))
        self.cracks[0].append(jagged(hit, (hit[0] + stub * rng.uniform(12, 18),
                                           hit[1] + rng.uniform(-6, 6)), 2))

        # second hit: long cracks out to both sides, with forks
        for side, edge in ((-1, r.left + 1), (1, r.right - 2)):
            end = (edge, rng.uniform(r.top + 6, r.bottom - 7))
            main = jagged(hit, end, 4)
            self.cracks[1].append(main)
            fork = main[len(main) // 2]
            fork_y = rng.choice((r.top + 1, r.bottom - 2))
            self.cracks[1].append(jagged(
                fork, (clamp(fork[0] + side * rng.uniform(4, 12),
                             r.left + 1, r.right - 2), fork_y), 2.5))

        # chips missing from the edges where cracks come out
        for (x, y), inward in ((top, 1), (bottom, -1)):
            w = rng.uniform(4, 6)
            edge_y = r.top if inward > 0 else r.bottom - 1
            self.chips.append([(x - w, edge_y), (x + w, edge_y),
                               (x + rng.uniform(-2, 2), edge_y + inward * rng.uniform(5, 7))])

    @property
    def breakable(self):
        return self.hp != -1

    @property
    def is_drone(self):
        return self.kind in ("D", "B")


class Boss(Block):
    """A big moving drone. It lives in the block list, so the orb, explosions
    and the win check all treat it like any other drone."""

    name = ""
    music = "eye"                      # which track plays during its fight
    weakness = 1                       # damage from each hit is multiplied by this
    attack_sets = ()                   # the attacks it picks from in each phase

    def __init__(self, hp, points, rect):
        self.kind = "B"
        self.hp = self.max_hp = hp
        self.points = points
        self.color = PINK
        self.rect = rect
        self.flash = 0.0
        self.next_hit = 0.0
        self.fire_timer = self.fire_gap()
        self.attacks = []              # shuffled attacks still to come
        self.shield = 0
        self.charge = 0.0              # only used by ordinary drones

    @property
    def stage(self):
        """0, 1 or 2: which third of its health it is in."""
        lost = 1 - max(0, self.hp) / self.max_hp
        return min(2, int(lost * 3 + 1e-9))

    @property
    def radius(self):
        """How far from its centre orbs bounce off, or None to use its rect."""
        return None

    def fire_gap(self):
        raise NotImplementedError

    def next_attack(self):
        if not self.attacks:
            self.attacks = list(self.attack_sets[self.stage])
            random.shuffle(self.attacks)
        return self.attacks.pop()

    def update(self, game, dt):
        """Move and attack."""
        raise NotImplementedError

    def blocks_hit(self, game, damage, normal):
        """Deal with a hit that does no damage. Returns True if it was one.

        normal points from the boss to the orb; it's None for an explosion.
        """
        return False

    def orb_lost(self):
        """Called when the player loses their last orb in play."""


def branching_cracks(rng, origins, inside, length):
    """Make cracks for a boss: each grows from an origin, forking as it goes.

    origins is a list of (x, y, angle). They open up one after another as the
    boss loses health. inside(x, y) says where a crack is allowed to be.
    """
    def jagged(x, y, angle, reach):
        points, gone = [(x, y)], 0.0
        while gone < reach:
            stride = rng.uniform(3.5, 7)
            turn = angle + rng.uniform(-0.8, 0.8)
            x, y = x + math.cos(turn) * stride, y + math.sin(turn) * stride
            if not inside(x, y):
                break
            points.append((x, y))
            gone += stride
        return points

    cracks = []
    for i, (x, y, angle) in enumerate(origins):
        main = max((jagged(x, y, angle + rng.uniform(-0.2, 0.2),
                           length * rng.uniform(0.75, 1.15)) for _ in range(8)), key=len)
        forks = []                     # (where it leaves the main crack, points, hole)
        for k in range(1, 4):
            at = k * len(main) // 4
            if not 0 < at < len(main) - 1:
                continue
            (ax, ay), (bx, by) = main[at - 1], main[at]
            bend = math.atan2(by - ay, bx - ax) + (-1) ** (k + i) * rng.uniform(0.6, 1.1)
            fork = jagged(bx, by, bend, length * rng.uniform(0.2, 0.4))
            hole = [(bx + math.cos(a) * rng.uniform(1.5, 4.0), by + math.sin(a) * rng.uniform(1.5, 4.0))
                    for a in (0.3, 1.9, 3.1, 4.6)]
            forks.append((at, fork, hole))
        # a chip broken away where the crack begins
        nx, ny = -math.sin(angle), math.cos(angle)
        half, deep = rng.uniform(3, 5), rng.uniform(5, 8)
        bx, by = x - math.cos(angle) * 2, y - math.sin(angle) * 2
        chip = [(bx + nx * half, by + ny * half), (bx - nx * half, by - ny * half),
                (x + math.cos(angle) * deep, y + math.sin(angle) * deep)]
        cracks.append({"start": 0.04 + 0.78 * i / len(origins), "main": main,
                       "forks": forks, "chip": chip})
    return cracks


class EyeOfChaos(Boss):
    name = "THE EYE OF CHAOS"
    music = "eye"
    attack_sets = BOSS_ATTACKS

    def __init__(self):
        super().__init__(BOSS_HP, BOSS_POINTS,
                         Rect(int(WIDTH / 2 - BOSS_W / 2), BOSS_TOP, BOSS_W, BOSS_H))
        self.phase = 0.0               # position in its side-to-side sway
        self.shield_timer = 0.0
        self.make_cracks(random.Random())

    def fire_gap(self):
        return BOSS_PHASES[self.stage][1]

    def hull(self):
        """The outline of the hull, relative to the boss's centre."""
        w, h = self.rect.width / 2, self.rect.height / 2
        return [(-w, -8), (34 - w, -h), (w - 34, -h), (w, -8),
                (w - 22, h - 6), (34, h), (-34, h), (22 - w, h - 6)]

    def make_cracks(self, rng):
        """Cracks run in from the edges of the hull, around the eye."""
        hull = self.hull()

        def inside(x, y):
            for (x0, y0), (x1, y1) in zip(hull, hull[1:] + hull[:1]):
                if (x1 - x0) * (y - y0) - (y1 - y0) * (x - x0) < 0:
                    return False
            return math.hypot(x, y) > 41

        origins = []
        # (edge of the hull, how far along it), one side then the other
        for edge, along in ((4, 0.35), (6, 0.65), (1, 0.82), (3, 0.45), (7, 0.55),
                            (4, 0.85), (1, 0.16), (6, 0.15), (2, 0.5), (0, 0.5)):
            (x0, y0), (x1, y1) = hull[edge], hull[(edge + 1) % len(hull)]
            x, y = x0 + (x1 - x0) * along, y0 + (y1 - y0) * along
            origins.append((x, y, math.atan2(-y, x * 0.62 - x)))
        self.cracks = branching_cracks(rng, origins, inside, 46)

    def update(self, game, dt):
        self.shield_timer = max(0.0, self.shield_timer - dt)
        if self.shield_timer <= 0:
            self.shield = 0
        self.phase += BOSS_PHASES[self.stage][0] * dt
        self.rect.centerx = int(WIDTH / 2 + math.sin(self.phase) * BOSS_SWAY)
        self.fire_timer -= dt
        if self.fire_timer <= 0:
            self.fire_timer = self.fire_gap()
            game.boss_attack(self, self.next_attack())

    def blocks_hit(self, game, damage, normal):
        if self.shield <= 0:
            return False
        self.shield = max(0, self.shield - damage)
        sfx("A3", 0.06)
        game.burst(*self.rect.center, CYAN, 12 if self.shield else 40, speed=320)
        return True


class DreadBorax(Boss):
    name = "DREAD BORAX"
    music = "borax"

    def __init__(self):
        super().__init__(BORAX_HP, BORAX_POINTS,
                         Rect(0, 0, BORAX_R * 2, BORAX_R * 2))
        self.color = ORANGE
        self.orb_lost()
        # cracks spread from the hole in its back, and in from its sides
        origins = []
        for y in (14, -21, 33, 0, -34):      # fanning out so they don't all meet
            origins.append((-math.sqrt(max(0, 34 ** 2 - y * y)) + 5, y, y * 0.03))
        for angle in (1.42, -1.25, 1.1, -1.48):
            origins.append((math.cos(angle) * BORAX_R, math.sin(angle) * BORAX_R,
                            math.atan2(-math.sin(angle), -0.5)))
        self.cracks = branching_cracks(
            random.Random(), origins,
            lambda x, y: math.hypot(x, y) < BORAX_R - 3 and (x < 14 or abs(y) > 29), 38)

    def orb_lost(self):
        """Back to the top of the stage, so it can't sit on the docked orb."""
        self.x, self.y = WIDTH / 2, 190.0
        self.direction = random.choice((-1, 1)) * random.uniform(0.5, 1.0) + math.pi / 2
        self.facing = self.direction
        self.spin = random.choice((-1, 1))      # which way it spins
        self.stun = 0.0
        self.rect.center = (int(self.x), int(self.y))

    @property
    def radius(self):
        return BORAX_R

    def fire_gap(self):
        return BORAX_FIRE_GAP[self.stage]

    def update(self, game, dt):
        if self.stun > 0:
            self.stun = max(0.0, self.stun - dt)
            return
        # it spins steadily whichever way it's going, so its back keeps coming
        # round to face the paddle
        self.facing = (self.facing + self.spin * BORAX_SPIN[self.stage] * dt) % math.tau
        distance = BORAX_SPEED[self.stage] * dt
        steps = max(1, math.ceil(distance / 4))
        for _ in range(steps):
            self.x += math.cos(self.direction) * distance / steps
            self.y += math.sin(self.direction) * distance / steps
            self.bounce(game)
        self.rect.center = (int(self.x), int(self.y))
        self.fire(game, dt)

    def bounce(self, game):
        """Bounce off the edges of the stage, the paddle and the blocks."""
        if self.x < BORAX_R:
            self.x = BORAX_R
            self.deflect(1, 0)
        elif self.x > WIDTH - BORAX_R:
            self.x = WIDTH - BORAX_R
            self.deflect(-1, 0)
        if self.y < 50 + BORAX_R:
            self.y = 50 + BORAX_R
            self.deflect(0, 1)
        elif self.y > HEIGHT - BORAX_R:
            self.y = HEIGHT - BORAX_R
            self.deflect(0, -1)
        if self.bounce_off(game.paddle_rect):
            game.jam_paddle(clamp(self.x, game.paddle_rect.left, game.paddle_rect.right),
                            PADDLE_Y, BORAX_JAM_TIME)
        for block in game.blocks:
            if block is not self:
                self.bounce_off(block.rect)
        # a block or the paddle mustn't push it out of the stage
        self.x = clamp(self.x, BORAX_R, WIDTH - BORAX_R)
        self.y = clamp(self.y, 50 + BORAX_R, HEIGHT - BORAX_R)

    def bounce_off(self, r):
        dx = self.x - clamp(self.x, r.left, r.right)
        dy = self.y - clamp(self.y, r.top, r.bottom)
        dist = math.hypot(dx, dy)
        if dist >= BORAX_R:
            return False
        if dist == 0:                  # its centre is inside: leave by the shortest way
            depth, dx, dy = min((self.x - r.left, -1, 0), (r.right - self.x, 1, 0),
                                (self.y - r.top, 0, -1), (r.bottom - self.y, 0, 1))
            push = BORAX_R + depth
        else:
            dx, dy, push = dx / dist, dy / dist, BORAX_R - dist
        self.x += dx * push
        self.y += dy * push
        self.deflect(dx, dy)
        return True

    def deflect(self, nx, ny):
        vx, vy = math.cos(self.direction), math.sin(self.direction)
        dot = vx * nx + vy * ny
        if dot >= 0:
            return
        vx, vy = vx - 2 * dot * nx, vy - 2 * dot * ny
        # a little scatter, and never quite level or upright, so it can't loop
        angle = math.atan2(vy, vx) + random.uniform(-0.12, 0.12)
        vx, vy = math.cos(angle), math.sin(angle)
        if abs(vx) < 0.25:
            vx = math.copysign(0.25, vx)
        if abs(vy) < 0.25:
            vy = math.copysign(0.25, vy)
        self.direction = math.atan2(vy, vx)

    def fire(self, game, dt):
        if not self.fire_gap():
            return
        self.fire_timer -= dt
        if self.fire_timer > 0 or self.y > PADDLE_Y - 220:
            return                     # too close to the paddle would be unfair
        self.fire_timer = self.fire_gap()
        if self.stage == 2 and random.random() < BORAX_SEEKER:
            game.boss_attack(self, "seeker")
        else:
            game.fire_bolts(self, 1)

    def blocks_hit(self, game, damage, normal):
        if self.stun > 0:
            self.weakness = BORAX_STUN_DAMAGE
            return False
        if normal:
            back = -(normal[0] * math.cos(self.facing) + normal[1] * math.sin(self.facing))
            if back >= math.cos(BORAX_WEAK):
                self.stun = BORAX_STUN
                game.shake = max(game.shake, 10)
                game.floaters.append([self.x, self.y - BORAX_R - 12, "STUNNED!", 1.5, YELLOW])
                game.burst(self.x + normal[0] * BORAX_R, self.y + normal[1] * BORAX_R,
                           YELLOW, 40, speed=320)
                sfx("F2", 0.3)
                self.weakness = BORAX_BACK_DAMAGE
                return False           # the stunning hit hurts a little too
            game.burst(self.x + normal[0] * BORAX_R, self.y + normal[1] * BORAX_R,
                       GREY, 6, speed=100)
        sfx("G2", 0.04)
        return True


def mech_step(stride, offset):
    """Where one of Mechanoth's feet is in its stride. Returns (slide, lift):
    slide runs from 0.5 to -0.5 while the foot grips the wall and the body moves
    past it, then the foot swings back up to the front, lift rising and falling
    from 0 to 1 as it clears the wall."""
    phase = (stride / MECH_STEP + offset) % 1
    grip = 0.65                        # the share of each stride a foot grips for
    if phase < grip:
        return 0.5 - phase / grip, 0.0
    swing = (phase - grip) / (1 - grip)
    ease = swing * swing * (3 - 2 * swing)
    return ease - 0.5, math.sin(math.pi * swing)


class Mechanoth(Boss):
    name = "MECHANOTH"
    music = "mechanoth"
    weakness = MECH_JUMP_DAMAGE        # it can only be hurt while it's jumping
    attack_sets = MECH_ATTACKS

    def __init__(self):
        super().__init__(MECH_HP, MECH_POINTS, Rect(0, 0, MECH_R * 2, MECH_R * 2))
        self.color = GREEN
        # cracks run in from the edges of its shell, around the reactor
        origins = [(x, y, math.atan2(-y * 0.8, -30 - x if abs(x + 30) > 20 else 14))
                   for x, y in ((-40, -36), (-14, 37), (3, -22), (-62, 23), (-18, -37),
                                (-44, 36), (-70, -5), (4, 20), (14, -22), (18, 21))]
        self.cracks = branching_cracks(
            random.Random(), origins,
            lambda x, y: (((x + 32) / 39) ** 2 + (y / 36) ** 2 < 1 or (0 < x < 30 and abs(y) < 19))
            and math.hypot(x + 28, y) > 22, 40)
        self.side = random.choice((-1, 1))      # which wall: -1 left, 1 right
        self.jump = None               # 0 to 1 through a jump, None on a wall
        self.perch = MECH_JUMP_GAP     # seconds until the next jump
        self.start = self.end = (self.wall_x(self.side), 240.0)
        self.x, self.y = self.start
        self.goal = random.uniform(*MECH_CRAWL_RANGE)   # where it's crawling to
        self.stride = 0.0              # how far it has crawled (up is negative), for its legs
        self.walk = 0.0                # 0 standing still, 1 walking, eased between
        self.rect.center = (int(self.x), int(self.y))

    @staticmethod
    def wall_x(side):
        return float(MECH_R + 8 if side < 0 else WIDTH - MECH_R - 8)

    @property
    def shielded(self):
        return self.jump is None

    @property
    def radius(self):
        return MECH_SHIELD_R if self.shielded else MECH_R

    def fire_gap(self):
        return MECH_FIRE_GAP[self.stage]

    def update(self, game, dt):
        if self.jump is None:
            self.perch -= dt
            if self.perch <= 0:
                self.side = -self.side
                self.jump = 0.0
                self.start = (self.x, self.y)
                self.end = (self.wall_x(self.side), random.uniform(*MECH_CRAWL_RANGE))
                sfx("D3", 0.2)
                if self.stage == 2:    # its last phase: it brings down rain as it leaps
                    game.boss_attack(self, "rain")
            else:
                self.crawl(dt)
                self.attack(game, dt)
        else:
            self.jump += dt / MECH_JUMP
            if self.jump >= 1:
                self.jump = None
                self.perch = MECH_JUMP_GAP - MECH_JUMP
                self.fire_timer = self.fire_gap()
                self.x, self.y = self.end
                self.goal = random.uniform(*MECH_CRAWL_RANGE)
                game.shake = max(game.shake, 6)
                sfx("C3", 0.15)
            else:
                self.x, self.y = self.path(self.jump)
        self.rect.center = (int(self.x), int(self.y))

    def crawl(self, dt):
        """Creep up or down the wall, holding still while it crouches to jump."""
        moving = self.perch >= MECH_CROUCH
        self.walk = clamp(self.walk + (dt if moving else -dt) * 5, 0, 1)
        if not moving:
            return
        gap = self.goal - self.y
        step = MECH_CRAWL[self.stage] * dt
        if abs(gap) <= step:
            self.y = self.goal
            low, high = MECH_CRAWL_RANGE
            # head for somewhere a good distance away
            self.goal = random.uniform(low, high)
            if abs(self.goal - self.y) < 80:
                self.goal = high if self.y < (low + high) / 2 else low
        else:
            self.y += math.copysign(step, gap)
            self.stride += math.copysign(step, gap)

    def path(self, t):
        """Where it is when it's this far through its jump."""
        return (self.start[0] + (self.end[0] - self.start[0]) * t,
                self.start[1] + (self.end[1] - self.start[1]) * t - math.sin(math.pi * t) * 50)

    def attack(self, game, dt):
        self.fire_timer -= dt
        if self.fire_timer > 0 or self.perch < MECH_CROUCH:
            return
        self.fire_timer = self.fire_gap()
        attack = self.next_attack()
        if attack == "bolt":
            game.fire_bolts(self, 1)
        elif attack == "warp" and self.perch < WARP_WARN + WARP_FIRE:
            game.fire_bolts(self, 1)   # it would jump before the beam was done
        else:
            game.boss_attack(self, attack)

    def blocks_hit(self, game, damage, normal):
        if not self.shielded:
            return False
        sfx("A3", 0.06)
        nx, ny = normal or (0, 0)
        game.burst(self.x + nx * MECH_SHIELD_R, self.y + ny * MECH_SHIELD_R, CYAN, 8, speed=160)
        return True


BOSSES = {"eye": EyeOfChaos, "borax": DreadBorax, "mechanoth": Mechanoth}


class Ball:
    def __init__(self, x, y, vx=0.0, vy=0.0, attached=False):
        self.x, self.y = x, y
        self.vx, self.vy = vx, vy
        self.attached = attached
        self.trail = []
        self.charged = False           # powered up by a perfect bounce
        self.paddle_hit_time = None    # for taps that land just after a hit
        self.in_armour = False         # phasing through armour right now
        self.idle = 0.0                # seconds since it broke or damaged anything

    @property
    def speed(self):
        return math.hypot(self.vx, self.vy)

    def set_speed(self, speed):
        current = self.speed or 1
        self.vx *= speed / current
        self.vy *= speed / current


class Capsule:
    def __init__(self, x, y, kind):
        self.x, self.y = x, y
        self.kind = kind
        self.spin = 0.0

    @property
    def rect(self):
        return Rect(self.x - 20, self.y - 10, 40, 20)


# ================================================================== music ===
# The tracks are composed in code when the game starts, so there are no music
# files: calm electronic music for the sectors, and hard rock for each boss.
MUSIC_VOLUME = 0.55               # 0 is silent, 1 is as loud as the effects
MUSIC_FADE = 1.2                  # seconds to fade from one track to the other


def compose_music(rate):
    """Return {"calm": samples, "borax": samples, ...}: a seamless loop for the
    sectors and one for each boss, as floats from -1 to 1, with one column per
    stereo side."""
    rng = np.random.default_rng(7)     # the same music every time
    cache = {}

    def hz(note):                      # MIDI note number -> frequency
        return 440.0 * 2 ** ((note - 69) / 12)

    def times(seconds):
        return np.arange(int(seconds * rate)) / rate

    def tone(freq, seconds, harmonics, falloff, detune=0.0):
        """A band-limited wave: falloff 1 is saw-like, 2 is soft and round."""
        key = ("tone", freq, seconds, harmonics, falloff, detune)
        if key not in cache:
            t = times(seconds)
            wave = np.zeros(len(t))
            for k in range(1, harmonics + 1):
                if freq * k > rate * 0.45:
                    break
                wave += np.sin(math.tau * freq * (1 + detune) * k * t) / k ** falloff
            cache[key] = wave
        return cache[key]

    def envelope(seconds, attack=0.005, decay=None, release=0.05):
        t = times(seconds)
        shape = np.minimum(1.0, t / attack)
        if decay:
            shape = shape * np.exp(-t / decay)
        tail = int(release * rate)
        if 0 < tail < len(t):
            shape[-tail:] *= np.linspace(1, 0, tail)
        return shape

    def noise(seconds, bright=True):
        hiss = rng.uniform(-1, 1, int(seconds * rate) + 1)
        return np.diff(hiss) if bright else hiss[:-1]

    def kick(seconds=0.35, punch=1.0):
        t = times(seconds)
        sweep = 48 + 90 * np.exp(-t * 32)
        return np.sin(math.tau * np.cumsum(sweep) / rate) * np.exp(-t * 11) * punch

    class Track:
        def __init__(self, seconds):
            self.length = int(seconds * rate)
            self.buffer = np.zeros((self.length + 4 * rate, 2))

        def add(self, start, sound, volume=1.0, pan=0.0):
            at = int(start * rate)
            sound = sound[:len(self.buffer) - at] * volume
            self.buffer[at:at + len(sound), 0] += sound * (1 - pan)
            self.buffer[at:at + len(sound), 1] += sound * (1 + pan)

        def echo(self, delay, feedback, taps, pan=0.4):
            """Add fading repeats of everything so far, bouncing side to side."""
            dry = self.buffer.copy()
            step = int(delay * rate)
            for k in range(1, taps + 1):
                gain = feedback ** k
                side = 1 if k % 2 else 0
                self.buffer[step * k:, side] += dry[:-step * k, side] * gain * (1 + pan)
                self.buffer[step * k:, 1 - side] += dry[:-step * k, 1 - side] * gain * (1 - pan)

        def loop(self):
            """Wrap the ringing tail round to the start, so the loop is seamless."""
            body = self.buffer[:self.length].copy()
            tail = self.buffer[self.length:]
            body[:len(tail)] += tail[:len(body)]
            return body / (np.abs(body).max() * 1.12)

    # ---- calm: D minor, 88 beats a minute, 16 bars of warm electric piano
    beat = 60 / 88
    bar = beat * 4
    calm = Track(bar * 16)

    def epiano(note, seconds):
        """A soft electric piano: a bell-like tone that mellows as it rings."""
        key = ("epiano", note, seconds)
        if key not in cache:
            t = times(seconds)
            freq = hz(note)
            brightness = 1.6 * np.exp(-t * 3.0)
            wave = np.sin(math.tau * freq * t + brightness * np.sin(math.tau * freq * t))
            wave += 0.25 * np.sin(math.tau * freq * 2 * t) * np.exp(-t * 6)
            cache[key] = wave * envelope(seconds, attack=0.004, decay=1.4, release=0.15)
        return cache[key]

    chords = [  # bass, then the chord's notes
        (38, (53, 57, 60, 64)),        # Dm9
        (34, (53, 57, 58, 62)),        # Bbmaj7
        (41, (52, 57, 60, 64)),        # Fmaj7
        (36, (52, 55, 57, 60)),        # C6
    ]
    duck = np.ones(calm.length + 4 * rate)      # the pad dips under each kick
    for k in range(64):
        if k >= 16:
            at = int(k * beat * rate)
            dip = 1 - 0.55 * np.exp(-times(beat) * 7)
            duck[at:at + len(dip)] = dip[:len(duck) - at]
    melody = [(0, 69, 1.5), (1.5, 67, 0.5), (2, 65, 1), (3, 64, 1),
              (4, 65, 1.5), (5.5, 64, 0.5), (6, 62, 2),
              (8, 69, 1), (9, 72, 1), (10, 70, 1), (11, 69, 1),
              (12, 67, 1.5), (13.5, 65, 0.5), (14, 64, 2)]
    pad = np.zeros_like(calm.buffer)
    for b in range(16):
        start = b * bar
        root, notes = chords[b % 4]
        for note in notes:             # a soft pad underneath
            sound = tone(hz(note), bar + 0.8, 4, 2) * envelope(bar + 0.8, attack=0.9, release=0.8)
            at = int(start * rate)
            sound = sound[:len(pad) - at] * 0.03
            pad[at:at + len(sound), 0] += sound
            pad[at:at + len(sound), 1] += sound
        for hit, length in ((0, 1.5), (1.5, 2.5)):    # syncopated chords
            for k, note in enumerate(notes):
                calm.add(start + hit * beat + k * 0.012, epiano(note, length * beat + 0.3),
                         0.1, (k - 1.5) * 0.15)
        calm.add(start, tone(hz(root), beat * 2.2, 3, 2)
                 * envelope(beat * 2.2, attack=0.01, decay=1.2, release=0.2), 0.2)
        calm.add(start + beat * 2.5, tone(hz(root + 12 if b % 2 else root), beat * 1.3, 3, 2)
                 * envelope(beat * 1.3, attack=0.01, decay=0.8, release=0.15), 0.14)
        if b >= 4:                     # soft drums, swung slightly
            for k in range(4):
                calm.add(start + k * beat, kick(0.4, 0.9), 0.26)
                if k in (1, 3):
                    rim = noise(0.08) * envelope(0.08, decay=0.012)
                    calm.add(start + k * beat, rim, 0.16, -0.15)
            for step in range(8):
                swing = beat / 2 * (step + (0.12 if step % 2 else 0))
                calm.add(start + swing, noise(0.04) * envelope(0.04, decay=0.008),
                         0.08 if step % 2 else 0.05, 0.35)
        if b >= 8:                     # a simple tune over the top
            for at, note, length in melody:
                if (b - 8) * 4 <= at < (b - 7) * 4:
                    when = start + (at - (b - 8) * 4) * beat
                    seconds = length * beat + 0.4
                    calm.add(when, tone(hz(note + 12), seconds, 3, 2.5)
                             * envelope(seconds, attack=0.02, decay=1.0, release=0.3), 0.13, 0.1)
    calm.buffer += pad * duck[:, None]
    calm.echo(beat * 0.75, 0.3, 4)

    # ---- The Eye Of Chaos: E minor hard rock, 160 beats a minute, 16 bars
    beat = 60 / 160
    sixteenth = beat / 4
    bar = beat * 4
    boss = Track(bar * 16)

    def guitar(root, steps, muted):
        """A distorted power chord, double-tracked left and right."""
        seconds = steps * sixteenth
        shape = (envelope(seconds, decay=0.06, release=0.01) if muted
                 else envelope(seconds, attack=0.004, release=0.03))
        for detune, pan in ((0.004, -0.7), (-0.004, 0.7)):
            chord = sum(tone(hz(note), seconds, 6 if muted else 18, 1, detune)
                        for note in (root, root + 7, root + 12))
            drive = 3.0 if muted else 5.0
            boss.add(start + step * sixteenth, np.tanh(chord * drive) * shape, 0.3, pan)

    # (step, semitones above E, length in sixteenths, palm-muted)
    gallop = [(0, 0, 2, False), (2, 0, 1, True), (3, 0, 1, True), (4, 0, 1, True),
              (6, 1, 2, False), (8, 0, 1, True), (9, 0, 1, True), (10, 3, 2, False),
              (12, 0, 1, True), (13, 0, 1, True), (14, 6, 2, False)]
    sustained = [(0, 5, 8, False), (8, 3, 4, False), (12, 1, 4, False)]
    falling = [(0, 7, 4, False), (4, 6, 4, False), (8, 5, 4, False), (12, 3, 4, False)]
    for b in range(16):
        start = b * bar
        riff = (gallop if b < 4 or 8 <= b < 12 else
                sustained if b < 8 else falling if b < 15 else gallop)
        for step, shift, steps, muted in riff:
            guitar(40 + shift, steps, muted)
            boss.add(start + step * sixteenth, tone(hz(40 + shift), steps * sixteenth, 6, 1.2)
                     * envelope(steps * sixteenth, release=0.02), 0.16)
        # drums: a crash every four bars, double kicks near the end
        if b % 4 == 0:
            boss.add(start, noise(1.6) * envelope(1.6, decay=0.5), 0.14)
        for step in range(16):
            at = start + step * sixteenth
            if (step % 2 == 0) or (b >= 12 and b < 15):
                boss.add(at, kick(0.18, 1.0), 0.3)
            if step % 8 == 4:
                snare = noise(0.25, False) * envelope(0.25, decay=0.06) + \
                    np.sin(math.tau * 190 * times(0.25)) * envelope(0.25, decay=0.04)
                boss.add(at, snare, 0.45)
            if step % 2 == 0:
                boss.add(at, noise(0.05) * envelope(0.05, decay=0.012), 0.09, 0.4)
        if b == 15:                    # a snare roll back into the loop
            for step in range(8, 16):
                snare = noise(0.12, False) * envelope(0.12, decay=0.04)
                boss.add(start + step * sixteenth, snare, 0.2 + 0.04 * step)
        if 8 <= b < 12:                # a wailing alarm over the top
            for half in range(2):
                note = (76, 77)[half]
                seconds = bar / 2
                wobble = np.sin(math.tau * 6 * times(seconds)) * 0.012
                t = times(seconds)
                lead = sum(np.sin(math.tau * hz(note) * k * (t + np.cumsum(wobble) / rate)) / k
                           for k in range(1, 6))
                boss.add(start + half * seconds, np.tanh(lead * 2)
                         * envelope(seconds, attack=0.03, release=0.05), 0.06, 0.2)
    boss.echo(beat * 0.5, 0.18, 2, pan=0.2)

    def power_chord(track, at, root, seconds, muted, volume=0.3, spread=0.7):
        """A distorted power chord, double-tracked left and right."""
        shape = (envelope(seconds, decay=0.06, release=0.01) if muted
                 else envelope(seconds, attack=0.004, release=0.03))
        for detune, pan in ((0.004, -spread), (-0.004, spread)):
            chord = sum(tone(hz(note), seconds, 6 if muted else 18, 1, detune)
                        for note in (root, root + 7, root + 12))
            track.add(at, np.tanh(chord * (3.0 if muted else 5.0)) * shape, volume, pan)

    def snare(seconds=0.25):
        return (noise(seconds, False) * envelope(seconds, decay=0.06)
                + np.sin(math.tau * 190 * times(seconds)) * envelope(seconds, decay=0.04))

    # ---- Dread Borax: a bouncing D minor groove, 140 beats a minute, 16 bars
    beat = 60 / 140
    sixteenth = beat / 4
    bar = beat * 4
    borax = Track(bar * 16)
    groove = [(0, 0, 3, False), (3, 0, 1, True), (4, 0, 1, True), (6, 3, 2, False),
              (8, 0, 2, False), (10, 0, 1, True), (11, 5, 2, False), (13, 6, 1, False),
              (14, 7, 2, False)]
    lifts = [(0, 8, 6, False), (6, 0, 1, True), (7, 0, 1, True), (8, 10, 6, False),
             (14, 0, 1, True), (15, 0, 1, True)]
    stomp = [(0, 0, 4, False), (8, 3, 4, False), (12, 8, 2, False), (14, 7, 2, False)]
    lick = [62, 65, 67, 69, 72, 69, 67, 65]
    for b in range(16):
        start = b * bar
        riff = groove if b < 4 or 8 <= b < 12 else lifts if b < 8 else stomp
        for step, shift, steps, muted in riff:
            power_chord(borax, start + step * sixteenth, 38 + shift, steps * sixteenth, muted)
        for k in range(8):             # a bass that bounces between octaves
            root = 38 + riff[0][1] if riff is not stomp else 38
            note = root + (12 if k % 2 else 0)
            borax.add(start + k * beat / 2, tone(hz(note), beat / 2, 6, 1.2)
                      * envelope(beat / 2, decay=0.25, release=0.02), 0.16)
        if b % 4 == 0:
            borax.add(start, noise(1.6) * envelope(1.6, decay=0.5), 0.14)
        half_time = b >= 12
        for step in range(16):
            at = start + step * sixteenth
            if step in ((0, 10) if half_time else (0, 6, 8)):
                borax.add(at, kick(0.2, 1.0), 0.32)
            if step == (8 if half_time else 4) or (not half_time and step == 12):
                borax.add(at, snare(), 0.45)
            if step % 2 == 0:
                borax.add(at, noise(0.05) * envelope(0.05, decay=0.012), 0.09, 0.4)
            if 8 <= b < 12 and step % 4 == 0:     # cowbell
                bell = (np.sin(math.tau * 560 * times(0.15)) + np.sin(math.tau * 845 * times(0.15)))
                borax.add(at, bell * envelope(0.15, decay=0.05), 0.07, -0.3)
        if 8 <= b < 12:                # a bouncy lead lick over the groove
            for k, note in enumerate(lick):
                seconds = beat / 2
                lead = sum(np.sin(math.tau * hz(note) * n * times(seconds)) / n for n in range(1, 6))
                borax.add(start + k * seconds, np.tanh(lead * 2.5)
                          * envelope(seconds, attack=0.005, decay=0.3, release=0.03), 0.07, 0.25)
        if b == 15:                    # a tom fill back into the loop
            for step in range(8, 16):
                pitch = 160 - step * 6
                tom = np.sin(math.tau * pitch * times(0.2)) * envelope(0.2, decay=0.08)
                borax.add(start + step * sixteenth, tom, 0.35, (step - 12) * 0.1)
    borax.echo(beat * 0.75, 0.15, 2, pan=0.2)

    # ---- Mechanoth: a creeping B minor riff, 150 beats a minute, 16 bars
    beat = 60 / 150
    sixteenth = beat / 4
    bar = beat * 4
    mech = Track(bar * 16)

    def bell(seconds=0.3):
        """A ride cymbal's bell: two clashing partials."""
        t = times(seconds)
        return (np.sin(math.tau * 820 * t) + 0.6 * np.sin(math.tau * 1290 * t)) * envelope(seconds, decay=0.12)

    for b in range(16):
        start = b * bar
        breakdown = b >= 12
        if b < 4 or 8 <= b < 12:
            # groups of three sixteenths against the beat: it lurches like a spider
            for step in range(0, 16, 3):
                power_chord(mech, start + step * sixteenth, 35, sixteenth * (3 if step == 0 else 1),
                            step != 0, 0.3 if step == 0 else 0.24, 0.8)
                mech.add(start + step * sixteenth, kick(0.18, 1.0), 0.32)
            if b % 2 == 1:             # creeping up a semitone at a time
                for k, shift in enumerate((1, 2)):
                    power_chord(mech, start + (14 + k) * sixteenth, 35 + shift, sixteenth, False, 0.26, 0.8)
        elif not breakdown:
            # slow, creeping chords: B, C, B, then F, a tritone away
            shift = (0, 1, 0, 6)[b - 4]
            power_chord(mech, start, 35 + shift, beat * 2, False, 0.3, 0.8)
            for step in range(8, 16):
                power_chord(mech, start + step * sixteenth, 35, sixteenth, True, 0.22, 0.8)
            for step in (0, 6, 8, 10, 12, 14):
                mech.add(start + step * sixteenth, kick(0.18, 1.0), 0.3)
        else:
            # a heavy half-time breakdown with mechanical stops
            for step, muted, length in ((0, False, 3), (3, True, 1), (6, False, 3), (10, False, 2)):
                power_chord(mech, start + step * sixteenth, 35 if b < 15 else 36,
                            sixteenth * length, muted, 0.32, 0.8)
                mech.add(start + step * sixteenth, kick(0.2, 1.0), 0.34)
        bass_root = 35 if not (4 <= b < 8) else 35 + (0, 1, 0, 6)[b - 4]
        mech.add(start, tone(hz(bass_root), bar, 6, 1.2)
                 * envelope(bar, attack=0.01, decay=1.2, release=0.05), 0.14)
        for step in ((8,) if breakdown else (4, 12)):
            mech.add(start + step * sixteenth, snare(0.3), 0.5)
        for k in range(4):             # the ride's bell on every beat
            mech.add(start + k * beat, bell(), 0.05 if breakdown and k % 2 else 0.08, 0.35)
        if 4 <= b < 12:
            # skittering legs: quick staccato notes a semitone and a tritone apart
            legs = (83, 84, 77, 83, 89, 84)
            for k in range(24):
                note = legs[k % 6] - (12 if b >= 8 else 0)
                seconds = beat / 6
                pluck = tone(hz(note), seconds, 4, 1.3) * envelope(seconds, decay=0.03, release=0.005)
                mech.add(start + k * seconds, pluck, 0.06, -0.6 if k % 2 else 0.6)
        if b == 11:                    # a falling servo into the breakdown
            t = times(bar)
            whine = np.sin(math.tau * np.cumsum(1400 * 0.15 ** (t / bar)) / rate)
            mech.add(start, whine * envelope(bar, attack=0.3, release=0.05), 0.05, -0.2)
        if b == 15:                    # and a rising one back to the start
            t = times(bar)
            whine = np.sin(math.tau * np.cumsum(180 * 7 ** (t / bar)) / rate)
            mech.add(start, whine * envelope(bar, attack=0.3, release=0.05), 0.05, 0.2)
        if b % 4 == 0:
            mech.add(start, noise(1.6) * envelope(1.6, decay=0.5), 0.13)
    mech.echo(beat * 0.75, 0.15, 2, pan=0.3)

    return {"calm": calm.loop(), "borax": borax.loop(), "mechanoth": mech.loop(),
            "eye": boss.loop()}


class Music:
    """Plays the right track, fading between them. The tracks are composed in
    a background thread, so the game starts straight away."""

    def __init__(self):
        self.on = True
        self.sounds = None
        self.thread = None
        self.channels = {}
        self.levels = {}

    def compose(self, rate, stereo):
        try:
            tracks = compose_music(rate)
            sounds = {}
            for name, samples in tracks.items():
                samples = (samples * 32767).astype(np.int16)
                if not stereo:
                    samples = samples.mean(axis=1).astype(np.int16)
                sounds[name] = pygame.sndarray.make_sound(np.ascontiguousarray(samples))
            self.sounds = sounds
        except Exception:
            self.sounds = {}           # no music, but the game carries on

    def update(self, dt, track, quiet):
        if np is None:
            return
        if self.thread is None:
            setup = pygame.mixer.get_init()
            if not setup:
                return
            rate, size, channels = setup
            self.thread = threading.Thread(target=self.compose,
                                           args=(rate, channels > 1), daemon=True)
            self.thread.start()
            return
        if not self.sounds:
            return
        if not self.channels:
            pygame.mixer.set_reserved(len(self.sounds))   # keep the effects off them
            self.channels = {name: pygame.mixer.Channel(k)
                             for k, name in enumerate(self.sounds)}
            self.levels = {name: 0.0 for name in self.sounds}
        loudness = MUSIC_VOLUME * (0.4 if quiet else 1.0) if self.on else 0.0
        for name, channel in self.channels.items():
            target = loudness if name == track else 0.0
            level = self.levels[name]
            if target > 0 and level == 0:
                channel.play(self.sounds[name], loops=-1)   # from the top
            step = dt * MUSIC_VOLUME / MUSIC_FADE
            level = min(target, level + step) if level < target else max(target, level - step)
            if level == 0:
                channel.stop()
            channel.set_volume(level)
            self.levels[name] = level

    def toggle(self):
        self.on = not self.on
        return self.on


# ============================================================ game state ===
class Game:
    def __init__(self):
        self.state = "title"
        self.stars = [[random.uniform(0, WIDTH), random.uniform(0, HEIGHT),
                       random.choice((1, 1, 2, 3))] for _ in range(140)]
        self.time = 0.0
        self.best_score = load_high_score()
        self.music = Music()
        self.reset_run()

    # ------------------------------------------------------------- setup ---
    def reset_run(self):
        self.level_index = 0
        self.score = 0
        self.lives = START_LIVES
        self.total_stars = []
        self.load_level()

    def load_level(self):
        level = LEVELS[self.level_index]
        self.level_name = level["name"]
        self.blocks = []
        for row, line in enumerate(level["map"]):
            for col, char in enumerate(line):
                if char in BLOCK_TYPES:
                    self.blocks.append(Block(char, col, row))
        if level.get("boss"):
            self.blocks.append(BOSSES[level["boss"]]())
        self.clear_attacks()
        self.drone_timer = self.drone_gap()
        self.breakable_total = sum(1 for b in self.blocks if b.breakable)
        self.paddle_x = WIDTH / 2
        self.paddle_w = PADDLE_W
        self.wide_timer = 0.0
        self.pierce_timer = 0.0
        self.gravity_timer = 0.0
        self.beam_shots = 0
        self.beam_timer = 0.0
        self.beam_x = 0.0
        self.capsules = []
        self.particles = []
        self.floaters = []
        self.combo = 0
        self.shake = 0.0
        self.orbs_lost = 0
        self.banner_timer = 2.0
        self.aim_angle = 0.0
        self.tap_time = None           # last Space press waiting for a hit
        self.tap_lockout = 0.0
        self.perfect_streak = 0
        self.balls = []
        self.dock_ball()

    def dock_ball(self):
        self.balls = [Ball(self.paddle_x, PADDLE_Y - PADDLE_H / 2 - BALL_R,
                           attached=True)]
        self.combo = 0
        self.perfect_streak = 0
        self.tap_time = None

    @property
    def paddle_rect(self):
        return Rect(self.paddle_x - self.paddle_w / 2, PADDLE_Y - PADDLE_H / 2,
                    self.paddle_w, PADDLE_H)

    def drones_left(self):
        return sum(1 for b in self.blocks if b.is_drone)

    @property
    def boss(self):
        return next((b for b in self.blocks if b.kind == "B"), None)

    def broken_fraction(self):
        if not self.breakable_total:
            return 1.0
        remaining = sum(1 for b in self.blocks if b.breakable)
        return 1 - remaining / self.breakable_total

    def stars_for(self, fraction):
        for stars, needed in STAR_THRESHOLDS:
            if fraction >= needed:
                return stars
        return 1

    # ------------------------------------------------------------ inputs ---
    def launch(self):
        for ball in self.balls:
            if ball.attached:
                ball.attached = False
                ball.vx = BALL_SPEED * math.sin(self.aim_angle)
                ball.vy = -BALL_SPEED * math.cos(self.aim_angle)
                sfx("A4", 0.08)

    def tap_bounce(self):
        """Space pressed mid-rally: try for a perfect bounce."""
        if self.orbs_paused or self.time < self.tap_lockout:
            return
        # Late tap: the orb bounced a moment ago.
        for ball in self.balls:
            if (ball.paddle_hit_time is not None
                    and self.time - ball.paddle_hit_time <= PERFECT_WINDOW):
                self.perfect_bounce(ball)
                return
        # Early tap: remember it; collide_paddle checks it on contact.
        self.tap_time = self.time
        self.tap_lockout = self.time + PERFECT_LOCKOUT

    def perfect_bounce(self, ball):
        ball.paddle_hit_time = None
        self.tap_time = None
        self.tap_lockout = 0.0
        if not ball.charged:
            ball.charged = True
            ball.set_speed(min(PERFECT_SPEED_MAX, ball.speed * PERFECT_SPEED_BOOST))
        self.perfect_streak += 1
        bonus = PERFECT_BONUS * self.perfect_streak
        self.score += bonus
        label = "PERFECT!" if self.perfect_streak < 2 else f"PERFECT x{self.perfect_streak}"
        self.floaters.append([ball.x, PADDLE_Y - 40, label, 1.0, YELLOW])
        self.burst(ball.x, ball.y, YELLOW, 24, speed=260)
        self.particles.append({"ring": True, "x": ball.x, "y": ball.y, "r": 8,
                               "life": 0.3, "max": 0.3, "color": YELLOW})
        self.shake = max(self.shake, 4)
        perfect_chime()

    def update_aim(self, mouse_pos):
        ball = next((b for b in self.balls if b.attached), None)
        if not ball:
            return
        dx = mouse_pos[0] - ball.x
        dy = ball.y - mouse_pos[1]
        if dy < 10:
            dy = 10
        self.aim_angle = clamp(math.atan2(dx, dy), -MAX_AIM, MAX_AIM)

    # ------------------------------------------------------------ update ---
    def update(self, dt):
        self.time += dt
        fighting = self.boss is not None and self.state in ("play", "paused")
        self.music.update(dt, self.boss.music if fighting else "calm", self.state == "paused")
        for star in self.stars:
            star[1] += star[2] * 18 * dt
            if star[1] > HEIGHT:
                star[0], star[1] = random.uniform(0, WIDTH), 0

        self.update_particles(dt)
        # fade shake in every state, so it can't freeze on an end screen
        self.shake = max(0.0, self.shake - dt * 30)
        if self.state != "paused":
            self.beam_timer = max(0.0, self.beam_timer - dt)
        if self.state != "play":
            return

        self.banner_timer = max(0.0, self.banner_timer - dt)
        self.update_paddle(dt)
        self.update_timers(dt)
        self.update_beam()
        for block in self.blocks:
            block.flash = max(0.0, block.flash - dt * 4)
        if self.orbs_paused:
            self.hold_orbs(dt)
        else:
            for ball in list(self.balls):
                self.update_ball(ball, dt)
        self.update_capsules(dt)
        self.update_boss(dt)
        self.check_end_conditions()

    def update_paddle(self, dt):
        move = 0
        if keyboard.left or keyboard.a:
            move -= 1
        if keyboard.right or keyboard.d:
            move += 1
        self.paddle_x += move * PADDLE_SPEED * dt
        half = self.paddle_w / 2
        self.paddle_x = clamp(self.paddle_x, half, WIDTH - half)

    @property
    def orbs_paused(self):
        return self.beam_timer > 0 and not any(b.attached for b in self.balls)

    def hold_orbs(self, dt):
        """Keep perfect-bounce timing in step while the orbs are paused."""
        self.tap_lockout += dt
        if self.tap_time is not None:
            self.tap_time += dt
        for ball in self.balls:
            if ball.paddle_hit_time is not None:
                ball.paddle_hit_time += dt

    def update_timers(self, dt):
        power_dt = 0 if self.orbs_paused else dt   # don't waste other power-ups
        if self.jam_timer > 0:
            self.jam_timer = max(0.0, self.jam_timer - power_dt)
        else:
            self.jam_guard = max(0.0, self.jam_guard - power_dt)
        if self.wide_timer > 0:
            self.wide_timer -= power_dt
        if self.jam_timer > 0:
            target = JAM_PADDLE_W
        elif self.wide_timer > 0:
            target = PADDLE_W_WIDE
        else:
            target = PADDLE_W
        self.paddle_w += (target - self.paddle_w) * min(1, dt * 10)
        self.pierce_timer = max(0.0, self.pierce_timer - power_dt)
        if self.gravity_timer > 0:
            self.gravity_timer = max(0.0, self.gravity_timer - power_dt)
            if self.gravity_timer == 0:
                self.end_gravity()

    def end_gravity(self):
        """Falling changes an orb's speed, so put it back in the usual range."""
        for ball in self.balls:
            if not ball.attached:
                top = PERFECT_SPEED_MAX if ball.charged else BALL_SPEED_MAX
                if ball.speed == 0:
                    ball.vy = -BALL_SPEED
                ball.set_speed(clamp(ball.speed, BALL_SPEED, top))

    def update_ball(self, ball, dt):
        if ball.attached:
            ball.x = self.paddle_x
            ball.y = PADDLE_Y - PADDLE_H / 2 - BALL_R
            return

        ball.idle = 0.0 if self.gravity_timer > 0 else ball.idle + dt
        ball.trail.append((ball.x, ball.y))
        ball.trail = ball.trail[-10:]

        if (ball.paddle_hit_time is not None
                and self.time - ball.paddle_hit_time > PERFECT_WINDOW):
            ball.paddle_hit_time = None   # window missed: streak broken
            self.perfect_streak = 0

        if self.gravity_timer > 0:
            ball.vy -= GRAVITY * dt
            if ball.speed > PERFECT_SPEED_MAX:
                ball.set_speed(PERFECT_SPEED_MAX)

        distance = ball.speed * dt
        steps = max(1, int(math.ceil(distance / 4)))
        sub_dt = dt / steps
        for _ in range(steps):
            ball.x += ball.vx * sub_dt
            ball.y += ball.vy * sub_dt
            self.collide_walls(ball)
            self.collide_paddle(ball)
            self.collide_blocks(ball)
            if ball.y - BALL_R > HEIGHT:
                break

        if ball.y - BALL_R > HEIGHT:
            self.balls.remove(ball)
            self.burst(ball.x, HEIGHT - 4, RED, 18)
            if not self.balls:
                self.lose_orb()

    def collide_walls(self, ball):
        before = (ball.vx, ball.vy)
        if ball.x - BALL_R < 0:
            ball.x = BALL_R
            ball.vx = abs(ball.vx)
            sfx("E3", 0.03)
        elif ball.x + BALL_R > WIDTH:
            ball.x = WIDTH - BALL_R
            ball.vx = -abs(ball.vx)
            sfx("E3", 0.03)
        if ball.y - BALL_R < 50:
            ball.y = 50 + BALL_R
            ball.vy = abs(ball.vy)
            if self.gravity_timer > 0:
                ball.vy = max(ball.vy, 120.0)   # don't just slide along the top
            sfx("E3", 0.03)
        if (ball.vx, ball.vy) != before:
            self.unstick(ball)
        if self.gravity_timer > 0:
            return                     # it has to slow down to turn back upwards
        # avoid boring near-horizontal loops
        if abs(ball.vy) < ball.speed * 0.2:
            ball.vy = math.copysign(ball.speed * 0.2, ball.vy or -1)
            ball.set_speed(math.hypot(ball.vx, ball.vy))

    def unstick(self, ball):
        """Turn an orb a little as it bounces, if it might be looping forever
        between walls and armour."""
        if ball.idle < STUCK_TIME:
            return
        turn = random.choice((-1, 1)) * random.uniform(0.15, 0.4)
        cos_a, sin_a = math.cos(turn), math.sin(turn)
        ball.vx, ball.vy = ball.vx * cos_a - ball.vy * sin_a, ball.vx * sin_a + ball.vy * cos_a
        ball.idle -= 1.0               # and again in a second, if that didn't help

    def collide_paddle(self, ball):
        if ball.vy <= 0:
            return
        pr = self.paddle_rect
        if (pr.left - BALL_R <= ball.x <= pr.right + BALL_R
                and pr.top - BALL_R <= ball.y <= pr.top + PADDLE_H):
            offset = clamp((ball.x - self.paddle_x) / (self.paddle_w / 2), -1, 1)
            angle = offset * math.radians(62)
            speed = ball.speed
            if ball.charged:
                # the charge is spent on this touch; drop back to normal speed
                ball.charged = False
                speed /= PERFECT_SPEED_BOOST
            speed = min(BALL_SPEED_MAX, speed * 1.02)
            if self.gravity_timer > 0:
                speed = max(speed, BALL_SPEED)
            ball.vx = speed * math.sin(angle)
            ball.vy = -speed * math.cos(angle)
            ball.y = pr.top - BALL_R
            self.combo = 0
            ball.idle = 0.0
            self.burst(ball.x, pr.top, CYAN, 8, speed=120)
            sfx("C4", 0.05)
            if (self.tap_time is not None
                    and self.time - self.tap_time <= PERFECT_WINDOW):
                self.perfect_bounce(ball)
            else:
                ball.paddle_hit_time = self.time  # a late tap can still count

    def collide_blocks(self, ball):
        piercing = self.pierce_timer > 0
        # If Phase runs out partway through armour, the orb keeps passing
        # through until it is clear, so it can't get stuck inside.
        through_armour = piercing or ball.in_armour
        touching_armour = False
        bounced = False
        for block in list(self.blocks):
            if block not in self.blocks:
                continue               # already taken out by an explosion
            if bounced and block.breakable:
                continue               # only looking for armour now
            r = block.rect
            reach = BALL_R
            if block.kind == "B" and block.radius:      # a round boss
                nearest_x, nearest_y = block.x, block.y
                reach += block.radius
            else:
                nearest_x = clamp(ball.x, r.left, r.right)
                nearest_y = clamp(ball.y, r.top, r.bottom)
            dx, dy = ball.x - nearest_x, ball.y - nearest_y
            dist_sq = dx * dx + dy * dy
            if dist_sq > reach * reach:
                continue
            normal = None

            if not block.breakable and through_armour:
                touching_armour = True
                block.flash = max(block.flash, 0.4)
                continue

            solid = not piercing or block.kind == "B"   # the boss stops Phase
            if solid:
                if dist_sq > 0:
                    dist = math.sqrt(dist_sq)
                    nx, ny = dx / dist, dy / dist
                    push = reach - dist
                else:
                    # centre inside the block: push out along the shallow axis
                    overlaps = [
                        (ball.x - r.left, -1, 0), (r.right - ball.x, 1, 0),
                        (ball.y - r.top, 0, -1), (r.bottom - ball.y, 0, 1),
                    ]
                    depth, nx, ny = min(overlaps)
                    push = depth + BALL_R
                dot = ball.vx * nx + ball.vy * ny
                if dot < 0:
                    ball.vx -= 2 * dot * nx
                    ball.vy -= 2 * dot * ny
                ball.x += nx * push
                ball.y += ny * push
                normal = (nx, ny)
                if not block.breakable or block.kind == "B":
                    self.unstick(ball)
            if block.breakable and block.kind != "B":
                ball.idle = 0.0

            if ball.charged:
                self.hit_block(block, PERFECT_DAMAGE, PERFECT_POWERUP_CHANCE, normal)
            else:
                self.hit_block(block, normal=normal)
            if solid:
                # one bounce per sub-step keeps reflections stable
                if not through_armour:
                    return
                bounced = True
        ball.in_armour = touching_armour

    # ----------------------------------------------------------- damage ---
    def hit_block(self, block, damage=1, drop_chance=None, normal=None):
        if block not in self.blocks:
            return
        if block.kind == "B":
            self.hit_boss(block, damage, normal)
            return
        block.flash = 1.0
        if not block.breakable:
            sfx("G2", 0.04)
            self.burst(block.rect.centerx, block.rect.centery, GREY, 4, speed=80)
            return
        block.hp -= damage
        if block.hp > 0:
            sfx("B4", 0.04)
            self.burst(block.rect.centerx, block.rect.centery, block.color, 6)
            return
        self.destroy_block(block, drop_chance)

    def hit_boss(self, boss, damage, normal=None):
        if self.time < boss.next_hit:
            return
        boss.next_hit = self.time + BOSS_HIT_GAP
        if boss.blocks_hit(self, damage, normal):
            return
        boss.flash = 1.0
        before = boss.stage
        boss.hp -= damage * boss.weakness
        if boss.hp <= 0:
            self.clear_attacks()
            cx, cy = boss.rect.center
            self.destroy_block(boss, 0)
            self.shake = max(self.shake, 20)
            sfx("C2", 0.5)
            for dx in (-70, 0, 70):
                self.burst(cx + dx, cy, random.choice((YELLOW, ORANGE, WHITE)), 50, speed=420)
                self.particles.append({"ring": True, "x": cx + dx, "y": cy, "r": 10,
                                       "life": 0.7, "max": 0.7, "color": PINK})
            return
        sfx("D3", 0.06)
        self.shake = max(self.shake, 3)
        self.burst(boss.rect.centerx, boss.rect.bottom, PINK, 8)
        if boss.stage != before:
            # each phase change shakes a capsule loose, to help with the next one
            boss.fire_timer = boss.fire_gap()
            boss.attacks = []          # start using the new phase's attacks
            self.shake = max(self.shake, 12)
            sfx("F2", 0.3)
            self.burst(*boss.rect.center, YELLOW, 40, speed=360)
            self.floaters.append([boss.rect.centerx, boss.rect.bottom + 24,
                                  f"{boss.name} ENRAGED", 1.5, YELLOW])
            self.capsules.append(Capsule(boss.rect.centerx, boss.rect.bottom,
                                         random.choice(("multi", "wide", "pierce"))))

    # ------------------------------------------------------ boss attacks ---
    def clear_attacks(self):
        self.bolts = []
        for block in self.blocks:
            block.charge = 0.0         # nobody is left partway through a shot
        self.warp = None
        self.jam_timer = 0.0
        self.jam_guard = 0.0

    def jam_paddle(self, x, y, seconds=JAM_TIME):
        self.burst(x, y, RED, 20)
        if self.jam_timer > 0 or self.jam_guard > 0:
            return                     # no chaining jams together
        self.jam_timer = seconds
        self.jam_guard = JAM_GUARD     # counts down once the jam ends
        self.shake = max(self.shake, 8)
        self.floaters.append([self.paddle_x, PADDLE_Y - 30, "JAMMED!", 1.2, RED])
        sfx("D2", 0.2)

    def drone_gap(self):
        """Seconds until the next drone shot; shorter in later sectors."""
        first, last = DRONE_FIRE_GAP
        progress = self.level_index / max(1, len(LEVELS) - 1)
        return (first + (last - first) * progress) * random.uniform(0.75, 1.25)

    def update_drones(self, dt):
        """One drone at a time charges up, then fires at the paddle."""
        if any(b.attached for b in self.balls):
            return
        drones = [b for b in self.blocks if b.kind == "D"]
        for drone in drones:
            if drone.charge > 0:
                drone.charge -= dt
                if drone.charge <= 0:
                    drone.charge = 0.0
                    self.fire_drone(drone)
        self.drone_timer -= dt
        if self.drone_timer <= 0 and drones:
            self.drone_timer = self.drone_gap()
            random.choice(drones).charge = DRONE_CHARGE

    def fire_drone(self, drone):
        x, y = drone.rect.centerx, drone.rect.centery
        aim = math.atan2(self.paddle_x - x, PADDLE_Y - y)
        self.bolts.append({"kind": "drone", "x": x, "y": y,
                           "vx": math.sin(aim) * DRONE_BOLT_SPEED,
                           "vy": math.cos(aim) * DRONE_BOLT_SPEED})
        sfx("G3", 0.05)

    def update_boss(self, dt):
        # everything holds still while the orbs are held for the beam
        if self.orbs_paused:
            return
        boss = self.boss
        if boss and not any(b.attached for b in self.balls):
            boss.update(self, dt)
        self.update_drones(dt)
        self.update_warp(dt)
        self.update_bolts(dt)

    def boss_attack(self, boss, attack):
        x, y = boss.rect.centerx, boss.rect.bottom
        if attack == "volley":
            self.fire_bolts(boss, BOSS_PHASES[boss.stage][2])
            return
        if attack == "seeker":
            self.bolts.append({"kind": "seeker", "x": x, "y": y,
                               "vx": 0.0, "vy": SEEKER_SPEED})
        elif attack == "rain":
            width = WIDTH / RAIN_COLUMNS
            gap = random.randrange(RAIN_COLUMNS - 1)
            for col in range(RAIN_COLUMNS):
                if col not in (gap, gap + 1):
                    self.bolts.append({"kind": "bolt", "x": (col + 0.5) * width, "y": 54,
                                       "vx": 0.0, "vy": RAIN_SPEED})
        elif attack == "warp":
            if isinstance(boss, Mechanoth):     # sideways, across the stage
                area = Rect(0, int(boss.y - WARP_W / 2), WIDTH, WARP_W)
            else:                               # straight down onto the paddle
                left = clamp(self.paddle_x - WARP_W / 2, 0, WIDTH - WARP_W)
                area = Rect(int(left), 50, WARP_W, HEIGHT - 50)
            self.warp = {"area": area, "time": 0.0, "moved": []}
        elif attack == "shield":
            boss.shield = SHIELD_HITS
            boss.shield_timer = SHIELD_TIME
        self.floaters.append([x, y + 24, "WARP BEAM" if attack == "warp" else attack.upper(),
                              1.2, ORANGE])
        sfx("B3", 0.1)

    def update_warp(self, dt):
        if not self.warp:
            return
        before = self.warp["time"]
        self.warp["time"] += dt
        now = self.warp["time"]
        if now >= WARP_WARN + WARP_FIRE:
            self.warp = None
            return
        if now >= WARP_WARN:
            area = self.warp["area"]
            if before < WARP_WARN:
                self.shake = max(self.shake, 8)
                sfx("F2", 0.4)
            if area.colliderect(self.paddle_rect):
                self.jam_paddle(clamp(area.centerx, self.paddle_rect.left,
                                      self.paddle_rect.right), PADDLE_Y)
            for ball in self.balls:
                if (not ball.attached and ball not in self.warp["moved"]
                        and area.inflate(BALL_R, BALL_R).collidepoint(ball.x, ball.y)):
                    self.warp["moved"].append(ball)     # only once per beam
                    self.warp_orb(ball)

    def warp_orb(self, ball):
        """Send an orb somewhere random and clear, in a random direction."""
        def clear(x, y):
            if self.warp and self.warp["area"].inflate(40, 40).collidepoint(x, y):
                return False
            for block in self.blocks:
                if block.kind == "B" and block.radius:
                    if math.hypot(x - block.x, y - block.y) < block.radius + 30:
                        return False
                elif block.rect.inflate(30, 30).collidepoint(x, y):
                    return False
            return True

        for _ in range(60):
            x, y = random.uniform(40, WIDTH - 40), random.uniform(90, 500)
            if clear(x, y):
                break
        else:
            x, y = WIDTH / 2, 500.0    # the stage is packed: just above the paddle
        for spot in ((ball.x, ball.y), (x, y)):
            self.burst(*spot, PURPLE, 24, speed=260)
            self.particles.append({"ring": True, "x": spot[0], "y": spot[1], "r": 6,
                                   "life": 0.35, "max": 0.35, "color": PURPLE})
        speed, angle = ball.speed, random.uniform(0, math.tau)
        ball.x, ball.y = x, y
        ball.vx, ball.vy = math.cos(angle) * speed, math.sin(angle) * speed
        ball.trail = []
        ball.in_armour = False
        sfx("A4", 0.1)

    def update_bolts(self, dt):
        paddle = self.paddle_rect.inflate(8, 8)
        for bolt in list(self.bolts):
            seeker = bolt["kind"] == "seeker"
            if seeker and bolt["y"] < PADDLE_Y - 150:   # then it commits
                steer = clamp(self.paddle_x - bolt["x"], -SEEKER_SPEED, SEEKER_SPEED)
                bolt["vx"] += (steer - bolt["vx"]) * min(1, dt * 2)
            bolt["x"] += bolt["vx"] * dt
            bolt["y"] += bolt["vy"] * dt
            if seeker and any(not b.attached and math.hypot(b.x - bolt["x"], b.y - bolt["y"])
                              < BALL_R + SEEKER_R for b in self.balls):
                self.bolts.remove(bolt)
                self.score += SEEKER_POINTS
                self.floaters.append([bolt["x"], bolt["y"], f"+{SEEKER_POINTS}", 1.0, YELLOW])
                self.burst(bolt["x"], bolt["y"], YELLOW, 24)
                sfx("E5", 0.06)
            elif paddle.collidepoint(bolt["x"], bolt["y"]):
                self.bolts.remove(bolt)
                self.jam_paddle(bolt["x"], bolt["y"],
                                DRONE_JAM_TIME if bolt["kind"] == "drone" else JAM_TIME)
            elif not 30 < bolt["y"] < HEIGHT + 20 or not -20 < bolt["x"] < WIDTH + 20:
                self.bolts.remove(bolt)

    def fire_bolts(self, boss, count):
        x, y = boss.rect.centerx, boss.rect.bottom
        aim = math.atan2(self.paddle_x - x, PADDLE_Y - y)
        for i in range(count):
            angle = aim + (i - (count - 1) / 2) * 0.28
            self.bolts.append({"kind": "bolt", "x": x, "y": y, "vx": math.sin(angle) * BOLT_SPEED,
                               "vy": math.cos(angle) * BOLT_SPEED})
        sfx("B3", 0.1)

    def destroy_block(self, block, drop_chance=None):
        if drop_chance is None:
            drop_chance = POWERUP_CHANCE
        self.blocks.remove(block)
        self.combo += 1
        gained = block.points * self.combo
        self.score += gained
        cx, cy = block.rect.center
        self.floaters.append([cx, cy, f"+{gained}", 1.0, block.color])
        self.burst(cx, cy, block.color, 22 if block.is_drone else 14)

        if block.is_drone:
            self.shake = max(self.shake, 8)
            sfx("C6", 0.12)
        else:
            sfx("E5", 0.05)

        if block.kind == "c":
            self.explode(cx, cy)

        if random.random() < drop_chance:
            kinds = ["multi", "multi", "wide", "wide", "pierce", "pierce", "beam",
                     "gravity"]
            if self.lives < 5:
                kinds.append("life")
            self.capsules.append(Capsule(cx, cy, random.choice(kinds)))

    def explode(self, x, y):
        sfx("C2", 0.25)
        self.shake = max(self.shake, 14)
        self.burst(x, y, YELLOW, 40, speed=360)
        self.particles.append({"ring": True, "x": x, "y": y, "r": 10,
                               "life": 0.4, "max": 0.4, "color": ORANGE})
        for other in list(self.blocks):
            ox, oy = other.rect.center
            if math.hypot(ox - x, oy - y) < 110:
                self.hit_block(other, damage=2)

    # ------------------------------------------------------------- beam ---
    def beam_rect(self, x):
        top = 50
        bottom = int(PADDLE_Y - PADDLE_H / 2)
        return Rect(int(x - BEAM_WIDTH / 2), top, BEAM_WIDTH, bottom - top)

    def fire_beam(self):
        if self.beam_shots <= 0 or self.beam_timer > 0:
            return
        self.beam_shots -= 1
        self.beam_timer = BEAM_TIME
        self.shake = max(self.shake, 6)
        sfx("A5", 0.5)
        self.update_beam()

    def update_beam(self):
        """While the beam is on, keep it on the paddle and burn what it touches."""
        if self.beam_timer <= 0:
            return
        self.beam_x = self.paddle_x
        beam = self.beam_rect(self.beam_x)
        targets = [b for b in self.blocks
                   if b.breakable and not b.is_drone and beam.colliderect(b.rect)]
        for block in targets:
            # an exploding core may already have taken this one out
            if block in self.blocks:
                self.destroy_block(block)

    # --------------------------------------------------------- capsules ---
    def update_capsules(self, dt):
        paddle = self.paddle_rect
        for cap in list(self.capsules):
            cap.y += 170 * dt
            cap.spin += dt * 4
            if cap.rect.colliderect(paddle):
                self.capsules.remove(cap)
                self.apply_powerup(cap.kind)
            elif cap.y > HEIGHT + 20:
                self.capsules.remove(cap)

    def apply_powerup(self, kind):
        sfx("G5", 0.1)
        color = POWERUPS[kind]["color"]
        self.burst(self.paddle_x, PADDLE_Y, color, 20)
        names = {"multi": "MULTI-ORB", "wide": "WIDE DECK",
                 "pierce": "PHASE ORB", "life": "EXTRA LIFE",
                 "beam": "BEAM READY", "gravity": "GRAVITATOR"}
        self.floaters.append([self.paddle_x, PADDLE_Y - 30, names[kind], 1.2, color])
        if kind == "wide":
            self.wide_timer = 12.0
            self.jam_timer = 0.0       # a wide deck also clears a jam
        elif kind == "pierce":
            self.pierce_timer = 7.0
        elif kind == "gravity":
            self.gravity_timer = GRAVITY_TIME
        elif kind == "beam":
            self.beam_shots = min(BEAM_MAX_SHOTS, self.beam_shots + 1)
        elif kind == "life":
            self.lives += 1
        elif kind == "multi":
            new_balls = []
            for ball in self.balls:
                if ball.attached:
                    continue
                for spread in (-0.35, 0.35):
                    cos_a, sin_a = math.cos(spread), math.sin(spread)
                    vx = ball.vx * cos_a - ball.vy * sin_a
                    vy = ball.vx * sin_a + ball.vy * cos_a
                    new_ball = Ball(ball.x, ball.y, vx, vy)
                    new_ball.in_armour = ball.in_armour
                    new_ball.charged = ball.charged   # perfect orbs split into perfect orbs
                    new_balls.append(new_ball)
            self.balls.extend(new_balls[:12])

    # ---------------------------------------------------------- outcomes ---
    def lose_orb(self):
        self.lives -= 1
        self.orbs_lost += 1
        self.shake = 12
        self.capsules.clear()
        self.wide_timer = self.pierce_timer = self.gravity_timer = 0
        self.beam_shots = 0
        self.beam_timer = 0.0
        self.clear_attacks()
        if self.boss:
            self.boss.orb_lost()
        sfx("C3", 0.3)
        if self.lives <= 0:
            self.record_score()
            self.state = "gameover"
        else:
            self.dock_ball()

    def record_score(self):
        if self.score > self.best_score:
            self.best_score = self.score
            save_high_score(self.best_score)

    def check_end_conditions(self):
        if self.drones_left() == 0:
            self.level_broken = self.broken_fraction()
            stars = self.stars_for(self.level_broken)
            self.level_stars = stars
            self.total_stars.append(stars)
            self.score += 500 * stars
            self.record_score()
            self.clear_attacks()
            self.state = "clear"
            for _ in range(4):
                self.burst(random.uniform(200, WIDTH - 200),
                           random.uniform(150, 400),
                           random.choice((CYAN, PINK, YELLOW, GREEN)), 30, speed=300)
            sfx("C5", 0.15)

    def next_level(self):
        self.level_index += 1
        if self.level_index >= len(LEVELS):
            self.state = "win"
        else:
            self.load_level()
            self.state = "play"

    # --------------------------------------------------------- particles ---
    def burst(self, x, y, color, count, speed=220):
        for _ in range(count):
            angle = random.uniform(0, math.tau)
            spd = random.uniform(0.3, 1.0) * speed
            life = random.uniform(0.3, 0.8)
            self.particles.append({"x": x, "y": y,
                                   "vx": math.cos(angle) * spd,
                                   "vy": math.sin(angle) * spd,
                                   "life": life, "max": life, "color": color})

    def update_particles(self, dt):
        alive = []
        for p in self.particles:
            p["life"] -= dt
            if p["life"] <= 0:
                continue
            if p.get("ring"):
                p["r"] += 320 * dt
            else:
                p["x"] += p["vx"] * dt
                p["y"] += p["vy"] * dt
                p["vx"] *= 0.96
                p["vy"] = p["vy"] * 0.96 + 300 * dt
            alive.append(p)
        self.particles = alive[-600:]
        for f in self.floaters:
            f[1] -= 40 * dt
            f[3] -= dt
        self.floaters = [f for f in self.floaters if f[3] > 0]

    # ======================================================== drawing ===
    def draw(self):
        screen.fill(BG)
        self.draw_background()
        if self.state == "title":
            self.draw_title()
            return
        if self.state == "win":
            self.draw_win()
            return

        self.draw_blocks()
        self.draw_beam()
        self.draw_bolts()
        self.draw_capsules()
        self.draw_aim()
        self.draw_paddle()
        self.draw_balls()
        self.draw_particles()

        # Shake only the playfield, and only during play; the HUD and any
        # overlay text are drawn afterwards so they always stay steady.
        if self.shake > 0 and self.state == "play":
            screen.surface.scroll(int(random.uniform(-self.shake, self.shake)),
                                  int(random.uniform(-self.shake, self.shake)))

        self.draw_hud()

        if self.banner_timer > 0 and self.state == "play":
            alpha = min(1, self.banner_timer)
            screen.draw.text(self.level_name, center=(WIDTH / 2, HEIGHT / 2 + 40),
                             fontsize=56, color=shade(CYAN, alpha),
                             owidth=1, ocolor=shade(PURPLE, alpha))
        if self.state == "paused":
            self.draw_overlay("PAUSED", "Press P to resume")
        elif self.state == "clear":
            self.draw_clear()
        elif self.state == "gameover":
            self.draw_overlay("SIGNAL LOST", f"Score {self.score}   -   click to retry",
                              color=RED)

    def draw_background(self):
        for x, y, size in self.stars:
            c = 60 + size * 50
            screen.draw.filled_rect(Rect(x, y, size, size), (c, c, min(255, c + 40)))
        # synthwave horizon grid at the bottom
        horizon = HEIGHT - 140
        for i in range(8):
            t = ((i + (self.time * 0.6) % 1) / 8) ** 2
            y = horizon + t * 140
            screen.draw.line((0, y), (WIDTH, y), shade(PURPLE, 0.25 + t * 0.4))
        for i in range(-10, 11):
            x_top = WIDTH / 2 + i * 40
            x_bottom = WIDTH / 2 + i * 160
            screen.draw.line((x_top, horizon), (x_bottom, HEIGHT), shade(PURPLE, 0.3))

    def draw_blocks(self):
        target = self.balls[0] if self.balls else None
        for b in self.blocks:
            r = b.rect
            if b.kind == "B":
                if isinstance(b, DreadBorax):
                    self.draw_borax(b)
                elif isinstance(b, Mechanoth):
                    self.draw_mechanoth(b, target)
                else:
                    self.draw_eye(b, target)
                self.draw_boss_health(b)
                continue
            if b.is_drone:
                self.draw_drone(b, target)
                continue
            base = b.color
            if b.kind == "s":
                base = shade(base, 0.45 + 0.55 * b.hp / b.max_hp)
            if b.kind == "c":
                pulse = 0.75 + 0.25 * math.sin(self.time * 6 + b.phase)
                base = shade(base, pulse)
                draw_glow(r.center, 34, shade(ORANGE, 0.5))
            fill = shade(base, 0.35)
            if b.flash:
                fill = tuple(int(f + (255 - f) * b.flash * 0.7) for f in fill)
            screen.draw.filled_rect(r, fill)
            screen.draw.rect(r, base)
            screen.draw.line((r.left + 3, r.top + 3), (r.right - 4, r.top + 3),
                             shade(base, 1.3))
            if b.kind == "x":
                for k in range(r.left + 6, r.right - 4, 12):
                    screen.draw.line((k, r.bottom - 4), (k + 8, r.top + 6), shade(GREY, 0.7))
            elif b.kind == "c":
                screen.draw.filled_circle(r.center, 7, YELLOW)
            elif b.kind == "s" and b.hp < b.max_hp:
                self.draw_cracks(b)

    def draw_cracks(self, b):
        """Glowing fractures, hotter and more of them the closer to breaking."""
        critical = b.hp == 1
        lines = b.cracks[0] + (b.cracks[1] if critical else [])
        pulse = 0.85 + 0.15 * math.sin(self.time * 5 + b.phase) if critical else 0.8
        core = shade((245, 225, 255) if critical else (190, 140, 255), pulse)
        for points in lines:
            pygame.draw.lines(screen.surface, (8, 2, 18), False, points, 4)
        if critical:
            for points in lines:
                pygame.draw.lines(screen.surface, shade(PURPLE, 0.75), False, points, 2)
        for points in lines:
            pygame.draw.lines(screen.surface, core, False, points)
        if critical:
            for chip in b.chips:
                pygame.draw.polygon(screen.surface, BG, chip)

    def draw_drone(self, b, target):
        """A hovering gun drone: an armoured pod with a tracking eye, carried
        by two rotors."""
        cx, cy = b.rect.center
        cy += math.sin(self.time * 3 + b.phase) * 3
        hurt = b.hp < b.max_hp
        ready = 1 - b.charge / DRONE_CHARGE if b.charge > 0 else 0.0
        tilt = math.sin(self.time * 1.7 + b.phase) * 1.5   # it rocks as it hovers
        draw_glow((cx, cy), 42, shade(RED if ready else PINK, 0.35 + 0.6 * ready))

        # the pod, drawn once for each look and reused
        body = drone_body(hurt)
        if b.flash:
            body = body.copy()
            body.fill((int(200 * b.flash),) * 3, special_flags=pygame.BLEND_RGB_ADD)
        screen.surface.blit(body, (cx - body.get_width() / 2, cy - body.get_height() / 2))

        # rotors: a blurred disc and a sweeping blade on each side
        for side in (-1, 1):
            rx, ry = cx + side * 30, cy - 9 + side * tilt
            wobble = random.uniform(-1, 1) if hurt and side > 0 else 0
            blur = Rect(rx - 11, ry - 2 + wobble, 22, 4)
            pygame.draw.ellipse(screen.surface, shade(PINK, 0.45), blur)
            spin = self.time * (31 if side > 0 else -29) + b.phase
            for blade in (0, math.pi / 2):
                reach = 11 * math.cos(spin + blade)
                pygame.draw.line(screen.surface, (255, 190, 235),
                                 (rx - reach, ry + wobble), (rx + reach, ry + wobble), 2)
            screen.draw.filled_circle((rx, ry + wobble), 2, WHITE)

        # the eye: a lens in a socket, tracking the orb
        ex, ey = 0.0, 0.0
        if target:
            dx, dy = target.x - cx, target.y - cy
            d = math.hypot(dx, dy) or 1
            ex, ey = dx / d * 3, dy / d * 3
        iris = RED if hurt or ready else YELLOW
        size = 5 + 2.5 * ready
        screen.draw.filled_circle((cx + ex, cy + ey), size + 1.5, shade(iris, 0.35))
        screen.draw.filled_circle((cx + ex, cy + ey), size, iris)
        screen.draw.filled_circle((cx + ex * 1.2, cy + ey * 1.2), max(1.5, size * 0.4), BG)
        screen.draw.filled_circle((cx + ex - 2, cy + ey - 2), 1.5, WHITE)
        if ready:                      # sights closing in as it charges a shot
            gap = 16 - 8 * ready
            for angle in (0.8, 2.35, 3.9, 5.5):
                px, py = cx + math.cos(angle) * gap, cy + math.sin(angle) * gap
                pygame.draw.line(screen.surface, RED, (px, py),
                                 (px + math.cos(angle) * 4, py + math.sin(angle) * 4), 2)

        # a blinking light on its antenna, and sparks once it's damaged
        blink = PINK if int(self.time * 3 + b.phase) % 2 else WHITE
        screen.draw.filled_circle((cx + 7, cy - 17), 2, blink)
        if hurt and random.random() < 0.25:
            sx, sy = cx + random.uniform(-14, 14), cy + random.uniform(-6, 8)
            for _ in range(3):
                angle = random.uniform(0, math.tau)
                pygame.draw.line(screen.surface, random.choice((YELLOW, ORANGE, WHITE)), (sx, sy),
                                 (sx + math.cos(angle) * 4, sy + math.sin(angle) * 4))

    def draw_eye(self, b, target):
        """A colossal war machine built around one camera eye: riveted armour,
        antenna horns, armoured wings and segmented cable arms with claws,
        in front of a crackling hex-field."""
        r = b.rect
        cx, cy = r.center
        hot = (PINK, ORANGE, RED)[b.stage]
        pulse = 0.7 + 0.3 * math.sin(self.time * (3 + 3 * b.stage))
        ready = clamp(1 - b.fire_timer / 0.6, 0, 1)
        warping = bool(self.warp)
        glare = PURPLE if warping else RED if ready else hot
        spin = self.time * (0.5 + 0.35 * b.stage)
        half_w, half_h, scale = 330, 150, 2
        layer = pygame.Surface((half_w * 2 * scale, half_h * 2 * scale), pygame.SRCALPHA)

        def tint(color, amount=1.0):
            color = shade(color, amount)
            if b.flash:
                color = tuple(int(c + (255 - c) * b.flash * 0.7) for c in color)
            return color

        def at(x, y):
            return (half_w + x) * scale, (half_h + y) * scale

        def poly(points, fill, edge=None, width=1):
            points = [at(*point) for point in points]
            pygame.draw.polygon(layer, fill, points)
            if edge:
                pygame.draw.polygon(layer, edge, points, int(width * scale))

        def disc(x, y, radius, color, width=0):
            pygame.draw.circle(layer, color, at(x, y), radius * scale, int(width * scale))

        def line(start, end, color, width):
            pygame.draw.line(layer, color, at(*start), at(*end), max(1, int(width * scale)))

        def lerp(a, c, t):
            return a[0] + (c[0] - a[0]) * t, a[1] + (c[1] - a[1]) * t

        dark, steel, light = (16, 12, 30), (70, 64, 104), (178, 172, 214)
        outline = tint(hot, 0.85)
        blink = int(self.time * 4) % 2

        # ---- armoured wings: struts from a hydraulic arm, plated between
        beat = math.sin(self.time * (1.6 + 0.4 * b.stage))
        for side in (-1, 1):
            def wing(x, y):            # the far parts flex as it beats
                lift = beat * 12 * (x / 300) ** 1.5
                return side * x * (1 - 0.03 * beat), y - lift
            shoulder, root = wing(56, -22), wing(78, 30)
            wrist = wing(168, -70)
            tips = [wing(*q) for q in ((318, -64), (316, 4), (262, 58), (178, 62))]
            # plates: one fan of panels between each pair of struts
            fans = [(shoulder, wrist, tips[0])] + list(zip([wrist] * 3, tips, tips[1:])) + [(wrist, tips[3], root)]
            for k, (a, c, e) in enumerate(fans):
                for n in range(3):     # each fan is three overlapping vanes
                    t0, t1 = n / 3, (n + 1) / 3 + 0.04
                    vane = [a, lerp(c, e, t0), lerp(c, e, min(1, t1))]
                    poly(vane, tint(steel, 0.75 + 0.12 * ((k + n) % 2)), tint(dark))
                    p0, p1 = lerp(a, lerp(c, e, t0), 0.45), lerp(a, lerp(c, e, t0), 0.95)
                    line(p0, p1, tint(light, 0.35), 1)
                line(c, e, tint(dark), 2)                       # its trailing edge, lit
                line(c, e, tint(hot, 0.45 + 0.35 * pulse), 1)
            if b.stage:                # blown-out plates, sparking, once it's been hurt
                for k, (fx, fy, wide, tall) in enumerate(((262, -44, 15, 12), (286, -22, 9, 8))[:b.stage]):
                    hx, hy = wing(fx, fy)
                    hole = [(hx + math.cos(a) * wide * (0.7 + 0.35 * (n % 2)) * side,
                             hy + math.sin(a) * tall * (0.7 + 0.35 * (n % 2)))
                            for n, a in ((n, n * math.tau / 12) for n in range(12))]
                    poly(hole, tint(hot, 0.5), tint(hot, 0.5), 3)
                    poly(hole, (4, 2, 10), tint(hot, 1.1), 1)
                    for w in range(3):  # torn wiring hanging in the gap
                        wx = hx + side * (w - 1) * wide * 0.4
                        line((wx, hy - tall * 0.6), (wx + side * 2, hy + tall * 0.2 + w * 2),
                             (CYAN, YELLOW, hot)[w], 1)
            # the struts, with a piston driving the main arm
            line(shoulder, wrist, tint(dark), 12)
            line(shoulder, wrist, tint(steel, 1.3), 9)
            line(lerp(shoulder, wrist, 0.1), lerp(shoulder, wrist, 0.9), tint(light, 0.8), 2)
            elbow = lerp(shoulder, wrist, 0.55)
            line(root, elbow, tint(dark), 6)                    # the piston
            line(root, lerp(root, elbow, 0.55), tint(steel, 1.1), 4)
            line(lerp(root, elbow, 0.5), elbow, tint(light, 0.95), 2)
            for q in tips:
                line(wrist, q, tint(dark), 6)
                line(wrist, q, tint(steel, 1.25), 4)
                line(wrist, q, tint(light, 0.6), 1)
                disc(*q, 4, tint(dark))                         # a thruster at each tip
                disc(*q, 2.5, tint(hot, pulse))
            for x, y in (wrist, shoulder):                     # geared joints
                for k in range(8):
                    a = spin * side + k * math.tau / 8
                    poly([(x + math.cos(a - 0.2) * 7, y + math.sin(a - 0.2) * 7),
                          (x + math.cos(a - 0.15) * 10, y + math.sin(a - 0.15) * 10),
                          (x + math.cos(a + 0.15) * 10, y + math.sin(a + 0.15) * 10),
                          (x + math.cos(a + 0.2) * 7, y + math.sin(a + 0.2) * 7)], tint(steel, 1.2))
                disc(x, y, 8, tint(steel, 1.1), 0)
                disc(x, y, 8, tint(dark), 1.5)
                disc(x, y, 3, tint(hot, pulse))
            # a blade fixed to the wrist
            poly([(wrist[0] - side * 4, wrist[1] - 6), (wrist[0] + side * 5, wrist[1] - 6),
                  (wrist[0] + side * 12, wrist[1] - 22), (wrist[0] + side * 1, wrist[1] - 15)],
                 tint(light, 0.9), tint(dark))

        # ---- a hex-field crackling behind it, wider as it gets angrier
        rift = []
        width, height = 140 + 8 * b.stage, 54 + 5 * b.stage
        for k in range(40):
            a = k * math.tau / 40
            rift.append((math.cos(a) * width, math.copysign(abs(math.sin(a)) ** 0.8, math.sin(a)) * height))
        for grow, amount in ((1.0, 0.1), (0.8, 0.16), (0.6, 0.24)):
            pygame.draw.polygon(layer, shade(hot, amount * (0.8 + 0.2 * pulse)),
                                [at(x * grow, y * grow) for x, y in rift])
        size = 9
        for row in range(-6, 7):
            for col in range(-9, 10):
                x = col * size * 1.73 + (row % 2) * size * 0.87
                y = row * size * 1.5
                if (x / width) ** 2 + (y / height) ** 2 > 0.8:
                    continue
                lit = 0.25 + 0.3 * max(0.0, math.sin(self.time * 3 - math.hypot(x, y) * 0.05))
                hexagon = [(x + math.cos(k * math.pi / 3 + math.pi / 6) * size * 0.9,
                            y + math.sin(k * math.pi / 3 + math.pi / 6) * size * 0.9) for k in range(6)]
                pygame.draw.polygon(layer, tint(hot, lit), [at(*q) for q in hexagon], scale)
        pygame.draw.polygon(layer, tint(hot, 0.3 + 0.2 * pulse), [at(*q) for q in rift], 3 * scale)
        pygame.draw.polygon(layer, tint(hot, 0.95), [at(*q) for q in rift], scale)

        # ---- a tilted track ring turning around it, carrying sensor pods
        rings = []
        for radius, squash, tilt, speed in ((128, 0.3, -0.18, 1.0),):
            ct, st = math.cos(tilt), math.sin(tilt)
            points = []
            for k in range(49):
                t = k * math.tau / 48
                x, y = math.cos(t) * radius, math.sin(t) * radius * squash
                points.append((x * ct - y * st, x * st + y * ct, math.sin(t)))
            marks = []
            for k in range(6):
                t = spin * speed + k * math.tau / 6
                x, y = math.cos(t) * radius, math.sin(t) * radius * squash
                marks.append((x * ct - y * st, x * st + y * ct, math.sin(t)))
            rings.append((points, marks))

        def draw_rings(front):
            for points, marks in rings:
                for k, ((x0, y0, d0), (x1, y1, d1)) in enumerate(zip(points, points[1:])):
                    if (d0 + d1 > 0) == front:
                        line((x0, y0), (x1, y1), tint(dark), 5)
                        line((x0, y0), (x1, y1), tint(steel, 1.0 + 0.3 * (d0 + d1) / 2), 3)
                        if k % 2:
                            disc(x0, y0, 0.8, tint(light, 0.8))
                for x, y, depth in marks:
                    if (depth > 0) == front:
                        size = 4.5 + 1.5 * depth
                        poly([(x - size, y - size * 0.6), (x + size, y - size * 0.6),
                              (x + size, y + size * 0.6), (x - size, y + size * 0.6)],
                             tint(steel, 1.2 + 0.2 * depth), tint(dark))
                        disc(x, y, size * 0.4, tint(glare, 0.6 + 0.4 * pulse))

        for radius, strength in ((150, 0.3), (110, 0.45)):
            draw_glow((cx, cy), radius, shade(hot, round(strength * pulse, 1)))
        draw_rings(False)

        # ---- cable arms: segmented, with clawed grabbers at their ends
        length = 124 + 16 * b.stage
        for side in (-1, 1):
            for n, (bx, by, heading, curl) in enumerate(((94, -12, -0.85, 2.0), (98, 4, -0.15, 0.9), (80, 26, 0.55, -0.7))):
                chain = []
                x, y = bx, by
                steps = 16
                for k in range(steps + 1):
                    t = k / steps
                    chain.append((side * x, y, 9 * (1 - t) ** 0.7 + 2.5))
                    angle = (heading + curl * t * t
                             + math.sin(self.time * 2.4 - k * 0.45 + n * 2.1 + side) * 0.35 * t)
                    x += math.cos(angle) * length / steps
                    y += math.sin(angle) * length / steps
                for extra, color in ((3, tint(dark)), (0, tint(steel, 0.9))):
                    for (x0, y0, s0), (x1, y1, _) in zip(chain, chain[1:]):
                        line((x0, y0), (x1, y1), color, s0 * 2 + extra)
                        disc(x1, y1, (s0 * 2 + extra) / 2 - 0.5, color)
                for k in range(1, steps):               # armoured segment collars
                    (x0, y0, _), (x1, y1, size), (x2, y2, _) = chain[k - 1], chain[k], chain[k + 1]
                    d = math.hypot(x2 - x0, y2 - y0) or 1
                    dx, dy = (x2 - x0) / d, (y2 - y0) / d
                    nx, ny = -dy, dx
                    collar = size + 1.5
                    poly([(x1 + nx * collar - dx * 2, y1 + ny * collar - dy * 2),
                          (x1 + nx * collar + dx * 2, y1 + ny * collar + dy * 2),
                          (x1 - nx * collar + dx * 2, y1 - ny * collar + dy * 2),
                          (x1 - nx * collar - dx * 2, y1 - ny * collar - dy * 2)],
                         tint(light, 0.75 - 0.25 * (k / steps)), tint(dark))
                    if k % 4 == 2:     # a running light
                        disc(x1, y1, 1.6, tint(hot, 0.5 + 0.5 * ((k // 4 + int(self.time * 6)) % 2)))
                # a three-fingered grabber at the tip, clamping open and shut
                (x0, y0, _), (x1, y1, _) = chain[-3], chain[-1]
                d = math.hypot(x1 - x0, y1 - y0) or 1
                dx, dy = (x1 - x0) / d, (y1 - y0) / d
                grip = max(0.0, math.sin(self.time * 3.2 + n * 1.9 + side * 0.7)) ** 3
                gape = 0.25 + 0.75 * grip + 0.4 * ready
                disc(x1, y1, 7, tint(dark))
                disc(x1, y1, 5.5, tint(steel, 1.3))
                disc(x1 + dx * 3, y1 + dy * 3, 2.5 + 2 * gape, tint(hot, 0.6 + 0.4 * pulse))
                for flip in (-1, 0, 1):
                    spread = flip * (0.35 + 0.6 * gape)
                    ca, sa = math.cos(spread), math.sin(spread)
                    fx, fy = dx * ca - dy * sa, dx * sa + dy * ca          # this finger's direction
                    gx, gy = -fy, fx
                    bend = -flip * 0.9 if flip else 0.0

                    def finger(f, s):
                        return (x1 + fx * f + gx * (s + bend * f * f / 18),
                                y1 + fy * f + gy * (s + bend * f * f / 18))
                    poly([finger(3, -2.5), finger(12, -2), finger(19, 0), finger(12, 2), finger(3, 2.5)],
                         tint(light, 0.95), tint(dark))
                    disc(*finger(10, 0), 1.6, tint(dark))

        # ---- the hull: riveted armour plating. Its outline is where orbs bounce off.
        hull = b.hull()
        inner = []
        for x, y in hull:
            d = math.hypot(x, y) or 1
            inner.append((x / d * 46, y / d * 46))
        for i in range(len(hull)):
            j = (i + 1) % len(hull)
            plate = [inner[i], hull[i], hull[j], inner[j]]
            mx = sum(q[0] for q in plate) / 4
            my = sum(q[1] for q in plate) / 4
            d = math.hypot(mx, my) or 1
            lit = (-0.55 * mx - 0.85 * my) / d          # light from the top left
            poly(plate, tint(steel, 1.0 + 0.35 * lit), tint(dark), 1.5)
            # a raised inner panel on each plate, with a bevel
            panel = [lerp((mx, my), q, 0.72) for q in plate]
            poly(panel, tint(steel, 1.12 + 0.35 * lit), tint(dark))
            line(panel[0], panel[1], tint(light, 0.6 + 0.3 * lit), 1)
            for q in plate:            # rivets in the corners
                rx, ry = lerp(q, (mx, my), 0.14)
                disc(rx, ry, 1.6, tint(dark))
                disc(rx - 0.4, ry - 0.4, 0.9, tint(light, 0.9))
        for i, (x0, y0) in enumerate(hull):           # cooling vents on the side plates
            x1, y1 = hull[(i + 1) % len(hull)]
            if abs(x0 + x1) < 140 or y0 + y1 < -30:
                continue
            for k in range(4):
                t = 0.3 + k * 0.12
                px, py = lerp(lerp((x0, y0), (x1, y1), t), (0, 0), 0.22)
                line((px - 5 * (1 if x0 > 0 else -1), py - 2), (px + 5 * (1 if x0 > 0 else -1), py + 2), tint(dark), 2)
                line((px - 5 * (1 if x0 > 0 else -1), py - 2), (px + 5 * (1 if x0 > 0 else -1), py + 2),
                     tint(hot, 0.3 + 0.3 * pulse), 1)
        for i in range(len(hull)):                     # fins along its upper edges
            j = (i + 1) % len(hull)
            (x0, y0), (x1, y1) = hull[i], hull[j]
            if y0 + y1 > -20:
                continue
            seg = math.hypot(x1 - x0, y1 - y0)
            nx, ny = (y1 - y0) / seg, -(x1 - x0) / seg
            ux, uy = (x1 - x0) / seg, (y1 - y0) / seg
            for t in (0.25, 0.5, 0.75):
                px, py = x0 + (x1 - x0) * t, y0 + (y1 - y0) * t
                poly([(px - ux * 4, py - uy * 4), (px - ux * 2 + nx * 8, py - uy * 2 + ny * 8),
                      (px + ux * 3 + nx * 8, py + uy * 3 + ny * 8), (px + ux * 4, py + uy * 4)],
                     tint(steel, 1.2), tint(dark))
        # readouts: rows of lights flickering across the lower plates
        for side in (-1, 1):
            for row in range(2):
                for k in range(5):
                    on = (k * 7 + row * 3 + int(self.time * (5 + 3 * b.stage)) * (k + 1)) % 4 != 0
                    x, y = side * (52 + k * 6), 18 + row * 5
                    poly([(x - 2, y - 1.5), (x + 2, y - 1.5), (x + 2, y + 1.5), (x - 2, y + 1.5)],
                         tint(glare if on else dark, 0.9 if on else 1.0))
        # a steel rim with indicator lights at each corner
        rim = [(x * 0.87, y * 0.84) for x, y in hull]
        pygame.draw.polygon(layer, tint(steel, 1.35), [at(*q) for q in hull], int(5 * scale))
        pygame.draw.polygon(layer, tint(light, 0.9), [at(*q) for q in hull], int(1.5 * scale))
        pygame.draw.polygon(layer, tint(dark), [at(x * 0.95, y * 0.92) for x, y in hull], scale)
        for k, (x, y) in enumerate(rim):
            disc(x, y, 3.6, tint(dark))
            disc(x, y, 2.6, tint(glare if (k + blink) % 2 or ready else steel, 0.6 + 0.4 * pulse))
            disc(x - 0.8, y - 0.8, 0.8, WHITE)
        # power conduits running out from the eye on each side
        for side in (-1, 1):
            for up in (-1, 1):
                pipe = [(side * 44, up * 10), (side * 58, up * 14), (side * 74, up * 14), (side * 84, up * 6)]
                pygame.draw.lines(layer, tint(dark), False, [at(*q) for q in pipe], 6 * scale)
                pygame.draw.lines(layer, tint(light, 0.7), False, [at(*q) for q in pipe], 4 * scale)
                pygame.draw.lines(layer, tint(hot, 0.4 + 0.4 * pulse), False, [at(*q) for q in pipe], scale)
                for q in pipe[1:3]:     # couplings
                    poly([(q[0] - 2.5, q[1] - 4), (q[0] + 2.5, q[1] - 4), (q[0] + 2.5, q[1] + 4),
                          (q[0] - 2.5, q[1] + 4)], tint(steel, 1.4), tint(dark))
            disc(side * 86, 0, 6, tint(dark))
            disc(side * 86, 0, 4.5, tint(steel, 1.3))
            disc(side * 86, 0, 2.5, tint(glare, pulse))
        pygame.draw.polygon(layer, outline, [at(*q) for q in hull], int(2 * scale))
        paths = self.draw_molten_cracks(b, layer, at, scale, tint, hot, (255, 240, 200), pulse)

        # ---- antenna horns: banded masts with beacons on their tips
        def horn(base, bend, tip, width, bands):
            left, right = [], []
            for k in range(13):
                t = k / 12
                x = (1 - t) ** 2 * base[0] + 2 * (1 - t) * t * bend[0] + t * t * tip[0]
                y = (1 - t) ** 2 * base[1] + 2 * (1 - t) * t * bend[1] + t * t * tip[1]
                tx = 2 * (1 - t) * (bend[0] - base[0]) + 2 * t * (tip[0] - bend[0])
                ty = 2 * (1 - t) * (bend[1] - base[1]) + 2 * t * (tip[1] - bend[1])
                d = math.hypot(tx, ty) or 1
                half = width * (1 - 0.75 * t) / 2
                left.append((x - ty / d * half, y + tx / d * half))
                right.append((x + ty / d * half, y - tx / d * half))
            poly(left + right[::-1], tint(steel, 1.0), tint(dark))
            poly(left + [((l[0] + q[0]) / 2, (l[1] + q[1]) / 2) for l, q in zip(left, right)][::-1],
                 tint(steel, 1.35))     # the lit side
            for k in range(1, bands + 1):   # armoured bands round the mast
                m = k * 11 // (bands + 1)
                a, c = left[m], right[m]
                ex, ey = (left[m + 1][0] - a[0]) * 0.6, (left[m + 1][1] - a[1]) * 0.6
                poly([a, c, (c[0] + ex, c[1] + ey), (a[0] + ex, a[1] + ey)], tint(light, 0.8), tint(dark))
            tip_x, tip_y = (left[-1][0] + right[-1][0]) / 2, (left[-1][1] + right[-1][1]) / 2
            disc(tip_x, tip_y, 3.5, tint(dark))
            disc(tip_x, tip_y, 2.5, tint(glare if blink or ready else hot, 0.5 + 0.5 * pulse))

        for side in (-1, 1):
            horn((side * 84, -22), (side * 118, -40), (side * 150, -26), 12, 3)
            horn((side * 44, -32), (side * 60, -86), (side * 142, -66), 22, 5)

        # ---- the great eye: a camera lens in a geared mount
        disc(0, 0, 42, tint(dark))
        for k in range(18):            # gear teeth turning round the mount
            a = -spin * 1.2 + k * math.tau / 18
            ca, sa = math.cos(a), math.sin(a)
            poly([(ca * 38 - sa * 3.5, sa * 38 + ca * 3.5), (ca * 44 - sa * 2.5, sa * 44 + ca * 2.5),
                  (ca * 44 + sa * 2.5, sa * 44 - ca * 2.5), (ca * 38 + sa * 3.5, sa * 38 - ca * 3.5)],
                 tint(steel, 1.3), tint(dark))
        disc(0, 0, 39, tint(steel, 1.4), 4)
        for k in range(36):            # a focus ring with tick marks
            a = spin * 0.8 + k * math.tau / 36
            reach = 33 if k % 3 else 31
            line((math.cos(a) * 36.5, math.sin(a) * 36.5), (math.cos(a) * reach, math.sin(a) * reach),
                 tint(light if k % 3 else glare, 0.8), 1)
        disc(0, 0, 36, outline, 1.5)
        for k in range(6):             # the white of the eye, bloodshot towards the rim
            t = k / 5
            disc(0, 0, 34.5 - k * 2.5, tint(tuple(int(a + (c - a) * t) for a, c in
                                                   zip((70, 14, 40), (34, 10, 46)))))
        for k in range(12):            # veins
            a = k * math.tau / 12 + 0.2 * math.sin(k * 2.3)
            x0, y0 = math.cos(a) * 34, math.sin(a) * 34
            x1, y1 = math.cos(a + 0.18) * 27, math.sin(a + 0.18) * 27
            line((x0, y0), (x1, y1), tint(hot, 0.55), 1)
            line((x1, y1), (math.cos(a - 0.05) * 21, math.sin(a - 0.05) * 21), tint(hot, 0.4), 1)
        ex = ey = 0.0                  # it watches the orb
        if target:
            dx, dy = target.x - cx, target.y - cy
            d = math.hypot(dx, dy) or 1
            ex, ey = dx / d * 10, dy / d * 10
        iris = 20 + 2 * ready
        for k in range(8):
            t = k / 7
            color = tuple(int(a + (c - a) * t) for a, c in zip(shade(glare, 0.2), glare))
            disc(ex, ey, iris * (1 - 0.6 * t), tint(color))
        for k in range(28):            # fibres spiralling inside the iris
            a = spin * 1.5 + k * math.tau / 28
            near, far = (7, iris - 2) if k % 2 else (9, iris - 6)
            line((ex + math.cos(a) * near, ey + math.sin(a) * near),
                 (ex + math.cos(a + 0.35) * far, ey + math.sin(a + 0.35) * far),
                 tint(YELLOW if k % 2 else WHITE, 0.4 + 0.3 * pulse), 1)
        disc(ex, ey, iris - 1, tint(glare, 0.6), 1)
        disc(ex, ey, iris, tint(dark), 2)
        # a slit pupil, which opens wide before it attacks
        wide = 3.5 + 6 * ready + (3 if warping else 0)
        slit = [(ex + math.copysign(abs(math.sin(a)) ** 1.6, math.sin(a)) * wide, ey - math.cos(a) * 16)
                for a in (k * math.tau / 24 for k in range(24))]
        poly(slit, (6, 2, 12), tint(YELLOW, pulse), 1)
        disc(ex - 7, ey - 8, 3.5, WHITE)
        disc(ex + 6, ey + 8, 1.8, tint(WHITE, 0.8))
        # blast shutters: they snap shut, close in when it's angry, and open to attack
        shut = max(0.0, 1 - abs((self.time % 4.6) - 0.12) / 0.12)
        opened = clamp(0.8 - 0.12 * b.stage + 0.3 * ready - shut * (1 - ready), 0.04, 1.0)
        for up in (-1, 1):
            rim, edge = [], []
            for k in range(17):
                x = -36 + 72 * k / 16
                curve = math.sqrt(max(0.0, 36 * 36 - x * x))
                rim.append((x, up * curve))
                edge.append((x, up * max(36 * opened, 0) if abs(up * curve) > 36 * opened else up * curve))
            poly(rim + edge[::-1], tint(steel, 1.3 if up < 0 else 0.95))
            y = up * 36 * opened
            for k in range(-5, 6, 2):  # hazard stripes along the shutter's edge
                x = k * 6
                if abs(x) + 3 > math.sqrt(max(0.0, 36 * 36 - y * y)):
                    continue
                poly([(x - 3, y), (x + 1, y), (x + 4, y + up * 4), (x, y + up * 4)], tint(YELLOW, 0.75))
            pygame.draw.lines(layer, tint(dark), False, [at(*q) for q in edge], 3 * scale)
            pygame.draw.lines(layer, tint(hot, pulse), False, [at(*q) for q in edge], scale)
        draw_rings(True)

        # ---- its shield: one ring for each hit it can still take
        for k in range(b.shield):
            ring = Rect(0, 0, (r.width + 22 + k * 14) * scale, (r.height + 22 + k * 12) * scale)
            ring.center = at(0, 0)
            pygame.draw.ellipse(layer, tint(CYAN, 0.55 + 0.45 * pulse), ring, 2 * scale)
            for n in range(10):
                a = self.time * (1 if k else -1) + n * math.tau / 10
                disc(math.cos(a) * ring.width / 2 / scale, math.sin(a) * ring.height / 2 / scale, 2.5, WHITE)

        small = pygame.transform.smoothscale(layer, (half_w * 2, half_h * 2))
        screen.surface.blit(small, (cx - half_w, cy - half_h))

        # ---- light
        def place(x, y):
            return cx + x, cy + y

        self.glow_cracks(b, paths, place, hot, pulse)
        if opened > 0.3:
            draw_glow(place(ex, ey), 46, shade(glare, round(0.5 * pulse + 0.5 * ready, 1)))
        if warping or ready > 0.5:
            draw_glow(place(0, 0), 92, shade(glare, 0.7))
        # electric arcs from the edge of the field once it's enraged
        if b.stage and self.state == "play" and random.random() < 0.12 * b.stage:
            x, y = random.choice(rift)
            arc = [place(x, y)]
            for k in range(1, 7):
                t = k / 7
                arc.append(place(x * (1 - t * 0.6) + random.uniform(-6, 6),
                                 y * (1 - t * 0.6) + random.uniform(-6, 6)))
            pygame.draw.lines(screen.surface, hot, False, arc, 3)
            pygame.draw.lines(screen.surface, WHITE, False, arc, 1)

    def draw_boss_health(self, b):
        hot = (PINK, ORANGE, RED)[b.stage]
        bar = Rect(0, 0, max(90, b.rect.width - 40), 7)
        bar.midbottom = (b.rect.centerx, max(64, b.rect.top - 7))
        bar.clamp_ip(Rect(4, 0, WIDTH - 8, HEIGHT))
        screen.draw.filled_rect(bar, (30, 14, 40))
        filled = int(bar.width * max(0, b.hp) / b.max_hp)
        screen.draw.filled_rect(Rect(bar.left, bar.top, filled, bar.height), hot)
        screen.draw.rect(bar, WHITE)

    def draw_borax(self, b):
        """A horned iron ball. Its back is torn open, baring the core: that gap
        is exactly the weak spot."""
        stunned = b.stun > 0
        hot = ((255, 150, 30), (255, 95, 25), RED)[b.stage]
        pulse = 0.7 + 0.3 * math.sin(self.time * (4 + 2 * b.stage))
        ready = 0.0                    # how close it is to firing
        if b.fire_gap() and not stunned:
            ready = clamp(1 - b.fire_timer / 0.6, 0, 1)
        cos, sin = math.cos(b.facing), math.sin(b.facing)
        half, scale = 84, 2
        layer = pygame.Surface((half * 2 * scale, half * 2 * scale), pygame.SRCALPHA)
        R = BORAX_R

        def tint(color, amount=1.0):
            color = shade(color, amount)
            if b.flash:
                color = tuple(int(c + (255 - c) * b.flash * 0.6) for c in color)
            return color

        def at(x, y):                  # x is forwards, the way it's facing
            return ((half + x * cos - y * sin) * scale, (half + x * sin + y * cos) * scale)

        def rim(angle, radius):        # 0 is straight ahead, pi is its back
            return math.cos(angle) * radius, math.sin(angle) * radius

        def poly(points, fill, edge=None, width=1):
            points = [at(*point) for point in points]
            pygame.draw.polygon(layer, fill, points)
            if edge:
                pygame.draw.polygon(layer, edge, points, int(width * scale))

        def disc(x, y, radius, color, width=0):
            pygame.draw.circle(layer, color, at(x, y), radius * scale, int(width * scale))

        def curve(points, color, width):
            pygame.draw.lines(layer, color, False, [at(*q) for q in points], int(width * scale))

        # embers streaming out behind it as it moves
        if not stunned:
            for k in range(1, 5):
                draw_glow((b.x - cos * k * 16, b.y - sin * k * 16), 60 - k * 9,
                          shade(hot, round(0.45 - k * 0.09, 2)))
        draw_glow((b.x, b.y), 92, shade(YELLOW if stunned else hot, round(0.5 * pulse, 1)))

        dark, iron, light = (22, 16, 26), (74, 62, 78), (176, 160, 172)
        # ---- horns and rim spikes, on the armoured side only
        for side in (-1, 1):
            poly([rim(side * 0.62, R - 3), rim(side * 1.02, R - 3), rim(side * 0.56, R + 17)],
                 tint(light, 0.85), tint(dark))
            poly([rim(side * 0.78, R - 3), rim(side * 1.02, R - 3), rim(side * 0.56, R + 17)],
                 tint(light, 0.5))
            for angle in (1.18, 1.42):
                poly([rim(side * (angle - 0.12), R - 2), rim(side * (angle + 0.12), R - 2),
                      rim(side * angle, R + 8)], tint(light, 0.7), tint(dark))
        # ---- the ball, lit from the top left whichever way it's facing
        middle = half * scale
        for k in range(22):
            t = k / 21
            color = tuple(int(a + (c - a) * t ** 1.3) for a, c in zip((24, 18, 30), (128, 112, 128)))
            pygame.draw.circle(layer, tint(color), (middle - 17 * t * scale, middle - 19 * t * scale),
                               R * (1 - 0.86 * t) * scale)
        # plates wrapped around it, joined by molten seams
        for lon in (0.0, 0.62):
            points = [(R * math.sin(lon) * math.cos(t / 10), R * math.sin(t / 10))
                      for t in range(-15, 16)]
            curve(points, tint(dark), 4)
            curve(points, tint(hot, 0.35 + 0.45 * pulse), 1.5)
        for lat in (-0.75, 0.75):
            y, reach = R * math.sin(lat), R * math.cos(lat)
            points = [(reach * math.sin(lon / 10), y) for lon in range(0, 16)]
            curve(points, tint(dark), 4)
            curve(points, tint(hot, 0.35 + 0.45 * pulse), 1.5)
        for x, y in ((8, 25), (8, 12), (22, 41), (6, 38)):
            for side in (-1, 1):
                disc(x, side * y, 2.5, tint(dark))
                disc(x - 0.5, side * y - 0.5, 1.5, tint(light, 0.8))

        # ---- its back: a ragged hole with the core inside
        first, last = math.pi - BORAX_WEAK, math.pi + BORAX_WEAK
        steps = 14
        outer = [rim(first + (last - first) * k / steps, R) for k in range(steps + 1)]
        ragged = [rim(first + (last - first) * k / steps, R - (14 if k % 2 else 24))
                  for k in range(1, steps)]
        hole = outer + ragged[::-1]
        bright = 1.0 if stunned else pulse
        poly(hole, tint((58, 26, 10)), tint(dark), 2)
        for depth, color in ((10, shade(ORANGE, 0.6)), (6, shade(YELLOW, 0.7)), (3, YELLOW)):
            curve([rim(first + 0.12 + (last - first - 0.24) * k / steps, R - depth)
                   for k in range(steps + 1)], tint(color, bright), depth * 0.8)
        for k in range(-2, 3):         # ribs across the gap
            angle = math.pi + k * BORAX_WEAK * 0.38
            curve([rim(angle, R + 1), rim(angle, R - 15)], tint(dark), 3)
        curve(outer, tint(YELLOW, bright), 2.5)
        # iron rim around the rest of it
        curve([rim(-first + 2 * first * k / 40, R - 1) for k in range(41)], tint(hot, 0.85), 2.5)

        # cracks spread from the hole as it's hurt
        paths = self.draw_molten_cracks(b, layer, at, scale, tint, hot, (255, 235, 170), pulse)

        # ---- face
        brow = tint(iron, 0.8)
        for side in (-1, 1):
            poly([(14, side * 9), (33, side * 6), (34, side * 13), (22, side * 25), (13, side * 20)],
                 tint(dark))
            if stunned:
                for a, c in (((17, 10), (29, 20)), ((29, 10), (17, 20))):
                    curve([(a[0], side * a[1]), (c[0], side * c[1])], WHITE, 2.5)
                continue
            poly([(18, side * 10), (31, side * 8), (31, side * 13), (22, side * 21)],
                 tint(hot), tint(YELLOW, pulse), 1)
            disc(27, side * 11.5, 2.5, WHITE)
            # heavy slanting brows
            poly([(31, side * 3), (37, side * 6), (26, side * 27), (19, side * 27)],
                 brow, tint(dark), 1.5)
        # a fanged mouth along its front edge, which opens to fire
        gape = 5 + 4 * ready - (2 if stunned else 0)
        lips = [rim(-0.5 + k * 0.1, R - 3) for k in range(11)]
        back = [rim(0.5 - k * 0.1, R - 3 - gape) for k in range(11)]
        poly(lips + back, tint(dark), tint(hot, 0.7))
        curve([rim(-0.4 + k * 0.1, R - 3 - gape / 2) for k in range(9)],
              tint(hot, 0.5 + 0.5 * ready), 2)
        for k in range(-2, 3):
            poly([rim(k * 0.2 - 0.07, R - 3 - gape), rim(k * 0.2 + 0.07, R - 3 - gape),
                  rim(k * 0.2, R - 1)], tint((235, 225, 205)))

        # ---- how long the stun has left
        if stunned:
            end = math.tau * b.stun / BORAX_STUN
            count = max(2, int(48 * b.stun / BORAX_STUN))
            points = []
            for k in range(count + 1):
                angle = -math.pi / 2 - end * k / count
                points.append((middle + math.cos(angle) * (R + 24) * scale,
                               middle + math.sin(angle) * (R + 24) * scale))
            pygame.draw.lines(layer, YELLOW, False, points, 3 * scale)

        small = pygame.transform.smoothscale(layer, (half * 2, half * 2))
        screen.surface.blit(small, (b.x - half, b.y - half))

        # ---- light from the core, eyes and mouth
        def place(x, y):
            return b.x + x * cos - y * sin, b.y + x * sin + y * cos

        self.glow_cracks(b, paths, place, hot, pulse)
        for angle in (-0.8, 0, 0.8):
            draw_glow(place(*rim(math.pi + angle, R - 8)), 34,
                      shade(YELLOW, round((0.9 if stunned else 0.6) * pulse, 1)))
        if not stunned:
            for side in (-1, 1):
                draw_glow(place(26, side * 13), 20, shade(hot, 0.8))
        if ready:
            draw_glow(place(R, 0), 42, shade(RED, round(ready, 1)))
        if stunned:
            for k in range(4):
                a = self.time * 3 + k * math.tau / 4
                self.draw_star_icon(b.x + math.cos(a) * 36, b.y - R - 2 + math.sin(a) * 8, 7, True)
            if self.state == "play" and random.random() < 0.25:
                angle = random.uniform(first, last)       # sparks fly out of the gap
                arc = [place(*rim(angle + random.uniform(-0.15, 0.15), R - 12 + k * 7))
                       for k in range(5)]
                pygame.draw.lines(screen.surface, YELLOW, False, arc, 2)

    def draw_mechanoth(self, b, target):
        """A giant armoured spider. The body is drawn at double size and scaled
        down, which smooths its edges."""
        hot = (GREEN, ORANGE, RED)[b.stage]
        pulse = 0.7 + 0.3 * math.sin(self.time * (3 + 2 * b.stage))
        crouch = b.shielded and b.perch < MECH_CROUCH
        ready = 0.0                    # how close it is to attacking
        if b.shielded and not crouch:
            ready = clamp(1 - b.fire_timer / 0.6, 0, 1)
        warping = bool(self.warp)
        # its head points into the stage on a wall, or along its jump
        ahead = -b.side if b.shielded else b.side
        cx, cy = b.x, b.y
        if crouch and self.state == "play":
            cx += random.uniform(-2, 2)
        if b.shielded:                 # it heaves itself along with each step
            cx += ahead * 2.5 * b.walk * abs(math.sin(b.stride / MECH_STEP * math.pi))
        breath = math.sin(self.time * 2.2) * 2

        # a fading trail and a thruster flame while it jumps
        if not b.shielded:
            for k in range(1, 6):
                draw_glow(b.path(max(0.0, b.jump - k * 0.035)), 64 - k * 8,
                          shade(hot, round(0.5 - k * 0.08, 2)))
            for length, color in ((46, hot), (28, YELLOW), (14, WHITE)):
                length *= random.uniform(0.8, 1.2)
                back = cx - ahead * 62
                pygame.draw.polygon(screen.surface, color, [
                    (back, cy - length * 0.3), (back, cy + length * 0.3),
                    (back - ahead * length, cy)])
        draw_glow((cx, cy), 110, shade(hot, round(0.45 * pulse, 1)))

        half, scale = 160, 2
        layer = pygame.Surface((half * 2 * scale, half * 2 * scale), pygame.SRCALPHA)

        def tint(color, amount=1.0):
            color = shade(color, amount)
            if b.flash:
                color = tuple(int(c + (255 - c) * b.flash * 0.7) for c in color)
            return color

        def at(x, y):                  # x is forwards, y is down
            return ((half + ahead * x) * scale, (half + y) * scale)

        def poly(points, fill, edge=None, width=1):
            points = [at(*point) for point in points]
            pygame.draw.polygon(layer, fill, points)
            if edge:
                pygame.draw.polygon(layer, edge, points, int(width * scale))

        def disc(x, y, radius, color, width=0):
            pygame.draw.circle(layer, color, at(x, y), radius * scale, int(width * scale))

        def line(start, end, color, width):
            pygame.draw.line(layer, color, at(*start), at(*end), int(width * scale))

        def limb(start, end, w0, w1, fill, edge):
            (x0, y0), (x1, y1) = start, end
            length = math.hypot(x1 - x0, y1 - y0) or 1
            nx, ny = -(y1 - y0) / length / 2, (x1 - x0) / length / 2
            poly([(x0 + nx * w0, y0 + ny * w0), (x1 + nx * w1, y1 + ny * w1),
                  (x1 - nx * w1, y1 - ny * w1), (x0 - nx * w0, y0 - ny * w0)], fill, edge)

        steel, dark, light = (62, 70, 94), (26, 29, 44), (136, 148, 178)
        outline = tint(hot, 0.8)

        # ---- legs: thigh, piston, shin and a blade for a foot
        joints = []
        for k in (3, 2, 1, 0):
            for up in (-1, 1):
                hip = (20 - k * 13, up * 18)
                if b.shielded:         # blades dug into the wall, stepping as it crawls
                    sway = math.sin(self.time * 2.2 + k) * 2 * (1 - b.walk)
                    slide, lift = mech_step(b.stride, (k + (up > 0)) % 2 * 0.5 + k * 0.06)
                    slide *= MECH_STEP * b.walk
                    lift *= b.walk
                    knee = (46 - k * 25 + lift * 4, up * (108 - k * 18 + sway + lift * 10) + slide * 0.45)
                    ankle = (-22 - k * 8 + lift * 12, up * (122 - k * 25 + sway - lift * 4) + slide * 0.85)
                    tip = (-64 + lift * 18, up * (136 - k * 27 + sway) + slide)
                else:                  # swept out, kicking as it flies
                    kick = math.sin(self.time * 9 + k * 1.3 + up) * 7
                    knee = (54 - k * 34, up * (62 + kick))
                    ankle = (84 - k * 54, up * (96 + kick))
                    tip = (94 - k * 68, up * (130 + kick))
                tone = 1.0 - k * 0.13
                limb(hip, knee, 13, 9, tint(steel, tone), tint(dark))
                line((hip[0] + 4, hip[1]), (knee[0] + 3, knee[1] - up * 6), tint(light, tone), 1.5)
                line(((hip[0] + knee[0]) / 2, (hip[1] + knee[1]) / 2),
                     ((knee[0] + ankle[0]) / 2, (knee[1] + ankle[1]) / 2), tint(light, 0.5), 2)
                limb(knee, ankle, 9, 6, tint(steel, tone * 0.8), tint(dark))
                limb(ankle, tip, 7, 0, tint(light, tone), outline)
                # a spike on the knee, and a lit joint
                poly([(knee[0] - 5, knee[1]), (knee[0] + 5, knee[1]),
                      (knee[0] + 4, knee[1] + up * 15)], tint(light, tone), tint(dark))
                disc(*knee, 7, tint(dark))
                disc(*knee, 4.5, tint(hot, pulse))
                disc(*ankle, 4, tint(dark))
                disc(*ankle, 2, tint(hot, 0.8))
                joints.append(knee)

        # ---- abdomen: overlapping armour plates around a reactor
        for x, up in ((-58, -1), (-58, 1), (-44, -1), (-44, 1), (-26, -1), (-26, 1)):
            poly([(x - 2, up * 24), (x + 12, up * 30), (x - 12, up * 49)],
                 tint(light, 0.8), tint(dark))
        shell = [(-72, 0), (-64, -22), (-44, -37), (-18, -38), (2, -25), (8, 0),
                 (2, 25), (-18, 38), (-44, 37), (-64, 22)]
        poly(shell, tint(dark), outline, 2)
        for x, reach, tone in ((-64, 20, 0.55), (-48, 32, 0.75), (-30, 36, 0.95), (-12, 33, 1.1)):
            for up in (-1, 1):
                poly([(x, up * 7), (x - 4, up * reach), (x + 13, up * (reach - 2)), (x + 16, up * 7)],
                     tint(steel, tone), tint(dark))
                line((x - 3, up * (reach - 2)), (x + 12, up * (reach - 4)), tint(light, tone), 1.5)
        # the reactor, behind an hourglass grille
        core = (-28, 0)
        disc(*core, 19, tint(dark))
        disc(*core, 17, tint(hot, 0.35))
        disc(*core, 10 + 2 * pulse, tint(hot, pulse))
        disc(*core, 6, tint(WHITE, 0.6 + 0.4 * pulse))
        for side in (-1, 1):
            poly([(core[0] + side * 2, 0), (core[0] + side * 18, -10), (core[0] + side * 18, 10)],
                 tint(dark))
        disc(*core, 18, outline, 2)
        # ---- thorax and head
        poly([(-2, -17), (14, -24), (30, -17), (34, 0), (30, 17), (14, 24), (-2, 17)],
             tint(steel, 0.9), outline, 1.5)
        poly([(4, -9), (24, -12), (24, 12), (4, 9)], tint(steel, 1.25), tint(dark))
        for x in (9, 14, 19):
            line((x, -6), (x, 6), tint(hot, pulse), 1.5)
        # cracks across its shell as it takes damage
        paths = self.draw_molten_cracks(b, layer, at, scale, tint, hot, WHITE, pulse)
        # mandibles, which open as it gets ready to attack
        spread = 1 if warping else ready
        for up in (-1, 1):
            elbow = (64, up * (13 + 9 * spread))
            limb((48, up * 11), elbow, 9, 7, tint(steel), tint(dark))
            limb(elbow, (80, up * (3 + 11 * spread)), 7, 0, tint(light), outline)
        head = [(24, -20), (42, -25), (58, -14), (62, 0), (58, 14), (42, 25), (24, 20), (30, 0)]
        poly(head, tint(steel, 1.1), outline, 2)
        poly([(34, -16), (44, -20), (56, -11), (58, 0), (40, -3)], tint(light, 0.65))
        # horns
        for up in (-1, 1):
            poly([(30, up * 19), (40, up * 23), (22, up * 42)], tint(light, 0.9), tint(dark))
        eye = PURPLE if warping else RED if ready or crouch else YELLOW if b.stage < 2 else RED
        for x, y, size in ((50, 8, 6), (40, 15, 4), (33, 10, 2.5), (55, 2.5, 2.5)):
            for up in (-1, 1):
                disc(x, up * y, size + 1.5, tint((10, 8, 18)))
                disc(x, up * y, size, eye)
                disc(x + size * 0.3, up * y - size * 0.3, size * 0.4, WHITE)

        small = pygame.transform.smoothscale(layer, (half * 2, half * 2))
        screen.surface.blit(small, (cx - half, cy - half + breath * 0.5))

        def place(x, y):               # the same spot on the screen
            return (cx + ahead * x, cy + y + breath * 0.5)

        # ---- light: the reactor, its eyes, and its mouth before an attack
        self.glow_cracks(b, paths, place, hot, pulse)
        draw_glow(place(*core), 40, shade(hot, round(0.9 * pulse, 1)))
        for up in (-1, 1):
            draw_glow(place(50, up * 8), 22, shade(eye, 0.8))
        if warping or ready:
            strength = 1.0 if warping else round(ready, 1)
            draw_glow(place(74, 0), 44, shade(PURPLE if warping else RED, strength))
            screen.draw.filled_circle(place(74, 0), 5 * strength, WHITE)
        # sparks jump from the reactor to its legs when it's badly damaged
        if b.stage and self.state == "play" and random.random() < 0.12 * b.stage:
            x, y = random.choice(joints)
            arc = [place(*core)]
            for k in range(1, 6):
                t = k / 6
                arc.append(place(core[0] + (x - core[0]) * t + random.uniform(-7, 7),
                                 y * t + random.uniform(-7, 7)))
            arc.append(place(x, y))
            pygame.draw.lines(screen.surface, hot, False, arc, 3)
            pygame.draw.lines(screen.surface, WHITE, False, arc, 1)
        if b.shielded and (not crouch or int(self.time * 14) % 2):
            self.draw_mech_shield(b)   # it flickers just before a jump

    def draw_mech_shield(self, b):
        """An energy dome: the bright ring is exactly where orbs bounce off."""
        glow = 0.7 + 0.3 * math.sin(self.time * 5)
        draw_glow((b.x, b.y), MECH_SHIELD_R + 12, shade(CYAN, 0.2))
        ring = pygame.Surface(((MECH_SHIELD_R + 4) * 4,) * 2, pygame.SRCALPHA)
        mid = ring.get_width() / 2

        def spot(angle, radius):
            return (mid + math.cos(angle) * radius * 2, mid + math.sin(angle) * radius * 2)

        # hexagons turning against each other inside the ring
        for turn, strength in ((0.5, 0.5), (-0.35, 0.3)):
            points = [spot(self.time * turn + k * math.tau / 6, MECH_SHIELD_R - 1) for k in range(6)]
            pygame.draw.polygon(ring, shade(CYAN, strength * glow), points, 2)
        pygame.draw.circle(ring, shade(CYAN, glow), (mid, mid), MECH_SHIELD_R * 2, 4)
        for k in range(6):             # bright nodes running around the edge
            x, y = spot(self.time * 0.5 + k * math.tau / 6, MECH_SHIELD_R - 1)
            pygame.draw.circle(ring, WHITE, (x, y), 6)
        size = ring.get_width() // 2
        screen.surface.blit(pygame.transform.smoothscale(ring, (size, size)),
                            (b.x - size / 2, b.y - size / 2))

    def draw_molten_cracks(self, b, layer, at, scale, tint, hot, core, pulse):
        """Fractures that open up and spread as a boss loses health.

        at turns a point on the boss into one on the layer. Returns the paths
        that are showing, for glow_cracks.
        """
        lost = 1 - max(0, b.hp) / b.max_hp
        wide = 1 + 0.15 * b.stage
        paths, holes, chips = [], [], []
        for crack in b.cracks:
            grown = clamp((lost - crack["start"]) / 0.18, 0, 1)
            if grown <= 0:
                continue
            count = max(2, math.ceil(grown * len(crack["main"])))
            main = crack["main"][:count]
            if len(main) < 2:
                continue
            paths.append((main, 3.0 * wide))
            for where, fork, hole in crack["forks"]:
                if where < count - 1:
                    holes.append(hole)
                    if len(fork) > 1:
                        paths.append((fork, 1.7 * wide))
            if grown >= 0.5:
                chips.append(crack["chip"])

        def wedge(points, width, dx=0.0, dy=0.0):
            """A strip that tapers from width at its start to a point."""
            left, right = [], []
            for i, (x, y) in enumerate(points):
                x0, y0 = points[max(0, i - 1)]
                x1, y1 = points[min(len(points) - 1, i + 1)]
                length = math.hypot(x1 - x0, y1 - y0) or 1
                half = width / 2 * (1 - 0.92 * i / (len(points) - 1))
                nx, ny = -(y1 - y0) / length * half, (x1 - x0) / length * half
                left.append((x + nx, y + ny))
                right.append((x - nx, y - ny))
            strip = [at(x, y) for x, y in left + right[::-1]]
            return [(x + dx * scale, y + dy * scale) for x, y in strip]

        dark = tint((10, 5, 14))
        for points, width in paths:    # lit lower edge, so the gap looks cut in
            pygame.draw.polygon(layer, tint((150, 140, 160), 0.7), wedge(points, width + 2, 0.8, 0.8))
        for points, width in paths:    # the gap itself
            pygame.draw.polygon(layer, dark, wedge(points, width + 2))
        for shape in chips + holes:
            pygame.draw.polygon(layer, dark, [at(*q) for q in shape])
        for shape in holes:            # heat showing through each hole
            mx = sum(x for x, y in shape) / len(shape)
            my = sum(y for x, y in shape) / len(shape)
            pygame.draw.polygon(layer, tint(hot, 0.5 + 0.4 * pulse),
                                [at(mx + (x - mx) * 0.6, my + (y - my) * 0.6) for x, y in shape])
        for fraction, color in ((1.0, tint(hot, 0.45)), (0.65, tint(hot, 0.6 + 0.4 * pulse)),
                                (0.25, tint(core, 0.5 + 0.4 * pulse))):
            for points, width in paths:
                pygame.draw.polygon(layer, color, wedge(points, width * fraction))
        return paths

    def glow_cracks(self, b, paths, place, hot, pulse):
        """Light spilling out of the cracks, with a spark running along each."""
        strength = round((0.2 + 0.1 * b.stage) * pulse, 1)
        main = [points for points, width in paths if width > 2.5]
        for i, points in enumerate(main):
            for x, y in points[::3]:
                draw_glow(place(x, y), 12, shade(hot, strength))
            if b.stage:
                x, y = points[int((self.time * 0.9 + i * 0.37) % 1 * len(points))]
                draw_glow(place(x, y), 14, shade(hot, 0.7))

    def draw_warp(self):
        if not self.warp:
            return
        area = self.warp["area"]
        now = self.warp["time"]
        sideways = area.width > area.height
        if now < WARP_WARN:
            # warning: a marked strip that blinks faster as it is about to fire
            blink = 0.5 + 0.5 * math.sin(now * (10 + 25 * now / WARP_WARN))
            edge = shade(PURPLE, 0.35 + 0.65 * blink)
            if sideways:
                for y in (area.top, area.bottom):
                    screen.draw.line((area.left, y), (area.right, y), edge)
            else:
                for x in (area.left, area.right):
                    screen.draw.line((x, area.top), (x, area.bottom), edge)
            layer = pygame.Surface(area.size)
            layer.fill(shade(PURPLE, 0.12 + 0.12 * blink))
            screen.surface.blit(layer, area.topleft, special_flags=pygame.BLEND_RGB_ADD)
            return
        fade = 1 - 0.5 * (now - WARP_WARN) / WARP_FIRE
        for scale, color in ((1.0, shade(PURPLE, 0.8 * fade)), (0.55, shade(PINK, 0.7 * fade)),
                             (0.2, shade(WHITE, fade))):
            strip = area.copy()
            if sideways:
                strip.height = max(2, int(area.height * scale))
            else:
                strip.width = max(2, int(area.width * scale))
            strip.center = area.center
            layer = pygame.Surface(strip.size)
            layer.fill(color)
            screen.surface.blit(layer, strip.topleft, special_flags=pygame.BLEND_RGB_ADD)

    def draw_bolts(self):
        self.draw_warp()
        for bolt in self.bolts:
            if bolt["kind"] == "seeker":
                self.draw_seeker(bolt)
            else:
                self.draw_shard(bolt)

    def draw_shard(self, bolt):
        """A plasma shard: a glowing diamond pointing where it's going, with a
        streak tapering away behind it."""
        x, y = bolt["x"], bolt["y"]
        speed = math.hypot(bolt["vx"], bolt["vy"]) or 1
        dx, dy = bolt["vx"] / speed, bolt["vy"] / speed       # forwards
        nx, ny = -dy, dx                                       # sideways
        small = bolt["kind"] == "drone"
        color, hot = (PINK, (255, 170, 230)) if small else (RED, (255, 180, 120))
        size = 0.8 if small else 1.0
        flicker = random.uniform(0.85, 1.15)
        draw_glow((x, y), 22 if small else 30, color)
        # the streak: a long tapering flare behind it, brighter at the middle
        for length, width, tone in ((44, 5, shade(color, 0.55)), (32, 2.5, shade(hot, 0.8))):
            length *= size
            width *= size
            pygame.draw.polygon(screen.surface, tone, [
                (x + nx * width, y + ny * width),
                (x - dx * length, y - dy * length),
                (x - nx * width, y - ny * width)])
        # the shard itself, in three layers from the rim to a white-hot core
        for length, width, tone in ((19, 8, shade(color, 0.95)), (14, 5, hot), (9, 2.5, WHITE)):
            length *= size * flicker
            width *= size
            pygame.draw.polygon(screen.surface, tone, [
                (x + dx * length * 0.6, y + dy * length * 0.6),
                (x + nx * width, y + ny * width),
                (x - dx * length, y - dy * length),
                (x - nx * width, y - ny * width)])

    def draw_seeker(self, bolt):
        """A homing mine: a spiked, spinning shell around a hot core, with a
        smoky trail. It blinks faster as it closes on the paddle."""
        x, y = bolt["x"], bolt["y"]
        trail = bolt.setdefault("trail", [])
        if self.state == "play":
            trail.insert(0, (x + random.uniform(-2, 2), y + random.uniform(-2, 2)))
            del trail[10:]
        for k, (tx, ty) in enumerate(trail[1:], 1):
            pygame.draw.circle(screen.surface, shade(ORANGE, 0.55 - k * 0.05), (tx, ty),
                               max(1, SEEKER_R * 0.55 - k * 0.6))
        near = clamp(1 - (PADDLE_Y - y) / 400, 0, 1)
        blink = math.sin(self.time * (8 + 22 * near)) > 0
        draw_glow((x, y), 38, shade(RED if blink else ORANGE, 0.9))
        spin = self.time * 4
        # spikes
        for k in range(8):
            a = spin + k * math.tau / 8
            reach = SEEKER_R + (7 if k % 2 else 4)
            ca, sa = math.cos(a), math.sin(a)
            pygame.draw.polygon(screen.surface, ORANGE if k % 2 else shade(ORANGE, 0.7), [
                (x + ca * reach, y + sa * reach),
                (x + ca * (SEEKER_R - 2) - sa * 3, y + sa * (SEEKER_R - 2) + ca * 3),
                (x + ca * (SEEKER_R - 2) + sa * 3, y + sa * (SEEKER_R - 2) - ca * 3)])
        # an armoured shell with vents, turning the other way
        shell = [(x + math.cos(-spin * 0.6 + k * math.tau / 6) * SEEKER_R,
                  y + math.sin(-spin * 0.6 + k * math.tau / 6) * SEEKER_R) for k in range(6)]
        pygame.draw.polygon(screen.surface, (70, 24, 20), shell)
        pygame.draw.polygon(screen.surface, ORANGE, shell, 2)
        for px, py in shell[::2]:
            pygame.draw.line(screen.surface, shade(ORANGE, 0.6), (px, py),
                             (x + (px - x) * 0.55, y + (py - y) * 0.55), 2)
        core = 5 + 1.5 * math.sin(self.time * 10)
        screen.draw.filled_circle((x, y), core + 2, RED if blink else ORANGE)
        screen.draw.filled_circle((x, y), core, YELLOW)
        screen.draw.filled_circle((x, y), core * 0.45, WHITE)

    def draw_aim(self):
        ball = next((b for b in self.balls if b.attached), None)
        if not ball or self.state != "play":
            return
        # dotted trajectory preview with up to two bounces
        x, y = ball.x, ball.y
        vx, vy = math.sin(self.aim_angle), -math.cos(self.aim_angle)
        bounces = 0
        for i in range(160):
            x += vx * 5
            y += vy * 5
            hit = None
            if x < BALL_R or x > WIDTH - BALL_R:
                vx = -vx
                hit = True
            elif y < 50 + BALL_R:
                vy = -vy
                hit = True
            else:
                for b in self.blocks:
                    if b.rect.inflate(BALL_R * 2, BALL_R * 2).collidepoint(x, y):
                        # decide which face we entered through
                        r = b.rect
                        if r.left <= x - vx * 5 <= r.right:
                            vy = -vy
                        else:
                            vx = -vx
                        hit = True
                        break
            if hit:
                bounces += 1
                if bounces > 2:
                    break
            if i % 4 == 0:
                fade = 1 - i / 160
                screen.draw.filled_circle((x, y), 2 if bounces else 3,
                                          shade(CYAN, 0.3 + 0.7 * fade))
        screen.draw.text("AIM WITH MOUSE  -  CLICK TO LAUNCH",
                         center=(WIDTH / 2, HEIGHT - 18), fontsize=22,
                         color=shade(CYAN, 0.6 + 0.4 * math.sin(self.time * 4)))

    def draw_paddle(self):
        r = self.paddle_rect
        color = CYAN if self.wide_timer <= 0 else GREEN
        if self.jam_timer > 0:
            color = RED
        flicker = random.uniform(0.6, 1.0)
        for tx in (r.left + 16, r.right - 16):
            draw_glow((tx, r.bottom + 6), 18, shade(ORANGE, 0.6 * flicker))
        draw_glow(r.center, int(r.width * 0.6), shade(color, 0.35))
        screen.draw.filled_rect(r, shade(color, 0.3))
        screen.draw.rect(r, color)
        screen.draw.filled_rect(Rect(r.left + 6, r.top + 3, r.width - 12, 3), WHITE)
        screen.draw.filled_rect(Rect(r.left - 4, r.top + 2, 6, r.height - 4), PINK)
        screen.draw.filled_rect(Rect(r.right - 2, r.top + 2, 6, r.height - 4), PINK)

    def draw_balls(self):
        piercing = self.pierce_timer > 0
        color = ORANGE if piercing else CYAN
        for ball in self.balls:
            ball_color = YELLOW if ball.charged else color
            for i, (tx, ty) in enumerate(ball.trail):
                size = 2 + i * (0.9 if ball.charged else 0.6)
                screen.draw.filled_circle((tx, ty), size, shade(ball_color, 0.2 + i * 0.06))
            if self.gravity_timer > 0:
                for k in range(3):     # chevrons drifting upwards
                    rise = (self.time * 1.5 + k / 3) % 1
                    y = ball.y - 12 - rise * 22
                    pygame.draw.lines(screen.surface, shade(PURPLE, 1.3 * (1 - rise)), False,
                                      [(ball.x - 6, y + 5), (ball.x, y), (ball.x + 6, y + 5)], 2)
            draw_glow((ball.x, ball.y), 42 if ball.charged else 30, shade(ball_color, 0.7))
            screen.draw.filled_circle((ball.x, ball.y), BALL_R, ball_color)
            screen.draw.filled_circle((ball.x - 2, ball.y - 2), 4, WHITE)
            if ball.charged:
                spark = self.time * 12
                for k in range(3):
                    a = spark + k * math.tau / 3
                    screen.draw.filled_circle((ball.x + math.cos(a) * 14,
                                               ball.y + math.sin(a) * 14), 2, WHITE)
            self.draw_timing_ring(ball)

    def draw_timing_ring(self, ball):
        """A ring that closes onto the orb as it reaches the paddle, so the
        player can see when to tap Space."""
        if ball.attached or ball.vy <= 0 or self.orbs_paused:
            return
        pr = self.paddle_rect
        if not (pr.left - 40 <= ball.x <= pr.right + 40):
            return
        gap = (pr.top - BALL_R) - ball.y           # pixels until contact
        reach = ball.vy * 0.35                      # show ~0.35 s ahead
        if gap < 0 or gap > reach:
            return
        t = gap / reach                             # 1 -> far, 0 -> contact
        radius = BALL_R + 4 + t * 36
        in_window = gap <= ball.vy * PERFECT_WINDOW
        ring_color = YELLOW if in_window else shade(WHITE, 0.4 + 0.6 * (1 - t))
        screen.draw.circle((ball.x, ball.y), radius, ring_color)
        if in_window:
            screen.draw.circle((ball.x, ball.y), radius + 2, ring_color)

    def draw_beam(self):
        if self.beam_timer <= 0:
            return
        fade = min(1.0, self.beam_timer / BEAM_FADE)
        area = self.beam_rect(self.beam_x)
        for scale, color in ((1.9, shade(RED, 0.35 * fade)),
                             (1.0, shade(RED, 0.9 * fade)),
                             (0.4, shade(WHITE, fade))):
            width = max(2, int(BEAM_WIDTH * scale * (0.4 + 0.6 * fade)))
            layer = pygame.Surface((width, area.height))
            layer.fill(color)
            screen.surface.blit(layer, (area.centerx - width // 2, area.top),
                                special_flags=pygame.BLEND_RGB_ADD)

    def draw_capsules(self):
        for cap in self.capsules:
            info = POWERUPS[cap.kind]
            r = cap.rect
            draw_glow(r.center, 26, shade(info["color"], 0.5))
            screen.draw.filled_rect(r, shade(info["color"], 0.3))
            screen.draw.rect(r, info["color"])
            screen.draw.text(info["label"], center=r.center, fontsize=20,
                             color=WHITE)

    def draw_particles(self):
        for p in self.particles:
            fade = p["life"] / p["max"]
            if p.get("ring"):
                screen.draw.circle((p["x"], p["y"]), p["r"], shade(p["color"], fade))
                continue
            size = 1 + 3 * fade
            screen.draw.filled_rect(Rect(p["x"], p["y"], size, size),
                                    shade(p["color"], 0.4 + 0.6 * fade))
        for x, y, text, life, color in self.floaters:
            screen.draw.text(text, center=(x, y), fontsize=24,
                             color=shade(color, min(1, life * 1.5)))

    def draw_hud(self):
        screen.draw.filled_rect(Rect(0, 0, WIDTH, 48), (14, 10, 34))
        screen.draw.line((0, 48), (WIDTH, 48), PURPLE)
        screen.draw.text(f"SCORE {self.score:06d}", topleft=(16, 12),
                         fontsize=30, color=CYAN)
        screen.draw.text(self.level_name, midtop=(WIDTH / 2, 14),
                         fontsize=24, color=PURPLE)
        boss = self.boss
        goal = (f"BOSS {max(0, boss.hp) / boss.max_hp:.0%}" if boss
                else f"DRONES {self.drones_left()}")
        screen.draw.text(goal, topright=(WIDTH - 150, 12),
                         fontsize=30, color=PINK)
        for i in range(min(self.lives, 6)):
            cx = WIDTH - 24 - i * 22
            draw_glow((cx, 24), 14, shade(CYAN, 0.5))
            screen.draw.filled_circle((cx, 24), 7, CYAN)
        if self.combo >= 2:
            screen.draw.text(f"COMBO x{self.combo}", midtop=(WIDTH / 2, 56),
                             fontsize=28, color=YELLOW)
        broken = self.broken_fraction()
        stars_now = self.stars_for(broken)
        screen.draw.text(f"BROKEN {broken:.0%}  " + "*" * stars_now,
                         topright=(WIDTH - 16, 56), fontsize=24,
                         color=YELLOW if stars_now == 3 else WHITE)
        timers = []
        if self.wide_timer > 0:
            timers.append((f"WIDE {self.wide_timer:0.0f}", GREEN))
        if self.pierce_timer > 0:
            timers.append((f"PHASE {self.pierce_timer:0.0f}", ORANGE))
        if self.gravity_timer > 0:
            timers.append((f"GRAVITATOR {self.gravity_timer:0.0f}", PURPLE))
        if self.jam_timer > 0:
            timers.append((f"JAMMED {self.jam_timer:0.0f}", RED))
        if self.beam_shots > 0:
            timers.append((f"BEAM x{self.beam_shots} - CLICK TO FIRE", RED))
        for i, (text, color) in enumerate(timers):
            screen.draw.text(text, topleft=(16, 56 + i * 24), fontsize=24, color=color)

    def draw_overlay(self, heading, sub, color=CYAN):
        shadow = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
        shadow.fill((0, 0, 0, 150))
        screen.surface.blit(shadow, (0, 0))
        screen.draw.text(heading, center=(WIDTH / 2, HEIGHT / 2 - 30),
                         fontsize=90, color=color, owidth=1.5, ocolor=PURPLE)
        screen.draw.text(sub, center=(WIDTH / 2, HEIGHT / 2 + 40),
                         fontsize=32, color=WHITE)

    def draw_star_icon(self, cx, cy, size, filled):
        points = []
        for i in range(10):
            angle = -math.pi / 2 + i * math.pi / 5
            radius = size if i % 2 == 0 else size * 0.45
            points.append((cx + math.cos(angle) * radius, cy + math.sin(angle) * radius))
        if filled:
            draw_glow((cx, cy), int(size * 1.6), shade(YELLOW, 0.5))
            pygame.draw.polygon(screen.surface, YELLOW, points)
        pygame.draw.polygon(screen.surface, YELLOW if filled else GREY, points, 2)

    def draw_clear(self):
        self.draw_overlay("SECTOR CLEAR", "")
        for i in range(3):
            bob = math.sin(self.time * 3 + i) * 4
            self.draw_star_icon(WIDTH / 2 + (i - 1) * 90, HEIGHT / 2 + 60 + bob,
                                34, i < self.level_stars)
        screen.draw.text(f"BLOCKS BROKEN {self.level_broken:.0%}",
                         center=(WIDTH / 2, HEIGHT / 2 + 108), fontsize=30,
                         color=YELLOW)
        targets = "   ".join(f"{'*' * stars} {needed:.0%}"
                               for stars, needed in STAR_THRESHOLDS)
        screen.draw.text(targets, center=(WIDTH / 2, HEIGHT / 2 + 136),
                         fontsize=22, color=GREY)
        last = self.level_index == len(LEVELS) - 1
        prompt = "Click to finish" if last else "Click for next sector"
        screen.draw.text(prompt, center=(WIDTH / 2, HEIGHT / 2 + 176),
                         fontsize=30, color=WHITE)

    def draw_title(self):
        bob = math.sin(self.time * 2) * 6
        screen.draw.text("CYBER", center=(WIDTH / 2, 190 + bob), fontsize=140,
                         color=CYAN, owidth=1.5, ocolor=PURPLE)
        screen.draw.text("BOUNCE", center=(WIDTH / 2, 300 + bob), fontsize=140,
                         color=PINK, owidth=1.5, ocolor=PURPLE)
        lines = [
            "Rogue drones have fortified the orbit.",
            "Bounce your plasma orb to destroy every drone in each sector.",
            "Plasma cores explode. Armour can't be broken. Catch capsules for power-ups.",
            "Tap SPACE as the orb hits your paddle for a PERFECT BOUNCE!",
        ]
        for i, line in enumerate(lines):
            screen.draw.text(line, center=(WIDTH / 2, 410 + i * 30), fontsize=26,
                             color=WHITE)
        pulse = shade(YELLOW, 0.6 + 0.4 * math.sin(self.time * 4))
        screen.draw.text("CLICK OR PRESS SPACE TO START", center=(WIDTH / 2, 555),
                         fontsize=40, color=pulse)
        screen.draw.text("Arrows: move    Click / Space: launch    Click / Up: beam    P: pause    M: music",
                         center=(WIDTH / 2, 610), fontsize=22, color=GREY)
        if not self.music.on:
            screen.draw.text("MUSIC OFF", bottomright=(WIDTH - 16, HEIGHT - 12),
                             fontsize=22, color=GREY)
        if self.best_score:
            screen.draw.text(f"BEST {self.best_score}", center=(WIDTH / 2, 650),
                             fontsize=26, color=CYAN)

    def draw_win(self):
        screen.draw.text("ORBIT SECURED", center=(WIDTH / 2, 220), fontsize=100,
                         color=GREEN, owidth=1.5, ocolor=PURPLE)
        screen.draw.text(f"FINAL SCORE {self.score}", center=(WIDTH / 2, 320),
                         fontsize=48, color=CYAN)
        earned = sum(self.total_stars)
        possible = 3 * len(LEVELS)
        screen.draw.text(f"STARS {earned} / {possible}", center=(WIDTH / 2, 380),
                         fontsize=40, color=YELLOW)
        per_row = 18                   # wrap so the stars always fit on screen
        for i in range(possible):
            row, col = divmod(i, per_row)
            in_row = min(per_row, possible - row * per_row)
            self.draw_star_icon(WIDTH / 2 + (col - (in_row - 1) / 2) * 44,
                                434 + row * 44, 16, i < earned)
        screen.draw.text("Click to play again", center=(WIDTH / 2, 575),
                         fontsize=32, color=WHITE)
        self.draw_particles()
        if random.random() < 0.08:
            self.burst(random.uniform(100, WIDTH - 100), random.uniform(100, 500),
                       random.choice((CYAN, PINK, YELLOW, GREEN)), 30, speed=260)

    # ---------------------------------------------------- input routing ---
    def primary_action(self):
        if self.state == "title":
            self.reset_run()
            self.state = "play"
        elif self.state == "play":
            if any(b.attached for b in self.balls):
                self.launch()
            else:
                self.fire_beam()
        elif self.state == "clear":
            self.next_level()
        elif self.state in ("gameover", "win"):
            self.state = "title"

    def toggle_music(self):
        on = self.music.toggle()
        self.floaters.append([WIDTH / 2, HEIGHT / 2, "MUSIC ON" if on else "MUSIC OFF", 1.2, CYAN])

    def space_pressed(self):
        if self.state == "play" and not any(b.attached for b in self.balls):
            self.tap_bounce()
        else:
            self.primary_action()


game = Game()


# ===================================================== Pygame Zero hooks ===
def update(dt):
    game.update(min(dt, 1 / 30))


def draw():
    game.draw()


def on_mouse_move(pos):
    if game.state == "play":

        game.update_aim(pos)


def on_mouse_down(pos, button):
    if button == mouse.LEFT:
        if game.state == "play":
            game.update_aim(pos)
        game.primary_action()


def on_key_down(key):
    if key == keys.SPACE:
        game.space_pressed()
    elif key == keys.RETURN:
        game.primary_action()
    elif key in (keys.UP, keys.W):
        if game.state == "play" and not any(b.attached for b in game.balls):
            game.fire_beam()
    elif key == keys.M:
        game.toggle_music()
    elif key == keys.P:
        if game.state == "play":
            game.state = "paused"
        elif game.state == "paused":
            game.state = "play"
    elif key == keys.ESCAPE:
        if game.state == "title":
            exit()
        game.record_score()
        game.state = "title"


pgzrun.go()
