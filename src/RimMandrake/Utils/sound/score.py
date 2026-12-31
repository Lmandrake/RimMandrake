#!/usr/bin/env python3
"""score.py: a biome's sound as a score of many parts, performed once into a file that a person can hear.

The user, 2026-12-31: a biome "should be a rich symphony of calls, wind, rattles, etc. unique to that place. It should
tell you a lot about a place." A score is a quiet ground and, over it, single sounds from real recordings with free
rights, spread in time and place. In the game each part is its own SoundDef and the game spreads them; this program
performs one possible minute of that, so that the user can judge the score before a mod is built.
Design: design/specs/2026-12-29-sound-without-review/WAY_FORWARD.md. Promises: design/specs/2026-12-31-biome-score/boundary.md.
Checks: selftest_sound_compare.py.

    score.py events FILE [--min-db 12] [--top 20]     the single sounds inside a recording: start, length, dB over the floor
    score.py render SCORE.json OUT.wav [--sources DIR] [--parts DIR]   perform the score; --parts also writes each part's cuts
    score.py check SCORE.json                          faults of the score file (a part with no rights, a source no part uses)

A SCORE file: {"biome", "seconds", "seed", "learn" (one line: what a listener should learn of the place), "sources":
{name: {"file", "url", "rights", "credit"}}, "parts": [...]}. A part: {"name", "role": "ground"|"single", "source",
"cuts": [[start, end]...] (seconds in the source), "gain_db": n or [lo, hi], "pan": n or [lo, hi] (-1 left .. 1 right),
"speed": n or [lo, hi] (1.0 = as recorded; 0.5 = an octave down and twice as long), "at": [seconds...] or "every": [lo, hi],
"clean": 0..1 (how far the recording's own background is turned down; default 0.7, 0 = as recorded), "highpass"/"lowpass": Hz,
"living": true (the part falls silent in a hush), "space": 0..1 (how much of the part is heard from the place around it),
"wide": true (the part keeps the two sides of a stereo recording; else it is one voice at one place), "fade": seconds (how slowly a cut comes and goes), "far": 0..1 (distance: duller and with less attack)}.
"hush": [[start, end]...] are the moments in which every living part stops; "hush_slow": [seconds to fall silent, seconds to
come back] (default [1, 5]). "space": seconds that the place rings after a sound; the parts with a `space` share this one place,
so that recordings from many places sound as one.
Exit 0 done; 1 a fault of the score; 2 a bad call; 3 a source could not be read.
"""
import argparse
import json
import random
import subprocess
import sys
import wave
from pathlib import Path

RATE = 48000
PEAK = 0.89         # the performance peaks at -1 dBFS
# budget: danger=a hung ffmpeg holds the render for good; longest=4 s for a 12-minute source (2026-12-31)
CALL_S = 600


class NotRead(Exception):
    """A source could not be decoded. There is no sound to judge: never read this as silence."""


def decode(path, sides=1):
    """-> float samples of a sound file at RATE: one row of samples, or (samples, 2) when sides is 2."""
    import numpy as np
    try:
        p = subprocess.run(["ffmpeg", "-v", "error", "-nostdin", "-i", str(path), "-ac", str(sides), "-ar", str(RATE), "-f",
                            "f32le", "-"], capture_output=True, timeout=CALL_S)
    except (OSError, subprocess.TimeoutExpired) as e:
        raise NotRead(f"ffmpeg did not run on {path}: {e}")
    if p.returncode or not p.stdout:
        raise NotRead(f"ffmpeg could not decode {path}: {p.stderr.decode(errors='replace').strip()[-200:]}")
    x = np.frombuffer(p.stdout, dtype="<f4").astype(np.float64)
    return x if sides == 1 else x.reshape(-1, sides)


def write_wav(path, x):
    import numpy as np
    x = np.atleast_2d(x.T).T
    with wave.open(str(path), "wb") as w:
        w.setnchannels(x.shape[1])
        w.setsampwidth(2)
        w.setframerate(RATE)
        w.writeframes(np.clip(np.round(x * 32767), -32768, 32767).astype("<i2").tobytes())


# ---- shaping a recording ------------------------------------------------------------------------------------------

W, H = 2048, 512


def _stft(x):
    import numpy as np
    x = np.concatenate([np.zeros(W), x, np.zeros(W)])
    n = 1 + (len(x) - W) // H
    idx = np.arange(W)[None, :] + H * np.arange(n)[:, None]
    return np.fft.rfft(x[idx] * np.hanning(W), axis=1), len(x)


def _istft(spec, total):
    import numpy as np
    out, norm, win = np.zeros(total), np.zeros(total), np.hanning(W)
    frames = np.fft.irfft(spec, W, axis=1) * win
    for i, f in enumerate(frames):
        out[i * H:i * H + W] += f
        norm[i * H:i * H + W] += win ** 2
    return (out / np.maximum(norm, 1e-6))[W:-W]


def clean(x, context, amount=0.7, highpass=0, lowpass=0, far=0.0):
    """Take the recording's own background out of a cut (a spectral gate), so that the single sound stands alone.
    context: the samples of the source around the cut; its quiet frames are the background. A bin stays only where the
    cut is clearly louder than that background, and the gate opens and closes softly, so no hiss rides on the sound."""
    import numpy as np
    spec, total = _stft(x)
    mag = np.abs(spec)
    freq = np.fft.rfftfreq(W, 1 / RATE)
    if amount > 0:
        cmag = np.abs(_stft(context)[0])
        quiet = cmag[cmag.sum(1) <= np.percentile(cmag.sum(1), 30)]
        floor = np.percentile(quiet, 80, axis=0) if len(quiet) else np.zeros(mag.shape[1])
        over = mag / (floor[None, :] * 2.0 + 1e-12)
        gate = np.clip(over - 1.0, 0, 1)                # 0 at twice the background, 1 from four times
        k = np.ones(5) / 5      # a gate that flickers from frame to frame or bin to bin rings like metal: smooth both ways
        gate = np.apply_along_axis(lambda g: np.convolve(g, k, mode="same"), 0, gate)
        gate = np.apply_along_axis(lambda g: np.convolve(g, k, mode="same"), 1, gate)
        spec = spec * (1 - amount + amount * gate)
    shape = np.ones(len(freq))
    if highpass:
        shape *= 1 / np.sqrt(1 + (highpass / np.maximum(freq, 1)) ** 8)
    if lowpass:
        shape *= 1 / np.sqrt(1 + (freq / lowpass) ** 8)
    if far:        # distance takes the top away: about -12 dB at 6 kHz when far = 1
        shape *= 1 / np.sqrt(1 + (freq / (9000 - 6500 * far)) ** 4)
    return _istft(spec * shape[None, :], total)


def respeed(x, speed):
    """Play faster or slower, as a tape does: pitch and length change together. Adds no noise."""
    import numpy as np
    if abs(speed - 1.0) < 1e-3:
        return x
    if x.ndim == 2:
        return np.stack([respeed(x[:, i], speed) for i in range(2)], axis=1)
    n = int(len(x) / speed)
    return np.interp(np.arange(n) * speed, np.arange(len(x)), x)


def fade(x, seconds=0.03):
    import numpy as np
    k = min(len(x) // 2, int(seconds * RATE))
    if k:
        x = x.copy()
        x[:k] *= np.sin(np.linspace(0, np.pi / 2, k)) ** 2
        x[-k:] *= np.cos(np.linspace(0, np.pi / 2, k)) ** 2
    return x


def events(x, min_db=12.0, top=20):
    """The single sounds inside a recording. -> [(start s, length s, dB over the floor)], the clearest first."""
    import numpy as np
    f = int(0.02 * RATE)
    level = 10 * np.log10((x[:len(x) // f * f].reshape(-1, f) ** 2).mean(1) + 1e-12)
    floor = np.percentile(level, 25)
    on = level > floor + min_db
    out, i = [], 0
    while i < len(on):
        if not on[i]:
            i += 1
            continue
        j, gap = i, 0
        while j < len(on) and gap < 12:         # a pause of a quarter second ends the sound
            gap = 0 if on[j] else gap + 1
            j += 1
        j -= gap
        if (j - i) * 0.02 >= 0.08:
            out.append((round(i * 0.02, 2), round((j - i) * 0.02, 2), round(float(level[i:j].max() - floor), 1)))
        i = j + 1
    return sorted(out, key=lambda e: -e[2])[:top]


# ---- the score ----------------------------------------------------------------------------------------------------

def faults(score):
    out = []
    for key in ("biome", "seconds", "seed", "learn", "sources", "parts"):
        if not score.get(key) and score.get(key) != 0:
            out.append(f"the score has no `{key}`")
    used = set()
    for p in score.get("parts", []):
        name = p.get("name", "?")
        used.add(p.get("source"))
        src = score.get("sources", {}).get(p.get("source"))
        if not src:
            out.append(f"part `{name}` names the source `{p.get('source')}`, which the score does not hold")
        elif not src.get("rights") or not src.get("url"):
            out.append(f"source `{p['source']}` does not say its rights and where it came from (`rights`, `url`)")
        if p.get("role") not in ("ground", "single"):
            out.append(f"part `{name}` has the role `{p.get('role')}` (ground or single)")
        if not p.get("cuts"):
            out.append(f"part `{name}` has no cuts")
        if p.get("role") == "single" and not (p.get("at") or p.get("every")):
            out.append(f"part `{name}` is a single sound with no `at` and no `every`")
    for s in sorted(set(score.get("sources", {})) - used):
        out.append(f"no part uses the source `{s}`")
    if not any(p.get("role") == "ground" for p in score.get("parts", [])):
        out.append("the score has no ground")
    if sum(p.get("role") == "single" for p in score.get("parts", [])) < 3:
        out.append("the score has fewer than 3 single parts: a ground alone is a bed, and a bed is what he refused")
    return out


def _pick(v, rng):
    return rng.uniform(v[0], v[1]) if isinstance(v, list) else float(v)


def _ring(x, seconds, seed):
    """x (stereo) as the place around it sends it back: a dense, even tail that dies in `seconds`, its top first."""
    import numpy as np
    rng = np.random.default_rng(seed)
    n = int(seconds * RATE)
    t = np.arange(n) / RATE
    tail = np.zeros((n, 2))
    for lo, hi, share in ((150, 900, 1.0), (900, 3000, 0.7), (3000, 7000, 0.4)):    # the high bands die sooner
        spec = np.fft.rfft(rng.standard_normal((n, 2)), axis=0)
        f = np.fft.rfftfreq(n, 1 / RATE)
        spec *= (1 / np.sqrt(1 + (lo / np.maximum(f, 1)) ** 4) / np.sqrt(1 + (f / hi) ** 4))[:, None]
        tail += np.fft.irfft(spec, n, axis=0) * (10 ** (-3 * t / (seconds * share)))[:, None]
    k = int(0.02 * RATE)
    tail[:k] *= np.linspace(0, 1, k)[:, None]           # the place answers after the sound, and softly
    tail /= np.sqrt((tail ** 2).sum(0))
    size = len(x) + n
    wet = np.fft.irfft(np.fft.rfft(x, size, axis=0) * np.fft.rfft(tail, size, axis=0), size, axis=0)[:len(x)]
    return 0.7 * wet + 0.3 * wet[:, ::-1]


def _place(mix, x, at, gain_db, pan):
    import numpy as np
    if x.ndim == 2:         # a wide sound keeps its own two sides, and `pan` does not move it
        for side, where in ((0, -1), (1, 1)):
            _place(mix, x[:, side], at, gain_db, where)
        return
    a = int(at * RATE)
    if a >= len(mix) or not len(x):
        return
    x = x[:len(mix) - a] * 10 ** (gain_db / 20)
    th = (pan + 1) * np.pi / 4          # equal power
    mix[a:a + len(x), 0] += x * np.cos(th)
    mix[a:a + len(x), 1] += x * np.sin(th)


def render(score, sources_dir, parts_dir=None):
    """Perform the score. -> (stereo samples, [(seconds, part name)] of every sound that was placed)."""
    import numpy as np
    rng = random.Random(score["seed"])
    n = int(score["seconds"] * RATE)
    whole = {}
    layers = {"living": np.zeros((n, 2)), "other": np.zeros((n, 2))}
    sent = {k: np.zeros((n, 2)) for k in layers}        # what each layer sends into the shared place
    log = []
    for p in score["parts"]:
        src = score["sources"][p["source"]]
        key = (p["source"], 2 if p.get("wide") else 1)
        if key not in whole:
            whole[key] = decode(Path(sources_dir) / src["file"], key[1])
        sides = whole[key].reshape(len(whole[key]), -1).T
        cuts = []
        for k, (a, b) in enumerate(p["cuts"]):
            ia, ib = int(a * RATE), int(b * RATE)
            c = [fade(clean(full[ia:ib], full[max(0, ia - 5 * RATE):ib + 5 * RATE], p.get("clean", 0.7), p.get("highpass", 0),
                            p.get("lowpass", 0), p.get("far", 0.0)), p.get("fade", 0.5 if p["role"] == "ground" else 0.08))
                 for full in sides]
            c = c[0] if len(c) == 1 else np.stack(c, axis=1)
            c = c / (np.abs(c).max() + 1e-9)
            cuts.append(c)
            if parts_dir:
                Path(parts_dir).mkdir(parents=True, exist_ok=True)
                write_wav(Path(parts_dir) / f"{p['name'].replace(' ', '_').replace(':', '')}_{k + 1}.wav", c * PEAK)
        kind = "living" if p.get("living") else "other"
        share = p.get("space", 0) if score.get("space") else 0
        # the part goes to its own track first; what it sends to the place leaves the dry sound weaker, as distance does
        mix = np.zeros((n, 2))
        if p["role"] == "ground":
            t, k = 0.0, 0
            while t < score["seconds"]:            # the cuts follow each other, each fading into the next
                c = respeed(cuts[k % len(cuts)], _pick(p.get("speed", 1.0), rng))
                _place(mix, c, t, _pick(p.get("gain_db", -18), rng), _pick(p.get("pan", 0), rng))
                t += len(c) / RATE - min(p.get("fade", 0.5), len(c) / RATE / 2)     # the fades lie over each other: no hole
                k += 1
            log.append((0.0, p["name"]))
            layers[kind] += mix * np.sqrt(1 - share)
            sent[kind] += mix * np.sqrt(share)
            continue
        times = list(p.get("at") or [])
        if not times:
            t = rng.uniform(0, p["every"][1])
            while t < score["seconds"]:
                times.append(t)
                t += rng.uniform(*p["every"])
        order, last = [], None
        for t in times:
            if not order:           # every cut once before any cut again, as the game avoids the sound it just played
                order = list(range(len(cuts)))
                rng.shuffle(order)
                if len(order) > 1 and order[-1] == last:
                    order[0], order[-1] = order[-1], order[0]
            last = order.pop()
            c = respeed(cuts[last], _pick(p.get("speed", 1.0), rng))
            _place(mix, c, t, _pick(p.get("gain_db", -10), rng), _pick(p.get("pan", [-0.7, 0.7]), rng))
            log.append((round(t, 2), p["name"]))
        layers[kind] += mix * np.sqrt(1 - share)
        sent[kind] += mix * np.sqrt(share)
    env = np.ones(n)
    for a, b in score.get("hush", []):          # every living thing falls silent, and comes back slowly
        ia, ib = int(a * RATE), int(b * RATE)
        k, back = (int(s * RATE) for s in score.get("hush_slow", (1.0, 5.0)))
        env[ia:ia + k] *= np.cos(np.linspace(0, np.pi / 2, k))[:len(env[ia:ia + k])] ** 2
        env[ia + k:ib] = 0
        env[ib:ib + back] *= np.linspace(0, 1, back)[:len(env[ib:ib + back])] ** 2
    out = layers["living"] * env[:, None] + layers["other"]
    send = sent["living"] * env[:, None] + sent["other"]
    if send.any():
        out += _ring(send, score["space"], score["seed"])
    k = int(1.0 * RATE)
    out[:k] *= np.linspace(0, 1, k)[:, None]
    out[-k:] *= np.linspace(1, 0, k)[:, None]
    return out * (PEAK / (np.abs(out).max() + 1e-9)), sorted(log)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="verb", required=True)
    e = sub.add_parser("events")
    e.add_argument("file")
    e.add_argument("--min-db", type=float, default=12.0)
    e.add_argument("--top", type=int, default=20)
    r = sub.add_parser("render")
    r.add_argument("score")
    r.add_argument("out")
    r.add_argument("--sources", default=".")
    r.add_argument("--parts")
    sub.add_parser("check").add_argument("score")
    a = ap.parse_args(argv)
    try:
        if a.verb == "events":
            found = events(decode(a.file), a.min_db, a.top)
            for start, length, db in found:
                print(f"{start:8.2f} s  {length:5.2f} s  {db:5.1f} dB over the floor")
            print(f"events: {len(found)} in {a.file}")
            return 0
        score = json.loads(Path(a.score).read_text(encoding="utf-8"))
        bad = faults(score)
        for f in bad:
            print(f"FAULT {f}")
        if a.verb == "check" or bad:
            print(f"check: {len(bad)} fault(s) in {a.score}")
            return 1 if bad else 0
        out, log = render(score, a.sources, a.parts)
        write_wav(a.out, out)
        for t, name in log:
            print(f"{t:6.2f} s  {name}")
        print(f"rendered {score['biome']}: {score['seconds']} s, {len(log)} sounds of {len(score['parts'])} parts -> {a.out}")
        return 0
    except NotRead as ex:
        print(f"NOT READ: {ex}")
        return 3


if __name__ == "__main__":
    sys.exit(main())
