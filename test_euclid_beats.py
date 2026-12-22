import contextlib
import io
import os
import tempfile
import unittest
import wave

import euclid_beats as eb


def text(pattern):
    return "".join("x" if hit else "." for hit in pattern)


class RhythmTests(unittest.TestCase):
    def test_known_patterns(self):
        self.assertEqual(text(eb.euclid(3, 8)), "x..x..x.")
        self.assertEqual(text(eb.euclid(4, 16)), "x...x...x...x...")
        self.assertEqual(text(eb.euclid(0, 4)), "....")
        self.assertEqual(text(eb.euclid(4, 4)), "xxxx")

    def test_shift_delays_and_wraps(self):
        self.assertEqual(text(eb.euclid(1, 4, 1)), ".x..")
        self.assertEqual(eb.euclid(3, 8, 8), eb.euclid(3, 8))

    def test_every_pattern_is_even(self):
        """Hit count is exact and gaps between hits differ by at most one step."""
        for steps in range(1, 33):
            for hits in range(1, steps + 1):
                on = [i for i, hit in enumerate(eb.euclid(hits, steps)) if hit]
                self.assertEqual(len(on), hits)
                gaps = [b - a for a, b in zip(on, on[1:] + [on[0] + steps])]
                self.assertLessEqual(max(gaps) - min(gaps), 1)


class ParseTests(unittest.TestCase):
    def test_full_form(self):
        layer = eb.parse_layer("hat:1/4+2@50")
        self.assertEqual((layer.voice, text(layer.pattern), layer.volume), ("hat", "..x.", 0.5))

    def test_rejects_bad_layers(self):
        for bad in ("kick", "gong:1/4", "kick:5/4", "kick:0/0", "kick:1/65", "kick:1/4@101", "kick:-1/4"):
            with self.subTest(bad), self.assertRaises(ValueError):
                eb.parse_layer(bad)


class GridTests(unittest.TestCase):
    def test_aligns_different_step_counts(self):
        rows = eb.grid([eb.parse_layer("kick:2/2"), eb.parse_layer("hat:3/3")]).splitlines()
        self.assertEqual(rows, ["kick  |x  x  | 2/2", "hat   |x x x | 3/3"])

    def test_falls_back_when_too_wide(self):
        self.assertIn("align", eb.grid([eb.parse_layer("kick:1/63"), eb.parse_layer("hat:1/64")]))


class SoundTests(unittest.TestCase):
    def test_length_and_silence(self):
        samples = eb.render([eb.parse_layer("kick:0/4")], bpm=120, bars=1)
        self.assertEqual(len(samples), 2 * eb.RATE)
        self.assertFalse(any(samples))

    def test_hit_lands_on_its_step(self):
        samples = eb.render([eb.parse_layer("clave:1/4+2")], bpm=120, bars=1)
        first = next(i for i, value in enumerate(samples) if value)
        self.assertLess(abs(first - eb.RATE), 5)

    def test_tail_wraps_to_start(self):
        # The hit is on the last step (at 0.28 s of 0.3 s), so its tail must wrap.
        samples = eb.render([eb.parse_layer("kick:1/16+15")], bpm=200, bars=1, beats=1)
        self.assertTrue(any(samples[:1000]))

    def test_loud_mix_does_not_overflow(self):
        samples = eb.render([eb.parse_layer("kick:16/16")] * 6, bars=1)
        self.assertLessEqual(max(map(abs, samples)), 32000)


class CliTests(unittest.TestCase):
    def run_cli(self, *args):
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            return eb.main(list(args))

    def test_writes_valid_and_repeatable_wav(self):
        with tempfile.TemporaryDirectory() as folder:
            paths = [os.path.join(folder, name) for name in ("a.wav", "b.wav")]
            for path in paths:
                self.assertEqual(self.run_cli("snare:2/4", "--bars", "1", "--bpm", "120", "-o", path), 0)
            with wave.open(paths[0]) as wav:
                self.assertEqual((wav.getnchannels(), wav.getframerate(), wav.getnframes()), (1, 44100, 88200))
            with open(paths[0], "rb") as a, open(paths[1], "rb") as b:
                self.assertEqual(a.read(), b.read())

    def test_errors(self):
        for args in (["gong:1/4"], ["kick:1/4", "--bpm", "nan"], ["kick:1/4", "--bars", "9999"]):
            with self.subTest(args), self.assertRaises(SystemExit) as caught:
                self.run_cli(*args)
            self.assertEqual(caught.exception.code, 2)
        self.assertEqual(self.run_cli("kick:1/4", "--bars", "1", "-o", os.path.join("no-such-dir", "x.wav")), 1)


if __name__ == "__main__":
    unittest.main()
