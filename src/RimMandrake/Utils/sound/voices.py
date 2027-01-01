#!/usr/bin/env python3
"""voices.py: cuts the dry clips of a biome's sources out of recordings, and puts them into the sound roster.

A source of a biome's sound (a beast, a wind, a liquid, an unseen thing) needs a dry, clean clip: the game adds the distance
itself (design/specs/2026-12-31-sources-and-acoustics/boundary.md). A VOICES file says for each SoundDef which seconds of which
recording it is, so that a clip can be made again, and who owns the sound. The clips are stand-ins: one act in the roster
(`./sound lock <ID> <file> --publish`) replaces one, and `put` never takes such a new lock back.
Checks: selftest_sound_voices.py.

    voices.py check VOICES.json                      faults of the file
    voices.py make VOICES.json OUT_DIR [ID...]       cut the clips; one line each with length, loudness and share of noise
    voices.py put VOICES.json CLIP_DIR [ID...]       write the needs, the clips, their sources and the locks into the roster
    voices.py owners VOICES.json                     the table of owners, as Markdown

VOICES file: {"sources": {name: {"file", "url", "rights"}}, "voices": {ID: {"mod", "owner", "family", "kind": "oneshot"|"loop", "desc",
"home": "roster"|"hand" (default roster), "noise": which real noise, "params": {field: value}, "score": the part of the liked score
that it stands for, "cuts": [...]}}}.
A cut: {"source", "at": [start, end] in seconds, "speed" (1 as recorded; 0.5 an octave down and twice as long), "highpass", "lowpass": Hz,
"clean": 0..1 (how far the recording's own background is turned down; default 0), "fade": seconds or [in, out], "level": dB of the
loudest 0.4 s (default -18), "again": [seconds...] (the cut sounds again at these moments, each a little softer: a rattle, a run
of clicks), "loop": seconds of the crossfade that closes a loop, "wide": true (keep both sides), "rate": Hz}.
Exit 0 done; 1 a fault; 2 a bad call; 3 a source could not be read.
"""
import argparse
import json
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.append(str(HERE))
import score  # noqa: E402  (decode, clean, respeed: one place for the shaping of a recording)

RATE = score.RATE
PEAK = 10 ** (-1 / 20)
STANDIN = "a stand-in cut by voices.py"        # `put` changes a lock only when it is its own
# budget: danger=a hung ./sound (git index lock) holds the run for good; longest=4 s for one act (2026-12-31)
CALL_S = 900


def faults(table):
    out, used = [], set()
    for name, s in table.get("sources", {}).items():
        if not s.get("rights") or not s.get("url") or not s.get("file"):
            out.append(f"source `{name}` does not say its file, its rights and where it came from (`file`, `rights`, `url`)")
    if not table.get("voices"):
        out.append("the file has no `voices`")
    for vid, v in table.get("voices", {}).items():
        for key in ("mod", "owner", "desc", "cuts", "kind"):
            if not v.get(key):
                out.append(f"`{vid}` has no `{key}`")
        if v.get("kind") not in ("oneshot", "loop"):
            out.append(f"`{vid}` has the kind `{v.get('kind')}` (oneshot or loop)")
        for c in v.get("cuts", []):
            used.add(c.get("source"))
            if c.get("source") not in table.get("sources", {}):
                out.append(f"`{vid}` names the source `{c.get('source')}`, which the file does not hold")
            if len(c.get("at", [])) != 2 or c["at"][0] >= c["at"][1]:
                out.append(f"`{vid}` has a cut with no start and end (`at`)")
            if (v.get("kind") == "loop") != bool(c.get("loop")):
                out.append(f"`{vid}`: a loop, and only a loop, names its crossfade (`loop`)")
    out += [f"no voice uses the source `{s}`" for s in sorted(set(table.get("sources", {})) - used)]
    return out


def level_db(x):
    """The loudest 0.4 s, in dBFS. A shorter sound is read as if silence followed it, as an ear does."""
    import numpy as np
    m = (x.reshape(len(x), -1) ** 2).mean(1)
    n = int(0.4 * RATE)
    total = np.concatenate([[0], np.cumsum(np.pad(m, (0, max(0, n - len(m)))))])
    return 10 * np.log10((total[n:] - total[:-n]).max() / n + 1e-12)


def close_loop(x, seconds):
    """The end flows into the start: the last seconds are laid over the first ones, at equal power. No step where it repeats."""
    import numpy as np
    k = min(int(seconds * RATE), len(x) // 3)
    up = np.sin(np.linspace(0, np.pi / 2, k)).reshape([-1] + [1] * (x.ndim - 1))
    head = x[:k] * up + x[-k:] * up[::-1]
    return np.concatenate([head, x[k:-k]])


def cut(c, whole):
    """One cut -> samples at RATE. `whole`: the samples of its source."""
    import numpy as np
    a, b = int(c["at"][0] * RATE), int(c["at"][1] * RATE)
    if a >= len(whole):
        raise score.NotRead(f"the cut {c['at']} of `{c['source']}` starts after the recording ends ({len(whole) / RATE:.1f} s)")
    sides = whole.reshape(len(whole), -1).T
    out = [score.clean(s[a:b], s[max(0, a - 5 * RATE):b + 5 * RATE], c.get("clean", 0), c.get("highpass", 0), c.get("lowpass", 0))
           for s in sides]
    x = out[0] if len(out) == 1 else np.stack(out, axis=1)
    x = score.respeed(x, c.get("speed", 1.0))
    if c.get("loop"):
        x = close_loop(x, c["loop"])
    else:
        x = x.copy()
        f = c.get("fade", [0.01, 0.08])
        fin, fout = f if isinstance(f, list) else (f, f)
        for k, end in ((int(fin * RATE), 0), (int(fout * RATE), 1)):
            k = min(k, len(x) // 2)
            if k:
                ramp = (np.sin(np.linspace(0, np.pi / 2, k)) ** 2).reshape([-1] + [1] * (x.ndim - 1))
                if end:
                    x[-k:] = x[-k:] * ramp[::-1]
                else:
                    x[:k] = x[:k] * ramp
    if c.get("again"):
        run = np.zeros((int(max(c["again"]) * RATE) + len(x),) + x.shape[1:])
        for i, t in enumerate([0, *c["again"]]):
            run[int(t * RATE):int(t * RATE) + len(x)] += x * 0.88 ** i
        x = run
    x = x * 10 ** ((c.get("level", -18) - level_db(x)) / 20)
    return x * min(1.0, PEAK / (np.abs(x).max() + 1e-12))


def write(path, x, rate=RATE):
    import wave
    import numpy as np
    if rate != RATE:
        n = round(len(x) * rate / RATE)         # a lower rate, by its spectrum: nothing above the new limit folds back
        x = np.fft.irfft(np.fft.rfft(x, axis=0)[:n // 2 + 1], n, axis=0) * n / len(x)
    x = x.reshape(len(x), -1)
    with wave.open(str(path), "wb") as w:
        w.setnchannels(x.shape[1])
        w.setsampwidth(2)
        w.setframerate(rate)
        w.writeframes(np.clip(np.round(x * 32767), -32768, 32767).astype("<i2").tobytes())


def chosen(table, ids):
    bad = [i for i in ids if i not in table["voices"]]
    if bad:
        raise SystemExit(f"NO SUCH VOICE {' '.join(bad)}")
    return {k: v for k, v in table["voices"].items() if not ids or k in ids}


def make(table, out, ids=()):
    import noise
    whole, over = {}, 0
    Path(out).mkdir(parents=True, exist_ok=True)
    for vid, v in chosen(table, ids).items():
        for old in Path(out).glob(f"{vid}_[0-9].wav"):
            old.unlink()
        for i, c in enumerate(v["cuts"], 1):
            key = (c["source"], 2 if c.get("wide") else 1)
            if key not in whole:
                whole[key] = score.decode(table["sources"][c["source"]]["file"], key[1])
            x = cut(c, whole[key])
            f = Path(out) / f"{vid}_{i}.wav"
            write(f, x, c.get("rate", RATE))
            m = noise.measure(f)
            bad = noise.over(m) and not v.get("noise")
            over += bad
            print(f"{f.name}  {len(x) / RATE:.2f} s  {level_db(x):.1f} dB  noise {m['plain']:.0%}{'  OVER THE LIMIT' if bad else ''}")
    return over


def sound(*args):
    p = subprocess.run([sys.executable, str(HERE / "roster.py"), *map(str, args)], capture_output=True, text=True, timeout=CALL_S)
    return p.returncode, (p.stdout + p.stderr).strip()


def put(table, clips, ids=()):
    import roster
    rc = 0
    for vid, v in chosen(table, ids).items():
        files = [Path(clips) / f"{vid}_{i}.wav" for i in range(1, len(v["cuts"]) + 1)]
        gone = [str(f) for f in files if not f.exists()]
        if gone:
            print(f"NO CLIP {' '.join(gone)}")
            rc = 1
            continue
        have = roster.Roster().needs.get(vid)
        acts = []
        if have is None:
            acts.append(["need", "add", vid, "--family", v.get("family", "creature"), "--kind", v["kind"], "--mod", v["mod"],
                         "--home", v.get("home", "roster"), "--desc", v["desc"]])
        acts.append(["need", "set", vid, f"desc={v['desc']}", f"noise={v.get('noise', '')}"] +
                    ([f"param.{k}={x}" for k, x in v.get("params", {}).items()] if v.get("home", "roster") == "roster" else []))
        by = (have or {}).get("lock_by") or {}
        own = not (have or {}).get("lock") or str(by.get("why", "")).startswith((STANDIN, "scan-defs"))
        if own and by.get("why", "").startswith(STANDIN):     # an older cut of ours goes; the bytes stay in the store
            acts.append(["rm", vid, *have["lock"]])
        for f, c in zip(files, v["cuts"]):
            s = table["sources"][c["source"]]
            acts.append(["add", vid, f, "--origin", "remix", "--rights", s["rights"], "--source",
                         f"{s['url']} seconds {c['at'][0]} to {c['at'][1]}, speed {c.get('speed', 1)}"])
        if own:
            acts.append(["lock", vid, *files, "--why", f"{STANDIN}, until the user records or picks another"])
        for a in acts:
            code, said = sound(*a)
            if code:
                print(f"FAILED {vid}: ./sound {' '.join(map(str, a[:3]))}: {said}")
                rc = 1
                break
        else:
            print(f"{vid}: {len(files)} clip(s)" + ("" if own else ", NOT LOCKED: another lock stands"))
    return rc


def owners(table):
    rows = ["| sound | owner | in the score that he liked | the stand-in is cut from |", "|---|---|---|---|"]
    for vid, v in sorted(table["voices"].items(), key=lambda kv: (kv[1]["mod"], kv[1]["owner"].startswith("unseen"), kv[0])):
        src = ", ".join(dict.fromkeys(Path(table["sources"][c["source"]]["file"]).stem for c in v["cuts"]))
        rows.append(f"| `{vid}` | {v['owner']} | {v.get('score', 'no')} | {src} |")
    return "\n".join(rows)


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("act", choices=("check", "make", "put", "owners"))
    p.add_argument("voices", help="the VOICES file")
    p.add_argument("folder", nargs="?", help="make: where the clips go; put: where they lie")
    p.add_argument("ids", nargs="*", help="only these sounds")
    a = p.parse_args(argv)
    if a.act in ("make", "put") and not a.folder:
        p.error(f"{a.act} needs a folder")
    table = json.loads(Path(a.voices).read_text(encoding="utf-8"))
    bad = faults(table)
    for f in bad:
        print(f"FAULT {f}")
    if bad or a.act == "check":
        print(f"check: {len(bad)} fault(s), {len(table.get('voices', {}))} voices in {a.voices}")
        return 1 if bad else 0
    try:
        if a.act == "make":
            return 1 if make(table, a.folder, a.ids) else 0
        if a.act == "put":
            return put(table, a.folder, a.ids)
    except score.NotRead as ex:
        print(f"NOT READ: {ex}")
        return 3
    print(owners(table))
    return 0


if __name__ == "__main__":
    sys.exit(main())
