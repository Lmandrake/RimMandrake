#!/usr/bin/env python3
"""selftest_sound_noise.py: the clean-sound rule and the user's verdicts, one test per promise of
design/specs/2026-12-31-clean-sound/boundary.md and the user's ear.

Each test makes its own sounds with numpy (seeded) and drives the roster's CLI on a throwaway repo. No network, no game.
Needs ffmpeg, as noise.py does.
"""
import contextlib
import io
import sys
import tempfile
import wave
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import noise  # noqa: E402
import roster  # noqa: E402
from selftest_sound_roster import Fx, cli  # noqa: E402

R = noise.RATE


def wav(path, x):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    x = 0.5 * x / np.abs(x).max()
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(R)
        w.writeframes(np.round(x * 32767).astype("<i2").tobytes())
    return path


def white(seconds, seed=1):
    return np.random.default_rng(seed).standard_normal(int(seconds * R))


def rumble(seconds, seed=2):
    """Filtered noise with a slow swell: what the refused biome beds and furnace-beast voices are made of."""
    spec = np.fft.rfft(white(seconds, seed))
    f = np.fft.rfftfreq(int(seconds * R), 1 / R)
    spec[(f < 60) | (f > 900)] = 0
    t = np.arange(int(seconds * R)) / R
    return np.fft.irfft(spec, int(seconds * R)) * (0.7 + 0.3 * np.sin(2 * np.pi * 0.2 * t))


def cry(seconds):
    """A voice: harmonics on a pitch that glides and trembles."""
    t = np.arange(int(seconds * R)) / R
    f0 = 400 + 250 * np.sin(2 * np.pi * 0.7 * t) + 20 * np.sin(2 * np.pi * 6 * t)
    ph = 2 * np.pi * np.cumsum(f0) / R
    return sum(np.sin(k * ph) / k for k in range(1, 8)) * np.hanning(len(t))


def rattle(seconds, seed=3):
    """Short dry bursts with gaps: noise in each burst, never steady."""
    x = white(seconds, seed)
    t = np.arange(len(x)) / R
    return x * ((t % 0.11) < 0.02) * np.exp(-((t % 0.11) * 90))


def surf(seconds, seed=4):
    """Noise that lives: every third of a second a new wash, each loud then gone, each in another band."""
    rng, out = np.random.default_rng(seed), []
    k = int(0.33 * R)
    f = np.fft.rfftfreq(k, 1 / R)
    for i in range(int(seconds / 0.33)):
        spec = np.fft.rfft(rng.standard_normal(k))
        lo = (200, 1500, 500, 3000, 900)[i % 5]
        spec[(f < lo) | (f > lo * 2.5)] = 0
        out.append(np.fft.irfft(spec, k) * np.exp(-np.arange(k) / (0.08 * R)) * (1.0, 0.3, 0.7)[i % 3])
    return np.concatenate(out)


def t_noise_measure_tells_a_bed_from_a_voice(tmp=None):
    for name, x in (("white", white(3)), ("rumble", rumble(5))):
        m = noise.measure_samples(x)
        assert noise.over(m), (name, m)
    # must stay green: a voice, a rattle of dry bursts, a pure tone, and half a second of noise (a snort, a hit)
    for name, x in (("cry", cry(3)), ("rattle", rattle(3)), ("surf", surf(4)), ("tone", np.sin(2 * np.pi * 220 * np.arange(3 * R) / R)),
                    ("snort", white(0.5))):
        m = noise.measure_samples(x)
        assert not noise.over(m), (name, m)
    # a cry over a constant bed of noise as loud as the cry is over; the same cry over a bed 30 dB down is not
    c, w = cry(3), white(3)
    c, w = c / np.sqrt((c ** 2).mean()), w / np.sqrt((w ** 2).mean())
    assert noise.over(noise.measure_samples(c * 0.3 + w)), noise.measure_samples(c * 0.3 + w)
    assert not noise.over(noise.measure_samples(c + w * 0.03)), noise.measure_samples(c + w * 0.03)
    for none in (np.zeros(R), np.zeros(0)):
        try:
            noise.measure_samples(none)
            raise AssertionError("silence gave a measurement")
        except noise.NotRead:
            pass
    with tempfile.TemporaryDirectory() as d:
        d = Path(d)
        bad = d / "bad.wav"
        bad.write_bytes(b"not audio")
        missing = d / "missing.wav"
        voice_wav = wav(d / "voice.wav", cry(3))
        bed_wav = wav(d / "bed.wav", rumble(5))
        for p in (bad, missing):
            try:
                noise.measure(p)
                raise AssertionError(f"unreadable file gave a measurement: {p}")
            except noise.NotRead:
                pass
        for args, want_rc, want_text in (
            ([str(bad)], 3, "NOT READ"),
            ([str(missing)], 3, "NOT READ"),
            ([str(voice_wav)], 0, " ok "),
            ([str(bed_wav)], 1, " OVER "),
            ([str(bed_wav), str(bad)], 3, "NOT READ"),
        ):
            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                rc = noise.main(args)
            assert rc == want_rc and want_text in buf.getvalue(), (args, rc, buf.getvalue())


def t_door_refuses_plain_noise():
    fx = Fx()
    try:
        bed, voice = wav(fx.files / "bed.wav", rumble(5)), wav(fx.files / "voice.wav", cry(3))
        assert cli("need", "add", "RT_Beast", "--mod", "src/RimTest/ModB")[0] == 0
        rc, out = cli("add", "RT_Beast", bed, "--origin", "generated")
        assert rc == 2 and out[0].startswith("REFUSED NOISE") and "need set RT_Beast noise=" in out[0], out
        assert fx.need("RT_Beast")["cands"] == [], "a refused file became a candidate"
        rc, out = cli("lock", "RT_Beast", bed, "--origin", "generated", "--why", "an agent's pick")
        assert rc == 2 and "NOISE" in out[0] and fx.need("RT_Beast")["lock"] == [], out
        # must stay green: a voice goes in, and so does the bed for a need that says which real noise it is
        assert cli("add", "RT_Beast", voice, "--origin", "generated")[0] == 0
        assert cli("need", "add", "RT_Wind", "--mod", "src/RimTest/ModB", "--kind", "loop")[0] == 0
        rc, out = cli("need", "set", "RT_Wind", "noise=hum")
        assert rc == 2 and "BAD NOISE" in out[0], out
        assert cli("need", "set", "RT_Wind", "noise=wind")[0] == 0 and fx.need("RT_Wind")["noise"] == "wind"
        rc, out = cli("lock", "RT_Wind", bed, "--origin", "generated", "--why", "wind is noise")
        assert rc == 0 and fx.need("RT_Wind")["lock"] == [fx.sha(bed)], out
        assert "noise" not in fx.need("RT_Beast"), "an unset field was written into another need"
    finally:
        fx.done()


def t_door_leaves_his_own_lock():
    fx = Fx()
    try:
        bed = wav(fx.files / "bed.wav", rumble(5))
        assert cli("need", "add", "RT_Ship", "--mod", "src/RimTest/ModB")[0] == 0
        rc, out = cli("lock", "RT_Ship", bed, "--origin", "generated", "--owner-said", "I like this one")
        assert rc == 0 and out[0].startswith("NOISE") and "the user's own word" in out[0], out
        assert fx.need("RT_Ship")["lock"] == [fx.sha(bed)]
    finally:
        fx.done()


def t_verdict_refused_never_locks():
    fx = Fx()
    try:
        a, b = wav(fx.files / "a.wav", cry(2)), wav(fx.files / "b.wav", cry(3))
        assert cli("need", "add", "RT_Call", "--mod", "src/RimTest/ModB")[0] == 0
        assert cli("lock", "RT_Call", a, "--origin", "generated", "--why", "default")[0] == 0
        assert cli("add", "RT_Call", b, "--origin", "generated")[0] == 0
        rc, out = cli("verdict", "refused", fx.sha(a)[:8], "--at", "2026-12-31", "--where", "sound trial T1",
                      "--owner-said", "clearly a synthesizer")
        assert rc == 0 and out[0].startswith("OFF THE LOCK") and "RT_Call" in out[0], out
        n = fx.need("RT_Call")
        assert n["lock"] == [] and n["lock_by"] == {} and fx.sha(a) in n["cands"], n
        rec = [s for s in map(__import__("json").loads, (fx.db / "samples.jsonl").read_text().splitlines())
               if s["id"] == fx.sha(a)][0]
        assert rec["heard"] == {"verdict": "refused", "at": "2026-12-31", "where": "sound trial T1",
                                "owner_said": "clearly a synthesizer"}, rec
        rc, out = cli("lock", "RT_Call", fx.sha(a)[:8], "--why", "a program's default")
        assert rc == 2 and "REFUSED BY THE USER" in out[0] and "2026-12-31" in out[0], out
        assert any("[refused 2026-12-31]" in ln for ln in cli("show", "RT_Call")[1])
        # a later "passed" never lifts a refusal
        assert cli("verdict", "passed-trial", fx.sha(a)[:8])[0] == 0
        assert cli("lock", "RT_Call", fx.sha(a)[:8], "--why", "again")[0] == 2
        # must stay green: the sample that he did not refuse still locks
        assert cli("lock", "RT_Call", fx.sha(b)[:8], "--why", "default")[0] == 0
        assert cli("verdict", "liked", fx.sha(b)[:8])[0] == 2
    finally:
        fx.done()


def t_verdict_takes_the_conductors_route():
    fx = Fx()
    try:
        a = wav(fx.files / "a.wav", cry(2))
        assert cli("need", "add", "RT_Call", "--mod", "src/RimTest/ModB")[0] == 0
        assert cli("add", "RT_Call", a, "--origin", "generated")[0] == 0
        assert cli("verdict", "refused", fx.sha(a)[:8], "--at", "2026-12-31", "--per-ruling", "A_RULING", "--why", "he said so")[0] == 0
        rec = [s for s in map(__import__("json").loads, (fx.db / "samples.jsonl").read_text().splitlines())
               if s["id"] == fx.sha(a)][0]
        assert rec["heard"] == {"verdict": "refused", "at": "2026-12-31", "per_ruling": "A_RULING", "why": "he said so"}, rec
    finally:
        fx.done()


def t_verdict_passed_is_no_approval():
    fx = Fx()
    try:
        a = wav(fx.files / "a.wav", cry(2))
        assert cli("need", "add", "RT_Call", "--mod", "src/RimTest/ModB")[0] == 0
        assert cli("add", "RT_Call", a, "--origin", "generated")[0] == 0
        before = cli("ls")[1]
        rc, out = cli("verdict", "passed-trial", fx.sha(a)[:8], "--at", "2026-12-31", "--where", "sound trial T1")
        assert rc == 0 and "0 lock(s) changed" in out[-1], out
        n = fx.need("RT_Call")
        assert n["lock"] == [] and n["lock_by"] == {}, "a clip that passed a trial was locked"
        assert cli("ls")[1] == before, "a verdict changed a status"
        assert any("[passed-trial 2026-12-31]" in ln for ln in cli("show", "RT_Call")[1])
    finally:
        fx.done()


def t_noise_census_lists_the_breakers():
    fx = Fx()
    try:
        bed, voice = wav(fx.files / "bed.wav", rumble(5)), wav(fx.files / "voice.wav", cry(3))
        for nid in ("RT_Ship", "RT_Wind", "RT_Call"):
            assert cli("need", "add", nid, "--mod", "src/RimTest/ModB")[0] == 0
        assert cli("lock", "RT_Ship", bed, "--origin", "generated", "--owner-said", "x")[0] == 0
        assert cli("need", "set", "RT_Wind", "noise=wind")[0] == 0
        assert cli("lock", "RT_Wind", bed, "--why", "x")[0] == 0
        assert cli("lock", "RT_Call", voice, "--origin", "generated", "--why", "x")[0] == 0
        rc, out = cli("noise")
        assert rc == 1 and len(out) == 2 and out[0].startswith("NOISE RT_Ship ") and "ModB" in out[0], out
        assert "1 clip(s)" in out[1] and "3 measured" in out[1] and "1 over the limit in a need that names" in out[1] \
            and "0 NOT READ" in out[1], out
        # a clip with no bytes here is NOT READ, never clean
        (fx.tmp / "store" / fx.sha(bed)[:2] / (fx.sha(bed) + ".wav")).unlink()
        (fx.tmp / "store" / "noise.json").unlink()
        rc, out = cli("noise")
        assert rc == 0 and "0 clip(s)" in out[-1] and "1 measured" in out[-1] and "2 NOT READ" in out[-1], out
    finally:
        fx.done()


def main():
    tests = [t_noise_measure_tells_a_bed_from_a_voice, t_door_refuses_plain_noise, t_door_leaves_his_own_lock,
             t_verdict_refused_never_locks, t_verdict_takes_the_conductors_route,
             t_verdict_passed_is_no_approval, t_noise_census_lists_the_breakers]
    fails = 0
    for t in tests:
        try:
            t()
            print(f"PASS {t.__name__}")
        except Exception as e:   # noqa: BLE001 - every failure is printed and counted
            fails += 1
            print(f"FAIL {t.__name__}: {type(e).__name__}: {e}")
    print(f"{len(tests) - fails}/{len(tests)} passed")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
