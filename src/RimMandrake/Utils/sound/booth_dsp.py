"""booth_dsp.py: from a voice to a beast. The treatments of the voice booth, as plain functions on mono float arrays at 48 kHz.

The rule of the user, 2026-12-31: a sound is clean. No treatment adds noise, clips, folds bits or saturates; each one only moves,
stretches, layers, filters or modulates the take itself. Room noise under a take is taken out first, because a slower and
deeper voice would turn it into a growl of noise.

    change(x, kind, size, throat=1.0) -> [{"key", "title", "words", "sound"}]    the four treatments of an animal
    look(x) -> {"peak", "floor", "voice", "clipped_ms", "says": [...]}           what is wrong with a take, in plain words
Runs in the environment ~/.venvs/voicebooth (numpy, scipy, praat-parselmouth).
Four ways to a bigger or smaller throat were compared on five voices, blind, by Gemini as listener (2026-12-31): the tape
(`warp`) won all five; WORLD, Rubber Band and PSOLA sounded phasey, metallic or hissing. So `warp` is the one engine here.
Design: design/specs/2026-12-31-voice-booth/boundary.md. Checks: selftest_voice_booth.py.
"""
import math

import numpy as np
from scipy import signal

SR = 48000
TOP = 11000     # Hz: a faster play or a ringing body puts nothing above this; higher up, a clean voice has only hiss


def db(v):
    return 20 * math.log10(max(float(v), 1e-9))


def frames_db(x, ms=20):
    """The level of each 20 ms, in dBFS."""
    n = int(SR * ms / 1000)
    k = max(1, len(x) // n)
    y = np.pad(x, (0, max(0, n * k - len(x))))[:n * k].reshape(k, n)
    return 20 * np.log10(np.sqrt((y ** 2).mean(axis=1)) + 1e-9)


# ---- the take -------------------------------------------------------------------------------------------------

def flat_ms(x):
    """Milliseconds in which the wave stands cut off at its top. A cut top is 3 or more equal samples; a clean deep tone is
    never quite equal there. (A cut top that was resampled on its way is no longer equal: `look` also reads a full scale.)"""
    peak = np.abs(x).max() if len(x) else 0
    if peak < .2:
        return 0.0
    same = (np.abs(np.diff(x)) <= peak * 1e-6) & (np.abs(x[1:]) >= peak * .98)
    return ms_of_runs(same, 2)


def ms_of_runs(hit, least):
    edge = np.flatnonzero(np.diff(np.concatenate([[0], hit.astype(int), [0]])))
    runs = edge[1::2] - edge[::2]
    return 1000 * float(runs[runs >= least].sum()) / SR


def rumble_off(x, hz=45):
    return signal.sosfiltfilt(signal.butter(2, hz, "highpass", fs=SR, output="sos"), x) if len(x) > 200 else x


def look(x):
    """What a program hears wrong in a take. Level of the quiet parts, of the voice, and the words to say about them."""
    y = rumble_off(x)
    f = np.sort(frames_db(y))
    out = {"peak": round(db(np.abs(x).max() if len(x) else 0), 1), "floor": round(float(f[:max(1, len(f) // 12)].mean()), 1),
           "voice": round(float(f[-10:].mean()), 1), "clipped_ms": round(max(flat_ms(x), ms_of_runs(np.abs(x) > .97, 3) if len(x) else 0), 1),
           "seconds": round(len(x) / SR, 2)}
    says = []
    if out["peak"] < -75:
        says.append("The microphone gave no sound. Is it plugged in and switched on?")
    elif out["voice"] < -42:
        says.append("Very quiet. Go nearer to the microphone, or be louder.")
    if out["clipped_ms"] >= .3 and out["peak"] > -6:
        says.append("Too loud: the top is cut off. Go back a little, or turn the microphone down.")
    if out["peak"] >= -75 and out["floor"] > -62 and out["voice"] - out["floor"] < 30:
        says.append("The room is loud: I hear a hum or a hiss under your voice. A fan, a window?")
    if out["peak"] >= -75 and out["seconds"] < .15:
        says.append("Too short to work with.")
    return dict(out, says=says)


def quiet_room(x):
    """Take the room out from under the voice: a smooth spectral gate, set by the quietest twelfth of the take. A take
    with no quiet moment, or a room under -78 dBFS, comes back as it is."""
    lv = frames_db(x)
    if len(lv) < 12:
        return x
    n, hop = 2048, 512
    _, _, Z = signal.stft(x, SR, nperseg=n, noverlap=n - hop)
    P = np.abs(Z) ** 2
    e = 10 * np.log10(P.sum(axis=0) + 1e-18)
    order = np.argsort(e)
    low = order[:max(4, len(order) // 12)]
    if e[low].mean() > e[order[-max(3, len(order) // 10):]].mean() - 18 or np.sort(lv)[:max(1, len(lv) // 12)].mean() < -78:
        return x
    noise = P[:, low].mean(axis=1, keepdims=True)
    noise = np.maximum(signal.medfilt(noise[:, 0], 9)[:, None], noise)
    S = signal.lfilter([.4], [1, -.6], P, axis=1)                                      # the level of each band, a little smoothed
    gain = np.clip(1 - 3.0 * noise / (S + 1e-18), 0, 1) ** .5
    gain = signal.convolve2d(gain, np.ones((5, 3)) / 15, mode="same", boundary="symm")  # no lone bands: they would tinkle
    _, y = signal.istft(Z * np.maximum(gain, .012), SR, nperseg=n, noverlap=n - hop)
    return np.pad(y, (0, max(0, len(x) - len(y))))[:len(x)]


def hush(x, down=14.0):
    """Turn the breaths down in which no throat sounds. In a slower voice an in-breath is a long hiss, and hiss is not clean."""
    n, hop = 1024, 256
    f, _, Z = signal.stft(x, SR, nperseg=n, noverlap=n - hop)
    P = np.abs(Z[(f > 700) & (f < 9000)]) ** 2 + 1e-14
    P = signal.convolve2d(P, np.ones((1, 9)) / 9, mode="same", boundary="symm")
    flat = np.exp(np.log(P).mean(axis=0)) / P.mean(axis=0)
    low = np.abs(Z[(f > 60) & (f < 700)]) ** 2
    low = low.sum(axis=0) / (P.sum(axis=0) + low.sum(axis=0) + 1e-14)                  # a throat has weight down here
    much = np.clip((flat - .3) / .3, 0, 1) * np.clip((.5 - low) / .3, 0, 1)
    much = np.convolve(much, np.hanning(9) / np.hanning(9).sum(), mode="same")
    g = 10 ** (-down * much / 20)
    y = signal.istft(Z * np.where(f[:, None] > 400, g[None], g[None] ** .5), SR, nperseg=n, noverlap=n - hop)[1]
    return np.pad(y, (0, max(0, len(x) - len(y))))[:len(x)]


def cut_out(x):
    """The part with the voice in it. A short knock in the first or last 0.25 s (the key that starts and stops) goes."""
    lv = frames_db(x, 10)
    if not len(lv) or lv.max() < -70:
        return x
    line = max(lv.max() - 38, np.sort(lv)[:max(1, len(lv) // 12)].mean() + 8)
    on = np.flatnonzero(lv > line)
    if not len(on):
        return x
    parts = np.split(on, np.flatnonzero(np.diff(on) > 12) + 1)
    spans = [(p[0], p[-1] + 1) for p in parts]
    edge = 25

    def knock(s):
        return s[1] - s[0] <= 7 and (s[0] < edge or s[1] > len(lv) - edge)
    kept = [s for s in spans if not knock(s)] or spans
    a, b = max(0, kept[0][0] - 3) * 480, min(len(lv), kept[-1][1] + 12) * 480
    return fade(x[a:b].copy(), .008, .06)


def fade(x, a=.005, b=.03):
    n, m = min(len(x) // 2, int(a * SR)), min(len(x) // 2, int(b * SR))
    if n:
        x[:n] *= np.sin(np.linspace(0, np.pi / 2, n)) ** 2
    if m:
        x[-m:] *= np.cos(np.linspace(0, np.pi / 2, m)) ** 2
    return x


def ready(x):
    """The take as each treatment gets it: no rumble, no room, no silence round it."""
    x = np.asarray(x, dtype=np.float64)
    if not len(x) or np.abs(x).max() < 1e-5:
        return x
    x = np.pad(x, (0, max(0, SR // 20 - len(x))))          # the filters below need more than a few ms
    y = cut_out(hush(quiet_room(rumble_off(x - x.mean()))))
    return y / max(np.abs(y).max(), 1e-9) * .7


# ---- the tools ------------------------------------------------------------------------------------------------

def warp(x, ratio):
    """Play the take at another speed, as a tape does: throat, pitch and time change together. ratio: a number, or one
    per sample (a glide). The voice itself stays whole: nothing is analysed or rebuilt."""
    r = np.broadcast_to(np.asarray(ratio, dtype=np.float64), x.shape)
    if r.max() > 1:
        x = signal.sosfiltfilt(signal.butter(8, TOP / r.max(), fs=SR, output="sos"), x)
    up = signal.resample_poly(x, 4, 1)
    pos = np.concatenate([[0], np.cumsum(1 / r)])                  # where each old sample lands in the new time
    t = np.interp(np.arange(int(pos[-1])), pos, np.arange(len(pos)))
    return np.interp(t * 4, np.arange(len(up)), up)


def tune(x):
    """The pitch of the voice at each sample in Hz; 0 where it has none."""
    import parselmouth
    if len(x) < SR * .07:
        return np.zeros(len(x))
    p = parselmouth.Sound(x, SR).to_pitch_ac(time_step=.01, pitch_floor=45, pitch_ceiling=1400, voicing_threshold=.35)
    f = p.selected_array["frequency"]
    if not (f > 0).any():
        return np.zeros(len(x))
    return np.interp(np.arange(len(x)) / SR, p.xs(), f)


def wander(n, hz, amount, seed=1):
    """A slow random curve round 0, so that no repeat sounds like a machine."""
    k = max(4, int(n / SR * hz) + 3)
    pts = np.random.default_rng(seed).normal(0, amount, k)
    return np.interp(np.linspace(0, k - 1, n), np.arange(k), pts)


def growl(x, div=2, depth=.8, rate=34.0):
    """True modulation, as in a growling throat: each second (div=2) or third wave is weaker, locked to the pitch itself,
    so the new tones lie an octave or more under the voice and nothing turns to noise. Where the take has no pitch it
    growls already by itself: there it is almost left alone, or its breath would buzz like a machine."""
    f = tune(x)
    voiced = (f > 0).astype(float)
    k = int(.05 * SR)
    sure = signal.fftconvolve(voiced, np.hanning(k) / np.hanning(k).sum(), mode="same").clip(0, 1) if len(x) > k else voiced
    f = np.where(voiced > 0, f / div, rate * .5 * 2 ** wander(len(x), 5, .35))
    f = np.where(f > 95, f / 2, f)                                 # over about 95 Hz the ear hears a second tone, not a growl
    ph = 2 * np.pi * np.cumsum(f) / SR + .6 * wander(len(x), 9, 1, 2)
    pulse = (1 + np.cos(ph)) / 2
    d = depth * (.08 + .92 * sure) * (1 + .25 * wander(len(x), 4, 1, 5)).clip(.4, 1.2)
    return x * (1 - d + d * 1.3 * pulse)


def tremble(x, hz=9.0, semis=.5, loud=.35):
    """A shake of pitch and loudness together, never even: it speeds up, slows down and fades like a throat."""
    n = len(x)
    s = np.sin(2 * np.pi * np.cumsum(hz * 2 ** wander(n, 3, .3)) / SR) * (1 + .5 * wander(n, 4, 1, 4)).clip(.1, 1.7)
    y = warp(x, 2 ** (semis * s / 12))
    y = np.interp(np.linspace(0, len(y) - 1, n), np.arange(len(y)), y)
    return y * (1 - loud / 2 + loud / 2 * np.roll(s, 200)).clip(.05, 2)


def chop(x, hz=24.0, depth=.9):
    """Soft uneven wing beats in the call."""
    ph = 2 * np.pi * np.cumsum(hz * 2 ** wander(len(x), 5, .22)) / SR
    d = depth * (1 + .3 * wander(len(x), 6, 1, 6)).clip(.3, 1.1)
    return x * (1 - d + d * 1.5 * ((1 + np.cos(ph)) / 2) ** 1.4)


def ticks(x, every=.085, long=.034, seed=7):
    """Only short pieces of the call are left, each with a soft edge, at uneven times: a creature that ticks and does not talk."""
    rng = np.random.default_rng(seed)
    g, at = np.zeros(len(x)), 0.0
    while at * SR < len(x):
        n = int(SR * long * 2 ** rng.normal(0, .35))
        a = int(at * SR)
        e = np.exp(-np.linspace(0, 4, n)) * np.minimum(1, np.arange(n) / (.0025 * SR)) * np.linspace(1, 0, n)
        g[a:a + n] = np.maximum(g[a:a + n], (e * rng.uniform(.55, 1))[:len(g) - a])
        at += every * 2 ** rng.normal(0, .55)
    return x * g


def utterances(x):
    """The separate cries of a take."""
    lv = frames_db(x, 10)
    on = np.flatnonzero(lv > lv.max() - 30)
    parts = np.split(on, np.flatnonzero(np.diff(on) > 6) + 1)
    return [fade(x[max(0, p[0] - 2) * 480:(p[-1] + 4) * 480].copy(), .006, .03) for p in parts if len(p) >= 2] or [x]


def layers(parts):
    """[(sound, gain in dB, start in s)] -> one sound."""
    n = max(len(p) + int(s * SR) for p, _, s in parts)
    out = np.zeros(n)
    for p, g, s in parts:
        a = int(s * SR)
        out[a:a + len(p)] += p * 10 ** (g / 20)
    return out


def peak_at(x, hz, gain, q=1.2):
    """Lift or lower one region, as a body does."""
    if hz >= SR * .45:
        return x
    a, w = 10 ** (gain / 40), 2 * np.pi * hz / SR
    al = math.sin(w) / (2 * q)
    b = [1 + al * a, -2 * math.cos(w), 1 - al * a]
    d = [1 + al / a, -2 * math.cos(w), 1 - al / a]
    return signal.lfilter(np.array(b) / d[0], np.array(d) / d[0], x)


def dull(x, hz, order=4):
    return signal.sosfiltfilt(signal.butter(order, hz, fs=SR, output="sos"), x)


def body(x, size, gain=5.0):
    """The chest and the head round the throat: three wide regions that move with the size of the animal."""
    k = max(size, .02) ** (-1 / 3)
    for hz, g in ((95 * k, 1.0), (260 * k, .7), (900 * k, .4)):
        x = peak_at(x, max(55, hz), gain * g)
    return x


def ring(x, tones, decay=.12, mix=.5):
    """Let a shell, a plate or a glass ring with the call: a few pure tones that the call itself strikes."""
    t = np.arange(int(decay * 6 * SR)) / SR
    ir = sum(a * np.exp(-t / (decay * d)) * np.sin(2 * np.pi * hz * t) for hz, a, d in tones if hz < TOP)
    wet = signal.fftconvolve(x, ir)
    wet *= np.abs(x).max() / max(np.abs(wet).max(), 1e-9)
    return layers([(x * (1 - mix), 0, 0), (wet * mix, 0, 0)])


def wobble(x, low=350.0, high=1500.0, hz=3.2):
    """A mouth full of water: one wide opening that slides up and down."""
    n, hop = 1024, 256
    f, t, Z = signal.stft(np.pad(x, (0, max(0, n - len(x)))), SR, nperseg=n, noverlap=n - hop)
    c = np.exp(np.log(low) + (np.log(high) - np.log(low)) * (.5 + .5 * np.sin(2 * np.pi * np.cumsum(hz * 2 ** wander(len(t), 200, .5, 12)) * hop / SR)))
    g = .16 + np.exp(-(np.log2((f[:, None] + 30) / c[None]) ** 2) / .5)
    y = signal.istft(Z * g, SR, nperseg=n, noverlap=n - hop)[1]
    return np.pad(y, (0, max(0, len(x) - len(y))))[:len(x)]


def swarm(x, many=7, spread=3.5, seed=3):
    """Many of them: the cries of the one take at other pitches, spread over the time so that two seldom fall together. (Copies
    on top of each other cancel and add by turns, and that sounds like metal.)"""
    rng = np.random.default_rng(seed)
    cries = [c[:int(.7 * SR)] for c in utterances(x)]
    out, at = [], 0.0
    for i in range(many):
        c = warp(cries[int(rng.integers(len(cries)))], 2 ** (rng.uniform(-spread, spread) / 12))
        out.append((fade(c, .006, .04), rng.uniform(-9, 0), at))
        at += max(.11, .75 * len(c) / SR) * rng.uniform(.7, 1.3)
    return layers(out)


def ground(x, r, hz=170):
    """The voice, and under it the same voice from a far bigger throat, only its lowest part: the ground shakes a moment
    longer than the voice lasts. The two lie in separate regions, so they do not fight."""
    hi = signal.sosfiltfilt(signal.butter(3, hz, "highpass", fs=SR, output="sos"), warp(x, r))
    return layers([(hi, 0, 0), (dull(warp(x, r * .62), hz * .9, 4), 3, 0)])


def place(x, where):
    """The land round the animal, thin. "far": one soft answer from a far wall. "deep": a big closed space. "near": the
    ground under it. Made of single echoes that get duller, not of a hiss."""
    spec = {"near": (.16, 26, .05, 5200, 7), "open": (.5, 40, .045, 2600, 5), "deep": (1.1, 90, .07, 2200, 9)}[where]
    length, many, wet, cut, seed = spec
    rng = np.random.default_rng(seed)
    n = int(length * SR)
    ir = np.zeros(n)
    at = (np.sort(rng.random(many)) ** 1.4 * (n - 1)).astype(int)
    ir[at] = rng.choice([-1, 1], many) * np.exp(-3.2 * at / n)
    y = signal.fftconvolve(x, dull(np.pad(ir, (0, 2000)), cut, 2))
    y *= np.sqrt((x ** 2).mean()) / max(np.sqrt((y[:len(x)] ** 2).mean()), 1e-9)
    return layers([(x, 0, 0), (y, 20 * math.log10(wet * 3), .012)])


# ITU-R BS.1770 at 48 kHz: the two filters before the level is read
K1 = ([1.53512485958697, -2.69169618940638, 1.19839281085285], [1, -1.69065929318241, .73248077421585])
K2 = ([1, -2, 1], [1, -1.99004745483398, .99007225036621])


def loudness(x):
    """The loudest 0.4 s, in LUFS (mono)."""
    y = signal.lfilter(*K2, signal.lfilter(*K1, x)) ** 2
    n = int(.4 * SR)
    m = signal.oaconvolve(y, np.ones(n) / n, mode="valid").max() if len(y) >= n else y.sum() / n
    return -.691 + 10 * math.log10(max(m, 1e-12))


def finish(x, level=-17.0, longest=9.0):
    """One loudness for all, never over -1 dBFS, no click at either end. A peak that is too high lowers the whole sound:
    nothing is limited or clipped."""
    x = signal.sosfiltfilt(signal.butter(2, 32, "highpass", fs=SR, output="sos"), x) if len(x) > 200 else x
    lv = frames_db(x)
    on = np.flatnonzero(lv > lv.max() - 52)
    x = x[on[0] * 960:(on[-1] + 2) * 960] if len(on) else x
    x = fade(x[:int(longest * SR)].copy(), .004, .05 if len(x) <= longest * SR else 1.0)
    if len(x) and np.abs(x).max() > 1e-6:
        x = x * 10 ** ((level - loudness(x)) / 20)
        x = x * min(1, 10 ** (-1 / 20) / np.abs(x).max())
    return x


# ---- the treatments -------------------------------------------------------------------------------------------

def ratio(size):
    """How far a throat of this body lies from the throat of a man: 1 for his own size, .45 for a beast of 14 men."""
    return float(np.clip(size ** -.3, .4, 2.4))


def big_throat(x, s, r):
    return place(body(warp(x, r), s), "open")


def deep_growl(x, s, r):
    return place(body(growl(warp(x, r * .92), 2, .82), s), "open")


def ground_shake(x, s, r):
    return place(body(ground(x, r), s, 3), "open")


def through_sand(x, s, r):
    return place(dull(body(warp(x, r * .85), s, 6), 520, 2), "near")


def shut_mouth(x, s, r):
    return place(dull(body(warp(x, r ** .9), s, 8), 1300 * r ** .5, 2), "near")


def small_throat(x, s, r):
    return place(warp(x, r), "near")


def nervous(x, s, r):
    return place(tremble(warp(x, r), 9, .8, .5), "near")


def answer(x, s, r):
    a = warp(x, r)
    c = utterances(x)
    b = warp(max(c, key=len), r * 1.22)
    return place(layers([(a, 0, 0), (b, -7, len(a) / SR * .97)]), "open")


def thin_nose(x, s, r):
    return place(peak_at(peak_at(warp(x, r * 1.2), 300, -7, .8), 1500 * r ** .5, 7, 1.6), "near")


def bird_throat(x, s, r):
    n = np.linspace(0, 1, len(x))
    return place(warp(x, r * 1.04 * 2 ** (-.12 * n)), "near")


def big_bird(x, s, r):
    return place(warp(x, r * .78), "open")


def crow(x, s, r):
    return place(peak_at(growl(warp(x, r * .9), 2, .3), 1500, 4), "near")


def flutter(x, s, r):
    return place(chop(peak_at(warp(x, r * 1.15), 3000, -5, .8), 23, .9), "near")


def many_small(x, s, r):
    return place(swarm(warp(x, r)), "near")


def tick_tock(x, s, r):
    return place(ticks(warp(x, r), .085 / r ** .5, .034 / r ** .3), "near")


def shell(x, s, r):
    k = 330 * r
    return place(ring(ticks(warp(x, r * .8), .1 / r ** .5, .045 / r ** .3), ((k, 1, 1), (k * 2.13, .5, .6), (k * 3.87, .25, .4)), .018, .45), "near")


def wet_mouth(x, s, r):
    return place(wobble(warp(x, r * .85), 300 * r, 1500 * r), "near")


def under_water(x, s, r):
    return dull(tremble(warp(x, r * .85), 3.5, 1.0, .25), 1100 * max(1, r), 3)


def turned(x, s, r):
    c = [fade(p[::-1].copy(), .03, .012) for p in utterances(warp(x, r))]
    at, out = 0.0, []
    for p in c:
        out.append((p, 0, at))
        at += len(p) / SR + .09
    return place(layers(out), "near")


def balloon(x, s, r):
    k = 190 * r
    return place(ring(tremble(warp(x, r * .8), 4.2, .9, .25), ((k, 1, 1), (k * 1.9, .6, .8), (k * 3.1, .3, .6)), .03, .4), "near")


def slow_hum(x, s, r):
    return place(warp(x, r * .5 * 2 ** (wander(len(x), 1.2, .8, 8) / 12)), "deep")


def throat_sac(x, s, r):
    k = 150 * r
    return place(ring(growl(warp(x, r * .9), 2, .6), ((k, 1, 1), (k * 2.1, .4, .6)), .05, .4), "near")


def glass(x, s, r):
    k = 900 * r
    return place(ring(warp(x, r * 1.2), ((k, 1, 1), (k * 1.5, .7, .9), (k * 2.76, .5, .7), (k * 5.4, .2, .4)), .3, .8), "near")


def glass_ticks(x, s, r):
    k, y = 1250 * r, warp(x, r * 1.2)
    a = ring(ticks(y, .13, .02), ((k, 1, 1), (k * 1.62, .6, .7), (k * 2.9, .4, .5)), .16, .8)
    return place(layers([(a, 0, 0), (y, -8, 0)]), "near")


def high_glass(x, s, r):
    k = 1700 * r
    return place(ring(warp(x, r * 1.9), ((k, 1, 1), (k * 1.34, .8, .8), (k * 2.1, .5, .6)), .22, .75), "deep")


def far_glass(x, s, r):
    k = 520 * r
    return place(ring(warp(x, r * .8), ((k, 1, 1), (k * 2.7, .6, .8), (k * 5.2, .3, .5)), .4, .8), "deep")


def there_and_back(x, s, r):
    a = warp(x, r * .9)
    b = warp(x, r * .8)
    return place(layers([(fade(a[::-1][:int(len(a) * .7)].copy(), .06, .03) * .8, 0, 0), (growl(b, 2, .6), 0, len(a) / SR * .66)]), "near")


T = {
    "big_throat": ("Big throat", "Your voice from a much longer throat, slower and deeper."),
    "deep_growl": ("Deep growl", "The big throat, with a true growl in every second wave."),
    "ground_shake": ("Shaking ground", "The big throat, and under it a far bigger one that shakes the ground."),
    "through_sand": ("Through the sand", "Only the low part comes up through the ground."),
    "shut_mouth": ("Shut mouth", "The sound stays in the chest, behind a closed mouth."),
    "small_throat": ("Small throat", "Your voice from a throat of the animal's size."),
    "nervous": ("Nervous", "The small throat with an uneven shake."),
    "answer": ("An answer", "A second, smaller one answers from farther off."),
    "thin_nose": ("Thin nose", "Higher, and all in the nose."),
    "bird_throat": ("Bird throat", "Your cry, small and high, falling a little."),
    "big_bird": ("Bigger bird", "The same cry from a heavier bird, a little farther off."),
    "crow": ("Crow", "A darker bird with a rough edge."),
    "flutter": ("Wings", "Soft uneven wing beats in the call."),
    "many_small": ("Many of them", "A whole swarm, all from your one take."),
    "tick_tock": ("Ticks", "Only short uneven ticks of your voice are left."),
    "shell": ("Hard shell", "Uneven knocks of your voice on a hard shell."),
    "wet_mouth": ("Wet mouth", "A mouth full of water that opens and shuts."),
    "under_water": ("Under water", "Soft and dull, with a slow sway."),
    "turned": ("Turned round", "Each cry of your take played backwards."),
    "balloon": ("Balloon", "A round hollow body with a slow shake."),
    "slow_hum": ("Slow hum", "Much slower, a hum that hangs in the air."),
    "throat_sac": ("Throat bag", "The croak fills a bag of skin."),
    "glass": ("Glass", "Your voice strikes a glass body."),
    "glass_ticks": ("Glass ticks", "Small ticks on glass, with a thin voice behind them."),
    "high_glass": ("High glass", "Small, thin glass that rings high."),
    "far_glass": ("Deep glass", "A big glass bell with your voice in it."),
    "there_and_back": ("There and back", "First backwards, then forwards with a growl."),
}
KINDS = {
    "giant": ("ground_shake", "big_throat", "shut_mouth", "deep_growl"),
    "swimmer": ("through_sand", "shut_mouth", "ground_shake", "big_throat"),
    "worm": ("ground_shake", "shut_mouth", "big_throat", "deep_growl"),
    "grazer": ("deep_growl", "big_throat", "ground_shake", "shut_mouth"),
    "hunter": ("shut_mouth", "big_throat", "deep_growl", "ground_shake"),
    "stalker": ("deep_growl", "big_throat", "shut_mouth", "tick_tock"),
    "nibbler": ("nervous", "small_throat", "answer", "thin_nose"),
    "rodent": ("small_throat", "thin_nose", "nervous", "answer"),
    "bird": ("bird_throat", "big_bird", "answer", "crow"),
    "moth": ("flutter", "tick_tock", "small_throat", "many_small"),
    "bug": ("tick_tock", "shell", "shut_mouth", "deep_growl"),
    "tick": ("tick_tock", "shell", "small_throat", "many_small"),
    "blob": ("wet_mouth", "small_throat", "under_water", "turned"),
    "floater": ("slow_hum", "balloon", "under_water", "small_throat"),
    "eel": ("under_water", "small_throat", "wet_mouth", "many_small"),
    "frog": ("throat_sac", "deep_growl", "big_throat", "answer"),
    "crystal": ("glass", "glass_ticks", "high_glass", "far_glass"),
    "horror": ("wet_mouth", "deep_growl", "there_and_back", "shut_mouth"),
}
# these kinds speak deeper or higher than their size alone says
LOWER = {"bug": .72, "frog": .72, "horror": .82, "stalker": .95, "eel": .9, "bird": 1.5}


def change(x, kind, size, throat_size=1.0, only=None, is_ready=False):
    """The four treatments of an animal of this kind and size. throat_size: his slider, 1 = as planned, 1.3 = a bigger throat.
    A take longer than 20 s: only its first 20 s are used (finish() ends each sound after 9 s)."""
    x = x if is_ready else ready(x)
    x = fade(np.pad(x[:20 * SR], (0, max(0, SR // 20 - len(x)))), 0, .05)
    r = ratio(size) * LOWER.get(kind, 1) / throat_size
    out = []
    for key in KINDS[kind]:
        if only and key != only:
            continue
        title, words = T[key]
        out.append({"key": key, "title": title, "words": words, "sound": finish(globals()[key](x, size, r))})
    return out
