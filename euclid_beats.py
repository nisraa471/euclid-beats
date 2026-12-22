#!/usr/bin/env python3
"""Turn Euclidean rhythms into a text grid and a WAV drum loop (stdlib only)."""
import argparse
import math
import random
import re
import sys
import wave
from array import array
from typing import NamedTuple

RATE = 44100
MAX_STEPS = 64
MAX_SECONDS = 300
LAYER_RE = re.compile(r"([a-z]+):(\d+)/(\d+)(?:\+(\d+))?(?:@(\d+))?", re.ASCII)


class Layer(NamedTuple):
    voice: str
    pattern: list  # one bool per step; the steps always span exactly one bar
    volume: float  # 0.0 to 1.0


# --- Rhythm ---------------------------------------------------------------

def euclid(hits, steps, shift=0):
    """Spread `hits` as evenly as possible over `steps`, then delay by `shift`."""
    if steps < 1 or not 0 <= hits <= steps:
        raise ValueError("need steps >= 1 and 0 <= hits <= steps")
    # Step i is a hit whenever the running total i*hits crosses a multiple of steps.
    return [((i - shift) % steps) * hits % steps < hits for i in range(steps)]


def parse_layer(text):
    """Parse 'voice:hits/steps[+shift][@volume]', e.g. 'hat:7/16+2@60'."""
    match = LAYER_RE.fullmatch(text)
    if not match:
        raise ValueError(f"bad layer '{text}': expected voice:hits/steps[+shift][@volume]")
    voice, hits, steps, shift, volume = match.groups()
    hits, steps = int(hits), int(steps)
    shift = int(shift or 0)
    volume = int(volume) if volume is not None else 100
    if voice not in VOICES:
        raise ValueError(f"unknown voice '{voice}': choose from {', '.join(VOICES)}")
    if not 1 <= steps <= MAX_STEPS:
        raise ValueError(f"bad layer '{text}': steps must be 1 to {MAX_STEPS}")
    if hits > steps:
        raise ValueError(f"bad layer '{text}': more hits than steps")
    if volume > 100:
        raise ValueError(f"bad layer '{text}': volume must be 0 to 100")
    return Layer(voice, euclid(hits, steps, shift), volume / 100)


def grid(layers):
    """Draw one bar. Layers with different step counts are aligned in time."""
    width = math.lcm(*(len(layer.pattern) for layer in layers))
    # Very uneven combinations need a huge common grid, so fall back to one
    # character per step, where columns no longer line up between layers.
    aligned = width <= 96
    lines = []
    for voice, pattern, _ in layers:
        gap = " " * (width // len(pattern) - 1) if aligned else ""
        cells = "".join(("x" if hit else ".") + gap for hit in pattern)
        lines.append(f"{voice:<5} |{cells}| {sum(pattern)}/{len(pattern)}")
    if not aligned:
        lines.append("(step counts differ too much to align columns)")
    return "\n".join(lines)


# --- Sound ----------------------------------------------------------------

def _tone(seconds, start_hz, end_hz, decay):
    """Sine wave whose pitch falls from start_hz towards end_hz while fading."""
    out, phase = [], 0.0
    for n in range(int(seconds * RATE)):
        t = n / RATE
        phase += 2 * math.pi * (end_hz + (start_hz - end_hz) * math.exp(-t * 30)) / RATE
        out.append(math.sin(phase) * math.exp(-t * decay))
    return out


def _noise(seconds, decay, bright):
    """Fading white noise; `bright` keeps only the fast changes (a crude high-pass)."""
    rng = random.Random(1)  # fixed seed: the same command gives the same file
    out, last = [], 0.0
    for n in range(int(seconds * RATE)):
        value = rng.uniform(-1, 1)
        out.append((value - last if bright else value) * math.exp(-n / RATE * decay))
        last = value
    return out


def _mix(a, b, gain_a, gain_b):
    size = max(len(a), len(b))
    a, b = a + [0.0] * (size - len(a)), b + [0.0] * (size - len(b))
    return [x * gain_a + y * gain_b for x, y in zip(a, b)]


VOICES = {
    "kick": lambda: _tone(0.35, 160, 48, 11),
    "snare": lambda: _mix(_tone(0.2, 240, 180, 22), _noise(0.2, 24, False), 0.4, 0.5),
    "hat": lambda: [v * 0.3 for v in _noise(0.06, 75, True)],
    "tom": lambda: [v * 0.8 for v in _tone(0.3, 190, 110, 13)],
    "clave": lambda: [v * 0.5 for v in _tone(0.06, 2400, 2400, 60)],
}


def render(layers, bpm=110, bars=4, beats=4):
    """Mix the layers to 16-bit samples. The result loops without a gap."""
    bar = beats * 60 / bpm * RATE
    total = round(bar * bars)
    mix = [0.0] * total
    for voice, pattern, volume in layers:
        sound = VOICES[voice]()
        for index in range(bars * len(pattern)):
            if not pattern[index % len(pattern)]:
                continue
            start = round(index * bar / len(pattern))
            for offset, value in enumerate(sound):
                # Tails that run past the end wrap to the start, keeping loops seamless.
                mix[(start + offset) % total] += value * volume
    # Only turn the mix down when it would clip, so volumes stay meaningful.
    peak = max(1.0, max(map(abs, mix)))
    return array("h", (round(v / peak * 32000) for v in mix))


def write_wav(path, samples):
    if sys.byteorder == "big":  # WAV data is little-endian
        samples = array("h", samples)
        samples.byteswap()
    # Open the file ourselves so a bad path raises a plain OSError.
    with open(path, "wb") as handle, wave.open(handle, "wb") as wav:
        wav.setnchannels(1)
        wav.setsampwidth(2)
        wav.setframerate(RATE)
        wav.writeframes(samples.tobytes())


# --- Command line ---------------------------------------------------------

def main(argv=None):
    parser = argparse.ArgumentParser(
        prog="euclid_beats", description=__doc__,
        epilog="Layer format: voice:hits/steps[+shift][@volume]. Voices: " + ", ".join(VOICES))
    parser.add_argument("layers", nargs="+", metavar="LAYER", help="for example kick:4/16 or hat:7/12+1@60")
    parser.add_argument("-o", "--output", metavar="FILE", help="write a WAV file (default: only print the grid)")
    parser.add_argument("--bpm", type=float, default=110, help="beats per minute, 20 to 400 (default 110)")
    parser.add_argument("--bars", type=int, default=4, help="bars to render (default 4)")
    parser.add_argument("--beats", type=int, default=4, help="beats per bar (default 4)")
    args = parser.parse_args(argv)

    if not 20 <= args.bpm <= 400:
        parser.error("--bpm must be 20 to 400")
    if args.bars < 1 or args.beats < 1:
        parser.error("--bars and --beats must be at least 1")
    seconds = args.bars * args.beats * 60 / args.bpm
    if seconds > MAX_SECONDS:
        parser.error(f"that is {seconds:.0f} s of audio; the limit is {MAX_SECONDS} s")
    try:
        layers = [parse_layer(text) for text in args.layers]
    except ValueError as error:
        parser.error(str(error))

    print(grid(layers))
    if args.output:
        try:
            write_wav(args.output, render(layers, args.bpm, args.bars, args.beats))
        except OSError as error:
            print(f"cannot write {args.output}: {error.strerror}", file=sys.stderr)
            return 1
        print(f"wrote {args.output} ({seconds:.1f} s)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
