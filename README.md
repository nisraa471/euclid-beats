# euclid-beats

A small Python command-line tool that turns Euclidean rhythms into a text grid and a WAV drum loop.

A Euclidean rhythm spreads a number of hits as evenly as possible over a number of steps. Three hits over eight steps gives `x..x..x.`. Stacking a few of these makes a groove, and layers with different step counts share the same bar, so you get polyrhythms too.

All drum sounds are synthesized in code. There are no samples and no dependencies.

## Install

You need Python 3.9 or newer.

```
git clone https://github.com/nisraa471/euclid-beats.git
cd euclid-beats
```

## Usage

```
python euclid_beats.py kick:4/16 snare:2/16+4 hat:7/16@60 clave:5/12@70 --bpm 112 -o beat.wav
```

```
kick  |x  .  .  .  x  .  .  .  x  .  .  .  x  .  .  .  | 4/16
snare |.  .  .  .  x  .  .  .  .  .  .  .  x  .  .  .  | 2/16
hat   |x  .  .  x  .  x  .  x  .  .  x  .  x  .  x  .  | 7/16
clave |x   .   .   x   .   x   .   .   x   .   x   .   | 5/12
wrote beat.wav (8.6 s)
```

Leave out `-o` to print the grid without writing a file.

### Layers

Each layer is written as `voice:hits/steps[+shift][@volume]`.

| Part | Meaning |
|---|---|
| `voice` | `kick`, `snare`, `hat`, `tom` or `clave` |
| `hits/steps` | how many hits, over how many steps in the bar (up to 64) |
| `+shift` | delay the pattern by this many steps (default 0) |
| `@volume` | 0 to 100 (default 100) |

### Options

| Option | Meaning |
|---|---|
| `-o FILE` | write a mono 16-bit 44.1 kHz WAV; an existing file is overwritten |
| `--bpm` | tempo, 20 to 400 (default 110) |
| `--bars` | bars to render (default 4) |
| `--beats` | beats per bar (default 4) |

## Good to know

- The file loops cleanly: a sound that rings past the end wraps around to the start.
- The same command always produces the same file.
- Some patterns are rotations of the version you may see elsewhere. For example, `5/8` gives `x.x.xx.x`. Use `+shift` to pick the starting point you want.

## Tests

```
python -m unittest
```

## License

MIT
