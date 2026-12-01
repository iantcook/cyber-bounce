# Cyber Bounce

A sci-fi brick breaker made with [Pygame Zero](https://pygame-zero.readthedocs.io/).

Rogue drones have built fortresses in orbit. Aim your plasma orb, launch it off
your hover-paddle, and bounce it through their defences. Destroy every drone to
clear a sector, and fight your way through 15 of them to the Overseer.

## Running the game

You need Python 3 and Pygame Zero. It was made with Python 3.9, Pygame Zero
1.2.1 and Pygame 2.6.1.

```bash
python3 -m pip install pgzero
```

```bash
python3 cyber_bounce.py
```

## Controls

| Input | Action |
|---|---|
| Left / Right or A / D | Move the paddle |
| Mouse | Aim while the orb is docked |
| Click, Space or Enter | Launch the orb |
| Space, as the orb hits the paddle | Perfect bounce |
| Click, Up, W or Enter | Fire the beam, once you've caught one |
| P | Pause |
| Esc | Return to the title screen, or quit from there |

## Perfect bounces

Tap Space at the moment the orb hits your paddle to charge it. Until it next
touches the paddle, a perfect orb:

- moves a little faster
- deals double damage
- makes the blocks it destroys more likely to drop capsules

Each perfect bounce scores bonus points, and more for a streak. Tapping at the
wrong time locks the move for a moment, so mashing won't help.

## Blocks

| Block | What it does |
|---|---|
| Glass | Breaks in one hit |
| Steel | Takes three hits |
| Plasma core | Explodes |
| Armour | Can't be broken |
| Drone | Takes two hits and shoots at your paddle. Destroy them all to clear the sector |

A drone's eye flares red before it fires. Its bolts pass through blocks, and one
that hits your paddle jams it, shrinking it for a couple of seconds.

## Power-ups

Destroyed blocks sometimes drop capsules. Catch them with your paddle.

| Capsule | Power-up | Effect |
|---|---|---|
| `OOO` | Multi-orb | Splits each orb into three. Perfect orbs stay perfect. |
| `<>` | Wide deck | Widens your paddle for 12 seconds |
| `^` | Phase orb | The orb passes through blocks, even armour, for 7 seconds |
| `\|\|` | Beam | Fires a shot that destroys every block it touches except armour and drones. The orbs pause while it fires. |
| `+1` | Extra life | Gives you another life |

## Stars

You earn up to three stars per sector, based on how many of its breakable
blocks you destroyed before the last drone fell: 60% for two stars and 90% for
three.

## The Overseer

The last sector is a boss fight. The Overseer has three phases, getting faster
and using more attacks as it loses health. Dodge its attacks or your paddle
will be jammed, which shrinks it for a few seconds. You can shoot down its
orange seekers with an orb. Phase orbs bounce off the Overseer, and the beam
doesn't hurt it.

## High score

Your best score is saved in `high_score.json`, next to the game. Delete that
file to reset it.

## License

Cyber Bounce is released under the [MIT License](LICENSE).
