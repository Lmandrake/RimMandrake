#!/usr/bin/env python3
"""wake_words.py: what the owner said since the previous wake, printed by a program at the Conductor's wake.

Item RIMMANDRAKE_SHOW_HIS_WORDS_AT_WAKE_FRESH_WINDOW_DENIED_A_MOD_PASS. Page:
design/specs/2026-11-23-wake-his-words/boundary.md. Tests: selftest_wake_words.py (one per promise) and
acceptance/wake_his_words_accept.py (the item's acceptance test).

The failure (2026-11-23): the Conductor window restarted at its 400k limit with no handoff. His "GSS walk full pass.
Looks great!" was on the OWNER shard; the wake printed none of his words, and the fresh window read a stale note and
told him the mod was not passed. A window at its context limit is the least reliable author, so nothing here is
written by a model: every line comes from records that already exist (the OWNER shard, the stage records, the hold
list, the window transcripts).

`seat_restart.py wake` calls Wake(...).first() before any other line, .sections() after the old window's last reply,
and .stamp() at its end. Every section keeps four answers apart: UNMEASURED (could not look, cause named), FAILED (the
code raised, cause named), "looked: none", and a list. A section that cannot look never stops the others.

No text cut and no count cap anywhere: his words are printed whole. The only number that shapes output is GROUP_AT
(a layout choice: above it, section 1 groups by item; every event is still printed).
"""
import datetime
import glob
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import seat_restart as SR  # noqa: E402

try:
    from zoneinfo import ZoneInfo
    PAC = ZoneInfo("America/Los_Angeles")
except Exception:                                   # noqa: BLE001 - no tz database: say UTC, never a wrong offset
    PAC = None

SHARDS = os.path.join("infrastructure", "state", "ledger", "events")
CONCEPTS = os.path.join("design", "concepts")
RECORD = os.path.join("version", "stage_record.json")
GROUP_AT = 30           # layout only: more of his words than this print grouped by item, every one still printed
MATCH_BEFORE_S = 3600   # an event up to 1 h older than the message may hold it: the probe's rule (probe_his_words.py);
#                         a message typed while the window was mid-turn is stamped when it is delivered, after the
#                         window may already have recorded it
WORD_FIELDS = ("ownerSaid", "byCard")
ECHO_FIELDS = ("ownerSaid", "text", "why", "title", "byCard", "reason")
STAGE_LINE = {"intake": "Intake, ideas waiting", "designer": "Stage 1, the Designer", "preflight": "Stage 2, preflight",
              "offline_build": "Stage 3, offline build", "blind_challenge": "Stages 4 and 5, the blind challenge",
              "in_game": "Stage 6, in-game acceptance", "pre_human": "Stage 7, the walk brief",
              "his_walk": "Stage 8, his live walk", "passed": "Version passed"}


def pac(t):
    """epoch -> '2026-11-22 9:56 PM PST' (local Pacific, the owner's clock)."""
    if t is None:
        return "(no time)"
    d = datetime.datetime.fromtimestamp(t, PAC) if PAC else datetime.datetime.utcfromtimestamp(t)
    return "%s %s %s" % (d.strftime("%Y-%m-%d"), d.strftime("%I:%M %p").lstrip("0"), d.strftime("%Z") if PAC else "UTC")


class Unmeasured(Exception):
    """Could not look. The message is the cause, said to the reader by name."""


# ---- normalising and matching (the probe's rule, src/RimMandrake/Utils/probe_his_words.py) ---

def norm(s):
    s = re.sub(r"<system-reminder>.*?</system-reminder>", " ", str(s or ""), flags=re.S)
    s = re.sub(r"\[Image #\d+\]", " ", s)
    s = s.replace("\u2019", "'").replace("\u201c", '"').replace("\u201d", '"')
    return re.findall(r"[a-z0-9']+", s.lower())


def grams(w, n=5):
    return {tuple(w[i:i + n]) for i in range(max(0, len(w) - n + 1))}


def _near_run(words, other):
    """A message under five words is matched when its words, joined, are within a typo of a run of as many words in
    `other` (difflib ratio >= 0.85; 'Thin outlien' matches 'thin outline')."""
    import difflib
    flat, k = " ".join(words), len(words)
    for i in range(max(1, len(other) - k + 1)):
        run = " ".join(other[i:i + k])
        if run == flat or difflib.SequenceMatcher(None, flat, run).ratio() >= 0.85:
            return True
    return False


def home_of(words, said, echoes):
    """-> ("QUOTED", event) | ("ECHOED", event) | (None, None) for one typed message's normalised words.
    said: [(event, its ownerSaid words)] in the time window; echoes: [(event, words of all ECHO_FIELDS)].
    QUOTED, the owner-said match: an ownerSaid holds >= half of the message's 5-word runs, or a quote of 5+ words lies
    (>= 80% of its runs) inside the message, or (a message under five words) a run of the quote is within a typo of it.
    ECHOED: no owner-said match, but some field holds a quarter of its runs or 8 words in a row."""
    if not words:
        return None, None
    g = grams(words)
    n = len(words)
    union, best = set(), None
    for ev, w in said:
        if n < 5:
            if _near_run(words, w):
                return "QUOTED", ev
            continue
        eg = grams(w)
        hit = g & eg
        if eg and len(hit) >= 0.8 * len(eg):
            return "QUOTED", ev
        if hit and (best is None or len(hit) > best[0]):
            best = (len(hit), ev)
        union |= hit
    if g and len(union) >= 0.5 * len(g):
        return "QUOTED", best[1] if best else None
    g8 = grams(words, 8)
    union = set()
    for ev, w in echoes:
        eg = grams(w)
        if g8 and g8 & grams(w, 8):
            return "ECHOED", ev
        union |= (g & eg)
        if g and len(union) >= 0.25 * len(g):
            return "ECHOED", ev
    return None, None


# ---- a message has a home only when each of its orders is on the ledger -----------------------------------------------
# MEASURED 2026-12-14 (design/RimMandrake/rulings_audit_2026-12-14.md, mechanism 2): home_of on the whole message called
# 4 long messages recorded with 1% to 49% of their words on the ledger, so the unrecorded orders were never shown
# again (the art grid of 12-10 7:28 PM, the 1500-script order of 12-12 9:41 AM). So each sentence that could be an order is
# tested alone. A question is no order; a sentence under ORDER_WORDS words is a fragment; a courtesy is none. A message with no such sentence
# keeps the whole-message rule. Boundary: design/specs/2026-12-14-list-open-direct-lines/boundary.md, promises 4 and 5.
ORDER_WORDS = 4
# A sentence that opens with thanks or a greeting is courtesy, not an order ("Thanks for the quick turn today."). Yes, no and
# ok are not listed: "Yes, leave the new change in." is a ruling.
COURTESY = ("thanks", "thank", "thx", "great", "nice", "perfect", "awesome", "cool", "wow", "hello", "hi", "hey", "sorry",
            "lol", "haha")
_SENTENCE_END = re.compile(r"(?<=[.!?])\s+|\n+")


def order_sentences(text):
    """-> [(sentence, its normalised words)] for each sentence of `text` that is not a question and has ORDER_WORDS
    words or more. Pure."""
    out = []
    for s in _SENTENCE_END.split(str(text or "")):
        s = s.strip()
        w = norm(s)
        if s and not s.endswith("?") and len(w) >= ORDER_WORDS and w[0] not in COURTESY:
            out.append((s, w))
    return out


def unrecorded(text, words, said, echoes):
    """-> the sentences of one typed message that are on no --owner-said event: [] when the message has a home. A message
    with no order sentence is tested whole (home_of), and its whole text is the one unrecorded part when it fails.
    said, echoes: as home_of. Pure."""
    sents = order_sentences(text)
    if not sents:
        kind, _ = home_of(words, said, echoes)
        return [] if kind == "QUOTED" or not words else [str(text).strip()]
    return [s for s, w in sents if home_of(w, said, echoes)[0] != "QUOTED"]


def message_key(ts, words):
    """-> the 8-hex key of a typed message (its minute and its words): what `seat_restart.py release-words` takes."""
    import hashlib
    return hashlib.sha1(("%d|%s" % (int(ts or 0) // 60, " ".join(words))).encode("utf-8")).hexdigest()[:8]


# A message the said record (said.py) holds has its home there: the wake's HIS WORDS STILL OPEN prints it until its work
# is done. Danger guarded: the same message printed twice at every wake (191 carried messages, about 25,000 tokens a
# wake, MEASURED 2026-12-20: 186 of 194 carried messages were already entries of said.jsonl).
HELD_PREFIX = 12         # words of a message that must open the said entry's words (a pasted block is cut from them)
HELD_WITHIN_S = 600      # the hook records a message within seconds of its typing


def said_words_held():
    """-> ([(epoch, first HELD_PREFIX words)] of every captured entry, None) | ([], why it could not be read)."""
    try:
        import said
        out = []
        for e in said.events():
            if e.get("ev") == "said":
                t = said.epoch(e.get("at"))
                w = norm(e.get("words"))
                if t is not None and w:
                    out.append((t, w[:HELD_PREFIX]))
        return out, None
    except Exception as e:  # noqa: BLE001 - said, never silent: the section then falls back to the --owner-said test
        return [], "the said record could not be read (%s: %s)" % (type(e).__name__, e)


def held_by_said(held, ts, words):
    """True when a captured entry of the said record is this typed message: its time within HELD_WITHIN_S and its first
    words the message's first words. Pure."""
    if not words or ts is None:
        return False
    head = words[:HELD_PREFIX]
    return any(abs(t - ts) <= HELD_WITHIN_S and (w[:len(head)] == head[:len(w)]) for t, w in held)


def carry_path(seat, root=None):
    return os.path.join(SR.restart_dir(root), "wake_unhomed.%s.json" % seat)


def read_carry(seat, root=None):
    """-> {"rows": [row], "released": {key: {at, why}}}. A file that is absent is empty; one that cannot be parsed is
    Unmeasured (never read as "nothing carried": the messages in it would vanish)."""
    p = carry_path(seat, root)
    if not os.path.exists(p):
        return {"rows": [], "released": {}}
    try:
        with open(p, encoding="utf-8") as f:
            d = json.load(f)
    except (OSError, ValueError) as e:
        raise Unmeasured("the carry file %s cannot be read (%s)" % (p, type(e).__name__))
    if not isinstance(d, dict):
        raise Unmeasured("the carry file %s is not an object" % p)
    return {"rows": [r for r in d.get("rows") or [] if isinstance(r, dict) and r.get("key")],
            "released": d.get("released") if isinstance(d.get("released"), dict) else {}}


def write_carry(seat, carry, root=None):
    p = carry_path(seat, root)
    os.makedirs(os.path.dirname(p), exist_ok=True)
    tmp = "%s.%d.tmp" % (p, os.getpid())
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(carry, f, indent=1)
    os.replace(tmp, p)


def release(seat, keys, why, root=None, now=None):
    """Release typed messages from the wake's no-home list. -> (released keys, keys the carry does not hold)."""
    import time
    carry = read_carry(seat, root)
    held = {r["key"] for r in carry["rows"]}
    done, unknown = [], []
    for k in keys:
        carry["released"][k] = {"at": now if now is not None else time.time(), "why": why or "(no reason given)"}
        (done if k in held else unknown).append(k)
    carry["rows"] = [r for r in carry["rows"] if r["key"] not in carry["released"]]
    write_carry(seat, carry, root)
    return done, unknown


# ---- the ledger: every shard read once ------------------------------------------------------------------------------

class Ledger(object):
    """events: every parsed event from every shard (with _ts epoch and _shard); titles: item id -> its newest title;
    bad: ["<shard> line N: why"] for lines that are not events (a torn last line included). Raises Unmeasured when the
    shard folder or the OWNER shard cannot be read."""

    def __init__(self, clone):
        self.dir = os.path.join(clone, SHARDS)
        self.owner_path = os.path.join(self.dir, "OWNER.jsonl")
        self.events, self.titles, self.bad = [], {}, []
        files = sorted(glob.glob(os.path.join(self.dir, "*.jsonl")))
        if not os.path.isfile(self.owner_path):
            raise Unmeasured("no OWNER shard at %s" % self.owner_path)
        for f in files:
            try:
                with open(f, encoding="utf-8", errors="replace") as fh:
                    lines = fh.readlines()
            except OSError as e:
                if f == self.owner_path:
                    raise Unmeasured("the OWNER shard %s cannot be read (%s)" % (f, type(e).__name__))
                self.bad.append("%s: unreadable (%s)" % (os.path.basename(f), type(e).__name__))
                continue
            for i, line in enumerate(lines, 1):
                if not line.strip():
                    continue
                try:
                    e = json.loads(line)
                except ValueError:
                    self.bad.append("%s line %d: not JSON%s" % (os.path.basename(f), i,
                                                                " (torn last line)" if i == len(lines) else ""))
                    continue
                if not isinstance(e, dict):
                    self.bad.append("%s line %d: not an event" % (os.path.basename(f), i))
                    continue
                e["_ts"] = SR._ts(e.get("ts"))
                e["_shard"] = os.path.basename(f)[:-len(".jsonl")]
                self.events.append(e)
                if e.get("id") and e.get("title"):
                    self.titles[e["id"]] = e["title"]
        self.events.sort(key=lambda e: (e["_ts"] or 0, e.get("tsn") or 0))

    def his_words(self, since=None):
        """-> OWNER-shard events that carry his words (ownerSaid or byCard), since `since` (epoch) when given, oldest
        first. An event with no readable time is kept (it may be recent) and said as such."""
        out = []
        for e in self.events:
            if e["_shard"] != "OWNER" or not any(e.get(k) for k in WORD_FIELDS):
                continue
            if since is not None and e["_ts"] is not None and e["_ts"] < since:
                continue
            out.append(e)
        return out

    def owner_bad(self):
        return [b for b in self.bad if b.startswith("OWNER.jsonl")]


def event_ref(e):
    return "%s:%s" % (e.get("_shard") or e.get("seat") or "?", e.get("tsn") or e.get("ts") or "?")


def words_lines(e, indent="    "):
    out = []
    if e.get("ownerSaid"):
        out.append('%ssaid: "%s"' % (indent, str(e["ownerSaid"]).strip()))
    if e.get("byCard"):
        out.append('%sby card: "%s"' % (indent, str(e["byCard"]).strip()))
    return out


# ---- mods -------------------------------------------------------------------------------------------------------------

def mod_terms(mod):
    """The spellings a ledger line uses for a mod: GimmeSomeSlack -> 'gimmesomeslack', 'gimme some slack' and, for a
    name of three or more capitals, its initials 'gss'."""
    parts = [p.lower() for p in re.findall(r"[A-Z][a-z0-9]*|[a-z0-9]+", mod)]
    terms = {mod.lower(), " ".join(parts)}
    if len(parts) >= 3:
        terms.add("".join(p[0] for p in parts))
    return {t for t in terms if t}


def names_mod(text_words, terms):
    flat = " " + " ".join(text_words) + " "
    return any((" %s " % t) in flat for t in terms)


def event_words(e, titles):
    """-> the normalised words of an event's item id, text fields and item title: what a mod name is looked for in."""
    blob = " ".join(str(e.get(k) or "") for k in ("id", "text", "ownerSaid", "byCard", "why", "title"))
    blob += " " + str(titles.get(e.get("id")) or "")
    return norm(blob.replace("_", " "))


def event_names_mod(e, terms, titles):
    return names_mod(event_words(e, titles), terms)


def read_mods(clone):
    """-> [(mod, record or None, why unreadable or None)] for every design/concepts/*/version/stage_record.json.
    Raises Unmeasured when the concepts folder cannot be listed."""
    root = os.path.join(clone, CONCEPTS)
    try:
        names = sorted(os.listdir(root))
    except OSError as e:
        raise Unmeasured("the mod folders %s cannot be listed (%s)" % (root, type(e).__name__))
    out = []
    for m in names:
        p = os.path.join(root, m, RECORD)
        if not os.path.exists(p):
            continue
        try:
            with open(p, encoding="utf-8") as f:
                rec = json.load(f)
            out.append((m, rec if isinstance(rec, dict) else None, None if isinstance(rec, dict) else "not a record"))
        except (OSError, ValueError) as e:
            out.append((m, None, "%s: %s" % (type(e).__name__, p)))
    return out


def read_holds():
    """-> ({mod: hold}, None) or (None, cause). The hold list as every pipeline status reads it (file and control
    store)."""
    try:
        import mod_owner_hold as MOH
        return MOH.load(), None
    except Exception as e:                          # noqa: BLE001 - Unreadable or a broken import: said by name
        return None, "%s: %s" % (type(e).__name__, e)


def passes_since(mods, since):
    """-> [(mod, move)] for each stage-record move to `passed` at or after `since`."""
    out = []
    for m, rec, _ in mods:
        for mv in (rec or {}).get("moves") or []:
            if isinstance(mv, dict) and mv.get("to") == "passed":
                t = SR._ts(mv.get("at"))
                if since is None or (t is not None and t >= since):
                    out.append((m, mv))
    return out


# ---- transcripts ------------------------------------------------------------------------------------------------------

def first_ts(path):
    """-> the first record time in a transcript, or None."""
    try:
        with open(path, "rb") as f:
            for raw in f:
                try:
                    r = json.loads(raw)
                except ValueError:
                    continue
                t = SR._ts(r.get("timestamp")) if isinstance(r, dict) else None
                if t is not None:
                    return t
    except OSError:
        return None
    return None


def window_transcripts(cfg, since, me_sid=None, extra=()):
    """-> the transcripts of this seat's windows (is_window_of) written at or after `since`, the reader's own excluded,
    plus `extra` (the old window's path the wake already knows). Raises Unmeasured when the folder cannot be listed."""
    pdir = os.path.dirname(SR.transcript_path(cfg.get("clone") or SR.REPO, "x"))
    try:
        names = [n for n in os.listdir(pdir) if n.endswith(".jsonl")]
    except OSError as e:
        raise Unmeasured("the window transcripts folder %s cannot be listed (%s)" % (pdir, type(e).__name__))
    out = []
    for n in names:
        p = os.path.join(pdir, n)
        if me_sid and n[:-6] == me_sid:
            continue
        try:
            if since is not None and os.path.getmtime(p) < since:
                continue
        except OSError:
            continue
        if SR.is_window_of(p, cfg.get("session_name")):
            out.append(p)
    for p in extra:
        if p and p not in out and not (me_sid and os.path.basename(p)[:-6] == me_sid):
            out.append(p)
    return sorted(out)


def typed_since(paths, since):
    """-> (messages, blind): messages are {ts, text, window, words} for every message he typed in those transcripts at
    or after `since`, oldest first, one per message (a copy in two transcripts counted once); blind is
    ["<path>: why"] for a transcript that could not be read to its end."""
    msgs, blind, seen = [], [], set()
    for p in paths:
        sc = SR.cursor_scan(p, 0)
        if sc is None:
            blind.append("%s: unreadable" % p)
            continue
        if sc["malformed"]:
            blind.append("%s: %s (read up to that line)" % (p, sc["malformed"]))
        for r in sc["human"]:
            t = SR._ts(r.get("timestamp"))
            if since is not None and t is not None and t < since:
                continue
            text = re.sub(r"<system-reminder>.*?</system-reminder>", "", SR._text(r), flags=re.S).strip()
            words = norm(text)
            key = (r.get("uuid") or "", " ".join(words), int(t or 0) // 60)
            if (key[0] and key[0] in seen) or key[1:] in seen:
                continue
            seen.update({key[0], key[1:]} - {""})
            extra = SR._non_text(r)
            msgs.append({"ts": t, "text": text, "words": words, "window": os.path.basename(p)[:8],
                         "extra": extra})
    msgs.sort(key=lambda m: m["ts"] or 0)
    return msgs, blind


# ---- the wake ---------------------------------------------------------------------------------------------------------

def stamp_path(seat, root=None):
    return os.path.join(SR.restart_dir(root), "%s.wake_words.json" % seat)


class Wake(object):
    """One Conductor wake's reading. Built once at the top of cmd_wake; nothing in it raises out."""

    def __init__(self, seat, cfg, rec=None, me=None, root=None, old_tx=None, now=None):
        import time
        self.seat, self.cfg, self.rec, self.root = seat, cfg, rec or {}, root
        self.me = me or {}
        self.now = now if now is not None else time.time()
        self.clone = cfg.get("clone") or SR.REPO
        self.old_tx = old_tx
        self.ledger = self.ledger_err = None
        try:
            self.ledger = Ledger(self.clone)
        except Unmeasured as e:
            self.ledger_err = "UNMEASURED: %s" % e
        except Exception as e:                      # noqa: BLE001 - FAILED, said by name
            self.ledger_err = "FAILED: %s: %s" % (type(e).__name__, e)
        self._carry_next = None
        self.since, self.since_how = self._since()
        self.mods = self.mods_err = None
        try:
            self.mods = read_mods(self.clone)
        except Unmeasured as e:
            self.mods_err = "UNMEASURED: %s" % e
        except Exception as e:                      # noqa: BLE001
            self.mods_err = "FAILED: %s: %s" % (type(e).__name__, e)

    def _since(self):
        """Read from the previous wake, carrying back when its window never answered."""
        st = SR._read_json(stamp_path(self.seat, self.root)) or {}
        self.repeat = None
        if st.get("at"):
            since = st.get("since") or st["at"]
            if self.me.get("sessionId") and st.get("session") == self.me.get("sessionId"):
                self.repeat = pac(st["at"])
                return since, "this window's own earlier wake read from %s" % pac(since)
            if st.get("tx") and not SR._turn_ended_since(st["tx"], st["at"]):
                return since, "the wake before last (the last woken window ended no turn)"
            return st["at"], "the previous wake of %s" % self.seat
        tx = self.old_tx or self.rec.get("tx_path")
        t0 = first_ts(tx) if tx else None
        if t0 is not None:
            return t0, "the start of the old window %s" % os.path.basename(tx)[:8]
        return None, None

    # -- the first line of the whole wake --
    def first(self):
        """-> lines for the very top of the wake: every version passed since the previous wake, and his words since
        then on a mod that is at his walk (Stage 8): the two facts a fresh window must not get wrong."""
        try:
            return self._first()
        except Exception as e:                      # noqa: BLE001
            return ["== PASSES SINCE THE PREVIOUS WAKE: FAILED (%s: %s); read the stage records yourself" % (
                type(e).__name__, e)]

    def _first(self):
        if self.since is None:
            return ["== PASSES SINCE THE PREVIOUS WAKE: UNMEASURED: the time of the previous wake could not be read "
                    "(no wake stamp, no old transcript); read each mod's stage record before you tell him a mod's state"]
        if self.mods is None:
            return ["== PASSES SINCE THE PREVIOUS WAKE (%s): %s" % (pac(self.since), self.mods_err)]
        out = []
        for m, mv in passes_since(self.mods, self.since):
            rec = next(r for n, r, _ in self.mods if n == m)
            out.append("== PASSED SINCE THE PREVIOUS WAKE: %s %s passed at %s (by %s: %s)" % (
                m, (rec or {}).get("version") or "?", pac(SR._ts(mv.get("at"))), mv.get("by") or "?",
                mv.get("why") or ""))
        walk = []
        if self.ledger is not None:
            recent = self.ledger.his_words(self.since)
            for m, rec, _ in self.mods:
                if (rec or {}).get("stage") != "his_walk":
                    continue
                terms = mod_terms(m)
                for e in recent:
                    if event_names_mod(e, terms, self.ledger.titles):
                        walk.append("== HIS WORDS ON %s %s, WHICH IS AT HIS WALK (Stage 8), since the previous wake. "
                                    "Read them before you tell him its state: %s %s (%s)" % (
                                        m, rec.get("version") or "?", pac(e["_ts"]), e.get("id") or "-",
                                        event_ref(e)))
                        walk += words_lines(e)
        if not out and not walk:
            out.append("== PASSES SINCE THE PREVIOUS WAKE (%s): looked: none in the stage records" % pac(self.since))
        return out + walk

    # -- the three sections --
    def sections(self):
        out = []
        for f in (self._his_words, self._mods_now, self._homeless):
            try:
                out += f()
            except Exception as e:                  # noqa: BLE001 - a section that breaks never stops the others
                out.append("\n== %s: FAILED (%s: %s)" % (f.__name__.strip("_").replace("_", " ").upper(),
                                                         type(e).__name__, e))
        return out

    def since_text(self):
        return self._since_text()

    def _since_text(self):
        return "since %s, %s" % (pac(self.since), self.since_how)

    def word_blocks(self, short=False):
        """Whole owner messages for the bounded wake. Each block fits or stays in the full view. short: a section with
        nothing in it is one plain line, without the text on how it was looked for."""
        if self.since is None or self.ledger is None:
            return self._his_words() + self._homeless()
        events = self.ledger.his_words(self.since)
        blocks = ["== HIS WORDS SINCE THE PREVIOUS WAKE (%d)" % len(events)]
        blocks.extend("UNMEASURED line: " + line for line in self.ledger.owner_bad())
        for event in events:
            head = "- %s %s (%s)" % (pac(event["_ts"]), event.get("id") or "(no item)", event_ref(event))
            blocks.append("\n".join([head] + words_lines(event)))
        homeless = self._homeless()
        if short and len(homeless) == 1 and homeless[0].endswith("looked: none)"):
            homeless = ["== HIS TYPED MESSAGES WITH NO HOME: none (looked)"]
        return blocks + homeless

    def _his_words(self):
        head = "\n== HIS WORDS SINCE THE PREVIOUS WAKE"
        if self.since is None:
            return [head + ": UNMEASURED: the time of the previous wake could not be read (no wake stamp, no old "
                    "transcript). Read the OWNER shard yourself before you tell him he has not said a thing."]
        if self.ledger is None:
            return [head + " (%s): %s" % (self._since_text(), self.ledger_err)]
        ev = self.ledger.his_words(self.since)
        out = [head + " (%s; from %s): %s, oldest first, word for word. These outrank any note about what he said." % (
            self._since_text(), self.ledger.owner_path, ("%d events" % len(ev)) if ev else "looked: none")]
        for b in self.ledger.owner_bad():
            out.append("UNMEASURED line: %s (its words, if any, are not shown)" % b)
        if len(ev) > GROUP_AT:
            order, by = [], {}
            for e in ev:
                k = e.get("id") or "(no item)"
                if k not in by:
                    order.append(k)
                    by[k] = []
                by[k].append(e)
            for k in order:
                out.append("- %s (%d):" % (k, len(by[k])))
                for e in by[k]:
                    out.append("  - %s (%s, %s)" % (pac(e["_ts"]), e.get("event") or "?", event_ref(e)))
                    out += words_lines(e, "      ")
        else:
            for e in ev:
                out.append("- %s %s (%s, %s)" % (pac(e["_ts"]), e.get("id") or "(no item)", e.get("event") or "?",
                                                 event_ref(e)))
                out += words_lines(e)
        return out

    def _mods_now(self):
        head = "\n== EACH MOD NOW (stage from its stage record; his newest words on an item that names it)"
        if self.mods is None:
            return [head + ": " + self.mods_err]
        holds, herr = read_holds()
        out = [head + ":"]
        if herr:
            out.append("UNMEASURED: the hold list could not be read (%s): every mod is listed, held or not" % herr)
        if self.ledger is None:
            out.append("his words: %s" % self.ledger_err)
        allw = self.ledger.his_words() if self.ledger is not None else []
        # each event's words normalised once, not once per mod (waste read 49: 19 mods x 7,621 events = 144,799 calls)
        allw = [(e, event_words(e, self.ledger.titles)) for e in allw]
        shown = 0
        for m, rec, why in self.mods:
            if holds is not None and m in holds:
                continue
            shown += 1
            if rec is None:
                out.append("- %s: stage UNMEASURED (%s)" % (m, why))
                continue
            st = rec.get("stage")
            line = "- %s %s: %s (since %s)" % (m, rec.get("version") or "?", STAGE_LINE.get(st, st or "?"),
                                              rec.get("since") or "?")
            if self.ledger is None:
                out.append(line)
                continue
            terms = mod_terms(m)
            mine = [e for e, w in allw if names_mod(w, terms)]
            if not mine:
                out.append(line + "; his words on it: looked: none on the OWNER shard")
                continue
            e = mine[-1]
            new = self.since is not None and e["_ts"] is not None and e["_ts"] >= self.since
            out.append(line + "; his newest words on it%s: %s %s (%s)" % (
                " (NEW since the previous wake)" if new else "", pac(e["_ts"]), e.get("id") or "-", event_ref(e)))
            out += words_lines(e)
        if shown == 0:
            out.append("looked: none (every mod with a stage record is held)")
        return out

    def _homeless(self):
        head = "\n== HIS TYPED MESSAGES WITH NO HOME"
        if self.since is None:
            return [head + ": UNMEASURED: the time of the previous wake could not be read"]
        # A failed transcript read still leaves earlier orders in the carry file.
        transcript_error = None
        try:
            paths = window_transcripts(self.cfg, self.since, self.me.get("sessionId"),
                                       [self.old_tx or self.rec.get("tx_path")])
        except Unmeasured as e:
            paths = []
            transcript_error = str(e)
        if not paths and not transcript_error:
            transcript_error = "no transcript of a %s window was written since then, so none was read" % (
                self.cfg.get("session_name"))
        import said
        msgs, blind = typed_since(paths, self.since)
        out = ["UNMEASURED transcript: %s" % b for b in blind]
        if paths and len(blind) == len(paths) and all(b.endswith(": unreadable") for b in blind):
            transcript_error = "no window transcript could be read"
        if transcript_error:
            out.insert(0, "UNMEASURED: %s" % transcript_error)
        if self.ledger is None:
            return [head + " (%s): the ledger %s, so no message can be matched; his %d typed messages, word for "
                    "word:" % (self._since_text(), self.ledger_err, len(msgs))] + out + [
                        "- %s [window %s]: %s" % (pac(m["ts"]), m["window"], m["text"]) for m in msgs]
        carry_err = None
        try:
            carry = read_carry(self.seat, self.root)
        except Unmeasured as e:
            carry, carry_err = {"rows": [], "released": {}}, str(e)
        released = carry["released"]
        evs = [e for e in self.ledger.events]
        rows, now_keys = [], set()
        held, held_err = said_words_held()
        if held_err:
            out.append("UNMEASURED: %s (a message the said record holds is then tested against --owner-said events only)"
                       % held_err)
        for m in msgs:
            key = message_key(m["ts"] or self.since, m["words"])
            now_keys.add(key)
            if key in released:
                continue
            if held_by_said(held, m["ts"] or self.since, m["words"]):
                continue
            bad = self._unrecorded(m["text"], m["words"], m["ts"] or self.since, evs)
            if bad:
                rows.append({"key": key, "ts": m["ts"], "window": m["window"], "text": m["text"], "extra": m["extra"],
                             "bad": bad, "first_seen": self.now, "carried": False})
        for r in carry["rows"]:           # a message of an earlier wake: tested again against the whole ledger
            if r["key"] in now_keys or said.from_launched_run(r.get("text")):   # carried before the rule saw it
                continue
            if held_by_said(held, r.get("ts") or self.since, norm(r.get("text") or "")):
                continue
            bad = self._unrecorded(r.get("text") or "", norm(r.get("text") or ""), r.get("ts") or self.since, evs)
            if bad:
                rows.append(dict(r, bad=bad, carried=True))
        rows.sort(key=lambda r: r.get("ts") or 0)
        self._carry_next = None if carry_err else {
            "rows": [{k: r.get(k) for k in ("key", "ts", "window", "text", "extra", "first_seen")} for r in rows],
            "released": released}
        ncar = sum(1 for r in rows if r["carried"])
        if carry_err:
            out.append("UNMEASURED: %s (no earlier message is carried until it is repaired)" % carry_err)
        if transcript_error and not rows:
            return [head + " (%s): %s" % (self._since_text(), out[0])] + out[1:]
        out.insert(0, head + " (%s; read %d typed messages in %d window transcripts; a message has a home when every "
                   "sentence of it that is not a question and has %d words or more is held by an --owner-said event from "
                   "1 h before it onward (half of its 5-word runs, or the same words within a typo for a short one): %s"
                   % (self._since_text(), len(msgs), len(paths), ORDER_WORDS,
                      ("%d with no home, word for word%s)" % (len(rows), ", %d of them from earlier wakes" % ncar
                                                              if ncar else "")) if rows else "looked: none)"))
        for r in rows:
            note = " (printed again: not yet recorded since %s)" % pac(r.get("first_seen")) if r["carried"] else ""
            extra = " (+ %s)" % ", ".join(r["extra"]) if r.get("extra") else ""
            out.append("- %s [window %s] key %s%s%s:\n%s" % (pac(r["ts"]), r["window"], r["key"], extra, note,
                                                            r["text"] or "(no text)"))
            if len(order_sentences(r["text"])) > 1 or r["bad"] != [str(r["text"]).strip()]:
                for s in r["bad"]:
                    out.append('    NOT ON THE LEDGER: "%s"' % s)
        if rows:
            out.append("Record each that states an instruction or decision on its item with `rimflow note <item> "
                       "--owner-said \"...\"`, or answer it. A message stays in this list at every wake until it is "
                       "recorded or released: `python3 src/RimMandrake/rimflow/seat_restart.py release-words <key> "
                       "--why \"<one line: why it needs no record>\"`.")
        return out

    def _unrecorded(self, text, words, ts, events):
        t = ts - MATCH_BEFORE_S
        normed = self.__dict__.setdefault("_normed", {})   # id(event) -> (said words, echo words): once per wake
        said, echoes = [], []
        for e in events:
            if (e["_ts"] or 0) < t:
                continue
            got = normed.get(id(e))
            if got is None:
                got = normed[id(e)] = (norm(e["ownerSaid"]) if e.get("ownerSaid") else None,
                                       norm(" ".join(str(e.get(k) or "") for k in ECHO_FIELDS)))
            if got[0] is not None:
                said.append((e, got[0]))
            echoes.append((e, got[1]))
        return unrecorded(text, words, said, echoes)

    def stamp(self):
        """Write this wake's time, so the next wake reads from here. Only a wake run by a named window stamps: a
        program or test without a session would move the next window's start past words it never showed."""
        sid = self.me.get("sessionId")
        if not sid:
            return False
        prev = SR._read_json(stamp_path(self.seat, self.root)) or {}
        since = self.since
        if prev.get("session") == sid and prev.get("since"):
            since = min(since or prev["since"], prev["since"])
        SR._write_json(stamp_path(self.seat, self.root), {
            "seat": self.seat, "at": self.now, "since": since, "session": sid,
            "tx": SR.transcript_for(self.me, self.cfg)})
        if getattr(self, "_carry_next", None) is not None:      # the no-home list carries to the next wake
            write_carry(self.seat, self._carry_next, self.root)
        return True
