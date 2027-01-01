#!/usr/bin/env python3
"""selftest_sound_voices.py: the clips of the sources of a biome's sound (voices.py), and the VOICES files that stand in design/.
Each test works in a temp folder with sounds that it makes itself, in a sound roster of its own."""
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import score  # noqa: E402
import voices  # noqa: E402

R = score.RATE
REPO = HERE.parents[3]


def tone(seconds, hz, loud=0.4):
    return loud * np.sin(2 * np.pi * hz * np.arange(int(seconds * R)) / R)


def table(tmp, **voice):
    score.write_wav(tmp / "src.wav", np.concatenate([tone(1, 300), tone(1, 900), tone(2, 300)]))
    v = {"mod": "src/T/M", "owner": "beast", "kind": "oneshot", "desc": "d", "params": {"volumeRange": "40"},
         "cuts": [{"source": "s", "at": [0.2, 0.9]}], **voice}
    return {"sources": {"s": {"file": str(tmp / "src.wav"), "url": "u", "rights": "r"}}, "voices": {"RM_T_Call": v}}


def peak_hz(x):
    f = np.abs(np.fft.rfft(x * np.hanning(len(x))))
    return np.argmax(f) * R / len(x)


def t_faults_name_what_is_missing(tmp):
    good = table(tmp)
    assert voices.faults(good) == []
    for change, word in (((lambda t: t["sources"]["s"].pop("rights")), "rights"), ((lambda t: t["voices"]["RM_T_Call"].pop("owner")), "owner"),
                         ((lambda t: t["voices"]["RM_T_Call"]["cuts"][0].update(source="x")), "`x`"),
                         ((lambda t: t["voices"]["RM_T_Call"].update(kind="loop")), "crossfade"),
                         ((lambda t: t["sources"].update(z=dict(t["sources"]["s"]))), "no voice uses")):
        t = json.loads(json.dumps(good))
        change(t)
        assert any(word in f for f in voices.faults(t)), word


def t_a_cut_is_the_named_seconds_at_the_named_loudness(tmp):
    whole = score.decode(table(tmp)["sources"]["s"]["file"])
    x = voices.cut({"source": "s", "at": [1.1, 1.8]}, whole)
    assert abs(len(x) / R - 0.7) < 0.01 and abs(peak_hz(x) - 900) < 10 and abs(voices.level_db(x) + 18) < 0.3
    slow = voices.cut({"source": "s", "at": [1.1, 1.8], "speed": 0.5}, whole)
    assert abs(len(slow) / R - 1.4) < 0.01 and abs(peak_hz(slow) - 450) < 10
    run = voices.cut({"source": "s", "at": [1.1, 1.3], "again": [0.5]}, whole)
    assert abs(len(run) / R - 0.7) < 0.01 and np.abs(run[int(0.25 * R):int(0.45 * R)]).max() < 1e-6 < np.abs(run[int(0.55 * R):]).max()


def t_a_loop_closes_with_no_step(tmp):
    x = tone(4, 100.0625)                # a quarter of a wave is left over: the raw end does not meet the raw start
    x = x + np.linspace(0, 0.3, len(x))
    raw, closed = x[: 3 * R], voices.close_loop(x, 1.0)
    step = lambda y: abs(y[0] - y[-1]) / np.abs(np.diff(y)).max()       # noqa: E731
    assert len(closed) == 3 * R and step(raw) > 10 and step(closed) < 1.5, (step(raw), step(closed))


def t_a_lower_rate_keeps_the_tone(tmp):
    voices.write(tmp / "a.wav", tone(1, 900), 24000)
    x = score.decode(tmp / "a.wav")
    assert abs(len(x) / R - 1) < 0.01 and abs(peak_hz(x) - 900) < 5


def t_put_replaces_its_own_clip_and_never_the_users(tmp):
    env = {"SOUND_REPO": str(tmp / "repo"), "SOUND_DB": str(tmp / "db"), "SOUNDSTORE": str(tmp / "store")}
    (tmp / "repo/src/T/M").mkdir(parents=True)
    (tmp / "store").mkdir()
    old = {k: os.environ.get(k) for k in env}
    os.environ.update(env)
    try:
        import roster
        t, clips = table(tmp), tmp / "clips"
        lock = lambda: roster.Roster().needs["RM_T_Call"]["lock"]       # noqa: E731
        assert voices.make(t, clips) == 0 and voices.put(t, clips) == 0
        first = lock()
        n = roster.Roster().needs["RM_T_Call"]
        assert len(first) == 1 and n["params"]["volumeRange"] == "40"
        assert roster.Roster().samples[first[0]]["rights"] == "r"
        t["voices"]["RM_T_Call"]["cuts"][0]["at"] = [1.2, 1.9]
        assert voices.make(t, clips) == 0 and voices.put(t, clips) == 0
        assert lock() != first and first[0] not in roster.Roster().needs["RM_T_Call"]["cands"]
        score.write_wav(tmp / "his.wav", tone(0.5, 500))
        code, said = voices.sound("lock", "RM_T_Call", tmp / "his.wav", "--origin", "owned", "--owner-said", "that one")
        assert code == 0, said
        his = lock()
        assert voices.put(t, clips) == 0 and lock() == his
    finally:
        for k, v in old.items():
            os.environ.pop(k) if v is None else os.environ.update({k: v})


def t_the_voices_files_of_this_repo_have_no_fault(tmp):
    found = sorted((REPO / "design/specs").glob("*/voices.json"))
    assert found
    for f in found:
        assert voices.faults(json.loads(f.read_text(encoding="utf-8"))) == [], f


def main():
    bad = 0
    for name, fn in sorted(globals().items()):
        if name.startswith("t_"):
            with tempfile.TemporaryDirectory() as d:
                try:
                    fn(Path(d))
                    print(f"ok   {name}")
                except Exception as e:      # noqa: BLE001  (a test reports every fault)
                    bad += 1
                    print(f"FAIL {name}: {type(e).__name__}: {e}")
    print(f"{'FAILED' if bad else 'PASSED'}: {bad} failed")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
