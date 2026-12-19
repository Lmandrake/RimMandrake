#!/usr/bin/env python3
"""roster.py — the sound roster: every sound the game needs, the samples that may play for it, and the one it plays.

Design and promises: design/specs/2026-12-19-sound-roster/boundary.md. Run it as `./sound` from the repo root.

    ./sound ls [TEXT] [--family F] [--mod M] [--status S]   one line per need, then one count line
    ./sound show NEED                                       the need, then one line per candidate (* = locked)
    ./sound need add ID --family F [--kind oneshot|loop|song] [--mod M] [--home roster|hand] [--desc ..] [--ref ..]
    ./sound need set ID key=value...                        family kind mod home desc ref param.<field> (empty drops)
    ./sound need mv OLD NEW                                 rename (the need file moves; `was` keeps OLD)
    ./sound need rm ID                                      the need goes; its samples stay
    ./sound add NEED FILE|SAMPLE... [--origin owned|remix|generated] [--from SAMPLE...] [--rights R] [--source ..]
    ./sound rm NEED SAMPLE...                               detach (also from the lock); the sample stays
    ./sound lock NEED SAMPLE|FILE... [--owner-said|--by-card|--per-ruling|--why ".."] [--publish] [--deploy]
    ./sound unlock NEED
    ./sound publish [--apply] [--deploy]                    write every lock into the mods; dry run unless --apply
    ./sound check                                           faults of the record and of what the mods hold
    ./sound page [TEXT] [--family F] [--mod M] [--status S] [--name N] [--open]   the listening page
    ./sound enact DECISIONS.json [--publish] [--deploy]     lock the picks saved from the page
    ./sound scan-defs DIR [--origin O] [--rights R] [--home H] [--strip PREFIX] [--family F] [--mod M] [--source-label L]
    ./sound samples [TEXT] [--origin O]                     one line per sample
    ./sound sync RSYNC_SOURCE                               copy missing store bytes, e.g. host:/path/soundstore
    ./sound log NEED | where | help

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
REPO_DEFAULT = HERE.parents[3]
SCHEMA = 1
AUDIO_EXTS = (".wav", ".ogg", ".mp3")
ORIGINS = ("owned", "remix", "generated", "vanilla")
KINDS = ("oneshot", "loop", "song")
HOMES = ("roster", "hand")
AUTH = ("owner_said", "by_card", "per_ruling", "sheet", "why")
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
        self._hand_index, self._hand_plays, self._nomedia = None, {}, {}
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
            else:
                raise Refused(f"BAD KEY {k} (family kind mod home desc ref param.<field>)")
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

    def add(self, nid, refs, **kw):
        n = self.need(nid)
        sids = [self.resolve(r, **kw) for r in refs]
        new = [s for s in dict.fromkeys(sids) if s not in n["cands"]]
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
                miss = [s for rel, s in files.items() if not self.has_bytes(s)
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
        return [p for p in out if (m / p).exists()]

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
            have = self.have(mod)
            fold = {k.lower(): k for k in have}
            for rel, v in sorted(files.items()):
                if v is None:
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
            deletes += [(mod, k) for k in sorted(have) if wanted.get(k.lower()) != k]
        return writes, deletes

    def publish(self, apply=False):
        """-> (lines, changed repo paths, touched mods, rc)."""
        want, lines, rc = self.plan()
        writes, deletes = self.diff(want)
        for mod, rel, v in writes:
            lines.append(f"{'WROTE' if apply else 'WOULD WRITE'} {mod}/{rel}")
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
        return set(files) == have and all(sha_file(m / r) == s for r, s in files.items())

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
PAGE_JS = r"""
const KEY='soundroster:'+document.title;
const picks=JSON.parse(localStorage.getItem(KEY)||'{}');
function count(){document.getElementById('npicks').textContent=Object.keys(picks).length;}
document.querySelectorAll('input[type=radio]').forEach(r=>{ const p=picks[r.name];
  if(p&&p[0]===r.value){r.checked=true;}
  r.addEventListener('change',()=>{ if(r.value){picks[r.name]=[r.value];} else {delete picks[r.name];}
    localStorage.setItem(KEY,JSON.stringify(picks)); count(); });});
count();
document.getElementById('save').onclick=()=>{ const b=new Blob([JSON.stringify({page:document.title,
  made:new Date().toISOString(),picks:picks},null,1)],{type:'application/json'}); const a=document.createElement('a');
  a.href=URL.createObjectURL(b); a.download='sound_decisions.json'; a.click(); };
"""


def write_page(r: Roster, needs, name: str) -> Path:
    pages = r.store / "pages"
    pages.mkdir(parents=True, exist_ok=True)
    e = html.escape
    out = ["<!doctype html><html><head><meta charset='utf-8'>", f"<title>sound roster: {e(name)}</title>",
           "<!-- sheet-kind: non-art -->",
           "<style>body{font:14px system-ui;margin:1em 2em}h2{margin-top:1.5em;border-bottom:1px solid #999}"
           ".need{margin:.8em 0;padding:.4em;background:#f6f6f6}.c{display:flex;gap:.8em;align-items:center}"
           ".lk{color:#060;font-weight:bold}.s{color:#666;font-size:12px}audio{height:28px}"
           "#bar{position:sticky;top:0;background:#fff;padding:.4em;border-bottom:1px solid #ccc}</style></head><body>",
           f"<div id='bar'><b>Sound roster: {e(name)}</b> &middot; {len(needs)} needs &middot; picks: "
           "<span id='npicks'>0</span> <button id='save'>Save decisions</button> <span class='s'>then: "
           "./sound enact sound_decisions.json --publish</span></div>"]
    fam = None
    for n in sorted(needs, key=lambda n: (n["family"], n["id"])):
        if n["family"] != fam:
            fam = n["family"]
            out.append(f"<h2>{e(fam or '(no family)')}</h2>")
        out.append(f"<div class='need' id='{e(n['id'])}'><b>{e(n['id'])}</b> <span class='s'>{r.status(n)} &middot; "
                   f"{e(n['kind'])} &middot; {e(n['mod'] or 'no mod')} &middot; {e(n['home'])}</span>"
                   f"<div class='s'>{e(n['desc'])}</div>"
                   f"<div class='c'><label><input type='radio' name='{e(n['id'])}' value=''> no pick</label></div>")
        for sid in sorted(n["cands"], key=lambda s: (s not in n["lock"], r.samples.get(s, {}).get("name", s), s)):
            s = r.samples.get(sid, {})
            sp = r.store_path(sid)
            if is_vanilla(sid):
                player = "<span class='s'>vanilla clip: plays in the game only</span>"
            elif sp and sp.exists():
                player = f"<audio controls preload='none' src='{e(os.path.relpath(sp, pages).replace(os.sep, '/'))}'></audio>"
            else:
                player = "<span class='s'>no bytes in this store</span>"
            dur = f"{s['dur']:.1f}s" if s.get("dur") else "?s"
            tag = "<span class='lk'>LOCKED</span>" if sid in n["lock"] else ""
            out.append(f"<div class='c'><label><input type='radio' name='{e(n['id'])}' value='{e(sid)}'> pick</label>"
                       f"{player}{tag}<span>{e(s.get('name', ''))}</span><span class='s'>{e(s.get('origin', '?'))} "
                       f"&middot; {dur} &middot; {e(short(sid))} &middot; {e(s.get('source', ''))}</span></div>")
        out.append("</div>")
    out.append(f"<script>{PAGE_JS}</script></body></html>\n")
    path = pages / f"{re.sub(r'[^A-Za-z0-9_-]+', '_', name).strip('_') or 'roster'}.html"
    path.write_text("\n".join(out), encoding="utf-8")
    return path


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
            p.add_argument("--name"); p.add_argument("--open", action="store_true")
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
                  f"{s.get('name', '')}{'' if r.has_bytes(sid) or is_vanilla(sid) else '  (no bytes here)'}")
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
        r.save(); print(f"ADDED {r.need(a.need)['id']} +{len(new)} " + " ".join(short(s) for s in new))
    elif a.cmd == "rm":
        sids, unlocked = r.rm(a.need, a.refs)
        r.save(); print(f"REMOVED {r.need(a.need)['id']} " + " ".join(short(s) for s in sids) +
                        (" (lock changed)" if unlocked else ""))
    elif a.cmd == "lock":
        n = r.lock(a.need, a.refs, {k: getattr(a, k, None) for k in AUTH}, **kw())
        r.save(); print(f"LOCKED {n['id']} " + " ".join(short(s) for s in n["lock"]))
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
    elif a.cmd == "page":
        rows = filt(r, a.text, a.family, a.mod, a.status)
        path = write_page(r, rows, a.name or a.text or a.family or a.mod or a.status or "roster")
        sys.path.insert(0, str(HERE.parent))
        import rmpaths  # noqa: E402
        print(f"PAGE {rmpaths.to_win(path)} ({len(rows)} needs)")
        if a.open:
            subprocess.run([sys.executable, str(r.repo / "src/RimMandrake/Utils/open_front.py"), str(path)],
                           timeout=300)   # a hung Windows shell; opening a page takes seconds
    elif a.cmd == "enact":
        raw = Path(a.file).read_bytes()
        keep = r.db / "decisions" / f"{hashlib.sha256(raw).hexdigest()[:12]}.json"
        keep.parent.mkdir(parents=True, exist_ok=True)
        keep.write_bytes(raw)
        for nid, sids in sorted((json.loads(raw).get("picks") or {}).items()):
            if sids:
                n = r.lock(nid, sids, {"sheet": str(keep.relative_to(r.repo)) if r.repo in keep.parents else str(keep)})
                print(f"LOCKED {n['id']} " + " ".join(short(s) for s in n["lock"]))
        r.save()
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
        p = subprocess.run(["rsync", "-a", "--ignore-existing", "--exclude", "pages/", a.source.rstrip("/") + "/",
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
