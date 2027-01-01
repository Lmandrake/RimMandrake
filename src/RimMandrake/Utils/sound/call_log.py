#!/usr/bin/env python3
"""call_log.py: makes a recording for the ear from the calls that a game really made.

A live game writes each sound that it starts (RM_BiomeSoundLog in CreatureBehaviors, read by prove_biome_sound_live.py): which clip,
when, from where, how loud, and the tones, the echo and the ring that the biome's acoustics gave it. This tool plays those same
clips through the game's own sound engine (waylithaudio.dll, with no sound device: nobody hears it), one voice at a time and with
those same numbers, gives each the loudness and the side of its distance by the engine's own rule, and adds them up with the loops of the log (the winds by their loudness of each moment, the bed until the
hush). So the recording holds what the game did, and leaves out what the tool does not know: footsteps, music, other sounds.
Page: design/specs/2026-12-31-sources-and-acoustics/boundary.md. Checks: selftest_call_log.py.

    python.exe call_log.py render LOG.jsonl OUT.wav --biome BIOMEDEF.xml --clips DIR... --defs DIR... [--from S] [--seconds N]
    python3    call_log.py list LOG.jsonl                    what is in the log, one line for each sound
    python3    call_log.py fullest LOG.jsonl --seconds N     the start of the N seconds with the most sounds of beasts

`render` needs Windows python with numpy. Exit 0 done, 1 a clip or the engine is missing, 2 a bad call.
"""
import argparse
import ctypes as C
import glob
import json
import math
import os
import sys
import time
import wave
import xml.etree.ElementTree as ET

RATE, TAP = 48000, 16384
BEASTS = ("call", "answer", "alarm")
VOICES = BEASTS + ("carried", "liquid", "wind", "unseen")
ENGINE = os.environ.get("RM_SOUND_ENGINE") or r"C:\Program Files (x86)\Steam\steamapps\common\RimWorld\waylithaudio.dll"
REVERB_LEVEL = 900.0      # RM_Acoustics.SetRing


def read_log(path):
    with open(path, encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]


def fullest(log, seconds):
    """the start time of the stretch of that length with the most sounds of beasts; the first of equals"""
    times = [x["t"] for x in log if x["kind"] in BEASTS]
    if not times:
        return None
    first = log[0]["t"]
    starts = [max(first, t - 3.0) for t in times]
    return max(starts, key=lambda s: (sum(s <= t < s + seconds - 4 for t in times), -s))


def said(x):
    who = x.get("who") or {"liquid": "a liquid", "wind": "the wind", "unseen": "unseen", "carried": "a mechanic of the game"}.get(x["kind"], "")
    return "%s, %s: %s, %s" % (who, x["kind"], x["def"], "%.0f cells off screen" % x["outside"] if x["far"] else "in the picture")


def acoustics(biome_def):
    # what the def leaves out is what RM_BiomeAcoustics has in the game; the whole element may be left out
    a = next(ET.parse(biome_def).getroot().iter("acoustics"), ET.Element("acoustics"))
    get = lambda name, default: float(a.findtext(name) or default)
    return {"echoSeconds": get("echoSeconds", 0.3), "echoDecay": get("echoDecay", 0.4), "ringSeconds": get("ringSeconds", 2.5), "ringBright": get("ringBright", 0.4)}


def loop_defs(folders):
    """{defName: loudness 0..1 of its loop, seconds of its fade} of every sustained SoundDef there"""
    out = {}
    for folder in folders:
        for path in glob.glob(os.path.join(folder, "**", "*.xml"), recursive=True):
            for d in ET.parse(path).getroot().iter("SoundDef"):
                sub = d.find("subSounds/li")
                if sub is None or (d.findtext("sustain") or "").lower() != "true":
                    continue
                v = [float(n) for n in (sub.findtext("volumeRange") or "50~50").split("~")]
                out[d.findtext("defName")] = (sum(v) / len(v) / 100, float(d.findtext("sustainFadeoutTime") or 1))
    return out


def envelope(points, start, seconds, rate, np):
    """a loudness for each sample from (time, loudness) points"""
    if not points:
        return np.zeros(int(seconds * rate), np.float32)
    t, v = zip(*points)
    return np.interp(np.arange(int(seconds * rate)) / rate + start, t, v).astype(np.float32)


def sides(line):
    """(left, right): the loudness that the engine gives a voice at this place, after its filters. An engine voice can be read only
    before this step (measured 2026-12-31: the same reading near and far), so here stands the rule of miniaudio: near field / distance,
    and for each side the part that looks towards the voice, never under 0.2. The ear hangs over the map and looks down."""
    dx, dy, dz = line["x"] - line["camx"], line["camy"], line["z"] - line["camz"]
    d = max(1e-3, math.sqrt(dx * dx + dy * dy + dz * dz))
    loss = line["near"] / max(d, line["near"])
    return tuple(line["volume"] * loss * max(0.2, (1 + 0.7071 * (side * dx + dy) / d) / 2) for side in (-1, 1))


class Engine:
    """the game's own sound engine, with no device"""

    def __init__(self, np):
        self.np, self.L = np, C.CDLL(ENGINE)
        f, u, i, h = C.c_float, C.c_uint, C.c_int, C.c_uint64
        for name, result, args in (
                ("wa_init", i, [u, u, i]), ("wa_time_frames", h, []), ("wa_update", None, []), ("wa_sound_load_pcm", h, [C.c_void_p, h, u, u, i]),
                ("wa_voice_play", h, [h, h, i, i]), ("wa_voice_set_paused", None, [h, i]), ("wa_voice_set_pitch", None, [h, f]),
                ("wa_voice_set_lowpass", i, [h, i, f, f]), ("wa_voice_set_echo", i, [h, i] + [f] * 4), ("wa_voice_set_reverb", i, [h, i] + [f] * 6),
                ("wa_voice_tap_enable", i, [h, u]), ("wa_voice_tap_read", i, [h, C.c_void_p, u, u]), 
                ("wa_voice_stop", None, [h]), ("wa_voice_is_playing", i, [h])):
            fn = getattr(self.L, name)
            fn.restype, fn.argtypes = result, args
        if self.L.wa_init(RATE, 2, 1) != 0:
            raise OSError("the engine did not start")

    def play(self, x, line, place):
        """-> both channels of this voice after its filters, as the engine gave them out"""
        np, L = self.np, self.L
        seconds = line["length"] / max(0.1, line["pitch"])
        pcm = np.zeros(max(len(x), int(line["length"] * RATE)), np.float32)
        pcm[:len(x)] = x
        pcm = (np.clip(pcm, -1, 1) * 32767).astype(np.int16)
        sound = L.wa_sound_load_pcm(pcm.ctypes.data, len(pcm), 1, RATE, 1)
        v = L.wa_voice_play(sound, 0, 1, 1)
        L.wa_voice_set_pitch(v, line["pitch"])
        if line["tones"] < 19999:
            L.wa_voice_set_lowpass(v, 1, line["tones"], 1.0)
        if line["echo"] > 0.03:
            L.wa_voice_set_echo(v, 1, place["echoSeconds"] * 1000, place["echoDecay"], line["echo"], 1.0)
        if line["ring"] > 0.03:
            size = min(0.98, max(0.0, (0.001 ** (0.0317 / max(0.05, place["ringSeconds"])) - 0.7) / 0.28))
            room = 2000 * math.log10(max(line["ring"], 0.001))
            L.wa_voice_set_reverb(v, 1, size, 1 - min(1, max(0.1, place["ringBright"])), 10 ** (min(2000, room + REVERB_LEVEL) / 2000) / 3, 1.0, 1.0, 0.0)
        if L.wa_voice_tap_enable(v, TAP) != 0:
            raise OSError("the engine gives no voice out")
        out = np.zeros((int(seconds * RATE) + TAP, 2), np.float32)
        piece = np.zeros(TAP, np.float32)
        t0 = L.wa_time_frames()
        L.wa_voice_set_paused(v, 0)
        while True:
            before, both = L.wa_time_frames(), []
            for channel in (0, 1):
                if L.wa_voice_tap_read(v, piece.ctypes.data, TAP, channel) == 0:
                    both.append(piece.copy())
            at = int(before - t0)
            if L.wa_time_frames() == before and len(both) == 2 and at > 0:       # no new block came in between
                lo, hi = max(0, at - TAP), min(len(out), at)
                for channel in (0, 1):
                    out[lo:hi, channel] = both[channel][lo - (at - TAP):hi - (at - TAP)]
            L.wa_update()
            if at > seconds * RATE or at > RATE and not L.wa_voice_is_playing(v):
                break
            time.sleep(0.008)      # wait-for: the next block of the engine, which runs in real time
        L.wa_voice_stop(v)
        return out[:int(seconds * RATE)]


def read_clip(path, np, mono=True):
    with wave.open(path) as w:
        x = np.frombuffer(w.readframes(w.getnframes()), np.int16).astype(np.float32).reshape(-1, w.getnchannels()) / 32768
        rate = w.getframerate()
    if rate != RATE:
        at = np.arange(int(len(x) * RATE / rate)) * rate / RATE
        x = np.stack([np.interp(at, np.arange(len(x)), x[:, c]) for c in range(x.shape[1])], 1).astype(np.float32)
    return x.mean(1) if mono else x if x.shape[1] == 2 else np.repeat(x, 2, 1)


def beds(log, start, seconds, loops, bed):
    """{defName: [(time, loudness)]}: each loop of the log, and the bed, which falls with the hush and stands again after it"""
    out = {}
    for x in log:
        if x["kind"] == "loop" and x["def"] in loops:
            out.setdefault(x["def"], []).append((x["t"], x["loudness"] * loops[x["def"]][0]))
    if bed:
        full, fade = loops[bed]
        points = [(start - 100, full)]
        for x in log:
            if x["kind"] == "hush":
                points += [(x["t"], full), (x["t"] + fade, 0.0)]
            elif x["kind"] == "hush-over":
                points += [(x["t"], 0.0), (x["t"] + 1.0, full)]
        out[bed] = points
    return out


def moving(log, start, seconds):
    """{voice and pass: its lines}: one pass ends where a voice says nothing for a second"""
    out, last = {}, {}
    for x in log:
        if x["kind"] != "moving" or not start <= x["t"] < start + seconds:
            continue
        key = (x["voice"], x["def"])
        if key not in last or x["t"] - last[key][1] > 1.0:
            last[key] = [x["t"], x["t"]]
        last[key][1] = x["t"]
        out.setdefault("%s %s %.2f" % (x["def"], x["voice"], last[key][0]), []).append(x)
    return out


def render(log, start, seconds, clips, loops, bed, place, engine, np):
    out, lines = np.zeros((int(seconds * RATE), 2), np.float32), []
    for name, points in sorted(beds(log, start, seconds, loops, bed).items()):
        loud = envelope(points, start, seconds, RATE, np)
        if loud.max() < 0.002:
            continue
        path = next((p for n, p in sorted(clips.items()) if n.startswith(name)), None)
        if path is None:
            raise FileNotFoundError("no clip of the loop %s" % name)
        x = read_clip(path, np, mono=False)
        out += np.resize(x, out.shape) * loud[:, None]
        lines.append("  all the time  ground: %s, loudness %.2f to %.2f" % (name, loud.min(), loud.max()))
    for name, track in sorted(moving(log, start, seconds).items()):
        clip = track[0]["clip"].split("/")[-1]
        if clip not in clips:
            lines.append("%6.2f s  NOT IN THE RECORDING, its clip is not ours: %s" % (track[0]["t"] - start, track[0]["def"]))
            continue
        x = read_clip(clips[clip], np)
        x = x[(np.arange(int(len(x) / track[0]["pitch"])) * track[0]["pitch"]).astype(int)]
        for side in (0, 1):
            points = [(track[0]["t"] - 0.3, 0.0)] + [(p["t"], sides(p)[side]) for p in track] + [(track[-1]["t"] + 0.5, 0.0)]
            out[:, side] += np.resize(x, len(out)) * envelope(points, start, seconds, RATE, np)
        lines.append("%6.2f s  %s, a loop that moves, for %.0f s; its ring is not in the recording" % (max(0, track[0]["t"] - start), track[0]["def"], track[-1]["t"] - track[0]["t"]))
    for v in log:
        if v["kind"] not in VOICES or not start <= v["t"] < start + seconds or "clip" not in v:
            continue
        name = v["clip"].split("/")[-1]
        if name not in clips:
            lines.append("%6.2f s  NOT IN THE RECORDING, its clip is not ours: %s" % (v["t"] - start, said(v)))
            continue
        y = engine.play(read_clip(clips[name], np), v, place) * np.array(sides(v), np.float32)
        stopped = next((x["t"] for x in log if x["kind"] == "stopped" and x["who"] == v.get("who") and v["t"] <= x["t"] < v["t"] + v["length"]), None)
        if stopped:
            y = y[:int((stopped - v["t"]) * RATE)]
        at = int((v["t"] - start) * RATE)
        y = y[:len(out) - at]
        out[at:at + len(y)] += y
        lines.append("%6.2f s  %s" % (v["t"] - start, said(v)))
    return out, lines


def main(argv=None):
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument("act", choices=("render", "list", "fullest"))
    a.add_argument("log")
    a.add_argument("out", nargs="?")
    a.add_argument("--biome", help="the file of the BiomeDef: its acoustics")
    a.add_argument("--clips", nargs="*", default=[])
    a.add_argument("--defs", nargs="*", default=[])
    a.add_argument("--bed", help="the SoundDef of the biome's own bed, which the hush ends")
    a.add_argument("--from", dest="start", type=float, help="seconds after the first line of the log")
    a.add_argument("--seconds", type=float, default=60)
    a = a.parse_args(argv)
    log = read_log(a.log)
    if not log:
        print("the log is empty", file=sys.stderr)
        return 1
    if a.act == "list":
        for x in log:
            if x["kind"] in VOICES:
                print("%7.2f s  %s" % (x["t"] - log[0]["t"], said(x)))
        return 0
    if a.act == "fullest":
        s = fullest(log, a.seconds)
        print("no beast calls in this log" if s is None else "%.2f" % (s - log[0]["t"]))
        return 1 if s is None else 0
    if not a.out or not a.biome:
        print("render needs OUT.wav and --biome", file=sys.stderr)
        return 2
    import numpy as np
    clips = {os.path.splitext(os.path.basename(p))[0]: p for d in a.clips for p in glob.glob(os.path.join(d, "**", "*.wav"), recursive=True)}
    start = log[0]["t"] + (a.start if a.start is not None else 0)
    try:
        out, lines = render(log, start, a.seconds, clips, loop_defs(a.defs), a.bed, acoustics(a.biome), Engine(np), np)
    except OSError as e:
        print("could not render: %s" % e, file=sys.stderr)
        return 1
    top = float(np.abs(out).max())
    if top > 0:
        out = out * (0.7 / top)
    with wave.open(a.out, "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(RATE)
        w.writeframes((out * 32767).astype(np.int16).tobytes())
    print("\n".join(lines))
    print("%s: %.0f s from the log of a live game; loudest sample in the game's own mix %.3f" % (a.out, a.seconds, top))
    return 0


if __name__ == "__main__":
    sys.exit(main())
