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

# Must come before "import pgzrun", which overwrites __file__.
HIGH_SCORE_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                               "high_score.json")

import pygame
import pgzrun
from pygame import Rect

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
POWERUP_CHANCE = 0.16

# Perfect bounce: tap Space within this many seconds of the orb hitting the
# paddle (before or after) to charge it. A charged orb is a little faster and
# deals double damage until it next touches the paddle. Blocks it destroys are
# also more likely to drop a capsule.
PERFECT_WINDOW = 0.05
PERFECT_LOCKOUT = 0.35            # mashing penalty after a mistimed tap
PERFECT_SPEED_BOOST = 1.1
PERFECT_SPEED_MAX = BALL_SPEED_MAX * PERFECT_SPEED_BOOST
PERFECT_DAMAGE = 2
PERFECT_POWERUP_CHANCE = 0.32     # capsule chance for blocks it destroys
PERFECT_BONUS = 30
PERFECT_CHIME_NOTES = ("G4", "E5")
PERFECT_CHIME_TIME = 0.12
PERFECT_CHIME_VOLUME = 0.3        # 0 is silent, 1 is as loud as other sounds
START_LIVES = 3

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

# Boss: the last sector. It sweeps from side to side, speeds up and fires more
# as it loses health, and its bolts jam (shrink) the paddle for a while.
BOSS_HP = 30
BOSS_POINTS = 1000
BOSS_W, BOSS_H = 200, 76
BOSS_TOP = 92
BOSS_SWAY = 300                   # how far it moves either side of centre
BOSS_HIT_GAP = 0.1                # shortest time between two hits
# one entry per phase: sway speed, seconds between volleys, bolts per volley
BOSS_PHASES = ((0.45, 3.0, 1), (0.6, 2.4, 2), (0.8, 2.0, 3))
# attacks it picks from in each phase (it uses each once before repeating)
#   volley  bolts aimed at the paddle      seeker  homing orb you can shoot down
#   rain    falling bolts with a safe gap  lance   marked column that erupts
#   shield  soaks up the next few hits
BOSS_ATTACKS = (("volley", "volley", "seeker"),
                ("volley", "seeker", "rain", "lance"),
                ("volley", "seeker", "rain", "lance", "shield"))
BOLT_SPEED = 250
RAIN_SPEED = 220
RAIN_COLUMNS = 8                  # two neighbouring columns are left safe
SEEKER_SPEED = 150
SEEKER_R = 12
SEEKER_POINTS = 50
LANCE_W = 70
LANCE_WARN = 1.1                  # seconds of warning before it fires
LANCE_FIRE = 0.5
SHIELD_HITS = 2
SHIELD_TIME = 5.0
JAM_GUARD = 2.0                   # can't be jammed again for this long after
JAM_TIME = 4.0
JAM_PADDLE_W = 50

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
        "name": "SECTOR 5 // CROSSFIRE",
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
        "name": "SECTOR 6 // O.S. CORE",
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
        "name": "SECTOR 7 // REACTOR",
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
        "name": "SECTOR 8 // MINEFIELD",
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
        "name": "SECTOR 9 // ARMADA",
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
        "name": "SECTOR 10 // THE HIVE",
        "map": [
            "D.D.D..D.D.D",
            "cgcgcgcgcgcg",
            "ssssssssssss",
            "............",
            "xxx..xx..xxx",
        ],
    },
    {
        "name": "SECTOR 11 // GEMINI",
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
        "name": "SECTOR 12 // BULWARK",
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
        "name": "SECTOR 13 // DRONE FACTORY",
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
        "name": "SECTOR 14 // MOTHERSHIP",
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
        "name": "SECTOR 15 // OVERSEER",
        "boss": True,
        "map": [
            "............",
            "............",
            "............",
            "gs.gc..cg.sg",
            "x..gg..gg..x",
            "..gs.gg.sg..",
            "gg..c..c..gg",
            ".sg..gg..gs.",
        ],
    },
]

POWERUPS = {
    "multi": {"label": "OOO", "color": GREEN},
    "wide": {"label": "<>", "color": CYAN},
    "pierce": {"label": "^", "color": ORANGE},
    "life": {"label": "+1", "color": PINK},
    "beam": {"label": "||", "color": RED},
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

    def __init__(self):
        self.kind = "B"
        self.hp = self.max_hp = BOSS_HP
        self.points = BOSS_POINTS
        self.color = PINK
        self.rect = Rect(int(WIDTH / 2 - BOSS_W / 2), BOSS_TOP, BOSS_W, BOSS_H)
        self.flash = 0.0
        self.phase = 0.0               # position in its side-to-side sway
        self.next_hit = 0.0
        self.fire_timer = BOSS_PHASES[0][1]
        self.attacks = []              # shuffled attacks still to come
        self.shield = 0
        self.shield_timer = 0.0
        self.charge = 0.0              # only used by ordinary drones
        self.make_cracks(random.Random())

    def hull(self):
        """The outline of the hull, relative to the boss's centre."""
        w, h = self.rect.width / 2, self.rect.height / 2
        return [(-w, -8), (34 - w, -h), (w - 34, -h), (w, -8),
                (w - 22, h - 6), (34, h), (-34, h), (22 - w, h - 6)]

    def make_cracks(self, rng):
        """Build this fight's cracks once, relative to the boss's centre, so
        they move with it and never flicker.

        Each crack runs in from the edge of the hull with a few forks, and
        opens up gradually once the boss has lost "start" of its health.
        """
        hull = self.hull()
        # (edge of the hull, how far along it), one side then the other
        spots = [(4, 0.35), (6, 0.65), (1, 0.8), (3, 0.45), (7, 0.55),
                 (5, 0.2), (1, 0.2), (5, 0.85), (2, 0.5), (0, 0.5)]
        self.cracks = []

        def inside(x, y):
            for (x0, y0), (x1, y1) in zip(hull, hull[1:] + hull[:1]):
                if (x1 - x0) * (y - y0) - (y1 - y0) * (x - x0) < 0:
                    return False
            return math.hypot(x, y) > 31       # keep off the eye

        def jagged(start, angle, length):
            points, (x, y), step = [start], start, 0
            while step < length:
                stride = rng.uniform(5, 9)
                turn = angle + rng.uniform(-0.75, 0.75)
                x, y = x + math.cos(turn) * stride, y + math.sin(turn) * stride
                if not inside(x, y):
                    break
                points.append((x, y))
                step += stride
            return points

        for i, (edge, along) in enumerate(spots):
            (x0, y0), (x1, y1) = hull[edge], hull[(edge + 1) % len(hull)]
            along += rng.uniform(-0.08, 0.08)
            start = (x0 + (x1 - x0) * along, y0 + (y1 - y0) * along)
            # head for a point part of the way out along the same side
            goal = (start[0] * 0.5 + rng.uniform(-8, 8), rng.uniform(-10, 10))
            angle = math.atan2(goal[1] - start[1], goal[0] - start[0])
            main = max((jagged(start, angle, rng.uniform(44, 62)) for _ in range(6)),
                       key=len)
            forks = []
            for at in (len(main) // 3, 2 * len(main) // 3):
                if 0 < at < len(main) - 1:
                    (ax, ay), (bx, by) = main[at - 1], main[at]
                    bend = math.atan2(by - ay, bx - ax) + rng.choice((-1, 1)) * rng.uniform(0.6, 1.0)
                    forks.append((at, jagged(main[at], bend, rng.uniform(12, 22))))
            # a chip knocked out of the edge where the crack begins
            length = math.hypot(x1 - x0, y1 - y0)
            ux, uy = (x1 - x0) / length, (y1 - y0) / length
            half, deep = rng.uniform(4, 7), rng.uniform(5, 8)
            chip = [(start[0] - ux * half + uy * 2, start[1] - uy * half - ux * 2),
                    (start[0] + ux * half + uy * 2, start[1] + uy * half - ux * 2),
                    (start[0] - uy * deep, start[1] + ux * deep)]
            self.cracks.append({"start": 0.04 + 0.085 * i, "main": main,
                                "forks": forks, "chip": chip})

    @property
    def stage(self):
        """0, 1 or 2: which third of its health it is in."""
        lost = 1 - max(0, self.hp) / self.max_hp
        return min(len(BOSS_PHASES) - 1, int(lost * len(BOSS_PHASES) + 1e-9))

    def next_attack(self):
        if not self.attacks:
            self.attacks = list(BOSS_ATTACKS[self.stage])
            random.shuffle(self.attacks)
        return self.attacks.pop()

    def move(self, dt):
        self.shield_timer = max(0.0, self.shield_timer - dt)
        if self.shield_timer <= 0:
            self.shield = 0
        self.phase += BOSS_PHASES[self.stage][0] * dt
        self.rect.centerx = int(WIDTH / 2 + math.sin(self.phase) * BOSS_SWAY)


class Ball:
    def __init__(self, x, y, vx=0.0, vy=0.0, attached=False):
        self.x, self.y = x, y
        self.vx, self.vy = vx, vy
        self.attached = attached
        self.trail = []
        self.charged = False           # powered up by a perfect bounce
        self.paddle_hit_time = None    # for taps that land just after a hit
        self.in_armour = False         # phasing through armour right now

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


# ============================================================ game state ===
class Game:
    def __init__(self):
        self.state = "title"
        self.stars = [[random.uniform(0, WIDTH), random.uniform(0, HEIGHT),
                       random.choice((1, 1, 2, 3))] for _ in range(140)]
        self.time = 0.0
        self.best_score = load_high_score()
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
            self.blocks.append(Boss())
        self.clear_attacks()
        self.drone_timer = self.drone_gap()
        self.breakable_total = sum(1 for b in self.blocks if b.breakable)
        self.paddle_x = WIDTH / 2
        self.paddle_w = PADDLE_W
        self.wide_timer = 0.0
        self.pierce_timer = 0.0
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

    def update_ball(self, ball, dt):
        if ball.attached:
            ball.x = self.paddle_x
            ball.y = PADDLE_Y - PADDLE_H / 2 - BALL_R
            return

        ball.trail.append((ball.x, ball.y))
        ball.trail = ball.trail[-10:]

        if (ball.paddle_hit_time is not None
                and self.time - ball.paddle_hit_time > PERFECT_WINDOW):
            ball.paddle_hit_time = None   # window missed: streak broken
            self.perfect_streak = 0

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
            sfx("E3", 0.03)
        # avoid boring near-horizontal loops
        if abs(ball.vy) < ball.speed * 0.2:
            ball.vy = math.copysign(ball.speed * 0.2, ball.vy or -1)
            ball.set_speed(math.hypot(ball.vx, ball.vy))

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
            ball.vx = speed * math.sin(angle)
            ball.vy = -speed * math.cos(angle)
            ball.y = pr.top - BALL_R
            self.combo = 0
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
            nearest_x = clamp(ball.x, r.left, r.right)
            nearest_y = clamp(ball.y, r.top, r.bottom)
            dx, dy = ball.x - nearest_x, ball.y - nearest_y
            dist_sq = dx * dx + dy * dy
            if dist_sq > BALL_R * BALL_R:
                continue

            if not block.breakable and through_armour:
                touching_armour = True
                block.flash = max(block.flash, 0.4)
                continue

            solid = not piercing or block.kind == "B"   # the boss stops Phase
            if solid:
                if dist_sq > 0:
                    dist = math.sqrt(dist_sq)
                    nx, ny = dx / dist, dy / dist
                    push = BALL_R - dist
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

            if ball.charged:
                self.hit_block(block, PERFECT_DAMAGE, PERFECT_POWERUP_CHANCE)
            else:
                self.hit_block(block)
            if solid:
                # one bounce per sub-step keeps reflections stable
                if not through_armour:
                    return
                bounced = True
        ball.in_armour = touching_armour

    # ----------------------------------------------------------- damage ---
    def hit_block(self, block, damage=1, drop_chance=None):
        if block not in self.blocks:
            return
        block.flash = 1.0
        if not block.breakable:
            sfx("G2", 0.04)
            self.burst(block.rect.centerx, block.rect.centery, GREY, 4, speed=80)
            return
        if block.kind == "B":
            self.hit_boss(block, damage)
            return
        block.hp -= damage
        if block.hp > 0:
            sfx("B4", 0.04)
            self.burst(block.rect.centerx, block.rect.centery, block.color, 6)
            return
        self.destroy_block(block, drop_chance)

    def hit_boss(self, boss, damage):
        if self.time < boss.next_hit:
            return
        boss.next_hit = self.time + BOSS_HIT_GAP
        if boss.shield > 0:
            boss.shield = max(0, boss.shield - damage)
            sfx("A3", 0.06)
            self.burst(*boss.rect.center, CYAN, 12 if boss.shield else 40, speed=320)
            return
        before = boss.stage
        boss.hp -= damage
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
            boss.fire_timer = BOSS_PHASES[boss.stage][1]
            boss.attacks = []          # start using the new phase's attacks
            self.shake = max(self.shake, 12)
            sfx("F2", 0.3)
            self.burst(*boss.rect.center, YELLOW, 40, speed=360)
            self.floaters.append([boss.rect.centerx, boss.rect.bottom + 24,
                                  "OVERSEER ENRAGED", 1.5, YELLOW])
            self.capsules.append(Capsule(boss.rect.centerx, boss.rect.bottom,
                                         random.choice(("multi", "wide", "pierce"))))

    # ------------------------------------------------------ boss attacks ---
    def clear_attacks(self):
        self.bolts = []
        for block in self.blocks:
            block.charge = 0.0         # nobody is left partway through a shot
        self.lance = None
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
            boss.move(dt)
            boss.fire_timer -= dt
            if boss.fire_timer <= 0:
                boss.fire_timer = BOSS_PHASES[boss.stage][1]
                self.boss_attack(boss, boss.next_attack())
        self.update_drones(dt)
        self.update_lance(dt)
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
        elif attack == "lance":
            self.lance = {"x": clamp(self.paddle_x, LANCE_W / 2, WIDTH - LANCE_W / 2),
                          "time": 0.0}
        elif attack == "shield":
            boss.shield = SHIELD_HITS
            boss.shield_timer = SHIELD_TIME
        self.floaters.append([x, y + 24, attack.upper(), 1.2, ORANGE])
        sfx("B3", 0.1)

    def lance_rect(self):
        return Rect(int(self.lance["x"] - LANCE_W / 2), 50, LANCE_W, HEIGHT - 50)

    def update_lance(self, dt):
        if not self.lance:
            return
        before = self.lance["time"]
        self.lance["time"] += dt
        now = self.lance["time"]
        if now >= LANCE_WARN + LANCE_FIRE:
            self.lance = None
            return
        if now >= LANCE_WARN:
            if before < LANCE_WARN:
                self.shake = max(self.shake, 8)
                sfx("F2", 0.4)
            if self.lance_rect().colliderect(self.paddle_rect):
                self.jam_paddle(clamp(self.lance["x"], self.paddle_rect.left,
                                      self.paddle_rect.right), PADDLE_Y)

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
            elif bolt["y"] > HEIGHT + 20 or not -20 < bolt["x"] < WIDTH + 20:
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
            kinds = ["multi", "multi", "wide", "wide", "pierce", "pierce", "beam"]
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
                 "beam": "BEAM READY"}
        self.floaters.append([self.paddle_x, PADDLE_Y - 30, names[kind], 1.2, color])
        if kind == "wide":
            self.wide_timer = 12.0
            self.jam_timer = 0.0       # a wide deck also clears a jam
        elif kind == "pierce":
            self.pierce_timer = 7.0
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
        self.wide_timer = self.pierce_timer = 0
        self.beam_shots = 0
        self.beam_timer = 0.0
        self.clear_attacks()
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
                self.draw_boss(b, target)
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
        cx, cy = b.rect.center
        cy += math.sin(self.time * 3 + b.phase) * 3
        hurt = b.hp < b.max_hp
        draw_glow((cx, cy), 40, shade(PINK, 0.45))
        # wings
        wing = shade(PINK, 0.5 if not hurt else 0.3)
        screen.draw.filled_rect(Rect(cx - 32, cy - 3, 64, 6), wing)
        screen.draw.filled_rect(Rect(cx - 34, cy - 9, 5, 18), PINK)
        screen.draw.filled_rect(Rect(cx + 29, cy - 9, 5, 18), PINK)
        # body
        body = (55, 40, 80) if not b.flash else (220, 200, 255)
        screen.draw.filled_circle((cx, cy), 14, body)
        screen.draw.circle((cx, cy), 14, PINK)
        # eye that tracks the orb
        ex, ey = 0.0, 0.0
        if target:
            dx, dy = target.x - cx, target.y - cy
            d = math.hypot(dx, dy) or 1
            ex, ey = dx / d * 5, dy / d * 5
        eye_color = RED if hurt else YELLOW
        size = 6
        if b.charge > 0:               # about to fire
            ready = 1 - b.charge / DRONE_CHARGE
            draw_glow((cx, cy), 40, shade(RED, round(0.5 + ready, 1)))
            eye_color = RED
            size = 6 + 3 * ready
        screen.draw.filled_circle((cx + ex, cy + ey), size, eye_color)
        screen.draw.filled_circle((cx + ex * 1.3, cy + ey * 1.3), 2, WHITE)
        # antenna
        screen.draw.line((cx, cy - 14), (cx, cy - 20), GREY)
        blink = PINK if int(self.time * 3 + b.phase) % 2 else WHITE
        screen.draw.filled_circle((cx, cy - 21), 2, blink)

    def draw_boss(self, b, target):
        r = b.rect
        cx, cy = r.center
        hot = (PINK, ORANGE, RED)[b.stage]
        pulse = 0.7 + 0.3 * math.sin(self.time * (3 + 3 * b.stage))
        draw_glow((cx, cy), 130, shade(hot, 0.5 * pulse))
        # hull
        hull = (46, 34, 74)
        if b.flash:
            hull = tuple(int(c + (255 - c) * b.flash * 0.7) for c in hull)
        points = [(cx + x, cy + y) for x, y in b.hull()]
        pygame.draw.polygon(screen.surface, hull, points)
        pygame.draw.polygon(screen.surface, hot, points, 3)
        # armour plates and vents
        for side in (-1, 1):
            plate = [(cx + side * 44, r.top + 8), (cx + side * 68, r.top + 8),
                     (cx + side * 88, cy - 6), (cx + side * 70, r.bottom - 14),
                     (cx + side * 44, r.bottom - 12)]
            pygame.draw.polygon(screen.surface, shade(hull, 0.65), plate)
            pygame.draw.polygon(screen.surface, shade(hot, 0.7), plate, 1)
            for k in range(3):
                y = cy - 12 + k * 10
                screen.draw.line((cx + side * 52, y), (cx + side * 72, y), shade(hot, pulse))
        self.draw_boss_cracks(b, cx, cy, pulse)
        # eye, which follows the orb and flares before it fires
        ex = ey = 0.0
        if target:
            dx, dy = target.x - cx, target.y - cy
            d = math.hypot(dx, dy) or 1
            ex, ey = dx / d * 9, dy / d * 9
        screen.draw.filled_circle((cx, cy), 27, (14, 8, 28))
        screen.draw.circle((cx, cy), 27, hot)
        charging = clamp(1 - b.fire_timer / 0.6, 0, 1)
        if charging:
            draw_glow((cx, cy), 60, shade(RED, 0.5 + charging))
        screen.draw.filled_circle((cx + ex, cy + ey), 12 + 3 * charging,
                                  RED if charging else YELLOW)
        screen.draw.filled_circle((cx + ex * 1.3, cy + ey * 1.3), 4, WHITE)
        if b.shield > 0:
            for k in range(b.shield):
                ring = r.inflate(22 + k * 10, 18 + k * 8)
                pygame.draw.ellipse(screen.surface, shade(CYAN, 0.6 + 0.4 * pulse), ring, 2)
        # health bar
        bar = Rect(r.left + 20, r.top - 14, r.width - 40, 7)
        screen.draw.filled_rect(bar, (30, 14, 40))
        filled = int(bar.width * max(0, b.hp) / b.max_hp)
        screen.draw.filled_rect(Rect(bar.left, bar.top, filled, bar.height), hot)
        screen.draw.rect(bar, WHITE)

    def draw_boss_cracks(self, b, cx, cy, pulse):
        """Molten fractures that spread across the hull as it loses health."""
        surface = screen.surface
        lost = 1 - max(0, b.hp) / b.max_hp
        heat = (ORANGE, ORANGE, RED)[b.stage]
        wide = 1 + 0.35 * b.stage
        paths = []                     # (points, width at the edge of the hull)
        for crack in b.cracks:
            grown = clamp((lost - crack["start"]) / 0.12, 0, 1)
            if grown <= 0:
                continue
            count = max(2, math.ceil(grown * len(crack["main"])))
            main = crack["main"][:count]
            if len(main) < 2:
                continue
            paths.append((main, 3.2 * wide))
            for at, fork in crack["forks"]:
                if at < count - 1 and len(fork) > 1:
                    paths.append((fork, 1.8 * wide))
            if grown >= 1:
                pygame.draw.polygon(surface, (10, 4, 18),
                                    [(cx + x, cy + y) for x, y in crack["chip"]])

        def wedge(points, width):
            """A strip that tapers from width at the start to a point."""
            left, right = [], []
            for i, (x, y) in enumerate(points):
                x0, y0 = points[max(0, i - 1)]
                x1, y1 = points[min(len(points) - 1, i + 1)]
                length = math.hypot(x1 - x0, y1 - y0) or 1
                half = width / 2 * (1 - i / (len(points) - 1))
                nx, ny = -(y1 - y0) / length * half, (x1 - x0) / length * half
                left.append((cx + x + nx, cy + y + ny))
                right.append((cx + x - nx, cy + y - ny))
            return left + right[::-1]

        if b.stage:
            for points, width in paths:
                for x, y in points[::2]:
                    draw_glow((cx + x, cy + y), 12,
                              shade(heat, round(0.35 * pulse * b.stage, 1)))
        for points, width in paths:    # the dark gap in the plating
            pygame.draw.polygon(surface, (10, 4, 18), wedge(points, width + 4))
        for points, width in paths:    # molten metal inside it
            pygame.draw.polygon(surface, shade(heat, 0.55 + 0.35 * pulse), wedge(points, width))
        for points, width in paths:    # white-hot thread down the middle
            core = [(cx + x, cy + y) for x, y in points]
            pygame.draw.aalines(surface, shade((255, 235, 170), 0.6 + 0.4 * pulse), False, core)

    def draw_lance(self):
        if not self.lance:
            return
        area = self.lance_rect()
        now = self.lance["time"]
        if now < LANCE_WARN:
            # warning: a marked column that blinks faster as it is about to fire
            blink = 0.5 + 0.5 * math.sin(now * (10 + 25 * now / LANCE_WARN))
            for x in (area.left, area.right):
                screen.draw.line((x, area.top), (x, area.bottom), shade(RED, 0.35 + 0.65 * blink))
            layer = pygame.Surface(area.size)
            layer.fill(shade(RED, 0.12 + 0.12 * blink))
            screen.surface.blit(layer, area.topleft, special_flags=pygame.BLEND_RGB_ADD)
            return
        fade = 1 - 0.5 * (now - LANCE_WARN) / LANCE_FIRE
        for scale, color in ((1.0, shade(RED, 0.8 * fade)), (0.55, shade(ORANGE, fade)),
                             (0.2, shade(WHITE, fade))):
            width = max(2, int(area.width * scale))
            layer = pygame.Surface((width, area.height))
            layer.fill(color)
            screen.surface.blit(layer, (area.centerx - width // 2, area.top),
                                special_flags=pygame.BLEND_RGB_ADD)

    def draw_bolts(self):
        self.draw_lance()
        for bolt in self.bolts:
            pos = (bolt["x"], bolt["y"])
            if bolt["kind"] == "seeker":
                draw_glow(pos, 34, ORANGE)
                screen.draw.filled_circle(pos, SEEKER_R, (70, 20, 20))
                screen.draw.circle(pos, SEEKER_R, ORANGE)
                for k in range(4):
                    a = self.time * 5 + k * math.tau / 4
                    screen.draw.line((pos[0] + math.cos(a) * 6, pos[1] + math.sin(a) * 6),
                                     (pos[0] + math.cos(a) * 17, pos[1] + math.sin(a) * 17), ORANGE)
                screen.draw.filled_circle(pos, 4, YELLOW)
                continue
            small = bolt["kind"] == "drone"
            color, size = (PINK, 4) if small else (RED, 5)
            tail = (pos[0] - bolt["vx"] * 0.07, pos[1] - bolt["vy"] * 0.07)
            draw_glow(pos, 18 if small else 24, color)
            pygame.draw.line(screen.surface, color, tail, pos, size)
            screen.draw.filled_circle(pos, size, WHITE)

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
        screen.draw.text("Mouse / Arrows: move    Click / Space: launch    Click / Up: beam    P: pause",
                         center=(WIDTH / 2, 610), fontsize=22, color=GREY)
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
        per_row = 15                   # wrap so the stars always fit on screen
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
