#!/usr/bin/env python3
"""roster.py — the sound roster: every sound the game needs, the samples that may play for it, and the one it plays.

Design and promises: design/specs/2026-12-19-sound-roster/boundary.md. Run it as `./sound` from the repo root.

    ./sound ls [TEXT] [--family F] [--mod M] [--status S]   one line per need, then one count line
    ./sound show NEED                                       the need, then one line per candidate (* = locked)
    ./sound need add ID --family F [--kind oneshot|loop|song] [--mod M] [--home roster|hand] [--desc ..] [--ref ..]
    ./sound need set ID key=value...                        family kind mod home desc ref noise param.<field> (empty drops)
    ./sound need mv OLD NEW                                 rename (the need file moves; `was` keeps OLD)
    ./sound need rm ID                                      the need goes; its samples stay
    ./sound add NEED FILE|SAMPLE... [--origin owned|remix|generated] [--from SAMPLE...] [--rights R] [--source ..]
    ./sound rm NEED SAMPLE...                               detach (also from the lock); the sample stays
    ./sound lock NEED SAMPLE|FILE... [--owner-said|--by-card|--per-ruling|--why ".."] [--publish] [--deploy]
    ./sound unlock NEED
    ./sound publish [--apply] [--deploy]                    write every lock into the mods; dry run unless --apply
    ./sound check                                           faults of the record and of what the mods hold
    ./sound verdict refused|passed-trial SAMPLE... [--at DATE] [--where ".."] [--owner-said|--per-ruling|--why ".."]   what the user's ear said
    ./sound noise [TEXT] [--mod M]                          each clip that a mod plays and that breaks the clean-sound rule
    ./sound page [TEXT] [--family F] [--mod M] [--status S] [--name N] [--by seat:S|judge:M]   the listening sheet
    ./sound enact <store>/<name>.decisions.json [--publish] [--deploy]   lock the rows marked Lock on the sheet
    ./sound scan-defs DIR [--origin O] [--rights R] [--home H] [--strip PREFIX] [--family F] [--mod M] [--source-label L]
    ./sound samples [TEXT] [--origin O]                     one line per sample
    ./sound sync RSYNC_SOURCE                               copy missing store bytes, e.g. host:/path/soundstore
    ./sound log NEED | where | help

The clean-sound rule (the user, 2026-12-31): a sound is clean; noise stands only in a sound of a thing that truly is
noise. `add` and `lock` measure each file (noise.py) and refuse one that is a bed of plain noise, unless the need says
which real noise it is: `./sound need set ID noise=wind` (wind waves rain steam sand fire thunder explosion water
engine-exhaust). A sample that the user refused (`verdict refused`) is never locked again.

A SAMPLE is a sha256 prefix (6+ hex), `vanilla:clip:<clipPath>` or `vanilla:folder:<clipFolderPath>`.
Environment: SOUNDSTORE (byte store; default <rmpaths data root>/soundstore), SOUND_DB (record dir; default
infrastructure/sound), SOUND_REPO (repo root), SOUND_NOW (fixed time stamp, for tests).
"""
from __future__ import annotations

import argparse
import hashlib
import html
import json
import os
import re
import shutil
import struct
import subprocess
import sys
import time
import wave
import xml.etree.ElementTree as ET
from pathlib import Path

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.append(str(HERE))      # noise.py, for a caller that imports roster from another folder
REPO_DEFAULT = HERE.parents[3]
SCHEMA = 1
AUDIO_EXTS = (".wav", ".ogg", ".mp3")
ORIGINS = ("owned", "remix", "generated", "vanilla")
KINDS = ("oneshot", "loop", "song")
HOMES = ("roster", "hand")
AUTH = ("owner_said", "by_card", "per_ruling", "sheet", "why")
VERDICTS = ("refused", "passed-trial")
STATUSES = ("EMPTY", "OPEN", "STANDIN", "LOCKED", "UNPUBLISHED")
ID_RX = re.compile(r"^[A-Za-z0-9_-]+$")   # defNames we ship hold `-` (Armoury)
GEN = "SoundRoster"        # the folder name publish owns in Sounds/, Defs/SoundDefs/ and Patches/
# SoundDef-level fields; every other param is written on the SubSoundDef.
SOUNDDEF_FIELDS = {"context", "eventNames", "maxVoices", "maxSimultaneous", "priorityMode", "sustain",
                   "sustainFadeoutTime", "sustainStartSound", "sustainStopSound", "testSustainer"}
KIND_DEFAULTS = {"oneshot": {"context": "MapOnly"},
                 "loop": {"context": "MapOnly", "sustain": "true", "priorityMode": "PrioritizeNearest"}}
FAMILY_WORDS = [("droid", "droid"), ("jawa", "jawa"), ("sandvoice", "tusken"), ("tusken", "tusken"),
                ("blaster", "weapon"), ("saber", "weapon"), ("shot", "weapon"), ("rifle", "weapon"),
                ("pistol", "weapon"), ("cannon", "weapon"), ("laser", "weapon"), ("melee", "weapon"),
                ("vessel", "vessel"), ("_god", "vessel"), ("pawn_", "creature"), ("ambient", "ambience"),
                ("wind", "ambience"), ("weather", "ambience"), ("rain", "ambience"), ("engine", "ship"),
                ("ship", "ship"), ("thruster", "ship"), ("music", "music"), ("song", "music"), ("_ui_", "ui")]


class Refused(Exception):
    """A refusal the CLI prints as one line and exits 2 on."""


def now_iso() -> str:
    return os.environ.get("SOUND_NOW") or time.strftime("%Y-%m-%dT%H:%M:%S%z")


def sha_file(p: Path) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def probe(p: Path) -> dict:
    """dur/rate/ch of an audio file: ffprobe when on PATH, else wave (.wav) or the Ogg Vorbis header; else None."""
    if shutil.which("ffprobe"):
        try:
            out = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration:stream=sample_rate,channels",
                                  "-of", "json", str(p)], capture_output=True, text=True, timeout=60).stdout
            d = json.loads(out or "{}")
            st = (d.get("streams") or [{}])[0]
            dur = d.get("format", {}).get("duration")
            return {"dur": round(float(dur), 3) if dur else None,
                    "rate": int(st["sample_rate"]) if st.get("sample_rate") else None, "ch": st.get("channels")}
        except (OSError, ValueError, subprocess.SubprocessError):
            pass
    try:
        if p.suffix.lower() == ".wav":
            with wave.open(str(p)) as w:
                return {"dur": round(w.getnframes() / w.getframerate(), 3), "rate": w.getframerate(),
                        "ch": w.getnchannels()}
        if p.suffix.lower() == ".ogg":
            b = p.read_bytes()
            i = b.find(b"\x01vorbis")
            if i >= 0:
                ch, rate = b[i + 11], struct.unpack("<I", b[i + 12:i + 16])[0]
                j = b.rfind(b"OggS")
                gran = struct.unpack("<q", b[j + 6:j + 14])[0] if j >= 0 else -1
                return {"dur": round(gran / rate, 3) if rate and gran > 0 else None, "rate": rate, "ch": ch}
    except (OSError, wave.Error, EOFError, struct.error, ZeroDivisionError):
        pass
    return {"dur": None, "rate": None, "ch": None}


def default_store() -> Path:
    if os.environ.get("SOUNDSTORE"):
        return Path(os.environ["SOUNDSTORE"])
    sys.path.insert(0, str(HERE.parent))
    import rmpaths  # noqa: E402
    return rmpaths.rm_path("soundstore")


def new_need(nid: str) -> dict:
    return {"schema": SCHEMA, "id": nid, "family": "", "kind": "oneshot", "mod": "", "home": "roster", "desc": "",
            "ref": "", "params": {}, "cands": [], "lock": [], "lock_by": {}, "was": []}


def is_vanilla(sid: str) -> bool:
    return sid.startswith("vanilla:")


def short(sid: str) -> str:
    return sid if is_vanilla(sid) else sid[:8]


def guess_family(nid: str, mod: str) -> str:
    low = nid.lower()
    for word, fam in FAMILY_WORDS:
        if word in low:
            return fam
    return mod.rsplit("/", 1)[-1].lower() if mod else "misc"


def _text(el) -> str:
    """A field's value in one form: `<min>a</min><max>b</max>` and `a~b` both read `a~b`."""
    if len(el) and el.find("min") is not None:
        return f"{(el.findtext('min') or '').strip()}~{(el.findtext('max') or '').strip()}"
    return (el.text or "").strip() if not len(el) else ""


def read_defs(d: Path):
    """Every non-abstract SoundDef under d/Defs, parsed. Yields dicts: name, file, comment, layers, clips
    ([("file", Path) | ("vanilla", ref)] over every layer), params (flat: SoundDef fields + the first layer's)."""
    sounds = d / "Sounds"
    index = {}
    if sounds.is_dir():
        for p in sorted(sounds.glob("**/*")):
            if p.is_file() and p.suffix.lower() in AUDIO_EXTS:
                index.setdefault(str(p.relative_to(sounds)).replace(os.sep, "/").rsplit(".", 1)[0].lower(), p)
    for x in sorted((d / "Defs").glob("**/*.xml")) if (d / "Defs").is_dir() else []:
        if x.parent.name == GEN:
            continue
        try:
            root = ET.parse(x, parser=ET.XMLParser(target=ET.TreeBuilder(insert_comments=True))).getroot()
        except ET.ParseError as e:
            yield {"error": f"UNREADABLE {x}: {e}"}
            continue
        comment = ""
        for el in root:
            if el.tag is ET.Comment:
                comment = (el.text or "").strip()
                continue
            if el.tag != "SoundDef" or el.get("Abstract", "").lower() == "true":
                comment = ""
                continue
            name = (el.findtext("defName") or "").strip()
            if not name:
                continue
            clips = []
            for g in el.iterfind("subSounds/li/grains/li"):
                cls = g.get("Class", "").lower()   # the game reads AudioGrain_clip too (18 Armoury defs)
                if cls.endswith("audiograin_clip"):
                    cp = (g.findtext("clipPath") or "").strip()
                    f = index.get(cp.lower())
                    clips.append(("file", f) if f else ("vanilla", f"vanilla:clip:{cp}"))
                elif cls.endswith("audiograin_folder"):
                    cp = (g.findtext("clipFolderPath") or "").strip().rstrip("/")
                    fs = [p for k, p in sorted(index.items()) if k.startswith(cp.lower() + "/")]
                    clips += [("file", f) for f in fs] or [("vanilla", f"vanilla:folder:{cp}")]
            params = {c.tag: _text(c) for c in el if c.tag in SOUNDDEF_FIELDS and c.tag != "eventNames" and _text(c)}
            first = el.find("subSounds/li")
            if first is not None:
                params.update({c.tag: _text(c) for c in first
                               if c.tag not in ("grains",) and c.tag is not ET.Comment and _text(c)})
            yield {"name": name, "file": x, "comment": comment, "clips": clips, "params": params,
                   "layers": len(el.findall("subSounds/li"))}
            comment = ""


class Roster:
    def __init__(self, repo=None, db=None, store=None):
        self.repo = Path(repo or os.environ.get("SOUND_REPO") or REPO_DEFAULT)
        self.db = Path(db or os.environ.get("SOUND_DB") or self.repo / "infrastructure" / "sound")
        self._store = Path(store) if store else None
        self.needs_dir = self.db / "needs"
        self.samples_path = self.db / "samples.jsonl"
        self.needs, self.samples = {}, {}
        self._dirty, self._removed, self._samples_dirty = set(), set(), False
        self._hand_index, self._hand_plays, self._nomedia, self._skipped = None, {}, {}, {}
        self._noise, self.door_lines = None, []
        self.load()

    # ---- the record -------------------------------------------------------------------------------------------
    @property
    def store(self) -> Path:
        if self._store is None:
            self._store = default_store()
        return self._store

    def load(self):
        if self.needs_dir.is_dir():
            for p in sorted(self.needs_dir.glob("*.json")):
                n = new_need(p.stem)
                n.update(json.loads(p.read_text(encoding="utf-8")))
                n["_file"] = p.stem
                self.needs[n["id"]] = n
        if self.samples_path.exists():
            lines = 0
            for line in self.samples_path.read_text(encoding="utf-8").splitlines():
                if not line.strip():
                    continue
                lines += 1
                s = json.loads(line)
                old = self.samples.get(s["id"])
                if old:   # a union merge left this id on two lines: fold; a filled field wins, the later line last
                    old.update({k: v for k, v in s.items() if v not in (None, "", [], {})})
                else:
                    self.samples[s["id"]] = s
            self._samples_dirty = lines != len(self.samples)

    def save(self):
        self.needs_dir.mkdir(parents=True, exist_ok=True)
        for nid in sorted(self._removed):
            p = self.needs_dir / f"{nid}.json"
            if p.exists() and nid not in self.needs:
                p.unlink()
        for nid in sorted(self._dirty):
            if nid not in self.needs:
                continue
            n = {k: v for k, v in self.needs[nid].items() if not k.startswith("_")}
            n["cands"], n["lock"] = sorted(set(n["cands"])), sorted(set(n["lock"]))
            text = json.dumps(n, sort_keys=True, indent=1, ensure_ascii=False) + "\n"
            p = self.needs_dir / f"{nid}.json"
            if not p.exists() or p.read_text(encoding="utf-8") != text:
                p.write_text(text, encoding="utf-8")
        if self._samples_dirty:
            self.db.mkdir(parents=True, exist_ok=True)
            text = "".join(json.dumps(self.samples[k], sort_keys=True, ensure_ascii=False) + "\n"
                           for k in sorted(self.samples))
            tmp = self.samples_path.with_suffix(".tmp")
            tmp.write_text(text, encoding="utf-8")
            if self.samples_path.exists():
                shutil.copymode(self.samples_path, tmp)   # git tracks the mode: a flip is a change to every clone
            os.replace(tmp, self.samples_path)
        self._dirty, self._removed, self._samples_dirty = set(), set(), False

    def need(self, nid: str) -> dict:
        if nid in self.needs:
            return self.needs[nid]
        hits = [k for k in self.needs if k.lower() == nid.lower() or nid in self.needs[k].get("was", [])]
        if len(hits) == 1:
            return self.needs[hits[0]]
        near = [k for k in self.needs if nid.lower() in k.lower()][:5]
        raise Refused(f"NO NEED {nid}" + (f" (near: {' '.join(near)})" if near else ""))

    def touch(self, nid: str):
        self._dirty.add(nid)

    # ---- samples ----------------------------------------------------------------------------------------------
    def store_path(self, sid: str):
        s = self.samples.get(sid)
        if not s or is_vanilla(sid):
            return None
        return self.store / sid[:2] / f"{sid}{s['ext']}"

    def has_bytes(self, sid: str) -> bool:
        p = self.store_path(sid)
        return bool(p and p.exists())

    def put_file(self, path: Path, origin=None, source=None, note=None, parents=None, rights=None) -> str:
        """Register a file as a sample (bytes into the store). Same bytes = same sample."""
        path = Path(path)
        ext = path.suffix.lower()
        if ext not in AUDIO_EXTS:
            raise Refused(f"NOT AUDIO {path} (takes {' '.join(AUDIO_EXTS)})")
        sid = sha_file(path)
        if sid not in self.samples and (origin not in ORIGINS or origin == "vanilla"):
            raise Refused(f"ORIGIN? new file {path.name}: add --origin owned|remix|generated")
        dest = self.store / sid[:2] / f"{sid}{ext}"
        if not dest.exists():
            dest.parent.mkdir(parents=True, exist_ok=True)
            tmp = dest.with_suffix(dest.suffix + f".{os.getpid()}.tmp")
            shutil.copyfile(path, tmp)
            os.replace(tmp, dest)
        if sid not in self.samples:
            rec = {"id": sid, "ext": ext, "name": path.stem, "origin": origin, "from": sorted(parents or []),
                   "rights": rights or "", "source": source or str(path), "bytes": path.stat().st_size,
                   "note": note or ""}
            rec.update(probe(path))
            self.samples[sid] = rec
            self._samples_dirty = True
        return sid

    def vanilla(self, ref: str) -> str:
        m = re.match(r"^vanilla:(clip|folder):(.+)$", ref)
        if not m:
            raise Refused(f"BAD VANILLA {ref} (vanilla:clip:<path> or vanilla:folder:<path>)")
        if ref not in self.samples:
            self.samples[ref] = {"id": ref, "ext": "", "name": m.group(2), "origin": "vanilla", "from": [],
                                 "rights": "game", "source": "packed game clip", "bytes": None, "note": "",
                                 "dur": None, "rate": None, "ch": None}
            self._samples_dirty = True
        return ref

    def resolve(self, ref: str, **kw) -> str:
        """A sample id from a sha prefix, a vanilla ref or a file path (registering the file)."""
        if is_vanilla(ref):
            return self.vanilla(ref)
        if Path(ref).is_file():
            return self.put_file(Path(ref), **kw)
        if re.fullmatch(r"[0-9a-f]{6,64}", ref):
            hits = [k for k in self.samples if k.startswith(ref)]
            if len(hits) == 1:
                return hits[0]
            raise Refused(f"{'AMBIGUOUS' if hits else 'NO SAMPLE'} {ref}")
        raise Refused(f"NO SAMPLE {ref} (not a file, a sha prefix or a vanilla: ref)")

    # ---- edits ------------------------------------------------------------------------------------------------
    def _new_id_ok(self, nid):
        if not ID_RX.match(nid):
            raise Refused(f"BAD ID {nid} (a defName: letters, digits, _ and -)")
        if nid in self.needs:
            raise Refused(f"EXISTS {nid}")
        clash = [k for k in self.needs if k.lower() == nid.lower()]
        if clash:
            raise Refused(f"CASE CLASH {nid} with {clash[0]} (Windows paths ignore case)")

    def need_add(self, nid, family="", kind="oneshot", mod="", home="roster", desc="", ref="", params=None):
        self._new_id_ok(nid)
        n = new_need(nid)
        n.update(family=family, kind=kind, mod=mod, home=home, desc=desc, ref=ref, params=dict(params or {}))
        self._check_fields(n)
        self.needs[nid] = n
        self.touch(nid)
        return n

    def _norm_mod(self, mod: str) -> str:
        if not mod:
            return ""
        repo = self.repo.resolve()
        p = (self.repo / mod.replace("\\", "/")).resolve()
        try:
            rel = p.relative_to(repo).as_posix()
        except ValueError:
            rel = ""
        if not rel or rel == "." or not p.is_dir():
            raise Refused(f"NO MOD {mod} (a repo path such as src/RimStarWars/Droidworks)")
        return rel

    def _check_fields(self, n):
        if n["kind"] not in KINDS:
            raise Refused(f"BAD KIND {n['kind']} ({' '.join(KINDS)})")
        if n["home"] not in HOMES:
            raise Refused(f"BAD HOME {n['home']} ({' '.join(HOMES)})")
        if n["mod"]:
            n["mod"] = self._norm_mod(n["mod"])

    def need_set(self, nid, pairs):
        n = self.need(nid)
        for pair in pairs:
            if "=" not in pair:
                raise Refused(f"BAD PAIR {pair} (key=value)")
            k, v = pair.split("=", 1)
            if k.startswith("param."):
                if v == "":
                    n["params"].pop(k[6:], None)
                else:
                    n["params"][k[6:]] = v
            elif k in ("family", "kind", "mod", "home", "desc", "ref"):
                n[k] = v
            elif k == "noise":      # which real noise the sound is; kept only when set, so other need files do not change
                import noise as NZ
                if v and v not in NZ.REAL_NOISE:
                    raise Refused(f"BAD NOISE {v} (the real noise that the sound is: {' '.join(NZ.REAL_NOISE)}; empty drops)")
                n.pop("noise", None)
                if v:
                    n["noise"] = v
            else:
                raise Refused(f"BAD KEY {k} (family kind mod home desc ref noise param.<field>)")
        self._check_fields(n)
        self.touch(n["id"])
        return n

    def need_mv(self, old, new):
        n = self.need(old)
        self._new_id_ok(new)
        del self.needs[n["id"]]
        self._removed.add(n["id"])
        n["was"] = sorted(set(n.get("was", [])) | {n["id"]})
        n["id"] = new
        self.needs[new] = n
        self.touch(new)
        return n

    def need_rm(self, nid):
        n = self.need(nid)
        del self.needs[n["id"]]
        self._removed.add(n["id"])

    # ---- the clean-sound rule and the user's ear -------------------------------------------------------------
    def noise_of(self, sid: str):
        """-> the measure of a file sample (noise.py), or None when there is no measurement (no bytes here, a file
        that does not decode, a vanilla clip). Kept in <store>/noise.json by sample id and measure, so one file is
        measured once."""
        import noise as NZ
        if is_vanilla(sid) or not self.has_bytes(sid):
            return None
        key = f"{NZ.LIMIT}/{NZ.MIN_S}/{NZ.NOISE_LIKE}/{NZ.STEADY_DB}"
        if self._noise is None:
            try:
                self._noise = json.loads((self.store / "noise.json").read_text(encoding="utf-8"))
            except (OSError, ValueError):
                self._noise = {}
            if self._noise.get("measure") != key:
                self._noise = {"measure": key, "of": {}}
        if sid not in self._noise["of"]:
            try:
                self._noise["of"][sid] = NZ.measure(self.store_path(sid))
            except NZ.NotRead:
                return None         # not kept: the next call looks again
            tmp = self.store / f"noise.json.{os.getpid()}.tmp"
            tmp.write_text(json.dumps(self._noise, sort_keys=True), encoding="utf-8")
            os.replace(tmp, self.store / "noise.json")
        return self._noise["of"][sid]

    def door(self, n, sids, own_act=False):
        """The door of the sound record. Refused: a sample that the user refused; a file that is a bed of plain noise
        for a need that names no real noise. own_act: the user's own lock (his words, his sheet) is never refused for
        noise; the lines say what was measured. -> lines to print."""
        import noise as NZ
        lines = []
        for sid in dict.fromkeys(sids):
            heard = self.samples.get(sid, {}).get("heard") or {}
            if heard.get("verdict") == "refused" and not own_act:
                raise Refused(f"REFUSED BY THE USER {short(sid)} {self.samples[sid].get('name', '')} on "
                              f"{heard.get('at', '?')} ({heard.get('where') or 'no place recorded'}): it is never locked "
                              f"again. Make another sound for {n['id']}.")
            if is_vanilla(sid):
                continue
            m = self.noise_of(sid)
            if m is None:
                lines.append(f"NOISE NOT READ {short(sid)}: no measurement (no bytes here, or the file does not decode)")
            elif NZ.over(m) and not n.get("noise"):
                said = (f"NOISE {short(sid)} {self.samples[sid].get('name', '')}: {m['plain']:.0%} of it is plain steady "
                        f"noise, for {m['plain_s']:.1f} s (limit {NZ.LIMIT:.0%} for {NZ.MIN_S:.0f} s)")
                if not own_act:
                    raise Refused(said + f". A sound is clean. If {n['id']} is the sound of a thing that truly is noise, "
                                  f"say which: ./sound need set {n['id']} noise=<{'|'.join(NZ.REAL_NOISE)}>")
                lines.append(said + "; locked on the user's own word")
        return lines

    def verdict(self, refs, verdict, at="", where="", owner_said="", per_ruling="", why=""):
        """Record what the user's ear said of each sample. `refused` takes the sample off every lock, so the mod plays
        what played before it (a hand-written def) or nothing; `passed-trial` records the fact and approves nothing.
        -> (sample ids, ids of the needs whose lock changed)"""
        if verdict not in VERDICTS:
            raise Refused(f"BAD VERDICT {verdict} ({' '.join(VERDICTS)})")
        sids = [self.resolve(r) for r in refs]
        if not sids:
            raise Refused("VERDICT ON WHAT? name one or more samples")
        changed = []
        for sid in sids:
            rec = {k: v for k, v in (("verdict", verdict), ("at", at or now_iso()), ("where", where),
                                     ("owner_said", owner_said), ("per_ruling", per_ruling), ("why", why)) if v}
            old = self.samples[sid].get("heard") or {}
            if old.get("verdict") == "refused" and verdict != "refused":
                continue            # a refusal stands: a later trial that he let it pass in does not lift it
            self.samples[sid]["heard"] = rec
            self._samples_dirty = True
            if verdict == "refused":
                for n in self.needs.values():
                    if sid in n["lock"]:
                        n["lock"] = [s for s in n["lock"] if s != sid]
                        if not n["lock"]:
                            n["lock_by"] = {}
                        self.touch(n["id"])
                        changed.append(n["id"])
        return sids, sorted(set(changed))

    def noise_census(self, needs):
        """Each locked file sample of a need in a mod, measured. -> (lines of the breakers, counts)"""
        import noise as NZ
        lines, c = [], {"measured": 0, "over": 0, "declared": 0, "not_read": 0}
        for n in needs:
            if not n["mod"]:
                continue
            for sid in n["lock"]:
                if is_vanilla(sid):
                    continue
                m = self.noise_of(sid)
                if m is None:
                    c["not_read"] += 1
                    continue
                c["measured"] += 1
                if not NZ.over(m):
                    continue
                if n.get("noise"):
                    c["declared"] += 1
                    continue
                c["over"] += 1
                lines.append(f"NOISE {n['id']} {short(sid)} {m['plain']:.0%} for {m['plain_s']:.1f} s  "
                             f"{self.samples[sid].get('origin', '?')}  {n['mod'].rsplit('/', 1)[-1]}  "
                             f"{self.samples[sid].get('name', '')}")
        return lines, c

    def add(self, nid, refs, **kw):
        n = self.need(nid)
        sids = [self.resolve(r, **kw) for r in refs]
        new = [s for s in dict.fromkeys(sids) if s not in n["cands"]]
        self.door_lines = self.door(n, new)
        n["cands"] = sorted(set(n["cands"]) | set(sids))
        self.touch(n["id"])
        return new

    def rm(self, nid, refs):
        n = self.need(nid)
        sids = [self.resolve(r) for r in refs]
        n["cands"] = [s for s in n["cands"] if s not in sids]
        was = list(n["lock"])
        n["lock"] = [s for s in n["lock"] if s not in sids]
        if was and not n["lock"]:
            n["lock_by"] = {}
        self.touch(n["id"])
        return sids, was != n["lock"]

    def lock(self, nid, refs, auth=None, **kw):
        n = self.need(nid)
        sids = [self.resolve(r, **kw) for r in refs]
        if not sids:
            raise Refused("LOCK WHAT? name one or more samples or files")
        self.door_lines = self.door(n, sids, own_act=bool((auth or {}).get("owner_said") or (auth or {}).get("sheet")))
        n["cands"] = sorted(set(n["cands"]) | set(sids))
        n["lock"] = sorted(set(sids))
        n["lock_by"] = {k: v for k, v in (auth or {}).items() if v} or {"why": "none given"}
        n["lock_by"]["at"] = now_iso()
        self.touch(n["id"])
        return n

    def unlock(self, nid):
        n = self.need(nid)
        n["lock"], n["lock_by"] = [], {}
        self.touch(n["id"])
        return n

    # ---- what the mods hold -----------------------------------------------------------------------------------
    def hand_index(self) -> dict:
        """defName -> repo path of every hand-written SoundDef under src/ (roster output excluded)."""
        if self._hand_index is None:
            idx = {}
            for p in sorted((self.repo / "src").glob("*/*/Defs/**/*.xml")):
                if p.parent.name == GEN:
                    continue
                try:
                    t = p.read_text(encoding="utf-8", errors="replace")
                except OSError:
                    continue
                if "<SoundDef" not in t:
                    continue
                try:
                    root = ET.fromstring(t)
                except ET.ParseError:
                    continue
                for el in root:
                    if el.tag != "SoundDef" or el.get("Abstract", "").lower() == "true":
                        continue
                    name = (el.findtext("defName") or "").strip()
                    if name:
                        idx.setdefault(name, p.relative_to(self.repo).as_posix())
            self._hand_index = idx
        return self._hand_index

    def missing_media(self, mod: str) -> int:
        """Audio files git tracks under the mod's Sounds/ that are not on disk (a slim clone holds no media)."""
        if mod not in self._nomedia:
            p = subprocess.run(["git", "-C", str(self.repo), "ls-files", "--", f"{mod}/Sounds"],
                               capture_output=True, text=True, timeout=600)   # a hung git (index lock); runs take <1 s
            self._nomedia[mod] = sum(1 for f in p.stdout.splitlines() if f.lower().endswith(AUDIO_EXTS)
                                     and f"/Sounds/{GEN}/" not in f and not (self.repo / f).exists())
        return self._nomedia[mod]

    def left_out(self, mod: str) -> dict:
        """rel -> git blob id of each file that publish owns in the mod, that git keeps and a sparse checkout leaves
        off the disk (a slim clone). Such a file is published, though it is not here."""
        if mod not in self._skipped:
            dirs = [f"{mod}/{sub}" for sub in (f"Sounds/{GEN}", f"Defs/SoundDefs/{GEN}", f"Patches/{GEN}")]
            p = subprocess.run(["git", "-C", str(self.repo), "ls-files", "-t", "-s", "-z", "--", *dirs],
                               capture_output=True, text=True, timeout=600)   # a hung git (index lock), as above
            out = {}
            for entry in filter(None, p.stdout.split("\0")):
                meta, path = entry.split("\t", 1)
                tag, _mode, blob, _stage = meta.split()
                if tag == "S":
                    out[path[len(mod) + 1:]] = blob
            self._skipped[mod] = out
        return {r: b for r, b in self._skipped[mod].items() if not (self.repo / mod / r).exists()}

    def left_out_is(self, sid: str, blob: str) -> bool:
        """True when the left-out file holds the sample. With no bytes here to compare, its name says so."""
        if not self.has_bytes(sid):
            return True
        data = self.store_path(sid).read_bytes()
        return hashlib.sha1(b"blob %d\0" % len(data) + data).hexdigest() == blob

    def hand_plays(self, mod: str) -> dict:
        """defName -> (sorted sample ids the hand-written def plays, layer count), for one mod."""
        if mod not in self._hand_plays:
            out = {}
            for d in read_defs(self.repo / mod):
                if "error" in d:
                    continue
                sids = [sha_file(v) if k == "file" else v for k, v in d["clips"]]
                out[d["name"]] = (sorted(set(sids)), d["layers"])
            self._hand_plays[mod] = out
        return self._hand_plays[mod]

    def clip_rel(self, n, sid) -> str:
        """The mod-relative path a locked file sample is published at."""
        return f"Sounds/{GEN}/{n['id']}/{n['id']}_{sid[:8]}{self.samples.get(sid, {}).get('ext', '')}"

    def grains_xml(self, n, indent) -> list:
        e, pad, out = html.escape, " " * indent, []
        for sid in n["lock"]:
            if sid.startswith("vanilla:folder:"):
                out.append(f'{pad}<li Class="AudioGrain_Folder"><clipFolderPath>{e(sid[15:])}</clipFolderPath></li>')
            elif sid.startswith("vanilla:clip:"):
                out.append(f'{pad}<li Class="AudioGrain_Clip"><clipPath>{e(sid[13:])}</clipPath></li>')
            else:
                clip = self.clip_rel(n, sid)[len("Sounds/"):].rsplit(".", 1)[0]
                out.append(f'{pad}<li Class="AudioGrain_Clip"><clipPath>{e(clip)}</clipPath></li>')
        return out

    def def_doc(self, n) -> str:
        """The generated Defs file of one roster need."""
        p = dict(KIND_DEFAULTS.get(n["kind"], {}))
        p.update(n.get("params") or {})
        top = {k: v for k, v in p.items() if k in SOUNDDEF_FIELDS}
        sub = {k: v for k, v in p.items() if k not in SOUNDDEF_FIELDS}
        e = html.escape
        lines = ['<?xml version="1.0" encoding="utf-8"?>', HEADER, "<Defs>"]
        lines += [f"  <!-- {re.sub(r'-{2,}', '-', e(n['desc']))} -->"] if n.get("desc") else []
        lines += ["  <SoundDef>", f"    <defName>{n['id']}</defName>"]
        lines += [f"    <{k}>{e(str(top[k]))}</{k}>" for k in sorted(top)]
        lines += ["    <subSounds>", "      <li>", "        <grains>"] + self.grains_xml(n, 10) + ["        </grains>"]
        lines += [f"        <{k}>{e(str(sub[k]))}</{k}>" for k in sorted(sub)]
        lines += ["      </li>", "    </subSounds>", "  </SoundDef>", "</Defs>", ""]
        return "\n".join(lines)

    def patch_doc(self, n) -> str:
        """The generated patch of one hand need whose lock differs from what its hand-written def plays."""
        return "\n".join(['<?xml version="1.0" encoding="utf-8"?>', HEADER, "<Patch>",
                          '  <Operation Class="PatchOperationReplace">',
                          f'    <xpath>Defs/SoundDef[defName="{n["id"]}"]/subSounds/li/grains</xpath>',
                          "    <value>", "      <grains>"] + self.grains_xml(n, 8) +
                         ["      </grains>", "    </value>", "  </Operation>", "</Patch>", ""])

    def plan(self):
        """What the mods must hold: -> (want {mod: {rel: sha | text}}, lines, rc). `want` maps each owned path to the
        sample whose bytes go there, or to the text of a generated XML file; None keeps the file as it is."""
        want, lines, rc = {}, [], 0
        hand = self.hand_index()
        mods = {n["mod"] for n in self.needs.values() if n["mod"]}
        for p in list((self.repo / "src").glob(f"*/*/Sounds/{GEN}")) + \
                list((self.repo / "src").glob(f"*/*/Defs/SoundDefs/{GEN}")) + \
                list((self.repo / "src").glob(f"*/*/Patches/{GEN}")):
            mods.add("/".join(p.relative_to(self.repo).parts[:3]))
        for mod in sorted(mods):
            want[mod] = {}
            nomedia, held_media = None, []
            for n in sorted((n for n in self.needs.values() if n["mod"] == mod), key=lambda n: n["id"]):
                if not n["lock"] or n["kind"] not in KIND_DEFAULTS:
                    if n["lock"] and n["kind"] == "song":
                        lines.append(f"SKIP {n['id']} (kind song: publish writes SoundDefs only)")
                    continue
                keep = self.owned_paths(mod, n)
                if n["home"] == "roster":
                    if n["id"] in hand:
                        lines.append(f"CLASH {n['id']} {hand[n['id']]} (a hand-written def: set home=hand)")
                        rc = 1
                        want[mod].update({k: None for k in keep})
                        continue
                    doc = (f"Defs/SoundDefs/{GEN}/{n['id']}.xml", self.def_doc(n))
                else:
                    if nomedia is None:
                        nomedia = self.missing_media(mod)
                    if nomedia:
                        if not held_media:     # one line per mod, not per need: a slim clone holds ~900 hand needs
                            lines.append(f"NOMEDIA {mod}: {nomedia} audio files are not on disk, so its hand needs are "
                                         "not checked (python3 src/RimMandrake/Utils/scratch_clone.py shape . --full)")
                        held_media.append(n["id"])
                        rc = 1
                        want[mod].update({k: None for k in keep})
                        continue
                    plays = self.hand_plays(mod).get(n["id"])
                    if plays is None:
                        lines.append(f"HAND DEF MISSING {n['id']} in {mod}")
                        rc = 1
                        continue
                    if plays[0] == n["lock"]:
                        continue    # the hand-written def already plays the lock
                    if plays[1] > 1:
                        lines.append(f"LAYERED {n['id']} ({plays[1]} subSounds: edit the hand-written def)")
                        rc = 1
                        continue
                    doc = (f"Patches/{GEN}/{n['id']}.xml", self.patch_doc(n))
                files = {self.clip_rel(n, s): s for s in n["lock"] if not is_vanilla(s)}
                miss = [s for rel, s in files.items() if not self.has_bytes(s) and rel not in self.left_out(mod)
                        and not ((self.repo / mod / rel).exists() and sha_file(self.repo / mod / rel) == s)]
                if miss:
                    lines.append(f"NOBYTES {n['id']} {' '.join(short(s) for s in miss)}")
                    rc = 1
                    want[mod].update({k: None for k in keep})
                    continue
                want[mod].update(files)
                want[mod][doc[0]] = doc[1]
        return want, lines, rc

    def owned_paths(self, mod, n) -> list:
        """The paths publish already wrote for one need in one mod."""
        m = self.repo / mod
        out = [f"Defs/SoundDefs/{GEN}/{n['id']}.xml", f"Patches/{GEN}/{n['id']}.xml"]
        d = m / "Sounds" / GEN / n["id"]
        out += [str(p.relative_to(m)).replace(os.sep, "/") for p in d.glob("*")] if d.is_dir() else []
        gone = self.left_out(mod)
        out = [p for p in out if (m / p).exists() or p in gone]
        return out + [p for p in sorted(gone) if p.startswith(f"Sounds/{GEN}/{n['id']}/")]

    def have(self, mod) -> dict:
        """Every path publish owns that exists in the mod now."""
        m, out = self.repo / mod, {}
        for sub in (f"Sounds/{GEN}", f"Defs/SoundDefs/{GEN}", f"Patches/{GEN}"):
            if (m / sub).is_dir():
                for p in (m / sub).glob("**/*"):
                    if p.is_file():
                        out[str(p.relative_to(m)).replace(os.sep, "/")] = p
        return out

    def diff(self, want):
        """-> (writes [(mod, rel, sha|text)], deletes [(mod, rel)]), compared case-folded (Windows)."""
        writes, deletes = [], []
        for mod, files in sorted(want.items()):
            have, gone = self.have(mod), self.left_out(mod)
            fold = {k.lower(): k for k in have}
            for rel, v in sorted(files.items()):
                if v is None:
                    continue
                if rel in gone and v in self.samples:
                    if not self.left_out_is(v, gone[rel]):
                        writes.append((mod, rel, v))
                    continue
                cur = fold.get(rel.lower())
                if cur is None or cur != rel:
                    writes.append((mod, rel, v))
                elif v in self.samples:
                    if sha_file(have[cur]) != v:
                        writes.append((mod, rel, v))
                elif have[cur].read_text(encoding="utf-8") != v:
                    writes.append((mod, rel, v))
            wanted = {k.lower(): k for k in files}
            deletes += [(mod, k) for k in sorted({*have, *gone}) if wanted.get(k.lower()) != k]
        return writes, deletes

    def publish(self, apply=False):
        """-> (lines, changed repo paths, touched mods, rc)."""
        want, lines, rc = self.plan()
        writes, deletes = self.diff(want)
        for mod, rel, v in writes:
            lines.append(f"{'WROTE' if apply else 'WOULD WRITE'} {mod}/{rel}")
        stuck = [(mod, rel) for mod, rel in deletes if rel in self.left_out(mod)]
        deletes = [d for d in deletes if d not in stuck]
        for mod, rel in stuck:
            rc = 1
            lines.append(f"NOT DELETED {mod}/{rel} (git keeps it and this slim clone leaves it off the disk: run "
                         f"python3 src/RimMandrake/Utils/scratch_clone.py shape . --media {mod}, then publish again)")
        for mod, rel in deletes:
            lines.append(f"{'DELETED' if apply else 'WOULD DELETE'} {mod}/{rel}")
        if apply:
            for mod, rel in deletes:
                (self.repo / mod / rel).unlink()
            for mod, rel, v in writes:
                dst = self.repo / mod / rel
                dst.parent.mkdir(parents=True, exist_ok=True)
                tmp = dst.with_name(dst.name + ".tmp")
                if v in self.samples:
                    shutil.copyfile(self.store_path(v), tmp)
                else:
                    tmp.write_text(v, encoding="utf-8")
                os.replace(tmp, dst)
            for mod in {m for m, *_ in writes + deletes}:
                for sub in (f"Sounds/{GEN}", f"Defs/SoundDefs/{GEN}", f"Patches/{GEN}"):
                    root = self.repo / mod / sub
                    if root.is_dir():
                        for d in sorted((p for p in root.glob("**/*") if p.is_dir()), key=lambda p: -len(p.parts)):
                            if not any(d.iterdir()):
                                d.rmdir()
                        if not any(root.iterdir()):
                            root.rmdir()
        changed = [f"{m}/{r}" for m, r, _ in writes] + [f"{m}/{r}" for m, r in deletes]
        return lines, changed, sorted({m for m, *_ in writes + deletes}), rc

    def published(self, n) -> bool:
        """True when the mod holds exactly what publish would write for this need."""
        if not (n["mod"] and n["lock"] and n["kind"] in KIND_DEFAULTS):
            return True
        if n["home"] == "hand":
            if self.missing_media(n["mod"]):
                return True     # not measurable in a slim clone; publish names it NOMEDIA
            plays = self.hand_plays(n["mod"]).get(n["id"])
            if plays and plays[0] == n["lock"]:
                return not self.owned_paths(n["mod"], n)
        m = self.repo / n["mod"]
        doc = (f"Defs/SoundDefs/{GEN}/{n['id']}.xml", self.def_doc(n)) if n["home"] == "roster" else \
            (f"Patches/{GEN}/{n['id']}.xml", self.patch_doc(n))
        if not (m / doc[0]).exists() or (m / doc[0]).read_text(encoding="utf-8") != doc[1]:
            return False
        files = {self.clip_rel(n, s): s for s in n["lock"] if not is_vanilla(s)}
        have = {p for p in self.owned_paths(n["mod"], n) if p.startswith("Sounds/")}
        gone = self.left_out(n["mod"])
        return set(files) == have and all(self.left_out_is(s, gone[r]) if r in gone else sha_file(m / r) == s
                                          for r, s in files.items())

    def status(self, n) -> str:
        if not n["cands"]:
            return "EMPTY"
        if not n["lock"]:
            return "OPEN"
        if not self.published(n):
            return "UNPUBLISHED"
        return "STANDIN" if all(is_vanilla(s) for s in n["lock"]) else "LOCKED"

    # ---- scan-defs --------------------------------------------------------------------------------------------
    def scan_defs(self, d, origin="owned", home=None, strip="", family=None, source_label=None, mod=None,
                  rights=None):
        """Import every SoundDef under d/Defs; -> (lines, counts)."""
        d = Path(d).resolve()
        try:
            in_repo = d.relative_to(self.repo.resolve()).as_posix()
            if in_repo == ".":
                in_repo = None
        except ValueError:
            in_repo = None
        mod_rel = self._norm_mod(mod) if mod is not None else (in_repo or "")
        home = home or ("hand" if in_repo else "roster")
        label = source_label or in_repo or str(d)
        counts = dict(defs=0, new_needs=0, new_cands=0, locks=0, vanilla=0)
        lines = []
        for df in read_defs(d):
            if "error" in df:
                lines.append(df["error"])
                continue
            counts["defs"] += 1
            nid = df["name"][len(strip):] if strip and df["name"].startswith(strip) else df["name"]
            sids = []
            for kind, v in df["clips"]:
                if kind == "file":
                    sids.append(self.put_file(v, origin, f"{label}/{str(v.relative_to(d)).replace(os.sep, '/')}",
                                              rights=rights))
                else:
                    counts["vanilla"] += 1
                    sids.append(self.vanilla(v))
            if nid not in self.needs:
                if any(k.lower() == nid.lower() for k in self.needs):
                    lines.append(f"CASE CLASH {nid}")
                    continue
                params = dict(df["params"])
                kind = "loop" if params.get("sustain", "").lower() == "true" else "oneshot"
                for k, v in KIND_DEFAULTS[kind].items():
                    if params.get(k, "").lower() == v.lower():
                        params.pop(k)
                n = new_need(nid)
                n.update(family=family or guess_family(nid, mod_rel), kind=kind, mod=mod_rel, home=home,
                         desc=df["comment"][:300], params=params if home == "roster" else {})
                self.needs[nid] = n
                self.touch(nid)
                counts["new_needs"] += 1
            n = self.needs[nid]
            new = [s for s in dict.fromkeys(sids) if s not in n["cands"]]
            if new:
                n["cands"] = sorted(set(n["cands"]) | set(sids))
                counts["new_cands"] += len(new)
                self.touch(nid)
            if n["home"] == "hand" and n["mod"] == mod_rel and in_repo and sids and not n["lock"]:
                n["lock"] = sorted(set(sids))
                n["lock_by"] = {"why": f"scan-defs: the hand-written def in {df['file'].relative_to(d)} plays these",
                                "at": now_iso()}
                counts["locks"] += 1
                self.touch(nid)
        return lines, counts

    # ---- check ------------------------------------------------------------------------------------------------
    def check(self):
        faults = []
        for nid, n in sorted(self.needs.items()):
            if n.get("_file", nid) != nid:
                faults.append(f"FILE NAME {n.get('_file')}.json holds id {nid}")
            faults += [f"NO SAMPLE {nid} {short(s)}" for s in n["cands"] if s not in self.samples]
            faults += [f"LOCK NOT CAND {nid} {short(s)}" for s in n["lock"] if s not in n["cands"]]
        _want, lines, _rc = self.plan()
        faults += lines
        writes, deletes = self.diff(_want)
        faults += [f"UNPUBLISHED {m}/{r}" for m, r, _ in writes] + [f"STRAY {m}/{r}" for m, r in deletes]
        nobytes = sum(1 for s in self.samples if not is_vanilla(s) and not self.has_bytes(s))
        return [f for f in faults if not f.startswith("SKIP ")], nobytes


HEADER = "<!-- Generated by ./sound publish from infrastructure/sound/. Change it with ./sound, never by hand. -->"


# ---- page ---------------------------------------------------------------------------------------------------------
# The listening page is a review sheet on the review-sheets template, so serve_gated.py serves it by its non-art route
# and every click saves into <name>.decisions.json (owner, 2026-10-31: pages auto-write as he goes; sheet_live_guard.py).
TEMPLATE = Path.home() / ".claude" / "skills" / "review-sheets" / "assets" / "sheet_template.html"
ART = HERE.parent / "art"
OPTIONS = [
    {"key": "lock", "label": "Lock: the game plays it", "hotkey": "1", "color": "#5ac37f", "counts": "in"},
    {"key": "pass", "label": "Not this one", "hotkey": "2", "color": "#9a9a9a", "counts": "out"},
]
PAGE_CSS = ("<style>.sndneed{font-size:13px;margin:2px 0 6px;padding:4px 8px;border-left:3px solid #888}"
            ".sndrow{display:flex;flex-wrap:wrap;gap:10px;align-items:center;margin:4px 0}.sndrow audio{height:30px}"
            ".sndlk{background:#1d6b33;color:#fff;font:bold 12px sans-serif;padding:2px 7px;border-radius:3px}"
            ".sndnone{color:#999;font-size:12px}</style>\n")
RENDER_JS = r"""<script id="RENDER">
window.itemBody = it => {
  const e = window.esc, s = it.snd || {}, n = s.need;
  const head = n ? `<div class="sndneed"><b>${e(n.status)}</b> &middot; ${e(n.kind)} &middot; ${e(n.mod || 'no mod')}`
    + ` &middot; ${e(n.home)}${n.desc ? `<div>${e(n.desc)}</div>` : ''}</div>` : '';
  const one = src => `<audio controls preload="none" src="${e(src)}"></audio>`;
  const player = s.src ? one(s.src) + (s.alt || []).map(one).join('') + (s.none ? `<span class="sndnone">${e(s.none)}</span>` : '')
    : `<span class="sndnone">${e(s.none || '')}</span>`;
  return head + `<div class="sndrow">${player}${s.locked ? '<span class="sndlk">LOCKED NOW</span>' : ''}</div>`
    + `<div class="effect">${e(it.effect || '')}</div>`;
};
</script>
"""
# One clip per Audio element; a clip that neither loads nor errors is cut off after CLIP_WAIT_MS (a hung decoder would
# otherwise hang the page build; measured 2026-12-19 on Archmagi: 8 clips decoded in 0.7 s, so 20 s is far above any).
CLIP_WAIT_MS = 20000
DECODE_JS = """async (srcs) => { const out = {};
  const one = s => new Promise(res => { const a = new Audio(); let done = false;
    const fin = v => { if (!done) { done = true; a.removeAttribute('src'); a.load(); res(v); } };
    a.preload = 'auto'; a.onloadeddata = () => fin({ok: true, dur: a.duration});
    a.onerror = () => fin({ok: false, err: a.error ? ('code ' + a.error.code + ' ' + (a.error.message || '')) : 'error'});
    setTimeout(() => fin({ok: false, err: 'no answer'}), %d); a.src = s; });
  for (let i = 0; i < srcs.length; i += 16) { const part = srcs.slice(i, i + 16);
    const rs = await Promise.all(part.map(one)); part.forEach((s, k) => out[s] = rs[k]); }
  return out; }""" % CLIP_WAIT_MS


# ---- listen copies: ADPCM WAVs that a browser cannot play --------------------------------------------------------
# KotOR and droid packs ship 4-bit ADPCM WAVs (format 2, MS ADPCM; format 0x11, IMA ADPCM). Chromium plays neither
# (measured 2026-12-19: 20 store samples, MEDIA_ERR_SRC_NOT_SUPPORTED). The page plays a 16-bit PCM copy kept in
# <store>/listen/<id>.wav; the game is always given the original file.
IMA_STEPS = [7, 8, 9, 10, 11, 12, 13, 14, 16, 17, 19, 21, 23, 25, 28, 31, 34, 37, 41, 45, 50, 55, 60, 66, 73, 80, 88,
             97, 107, 118, 130, 143, 157, 173, 190, 209, 230, 253, 279, 307, 337, 371, 408, 449, 494, 544, 598, 658,
             724, 796, 876, 963, 1060, 1166, 1282, 1411, 1552, 1707, 1878, 2066, 2272, 2499, 2749, 3024, 3327, 3660,
             4026, 4428, 4871, 5358, 5894, 6484, 7132, 7845, 8630, 9493, 10442, 11487, 12635, 13899, 15289, 16818,
             18500, 20350, 22385, 24623, 27086, 29794, 32767]
_IMA_INDEX = [-1, -1, -1, -1, 2, 4, 6, 8] * 2
_MS_ADAPT = [230, 230, 230, 230, 307, 409, 512, 614, 768, 614, 512, 409, 307, 230, 230, 230]


def _clamp16(v: int) -> int:
    return -32768 if v < -32768 else 32767 if v > 32767 else v


def _ima_block(b: bytes, ch: int) -> list:
    """One IMA ADPCM block -> interleaved samples. Header per channel: int16 sample, uint8 step index, pad."""
    pred, idx, out = [], [], [[] for _ in range(ch)]
    for c in range(ch):
        p, i, _ = struct.unpack_from("<hBB", b, 4 * c)
        pred.append(p); idx.append(min(i, 88)); out[c].append(p)
    pos = 4 * ch
    while pos + 4 * ch <= len(b):
        for c in range(ch):
            for byte in b[pos:pos + 4]:
                for n in (byte & 15, byte >> 4):
                    step = IMA_STEPS[idx[c]]
                    diff = step >> 3
                    if n & 4:
                        diff += step
                    if n & 2:
                        diff += step >> 1
                    if n & 1:
                        diff += step >> 2
                    pred[c] = _clamp16(pred[c] - diff if n & 8 else pred[c] + diff)
                    idx[c] = max(0, min(88, idx[c] + _IMA_INDEX[n]))
                    out[c].append(pred[c])
            pos += 4
    return [s for frame in zip(*out) for s in frame]


def _ms_block(b: bytes, ch: int, coefs: list) -> list:
    """One MS ADPCM block -> interleaved samples. Header: predictor[ch], delta[ch], sample1[ch], sample2[ch]."""
    if len(b) < 7 * ch:
        return []
    c1, c2, delta, s1, s2 = [], [], [], [], []
    for c in range(ch):
        k = min(b[c], len(coefs) - 1)
        c1.append(coefs[k][0]); c2.append(coefs[k][1])
    o = ch
    for arr in (delta, s1, s2):
        for c in range(ch):
            arr.append(struct.unpack_from("<h", b, o)[0]); o += 2
    out = [s2[c] for c in range(ch)] + [s1[c] for c in range(ch)]
    c = 0
    for byte in b[o:]:
        for n in (byte >> 4, byte & 15):
            pred = (s1[c] * c1[c] + s2[c] * c2[c]) >> 8
            new = _clamp16(pred + (n - 16 if n & 8 else n) * delta[c])
            s2[c], s1[c] = s1[c], new
            delta[c] = max(16, (_MS_ADAPT[n] * delta[c]) >> 8)
            out.append(new)
            c = (c + 1) % ch
    return out


def listen_copy(src: Path, dest: Path) -> bool:
    """Write a 16-bit PCM copy of an MS or IMA ADPCM WAV at dest. False (nothing written) for any other file."""
    try:
        raw = Path(src).read_bytes()
    except OSError:
        return False
    if raw[:4] != b"RIFF" or raw[8:12] != b"WAVE":
        return False
    fmt, data, total, pos = None, None, None, 12
    while pos + 8 <= len(raw):
        cid, size = raw[pos:pos + 4], struct.unpack_from("<I", raw, pos + 4)[0]
        body = raw[pos + 8:pos + 8 + size]
        if cid == b"fmt ":
            fmt = body
        elif cid == b"fact" and len(body) >= 4:
            total = struct.unpack_from("<I", body)[0]
        elif cid == b"data":
            data = body
        pos += 8 + size + (size & 1)
    if not fmt or data is None or len(fmt) < 16:
        return False
    tag, ch, rate, _, align = struct.unpack_from("<HHIIH", fmt)
    if tag not in (2, 0x11) or ch not in (1, 2) or align < 8 * ch:
        return False
    coefs = []
    if tag == 2:
        if len(fmt) < 22:
            return False
        n = struct.unpack_from("<H", fmt, 20)[0]
        coefs = [struct.unpack_from("<hh", fmt, 22 + 4 * i) for i in range(n) if 26 + 4 * i <= len(fmt)]
        if not coefs:
            return False
    pcm = []
    for k in range(0, len(data), align):
        block = data[k:k + align]
        pcm += _ms_block(block, ch, coefs) if tag == 2 else _ima_block(block, ch)
    if total is not None:
        pcm = pcm[:total * ch]
    if not pcm:
        return False
    dest.parent.mkdir(parents=True, exist_ok=True)
    tmp = dest.with_suffix(".tmp")
    with wave.open(str(tmp), "wb") as w:
        w.setnchannels(ch); w.setsampwidth(2); w.setframerate(rate)
        w.writeframes(struct.pack(f"<{len(pcm)}h", *pcm))
    os.replace(tmp, dest)
    return True


# Vanilla clips: RimWorld 1.7 keeps the game's sounds as plain files in its packs (Core <game>/Assets.zip under
# Resources/Sounds/, each DLC <game>/Data/<DLC>/Assets.zip under Sounds/; measured 2026-12-19 on Archmagi). The page
# plays a copy of each in <store>/listen/vanilla/; the game plays its own.
VANILLA_DLC = ("Royalty", "Ideology", "Biotech", "Anomaly", "Odyssey")   # the game's load order, as vanilla_art.py
VANILLA_FOLDER_MAX = 12      # a folder grain can hold dozens of clips; the page shows this many players for it


def game_dir() -> Path:
    if os.environ.get("SOUND_GAME"):
        return Path(os.environ["SOUND_GAME"])
    return Path(os.environ.get("RM_STEAMAPPS") or "/mnt/c/Program Files (x86)/Steam/steamapps") / "common" / "RimWorld"


def vanilla_entries(sid: str, game: Path) -> list:
    """[(zip path, entry)] of the game files a vanilla sample plays, the later pack winning a clip, as in the game.
    [] when no pack is found or none holds it. Case is ignored, as the game ignores it."""
    import zipfile
    kind, ref = sid.split(":", 2)[1:]
    ref = ref.strip("/").lower()
    found = {}
    for zp, prefix in [(game / "Assets.zip", "resources/sounds/")] + \
            [(game / "Data" / d / "Assets.zip", "sounds/") for d in VANILLA_DLC]:
        if not zp.is_file():
            continue
        try:
            names = zipfile.ZipFile(zp).namelist()
        except (OSError, zipfile.BadZipFile):
            continue
        for e in names:
            low = e.lower()
            if not low.startswith(prefix) or not low.endswith(AUDIO_EXTS):
                continue
            rel = low[len(prefix):].rsplit(".", 1)[0]
            # a folder path that names one file plays that file: 1.7 Core's own Tick_Tiny is the folder grain
            # UI/TickTiny over the single Resources/Sounds/UI/TickTiny.ogg (measured 2026-12-19)
            if rel == ref or (kind == "folder" and rel.startswith(ref + "/")):
                found[rel] = (zp, e)
    return [found[k] for k in sorted(found)][:VANILLA_FOLDER_MAX]


def vanilla_listen(store: Path, sid: str, game: Path) -> list:
    """Copy the game files of a vanilla sample to <store>/listen/vanilla/<key>/ and return their store paths."""
    import zipfile
    out = []
    key = hashlib.sha256(sid.encode()).hexdigest()[:16]
    for i, (zp, e) in enumerate(vanilla_entries(sid, game)):
        name = re.sub(r"[^A-Za-z0-9_.-]+", "_", e.rsplit("/", 1)[-1])
        dest = store / "listen" / "vanilla" / key / f"{i:02d}_{name}"
        if not dest.is_file():
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_bytes(zipfile.ZipFile(zp).read(e))
        out.append(dest.relative_to(store).as_posix())
    return out


def browser_libs() -> str:
    """Extra shared libraries for headless Chromium (Archmagi's WSL lacks libasound), or "" when none are kept."""
    if os.environ.get("SOUND_BROWSER_LIBS"):
        return os.environ["SOUND_BROWSER_LIBS"]
    sys.path.insert(0, str(HERE.parent))
    import rmpaths  # noqa: E402
    p = rmpaths.rm_path("browser_libs") / "usr" / "lib" / "x86_64-linux-gnu"
    return str(p) if p.is_dir() else ""


def decode_in_browser(store: Path, rels: list) -> dict:
    """{rel: {"ok": True, "dur": s} | {"ok": False, "err": ..}}: each clip loaded by headless Chromium from a file://
    page in the store, as the owner's browser loads it. Raises RuntimeError when the browser cannot look."""
    try:
        from playwright.sync_api import sync_playwright
    except ImportError as e:
        raise RuntimeError(f"playwright is not installed ({e})")
    env = dict(os.environ)
    libs = browser_libs()
    if libs:
        env["LD_LIBRARY_PATH"] = libs + (":" + env["LD_LIBRARY_PATH"] if env.get("LD_LIBRARY_PATH") else "")
    probe = store / ".decode_probe.html"
    probe.write_text("<!doctype html><title>sound decode probe</title>", encoding="utf-8")
    out = {}
    try:
        with sync_playwright() as pw:
            try:
                br = pw.chromium.launch(env=env)
            except Exception as e:  # noqa: BLE001 - every launch failure is a could-not-look, named
                fix = (" (fix: apt-get download libasound2t64 && dpkg -x libasound2t64_*.deb <rm data root>/browser_libs)"
                       if "libasound" in str(e) else "")
                raise RuntimeError(f"Chromium did not start: {str(e).splitlines()[0][:200]}{fix}")
            try:
                pg = br.new_page()
                pg.goto(probe.resolve().as_uri())
                for i in range(0, len(rels), 256):
                    out.update(pg.evaluate(DECODE_JS, rels[i:i + 256]))
            finally:
                br.close()
    finally:
        probe.unlink(missing_ok=True)
    return out


def audit(r: Roster, needs) -> tuple:
    """(decoded, could_not_look): every candidate's bytes played once in the browser. Results are kept by sample id in
    <store>/decoded.json; the id is the sha256 of the bytes, so a kept result never goes stale."""
    cache_p = r.store / "decoded.json"
    try:
        cache = json.loads(cache_p.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        cache = {}
    want, vanilla, game = {}, {}, game_dir()
    for n in needs:
        for sid in n["cands"]:
            if sid in cache or sid in want or sid in vanilla:
                continue
            if is_vanilla(sid):
                rels = vanilla_listen(r.store, sid, game)
                if rels:
                    vanilla[sid] = rels
                continue
            sp = r.store_path(sid)
            if sp and sp.is_file() and not sp.is_symlink():
                want[sid] = f"{sid[:2]}/{sp.name}"
    if not want and not vanilla:
        return cache, ""
    try:
        res = decode_in_browser(r.store, sorted(set(want.values()) | {x for v in vanilla.values() for x in v}))
    except RuntimeError as e:
        return cache, str(e)
    for sid, rels in vanilla.items():
        vs = [res.get(x) for x in rels]
        if all(v and v.get("ok") for v in vs):
            cache[sid] = {"ok": True, "dur": vs[0].get("dur"), "listen": rels}
        elif all(v for v in vs) and not any(v.get("err") == "no answer" for v in vs):
            bad = next(v for v in vs if not v.get("ok"))
            cache[sid] = {"ok": False, "err": bad.get("err")}
    listen = {}
    for sid, rel in want.items():
        v = res.get(rel)
        if v and not v.get("ok") and v.get("err") != "no answer" and \
                listen_copy(r.store / rel, r.store / "listen" / f"{sid}.wav"):
            listen[sid] = f"listen/{sid}.wav"
    if listen:
        try:
            res.update(decode_in_browser(r.store, sorted(listen.values())))
        except RuntimeError as e:
            return cache, str(e)
    for sid, rel in want.items():
        v = res.get(listen.get(sid, rel))
        if v and (v.get("ok") or v.get("err") != "no answer"):
            cache[sid] = dict(v, listen=listen[sid]) if sid in listen and v.get("ok") else v
    r.store.mkdir(parents=True, exist_ok=True)
    cache_p.write_text(json.dumps(cache, sort_keys=True, indent=0) + "\n", encoding="utf-8")
    silent = sum(1 for sid in want if sid not in cache)
    return cache, (f"{silent} clip(s) gave no answer in {CLIP_WAIT_MS // 1000} s" if silent else "")


USE_RX = re.compile(r"<(\w+)(?:\s[^>]*)?>\s*([A-Za-z0-9_-]+)\s*</\1>")
CS_RX = re.compile(r'"([A-Za-z0-9_-]+)"|\b([A-Za-z_]\w*)\b')   # a string literal, or an identifier (a DefOf field)
SKIP_DIRS = {".git", "obj", "bin", GEN}


def sound_users(repo: Path, ids) -> dict:
    """{need id: ["ThingDef RT_Gun (soundCast)", "patch X.xml (soundCast)", "C# <path>", ...]}: what under src/ names
    each sound. A def's own <defName> and the roster's generated folders do not count. Pure reads."""
    ids, out = set(ids), {}
    src = repo / "src"
    for p in sorted(src.rglob("*.xml")) + sorted(src.rglob("*.cs")):
        if SKIP_DIRS & set(p.relative_to(src).parts):
            continue
        try:
            text = p.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        if p.suffix == ".cs":
            for nid in sorted({m.group(1) or m.group(2) for m in CS_RX.finditer(text)} & ids):
                out.setdefault(nid, []).append(f"C#: {p.relative_to(repo).as_posix()}")
            continue
        if not any(m.group(2) in ids and m.group(1) != "defName" for m in USE_RX.finditer(text)):
            continue
        try:
            root = ET.fromstring(text)
        except ET.ParseError:
            root = None
        if root is None:
            for m in USE_RX.finditer(text):
                if m.group(2) in ids and m.group(1) != "defName":
                    out.setdefault(m.group(2), []).append(f"{p.name} ({m.group(1)})")
            continue
        for top in root:
            if not isinstance(top.tag, str):
                continue
            who = (f"{top.tag} {top.findtext('defName') or top.get('Name') or '?'}" if root.tag == "Defs"
                   else f"patch {p.name}")
            for el in top.iter():
                v = (el.text or "").strip()
                if v in ids and el.tag != "defName" and isinstance(el.tag, str):
                    out.setdefault(v, []).append(f"{who} ({el.tag})")
    return out


def used_line(users: list) -> str:
    """The page's line for a need with no description: what plays it, from sound_users."""
    if not users:
        return ("Nothing under src/ names this sound (no def, patch or C#): vanilla or DLC code may play it by this "
                "name, or nothing plays it.")
    xml = sorted(dict.fromkeys(u for u in users if not u.startswith("C#: ")))
    cs = sorted(dict.fromkeys(u[4:] for u in users if u.startswith("C#: ")))
    parts = (["Played by " + "; ".join(xml[:3]) + (f"; and {len(xml) - 3} more" if len(xml) > 3 else "")] if xml else []) \
        + (["Played from C#: " + ", ".join(cs[:3]) + (f" and {len(cs) - 3} more" if len(cs) > 3 else "")] if cs else [])
    return ". ".join(parts)


def page_items(r: Roster, needs, decoded: dict) -> tuple:
    """(items, looks, dropped): one row per candidate of each need, grouped by need; a row that cannot play is dropped
    and named. looks[row] is the pre-review verdict, None where nothing has looked."""
    items, looks, dropped = [], {}, []
    users = sound_users(r.repo, [n["id"] for n in needs if not n["desc"].strip()])
    for n in sorted(needs, key=lambda n: (n["family"], n["id"])):
        head = {"status": r.status(n), "kind": n["kind"], "mod": n["mod"], "home": n["home"],
                "desc": n["desc"].strip() or used_line(users.get(n["id"], []))}
        for sid in sorted(n["cands"], key=lambda s: (s not in n["lock"], r.samples.get(s, {}).get("name", s), s)):
            s = r.samples.get(sid, {})
            rid = f"{n['id']}|{sid}"
            snd = {"src": "", "locked": sid in n["lock"]}
            if is_vanilla(sid):
                d = decoded.get(sid) or {}
                rels = [x for x in d.get("listen") or [] if (r.store / x).is_file()]
                if d.get("ok") and rels:
                    snd["src"], snd["alt"] = rels[0], rels[1:]
                    snd["none"] = "vanilla: a copy of the game's own file" + (
                        f"s ({len(rels)} players: the game picks one at random)" if len(rels) > 1 else "")
                    look = {"verdict": "OK", "note": f"vanilla: {len(rels)} file(s) copied from the game's packs, "
                                                    f"each plays in Chromium"}
                elif d and not d.get("ok"):
                    dropped.append({"row": rid, "why": f"the game's file does not play in Chromium: {d.get('err')}"})
                    continue
                else:
                    snd["none"] = "vanilla clip: not found in the game's packs here, so it plays only in the game"
                    look = {"verdict": "FLAG", "note": f"vanilla clip not found in the packs under {game_dir()}"}
            else:
                sp = r.store_path(sid)
                if not sp or not sp.is_file():
                    dropped.append({"row": rid, "why": f"no bytes in {r.store} (./sound sync HOST:PATH)"})
                    continue
                if sp.is_symlink():
                    dropped.append({"row": rid, "why": "the stored file is a symlink, which a Windows page cannot follow"})
                    continue
                d = decoded.get(sid)
                if d is not None and not d.get("ok"):
                    dropped.append({"row": rid, "why": f"does not play in Chromium: {d.get('err')}"})
                    continue
                lc = d.get("listen") if d else None
                if lc and not (r.store / lc).is_file():
                    lc = None if not listen_copy(sp, r.store / lc) else lc
                snd["src"] = lc or f"{sid[:2]}/{sp.name}"
                look = None if d is None else {"verdict": "OK", "note": "plays in Chromium" + (
                    f", {d['dur']:.2f} s" if isinstance(d.get("dur"), (int, float)) else "") + (
                    "; through a listen copy (16-bit PCM decoded from its ADPCM; the game gets the original)"
                    if lc else "")}
                if lc:
                    snd["none"] = "listen copy: the browser cannot play ADPCM; the game gets the original"
            if not any(it["group"] == n["id"] for it in items[-1:]):
                snd["need"] = head
            dur = f"{s['dur']:.1f}s" if s.get("dur") else "?s"
            items.append({"id": rid, "group": n["id"], "label": s.get("name") or short(sid), "desc": sid,
                          "effect": f"{s.get('origin', '?')} · {dur} · {short(sid)} · {s.get('source', '')}",
                          "prefill": "lock" if sid in n["lock"] else "pass", "snd": snd})
            looks[rid] = look
    return items, looks, dropped


def merge_decisions(path: Path, stem: str, items) -> list:
    """Write <name>.decisions.json: a row he changed keeps his decision and note; an untouched row follows today's
    pre-fill; a row no longer on the page goes. Returns the rows he had changed that went."""
    try:
        doc = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        doc = None
    if not isinstance(doc, dict) or not isinstance(doc.get("decisions"), dict):
        doc = {"sheetId": stem, "posture": "whitelist", "decidedCount": 0, "frozen": False,
               "reviewStatus": {"state": "prefill"}, "decisions": {}}
    his = lambda e: isinstance(e, dict) and e.get("decision") not in (None, "", e.get("prefill"))  # noqa: E731
    old, new = doc["decisions"], {}
    for it in items:
        e, pre = old.get(it["id"]), it["prefill"]
        if his(e):
            new[it["id"]] = dict(e, prefill=pre)
        elif isinstance(e, dict):
            new[it["id"]] = dict(e, decision=pre, prefill=pre)
        else:
            new[it["id"]] = {"decision": pre, "prefill": pre, "note": ""}
    gone = [rid for rid, e in old.items() if rid not in new and his(e)]
    doc.update(sheetId=stem, decisions=new)
    path.write_text(json.dumps(doc, indent=1, sort_keys=True, ensure_ascii=False) + "\n", encoding="utf-8")
    return gone


def write_page(r: Roster, needs, name: str, by: str = "") -> tuple:
    """Write <store>/<name>.html, its decisions file and its pre-review record. Returns (page, decisions, lines, rc)."""
    if not TEMPLATE.is_file():
        raise Refused(f"NO TEMPLATE {TEMPLATE} (the review-sheets skill)")
    sys.path.insert(0, str(HERE.parent))
    sys.path.insert(0, str(ART))
    import rmpaths  # noqa: E402
    import nonart_sheet  # noqa: E402
    import prereview  # noqa: E402
    stem = re.sub(r"[^A-Za-z0-9_-]+", "_", name).strip("_") or "roster"
    r.store.mkdir(parents=True, exist_ok=True)
    page, dec = r.store / f"{stem}.html", r.store / f"{stem}.decisions.json"
    rec_p = prereview.record_path(page)
    decoded, blind = audit(r, needs)
    items, looks, dropped = page_items(r, needs, decoded)
    if not items:
        raise Refused(f"EMPTY PAGE {stem}: no need here has a candidate that plays")
    shown = {it["group"] for it in items}
    lines = []
    cfg = {
        "sheetId": stem, "title": f"Sound roster: {name}",
        "subtitle": f"{len(shown)} needs · {len(items)} candidates · {sum(it['prefill'] == 'lock' for it in items)} locked now",
        "briefHtml": (
            "<p><b>Listen, then mark.</b> Each block is one sound the game plays (its SoundDef, named in the block's "
            "title), with its status, its mod and what it is for. Play each candidate; mark <b>Lock</b> on the one the "
            "game should play and <b>Not this one</b> on the rest. Several Locks in one block make a variation set: "
            "the game picks one of them at random each time. Your marks save as you click.</p>"
            "<p>A block with no row marked Lock keeps its lock as it is; to take a lock off, say so in a note. When you "
            "are done, tell the Conductor; <code>./sound enact " + html.escape(rmpaths.to_win(dec)) + " --publish "
            "--deploy</code> locks your picks and puts them in the game.</p>"
            "<p>A vanilla candidate plays from a copy of the game's own file; several players on one row are a "
            "folder, of which the game picks one at random each time.</p>"),
        "criterion": "Needs by family, then by name; in each need the sample locked today first, then by name.",
        "invented": ["Pre-fill: each sample locked today is pre-marked Lock; every other candidate is pre-marked "
                     "Not this one."],
        "posture": {"mode": "whitelist", "explain": "Lock = the game plays it for that need. A need with no Lock "
                                                    "keeps what it has."},
        "options": OPTIONS, "groupLabel": "need", "media": False, "trueSize": "optional",
        "decisionsFile": dec.name, "decisionsPath": rmpaths.to_win(dec), "sheetPath": rmpaths.to_win(page),
    }
    doc = TEMPLATE.read_text(encoding="utf-8")
    for block, payload in (("CONFIG", json.dumps(cfg, indent=1, ensure_ascii=False)),
                           ("ITEMS", json.dumps(items, indent=0, ensure_ascii=False))):
        doc, k = re.subn(r'(<script id="%s" type="application/json">)(.*?)(</script>)' % block,
                         lambda m: m.group(1) + "\n" + payload.replace("</", "<\\/") + "\n" + m.group(3), doc, count=1,
                         flags=re.S)
        if k != 1:
            raise Refused(f"TEMPLATE CHANGED {TEMPLATE}: no {block} block")
    marker = "-->\n\n<script>\n\"use strict\";"
    if marker not in doc or doc.count("</style>\n</head>") != 1:
        raise Refused(f"TEMPLATE CHANGED {TEMPLATE}: cannot place the RENDER hook or the style")
    doc = doc.replace(marker, "-->\n" + RENDER_JS + "\n<script>\n\"use strict\";", 1)
    doc = doc.replace("</style>\n</head>", "</style>\n" + PAGE_CSS + "</head>", 1)
    doc = doc.replace("<title>Review sheet</title>", f"<title>Sound roster: {html.escape(name)}</title>", 1)
    page.write_text(nonart_sheet.declare(doc), encoding="utf-8")
    gone = merge_decisions(dec, stem, items)
    if gone:
        lines.append(f"GONE {len(gone)} of his marks were on rows no longer on the page: " + " ".join(gone[:5]))
    empty = sum(1 for n in needs if not n["cands"])
    nlook = sum(1 for v in looks.values() if v is None)
    by = by or (f"seat:{os.environ['RIMFLOW_SEAT']}" if os.environ.get("RIMFLOW_SEAT") else "")
    rc = 0
    if blind or nlook:
        rec_p.unlink(missing_ok=True)
        lines.append(f"COULD NOT LOOK at {nlook} candidate(s): {blind or 'not decoded'}; no pre-review record, so "
                     f"serve_gated.py refuses the page")
        rc = 1
    elif not by:
        rec_p.unlink(missing_ok=True)
        lines.append("NO RECORD: pass --by seat:<SEAT>|judge:<model> (or set RIMFLOW_SEAT) to write the pre-review record")
        rc = 1
    else:
        n_ok = sum(1 for v in looks.values() if v["verdict"] == "OK")
        caught = (f"every candidate was played once in headless Chromium from this folder: {n_ok} play, "
                  f"{len(looks) - n_ok} flagged (vanilla clips not found in the game's packs here), "
                  f"{len(dropped)} dropped as broken (listed under dropped). Nobody listened: how they sound is yours "
                  f"to judge.")
        rec = {"sheet": page.name, "looked_by": by, "when": now_iso(), "caught": caught,
               "criteria": list(prereview.CRITERIA),
               "rows": {it["id"]: dict(looks[it["id"]], fp=prereview.fingerprint(it)) for it in items},
               "dropped": dropped}
        rec_p.write_text(json.dumps(rec, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    lines.insert(0, f"PAGE {rmpaths.to_win(page)} ({len(shown)} needs, {len(items)} candidates; {len(dropped)} dropped, "
                    f"{empty} need(s) with no candidate left off)")
    lines.append(f"SERVE python3 src/RimMandrake/Utils/art/serve_gated.py --no-open --sheet {page} --decisions {dec}")
    return page, dec, lines, rc


# ---- CLI ----------------------------------------------------------------------------------------------------------
def filt(r: Roster, text=None, family=None, mod=None, status=None):
    out = []
    for nid in sorted(r.needs):
        n = r.needs[nid]
        if text and text.lower() not in (nid + " " + n["desc"]).lower():
            continue
        if family and n["family"] != family:
            continue
        if mod and mod.lower() not in n["mod"].lower():
            continue
        if status and r.status(n) != status.upper():
            continue
        out.append(n)
    return out


def need_line(r, n, st=None) -> str:
    lk = " ".join(short(s) for s in n["lock"][:3]) + (" +" if len(n["lock"]) > 3 else "")
    return (f"{st or r.status(n):<11} {n['id']}  c{len(n['cands'])} {('L ' + lk) if lk else '-'}  "
            f"{n['family']} {n['mod'].rsplit('/', 1)[-1] or '-'}{' hand' if n['home'] == 'hand' else ''}")


def do_publish(r: Roster, apply, dep) -> int:
    lines, changed, mods, rc = r.publish(apply=apply)
    for ln in lines:
        print(ln)
    print(f"publish: {len(changed)} file(s) {'changed' if apply else 'would change'} in {len(mods)} mod(s)"
          + ("" if apply else " (dry run; --apply writes)"))
    if apply and changed:
        print("land: ./publish -m 'sound: publish' -- infrastructure/sound " + " ".join(mods))
    if apply and dep:
        if changed:
            print("deploy copies the working tree; commit first so a deleted clip leaves the game too")
        for mod in mods:
            p = subprocess.run([sys.executable, str(r.repo / "src/RimMandrake/Utils/deploy_custom_mods.py"), "--mod",
                                mod.rsplit("/", 1)[-1], "--apply"], capture_output=True, text=True,
                               timeout=3600)   # a hung copy into the game folder; one mod's deploy takes minutes at most
            print(f"DEPLOY {mod} rc={p.returncode} {(p.stdout.strip().splitlines() or [''])[-1]}")
            rc = rc or p.returncode
    return rc


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="sound", add_help=False)
    sp = ap.add_subparsers(dest="cmd")
    for name in ("ls", "page"):
        p = sp.add_parser(name)
        p.add_argument("text", nargs="?"); p.add_argument("--family"); p.add_argument("--mod")
        p.add_argument("--status")
        if name == "page":
            p.add_argument("--name"); p.add_argument("--by")
    p = sp.add_parser("show"); p.add_argument("need")
    p = sp.add_parser("need"); p.add_argument("op", choices=("add", "set", "mv", "rm")); p.add_argument("id")
    p.add_argument("pairs", nargs="*"); p.add_argument("--family", default=""); p.add_argument("--kind", default="oneshot")
    p.add_argument("--mod", default=""); p.add_argument("--home", default="roster"); p.add_argument("--desc", default="")
    p.add_argument("--ref", default="")
    for name in ("add", "lock"):
        p = sp.add_parser(name); p.add_argument("need"); p.add_argument("refs", nargs="*")
        p.add_argument("--origin"); p.add_argument("--from", dest="parents", nargs="*", default=[])
        p.add_argument("--rights"); p.add_argument("--source"); p.add_argument("--note")
        if name == "lock":
            for k in AUTH:
                if k != "sheet":
                    p.add_argument("--" + k.replace("_", "-"), dest=k)
            p.add_argument("--publish", action="store_true"); p.add_argument("--deploy", action="store_true")
    p = sp.add_parser("rm"); p.add_argument("need"); p.add_argument("refs", nargs="+")
    p = sp.add_parser("unlock"); p.add_argument("need")
    for name in ("publish", "enact"):
        p = sp.add_parser(name)
        if name == "enact":
            p.add_argument("file"); p.add_argument("--publish", action="store_true")
        else:
            p.add_argument("--apply", action="store_true")
        p.add_argument("--deploy", action="store_true")
    sp.add_parser("check")
    p = sp.add_parser("verdict"); p.add_argument("verdict"); p.add_argument("refs", nargs="+"); p.add_argument("--at", default="")
    p.add_argument("--where", default=""); p.add_argument("--owner-said", dest="owner_said", default="")
    p.add_argument("--per-ruling", dest="per_ruling", default=""); p.add_argument("--why", default="")
    p = sp.add_parser("noise"); p.add_argument("text", nargs="?"); p.add_argument("--mod")
    p = sp.add_parser("scan-defs"); p.add_argument("dir"); p.add_argument("--origin", default="owned")
    p.add_argument("--rights"); p.add_argument("--home"); p.add_argument("--strip", default="")
    p.add_argument("--family"); p.add_argument("--source-label"); p.add_argument("--mod")
    p = sp.add_parser("samples"); p.add_argument("text", nargs="?"); p.add_argument("--origin")
    p = sp.add_parser("sync"); p.add_argument("source")
    p = sp.add_parser("log"); p.add_argument("need")
    sp.add_parser("where"); sp.add_parser("help")
    a = ap.parse_args(argv)
    if a.cmd in (None, "help"):
        print(__doc__.split("\n\n", 1)[1].rstrip())
        return 0
    try:
        return run(a)
    except Refused as e:
        print(f"REFUSED {e}")
        return 2


def run(a) -> int:
    r = Roster()
    kw = lambda: dict(origin=a.origin, source=a.source, note=a.note, parents=a.parents, rights=a.rights)  # noqa: E731
    if a.cmd == "ls":
        counts = {}
        rows = filt(r, a.text, a.family, a.mod, a.status)
        for n in rows:
            st = r.status(n)
            counts[st] = counts.get(st, 0) + 1
            print(need_line(r, n, st))
        print(f"needs {len(rows)}: " + ", ".join(f"{s} {counts.get(s, 0)}" for s in STATUSES))
    elif a.cmd == "show":
        n = r.need(a.need)
        lb = " ".join(f"{k}={v}" for k, v in sorted(n["lock_by"].items()))
        print(need_line(r, n) + (f"  [{lb}]" if lb else "") + (f"  -- {n['desc']}" if n["desc"] else ""))
        for sid in sorted(n["cands"], key=lambda s: (s not in n["lock"], s)):
            s = r.samples.get(sid, {})
            dur = f"{s['dur']:.1f}s" if s.get("dur") else "?s"
            print(f"{'*' if sid in n['lock'] else ' '} {short(sid):<8} {s.get('origin', '?'):<9} {dur:>6} "
                  f"{s.get('name', '')}{'' if r.has_bytes(sid) or is_vanilla(sid) else '  (no bytes here)'}"
                  + (f"  [{s['heard']['verdict']} {s['heard'].get('at', '')[:10]}]" if s.get("heard") else ""))
    elif a.cmd == "need":
        if a.op == "add":
            n = r.need_add(a.id, a.family, a.kind, a.mod, a.home, a.desc, a.ref); r.save(); print(f"ADDED {n['id']}")
        elif a.op == "set":
            n = r.need_set(a.id, a.pairs); r.save(); print(need_line(r, n))
        elif a.op == "mv":
            if len(a.pairs) != 1:
                raise Refused("need mv OLD NEW")
            n = r.need_mv(a.id, a.pairs[0]); r.save(); print(f"MOVED {a.id} -> {n['id']}")
        else:
            r.need_rm(a.id); r.save(); print(f"REMOVED {a.id}")
    elif a.cmd == "add":
        new = r.add(a.need, a.refs, **kw())
        r.save(); print("\n".join(r.door_lines + [f"ADDED {r.need(a.need)['id']} +{len(new)} " + " ".join(short(s) for s in new)]))
    elif a.cmd == "rm":
        sids, unlocked = r.rm(a.need, a.refs)
        r.save(); print(f"REMOVED {r.need(a.need)['id']} " + " ".join(short(s) for s in sids) +
                        (" (lock changed)" if unlocked else ""))
    elif a.cmd == "lock":
        n = r.lock(a.need, a.refs, {k: getattr(a, k, None) for k in AUTH}, **kw())
        r.save(); print("\n".join(r.door_lines + [f"LOCKED {n['id']} " + " ".join(short(s) for s in n["lock"])]))
        if a.publish or a.deploy:
            return do_publish(r, True, a.deploy)
    elif a.cmd == "unlock":
        n = r.unlock(a.need); r.save(); print(f"UNLOCKED {n['id']}")
    elif a.cmd == "publish":
        return do_publish(r, a.apply, a.deploy)
    elif a.cmd == "check":
        faults, nobytes = r.check()
        for f in faults:
            print(f)
        print(f"check: {len(faults)} fault(s); {len(r.needs)} needs, {len(r.samples)} samples, "
              f"{nobytes} without bytes in {r.store}")
        return 1 if faults else 0
    elif a.cmd == "verdict":
        sids, changed = r.verdict(a.refs, a.verdict, a.at, a.where, a.owner_said, a.per_ruling, a.why)
        r.save()
        for nid in changed:
            print(f"OFF THE LOCK {need_line(r, r.needs[nid])}")
        print(f"verdict {a.verdict}: {len(sids)} sample(s), {len(changed)} lock(s) changed"
              + ("; ./sound publish --apply takes the clips out of the mods" if changed else ""))
    elif a.cmd == "noise":
        lines, c = r.noise_census(filt(r, a.text, None, a.mod, None))
        for ln in lines:
            print(ln)
        print(f"noise: {c['over']} clip(s) that a mod plays break the clean-sound rule; {c['measured']} measured, "
              f"{c['declared']} over the limit in a need that names its real noise, {c['not_read']} NOT READ (no bytes "
              f"here or no decode: no finding about them)")
        return 1 if lines else 0
    elif a.cmd == "page":
        rows = filt(r, a.text, a.family, a.mod, a.status)
        _, _, lines, rc = write_page(r, rows, a.name or a.text or a.family or a.mod or a.status or "roster", a.by or "")
        for ln in lines:
            print(ln)
        return rc
    elif a.cmd == "enact":
        raw = Path(a.file).read_bytes()
        try:
            doc = json.loads(raw)
        except ValueError as e:
            raise Refused(f"NOT JSON {a.file} ({e})")
        dec = doc.get("decisions") if isinstance(doc, dict) else None
        if not isinstance(dec, dict):
            raise Refused(f"NOT DECISIONS {a.file} (no 'decisions' object; it is the <name>.decisions.json of ./sound page)")
        keep = r.db / "decisions" / f"{hashlib.sha256(raw).hexdigest()[:12]}.json"
        keep.parent.mkdir(parents=True, exist_ok=True)
        keep.write_bytes(raw)
        sheet = str(keep.relative_to(r.repo)) if r.repo in keep.parents else str(keep)
        picks, marked, notes = {}, {}, []
        for rid, v in sorted(dec.items()):
            nid, _, sid = rid.partition("|")
            if not sid or not isinstance(v, dict):
                continue
            marked.setdefault(nid, set()).add(sid)
            if v.get("decision") == "lock":
                picks.setdefault(nid, []).append(sid)
            if str(v.get("note") or "").strip():
                notes.append(f"NOTE {nid} {short(sid)}: {str(v['note']).strip()}")
        k = {"locked": 0, "unchanged": 0, "left": 0, "skipped": 0}
        for nid in sorted(marked):
            if nid not in r.needs:
                print(f"SKIP {nid} (no longer in the roster)"); k["skipped"] += 1
                continue
            n = r.needs[nid]
            want = sorted(set(picks.get(nid, [])))
            if not want:
                if n["lock"]:   # every row marked Not this one: a lock is taken off only by `unlock`, never by omission
                    print(f"LEFT {nid} (no row marked Lock; its lock stays: ./sound unlock {nid} takes it off)")
                    k["left"] += 1
                continue
            if want == sorted(n["lock"]):
                k["unchanged"] += 1
                continue
            n = r.lock(nid, want, {"sheet": sheet})
            print(f"LOCKED {n['id']} " + " ".join(short(s) for s in n["lock"])); k["locked"] += 1
        r.save()
        for ln in notes:
            print(ln)
        print(f"enact {sheet}: " + ", ".join(f"{v} {kk}" for kk, v in k.items()) + f", {len(notes)} note(s)")
        if a.publish or a.deploy:
            return do_publish(r, True, a.deploy)
    elif a.cmd == "scan-defs":
        lines, c = r.scan_defs(a.dir, a.origin, a.home, a.strip, a.family, a.source_label, a.mod, a.rights)
        r.save()
        for ln in lines:
            print(ln)
        print(f"scan-defs {a.dir}: {c['defs']} defs, {c['new_needs']} new needs, {c['new_cands']} new candidates, "
              f"{c['locks']} locks set, {c['vanilla']} vanilla clips")
    elif a.cmd == "samples":
        k = 0
        for sid in sorted(r.samples):
            s = r.samples[sid]
            if (a.origin and s["origin"] != a.origin) or \
                    (a.text and a.text.lower() not in (s["name"] + " " + s.get("source", "")).lower()):
                continue
            k += 1
            dur = f"{s['dur']:.1f}s" if s.get("dur") else "?s"
            print(f"{short(sid):<8} {s['origin']:<9} {dur:>6} {s['name']}  {s.get('source', '')}")
        print(f"samples {k}")
    elif a.cmd == "sync":
        r.store.mkdir(parents=True, exist_ok=True)
        # the bytes only: pages, their decisions and records belong to the machine that serves them
        p = subprocess.run(["rsync", "-a", "--ignore-existing", "--exclude", "pages/", "--exclude", "/*.html",
                            "--exclude", "/*.json", "--exclude", "/*.js", a.source.rstrip("/") + "/",
                            str(r.store) + "/"], timeout=7200)   # a dead link; a full store (1-2 GB) copies in minutes
        print(f"sync {a.source} -> {r.store}: rc={p.returncode}")
        return p.returncode
    elif a.cmd == "log":
        n = r.need(a.need)
        rel = (r.needs_dir / f"{n['id']}.json").relative_to(r.repo)
        p = subprocess.run(["git", "-C", str(r.repo), "log", "--follow", "--format=%h %ad %s", "--date=short", "--",
                            str(rel)], capture_output=True, text=True, timeout=600)   # a hung git; runs take <1 s
        print(p.stdout.rstrip() or f"no commits yet for {n['id']}")
    elif a.cmd == "where":
        nob = sum(1 for s in r.samples if not is_vanilla(s) and not r.has_bytes(s))
        print(f"record {r.db} ({len(r.needs)} needs, {len(r.samples)} samples); store {r.store} "
              f"({nob} samples without bytes here)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
