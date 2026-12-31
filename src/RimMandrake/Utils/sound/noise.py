#!/usr/bin/env python3
"""noise.py: how much of a sound file is plain steady noise (hiss, static, a wash of filtered white noise).

The rule (the user, 2026-12-31): a sound is clean. Noise stands only in a sound of a thing that truly is noise: wind,
waves, rain, steam, sand, fire. Page: design/specs/2026-12-31-clean-sound/boundary.md.
The door that uses this measure: roster.py (`./sound add`, `./sound lock`, `./sound noise`). Checks: selftest_sound_noise.py.

    noise.py FILE...      one line per file; exit 0 none over the limit, 1 one or more over, 3 a file could not be read

THE MEASURE. The file is cut into frames of 64 ms. A frame is NOISE-LIKE when, inside each narrow band that holds its
energy, the energy lies flat across the band (spectral flatness, 1.0 = white noise, near 0 = tones and harmonics). A frame
is STEADY when its spectrum hardly changes over the next 128 ms. `plain` is the share of the sounding frames that are both.
A voice, a call, a rattle, a hit and a tone all fail one of the two; a hiss, a rumble of filtered noise and a static bed
pass both for most of their length.

THE LIMIT, and its evidence (measured 2026-12-31; design/specs/2026-12-29-sound-without-review/WAY_FORWARD.md):
the danger is a sound that is a bed of synthesized noise where the user asked for a voice, a place or a machine. He
refused such clips by ear in the sound trial of 2026-12-31. LIMIT with MIN_S passes all 773 real animal recordings of
the base game (3 bison snorts of about 0.6 s reach LIMIT alone) and refuses the 4 refused biome beds and the 3 refused
furnace-beast voices. A wrong refusal costs one `./sound need set ID noise=<which>`; a wrong pass costs his ear.
"""
import subprocess
import sys

RATE = 32000        # Hz; hiss above 16 kHz is not measured
WINDOW, HOP = 2048, 512
SPAN = 8            # hops between the two frames whose spectra are compared (128 ms)
LIVE_DB = 40        # a frame sounds when it is within this many dB of the loudest frame
NOISE_LIKE = 0.6    # band flatness, as a share of white noise's, from which a frame counts as noise-like
STEADY_DB = 3.0     # a frame is steady when its band levels move less than this in SPAN hops (energy-weighted mean)
LIMIT = 0.35        # a file with this share of plain steady noise, or more, breaks the rule...
MIN_S = 1.0         # ...when that noise lasts this long in all: a snort or a hit of half a second is no bed of noise
MAX_S = 60          # only the first minute is measured: a bed shows what it is long before that
WHITE = 0.56        # the flatness that one frame of white noise measures (exp(-Euler's constant))
# budget: danger=a hung ffmpeg holds the door of the sound record for good; longest=2 s for a 60 s file (2026-12-31)
CALL_S = 600
REAL_NOISE = ("wind", "waves", "rain", "steam", "sand", "fire", "thunder", "explosion", "water", "engine-exhaust")


class NotRead(Exception):
    """The file could not be decoded, or holds no sound. There is no measurement: never read this as 'clean'."""


def decode(path):
    import numpy as np
    try:
        p = subprocess.run(["ffmpeg", "-v", "error", "-nostdin", "-t", str(MAX_S), "-i", str(path), "-ac", "1", "-ar",
                            str(RATE), "-f", "f32le", "-"], capture_output=True, timeout=CALL_S)
    except (OSError, subprocess.TimeoutExpired) as e:
        raise NotRead(f"ffmpeg did not run on {path}: {e}")
    if p.returncode or not p.stdout:
        raise NotRead(f"ffmpeg could not decode {path}: {p.stderr.decode(errors='replace').strip()[-200:]}")
    return np.frombuffer(p.stdout, dtype="<f4").astype(np.float64)


def measure_samples(x):
    """x: mono samples at RATE. -> {plain, noise, change, plain_s, seconds}. NotRead when x holds no sound."""
    import numpy as np
    if not len(x) or np.abs(x).max() < 1e-4:
        raise NotRead("the file is silent")
    if len(x) < WINDOW:
        x = np.pad(x, (0, WINDOW - len(x)))
    n = 1 + (len(x) - WINDOW) // HOP
    idx = np.arange(WINDOW)[None, :] + HOP * np.arange(n)[:, None]
    spec = np.abs(np.fft.rfft(x[idx] * np.hanning(WINDOW), axis=1)) ** 2 + 1e-20
    freq = np.fft.rfftfreq(WINDOW, 1 / RATE)
    energy = spec.sum(1)
    live = energy > energy.max() * 10 ** (-LIVE_DB / 10)
    edges = [60.0]
    while edges[-1] < 15000:        # bands at least 150 Hz wide (10 bins), a quarter of their frequency above 600 Hz
        edges.append(edges[-1] + max(150.0, edges[-1] / 4))
    band, flat = [], []
    for a, b in zip(edges, edges[1:]):
        part = spec[:, (freq >= a) & (freq < b)]
        band.append(part.sum(1))
        flat.append(np.exp(np.log(part).mean(1)) / part.mean(1))
    band, flat = np.array(band).T, np.array(flat).T
    noise_like = (band * flat).sum(1) / band.sum(1) / WHITE
    level = 10 * np.log10(band + 1e-9 * band.max())
    share = band / band.sum(1, keepdims=True)
    change = np.full(n, 99.0)       # too short to compare: not steady
    if n > SPAN:
        d = (np.abs(level[SPAN:] - level[:-SPAN]) * np.maximum(share[SPAN:], share[:-SPAN])).sum(1)
        h = SPAN // 2
        change[h:h + len(d)], change[:h], change[h + len(d):] = d, d[0], d[-1]
    w = energy * live
    plain = (noise_like >= NOISE_LIKE) & (change < STEADY_DB) & live
    return {"plain": round(float(plain.sum() / live.sum()), 3),
            "noise": round(float((noise_like * w).sum() / w.sum()), 3),
            "change": round(float((change * w).sum() / w.sum()), 2),
            "plain_s": round(float(plain.sum() * HOP / RATE), 2),
            "seconds": round(len(x) / RATE, 2)}


def measure(path):
    """-> {plain, noise, change, plain_s, seconds} of a sound file. NotRead when there is no measurement."""
    return measure_samples(decode(path))


def over(m):
    return m["plain"] >= LIMIT and m["plain_s"] >= MIN_S


def line(m):
    return (f"plain {m['plain']:.2f} for {m['plain_s']:.1f} s (limit {LIMIT:.2f} for {MIN_S:.0f} s)  noise-like {m['noise']:.2f}  change {m['change']:.1f} dB  "
            f"{m['seconds']:.1f} s  {'OVER' if over(m) else 'ok'}")


def main(argv=None):
    files = sys.argv[1:] if argv is None else argv
    if not files or files[0] in ("-h", "--help"):
        print(__doc__)
        return 0 if files else 2
    rc = 0
    for f in files:
        try:
            m = measure(f)
        except NotRead as e:
            print(f"NOT READ: {e}")
            rc = 3
            continue
        print(f"{line(m)}  {f}")
        rc = rc or (1 if over(m) else 0)
    return rc


if __name__ == "__main__":
    sys.exit(main())
