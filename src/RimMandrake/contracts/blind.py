"""contracts.blind -- BlindView: the CLOSED type every token-blind page is built from (BLINDVIEW_BUILD_CLOSED_TYPE_LEAKPROOF).

Owner ruling 2026-10-27: only Operations and the Conductor (2026-10-31) are token-aware; every other role is token-blind. Free-text redaction (the old
blind_view.redact) can never be complete, so a blind page carries no free text at all:

  * every model is extra="forbid", strict and frozen;
  * classes, sources, decisions, actions, outcomes, states, seats and needs are closed sets (Literal);
  * an identifier (item id, subject, kind, file name) is admitted only by contracts.blind_core: the rimflow id grammar,
    and no part that is an account name, a token/quota/cap/spend word, a unit figure or a long number;
  * an evidence path is admitted only under an allowed root (blind_core.EVIDENCE_ROOTS), segment by segment;
  * a reason is an enum, never prose: titles, notes, block reasons, summaries, commit subjects, `why` details and an
    unban's quoted words are DROPPED, never redacted.

The projection functions (project_digest, project_queue, project_item, project_note) are the ONLY way to make one: a
model validated without this module's private token refuses, model_construct / model_copy / copy refuse, and every
renderer takes only a model a projection ISSUED, unchanged since (a fingerprint of its content is kept at issue: a
model built by a base-class constructor or edited through __dict__ never renders). A value that fails its check is
never mangled: the record is withheld (an item id) or the field dropped (anything else), and both are COUNTED.

Hidden by SOURCE, not by word list (review blind 2026-10-27):
  * item ids come from an Identity(known, hidden): an id shows only when the ledger knows it and it is not hidden;
    Identity None (the ledger did not read) withholds every record that names an item and drops every name;
  * a kind is a closed enum, a row a 1-2 digit number; a subject or file name passes blind_core.name_problem (no
    figure, no key, no account) and names no hidden id;
  * every sha handled is one the injected resolver (blind_core.git_resolver) proved is a commit; no resolver, no sha;
    art-ledger digests and event ids are never shown;
  * a note filter is a closed category (NOTE_CATEGORIES), never free text;
  * the dispatcher's note never carries the unit name.
The renderers write ONLY through blind_core.Page (the allowlist renderer): template words (TEMPLATE_VOCAB, exactly
the words of this module's .lit() calls), labels of the registered Literal / SRC_LABELS / verb domains, ledger ids
the page Identity admits, registered names, numbers of declared measures and formatted times. A sha or evidence path
never prints: it is an opaque handle E<n> whose map rides on the returned Rendered str (.handles) for the caller to
store where only Operations reads. Page.text() gates the whole page (every token emitted, no account, registry
readable) and the old word guard (page_problem) runs after it as a second layer; either refusal fails closed.

Imports pydantic (~50 ms): never import this from the dispatcher's tick; it uses blind_core's stdlib twins.
"""
import datetime as dt
import hashlib
import os
import re
import sys
import weakref
from collections import namedtuple
from typing import Annotated, Literal, Optional

from pydantic import AfterValidator, BaseModel, ConfigDict, Field, model_validator

try:
    from contracts import blind_core as C
except ImportError:  # run as a file next to blind_core
    import blind_core as C  # type: ignore

SCHEMA = "rimflow.blind-digest/1"
_TOKEN = object()                      # the projection's private key: only this module holds it
_ISSUED = {}         # id(model) -> (weakref to the model, fingerprint, private snapshot, Identity) per live page

Identity = namedtuple("Identity", "known hidden")   # ledger ids that exist; ids withheld (about accounts)


def _identity(ids):
    """ids is an Identity or None (unavailable); anything else (an old bare hidden set) is a programming error."""
    if ids is not None and not isinstance(ids, Identity):
        raise TypeError("ids must be blind.Identity or None, not %s" % type(ids).__name__)
    return ids
NOTE_CATEGORIES = ("REPLAN REQUEST", "CUT LIST", "CUT DECISION", "CUT APPLIED", "CUT")


class ProjectionOnly(TypeError):
    """A BlindView model was made outside a projection function."""


class _Closed(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, frozen=True)

    @model_validator(mode="before")
    @classmethod
    def _only_by_projection(cls, data, info):
        if not (info.context and info.context.get("blind_projection") is _TOKEN):
            raise ValueError("a BlindView is made only by a contracts.blind projection function")
        return data

    @classmethod
    def model_construct(cls, *a, **k):  # noqa: D102 - closes the validation bypass
        raise ProjectionOnly("model_construct bypasses the checks; use a projection function")

    def model_copy(self, *a, **k):  # noqa: D102
        raise ProjectionOnly("model_copy can set unchecked fields; use a projection function")

    def copy(self, *a, **k):  # noqa: D102 - pydantic v1's copy(update=) sets unchecked fields too
        raise ProjectionOnly("copy can set unchecked fields; use a projection function")


def _fp(m):
    return hashlib.sha256(BaseModel.model_dump_json(m, by_alias=True).encode("utf-8")).hexdigest()


def _issue(cls, data, ids=None):
    """Validate the projection's data and keep a PRIVATE snapshot, re-validated from its JSON (fresh nested objects,
    nothing shared with the model handed out). Renderers render the snapshot, never the caller's object, so no
    mutation, shadowed method or swapped nested model of the handed-out object can reach a page."""
    m = cls.model_validate(data, context={"blind_projection": _TOKEN})
    js = BaseModel.model_dump_json(m, by_alias=True)
    snap = cls.model_validate_json(js, strict=False, context={"blind_projection": _TOKEN})
    k = id(m)
    _ISSUED[k] = (weakref.ref(m), hashlib.sha256(js.encode("utf-8")).hexdigest(), snap, _identity(ids))
    weakref.finalize(m, _release, k)       # a page no caller holds leaves the registry (review r6)
    return m


def _release(k):
    e = _ISSUED.get(k)
    if e is not None and e[0]() is None:   # never a newer page that reused the id
        del _ISSUED[k]


def _issued(m, cls):
    """-> (the private snapshot of an issued page, the Identity it was projected with). Refuses anything a projection did not issue, or that changed since
    (object.__setattr__, __dict__ edits): a tampered object is an error, never silently rendered as issued."""
    e = _ISSUED.get(id(m))
    try:
        same = e is not None and e[0]() is m and type(m) is cls and _fp(m) == e[1]
    except Exception:  # noqa: BLE001 - a tampered object that cannot even serialise is refused
        same = False
    if not same:
        raise ProjectionOnly("%s renders only a %s a projection issued, unchanged" % (cls.__name__, cls.__name__))
    return e[2], e[3]


def _check(fn, *args):
    def run(v):
        r = fn(v, *args)
        if r:
            raise ValueError("refused: %s" % r)
        return v
    return AfterValidator(run)


def _utc(v):
    if v.tzinfo is None or v.utcoffset() != dt.timedelta(0):
        raise ValueError("refused: a time on a blind page is aware UTC")
    return v


ItemId = Annotated[str, _check(C.item_id_problem)]
Ident = Annotated[str, _check(C.ident_problem, 120)]
Short = Annotated[str, _check(C.ident_problem, 40)]
Evidence = Annotated[str, _check(C.evidence_problem)]
Sha = Annotated[str, Field(pattern=r"^[0-9a-f]{40}$")]       # a resolved commit (the full sha a resolver returned)
Name = Annotated[str, _check(C.name_problem)]
Row = Annotated[str, Field(pattern=r"^[0-9]{1,2}$")]
Time = Annotated[dt.datetime, AfterValidator(_utc)]
Date = Annotated[str, Field(pattern=r"^20\d\d-(0[1-9]|1[0-2])-(0[1-9]|[12]\d|3[01])$")]
Count = Annotated[int, Field(ge=0)]

Seat = Literal["BENCH", "FOUNDRY", "OWNER", "DECIDE", "BUILD", "CHECK", "REP", "RUNNER", "DISPATCHER"]
State = Literal["proposed", "ready", "doing", "built", "validated", "done", "dropped", "superseded"]
Needs = Literal["offline", "deploy", "game-up", "bridge", "harvest", "owner"]
DigestClass = Literal["technical", "scope", "design", "art", "cosmetic", "art geometric correction", "art marks",
                      "bridge idle", "leftovers", "ceiling release", "evidence-for-ask", "conductor act", "ledger deletion",
                      "store act", "unclassified"]
# longest first: `art marks` > `art`. The last two are no policy class: a store act is the program's, not a `delegated:` why.
POLICY_CLASSES = tuple(sorted(DigestClass.__args__[:-2], key=len, reverse=True))
Source = Literal["ledger", "verdict", "commit", "marks", "art_install", "leftovers", "release", "deletion", "store_act"]
SOURCES = Source.__args__
Decision = Literal["ACCEPT", "REGEN", "ESCALATE", "HOLD_ERROR", "HOLD_INPUT", "REDO", "KEEP", "REJECT", "PASS",
                   "FAIL", "PICK", "OTHER"]
Pick = Literal["A", "B", "C", "D", "E", "F", "G", "H"]
JudgeFamily = Literal["opus", "sonnet", "haiku", "gpt", "gemini", "nemotron", "human"]
By = Literal["BENCH", "FOUNDRY", "OWNER", "DECIDE", "BUILD", "CHECK", "REP", "RUNNER", "DISPATCHER", "git",
             "art_enact", "art_pipeline", "leftovers"]
MarkAction = Literal["archived", "restored", "installed_over_keep", "x_removed", "banned", "unbanned", "ban_hit",
                     "installed"]
LeftKind = Literal["save", "setting", "clone", "other"]
# a maturation ceiling release (maturation_dispatch.py release; RIMMANDRAKE_RELEASE_STAGE_CEILING_PER_MOD_ONLY_GLOBAL_KNOB):
# the stage is closed, the mod one of the advancing list (_mod_domain). Its dollars and its why never reach the page
# (token-blind: blind_core refuses a money word); the Conductor reads them with `maturation_dispatch.py releases`
ReleaseStage = Literal["offline_build", "blind_challenge", "in_game"]
# a deleted mod-ledger entry the monitor flagged (modledger.deletions; RIMMANDRAKE_LIST_MODLEDGER_DELETIONS_ON_DAILY_DIGEST):
# the mod, the class of the shard it left, its entry kind and whether the finding was open. Never its text or subject.
ShardClass = Literal["DISPATCH", "HOLDER", "JUDGE", "OWNER", "STEWARD", "BACKFILL"]
EntryKind = Literal["bar.added", "bar.deferred", "bar.eased", "bar.locked", "cause.refuted", "cause.reopened",
                    "cause.tried", "decision", "finding.claimed_fixed", "finding.disputed", "finding.open",
                    "finding.reopened", "finding.verified", "finding.withdrawn", "judge.sealed", "lease.grant",
                    "lease.release", "lease.renew", "lease.revoke", "live.run", "note", "question.answer",
                    "question.ask", "question.withdrawn", "run.end", "run.start", "session.checkpoint", "session.id",
                    "spend", "stage.accepted", "stage.enter", "stage.exit_claimed", "stage.exit_confirmed",
                    "stage.rejected", "test.run", "trap.cleared", "trap.noted", "version.open"]
WasOpen = Literal["was open", "was not open"]
SourceState = Literal["measured", "unmeasured"]
SourceFault = Literal["none", "absent", "unreadable", "git_failed", "import_failed", "error"]
SectionTitle = Literal["NEXT", "IN PROGRESS", "BLOCKED", "WAITING ON A WINDOW", "NOT THIS TARGET", "BUILT", "PROPOSED",
                       "OTHER"]   # a section queue grows later reads OTHER: never silently dropped
NoteRole = Literal["Conductor", "Operations"]
NoteMode = Literal["quick", "run", "economy", "alarm"]
NoteOutcome = Literal[tuple(C.NOTE_OUTCOMES)]
LedgerVerb = Short                     # a rimflow verb; projections map anything outside model.VERBS to "other"
Kind = Literal["task", "bug", "build", "decision", "design", "check", "fix", "defect", "art", "feature", "finding",
               "code", "verify", "trial", "investigate", "chore", "ruling", "improvement", "question", "card",
               "continuity", "review", "perf", "harness", "decide", "mechanism", "engine", "tooling", "test", "repair",
               "other"]                # anything else reads "other" (a closed set, never the text)
NoteCategory = Literal[NOTE_CATEGORIES]


def _kind(v):
    k = str(v or "").strip().lower()
    return k if k in Kind.__args__ else "other"


# ------------------------------------------------------------------------------------------- digest -------
class DigestRecord(_Closed):
    source: Source
    cls: DigestClass
    t: Time
    item: Optional[ItemId] = None
    subject: Optional[Name] = None
    verb: Optional[LedgerVerb] = None
    decision: Optional[Decision] = None
    pick: Optional[Pick] = None
    action: Optional[MarkAction] = None
    judge: tuple[JudgeFamily, ...] = ()
    by: Optional[By] = None
    sha: Optional[Sha] = None
    kind: Optional[LeftKind] = None
    mod: Optional[str] = None                # checked against _mod_domain() at projection and again at render
    stage: Optional[ReleaseStage] = None
    shard_class: Optional[ShardClass] = None
    entry_kind: Optional[EntryKind] = None
    was_open: Optional[WasOpen] = None
    evidence: tuple[Evidence, ...] = Field(default=(), max_length=4)


class DigestSource(_Closed):
    source: Source
    state: SourceState
    fault: SourceFault
    records: Count
    malformed: Count
    withheld: Count
    fields_withheld: Count
    all_time: Optional[Count] = None
    newest: Optional[Time] = None


class OwnerAsk(_Closed):
    """One open item on the OWNER seat at the page's cut (OWNER_ASKS_MEASURE_AGE_IN_DIGEST): its age since `file`, and
    how many open items wait on it: `waiting` whose live block names it, `chain` whose chain of live blocks reaches it
    (`waiting` included). Visibility only: no default is carried, so none can be shown or applied (D4(a))."""
    id: ItemId
    filed: Time
    age_hours: Count
    state: State
    needs: Needs
    blocked: bool
    waiting: Count
    chain: Count


class OwnerAsks(_Closed):
    state: SourceState                       # unmeasured: the ledger did not read, so no ask is shown or counted
    asks: tuple[OwnerAsk, ...] = ()
    withheld: Count = 0                      # an ask whose id is unknown or about accounts: counted, never named
    malformed: Count = 0                     # an ask with no readable filing time or an unknown state/needs


MonitorReport = Annotated[str, Field(pattern=r"^[A-Z]:\\ClaudeWork\\rimmandrake\\work_bundle_monitor\\report_20\d\d-\d\d-\d\d\.md$")]


class MonitorLine(_Closed):
    """The Temporary Work Bundle Monitor's day (work_bundle_monitor.latest; item
    RIMMANDRAKE_BUILD_TEMPORARY_WORK_BUNDLE_MONITOR_DAILY): counts only, None = UNMEASURED, and the report's path, shown
    only as a handle. No token or spend figure is a field."""
    state: SourceState
    date: Optional[Date] = None
    bundle_runs: Optional[Count] = None
    bundle_of_one_runs: Optional[Count] = None
    single_runs: Optional[Count] = None
    set_downs: Optional[Count] = None
    prev_set_downs: Optional[Count] = None
    not_sincere: Optional[Count] = None
    sincere: Optional[Count] = None
    could_not_judge: Optional[Count] = None
    backward_moves: Optional[Count] = None
    # the polish watch (RIMMANDRAKE_WATCH_POLISH_FOR_NEW_BUGS_HE_FEARS_THE_OLD_NOISE): counts and one closed flag
    born: Optional[Count] = None
    closed: Optional[Count] = None
    bundle_born: Optional[Count] = None
    bundle_closed: Optional[Count] = None
    born_line_crossed: Optional[bool] = None
    polish_changes: Optional[Count] = None
    polish_findings: Optional[Count] = None
    polish_files_ripe: Optional[Count] = None
    polish_files_regressed: Optional[Count] = None
    plain_files_ripe: Optional[Count] = None
    plain_files_regressed: Optional[Count] = None
    report: Optional[MonitorReport] = None


class AnswerLine(_Closed):
    """The answer-first measure of one Pacific day (answer_first.digest_fields; item
    RIMMANDRAKE_FINISH_CONDUCTOR_REBUILD_MISSING_PARTS_CARD_FREEZE_DIGEST_QUIET, part 2): whole seconds and counts
    only, None = UNMEASURED. His words are never a field."""
    state: SourceState
    date: Optional[Date] = None
    messages: Optional[Count] = None
    no_answer: Optional[Count] = None
    first_median_s: Optional[Count] = None
    first_p90_s: Optional[Count] = None
    over_one_min: Optional[Count] = None
    done_median_s: Optional[Count] = None


class DigestPage(_Closed):
    schema_: Literal["rimflow.blind-digest/1"] = Field(alias="schema")
    date: Date
    floor: Optional[Time]
    cut: Time
    records: tuple[DigestRecord, ...]
    sources: tuple[DigestSource, ...]
    owner_asks: OwnerAsks
    monitor: MonitorLine
    answer_first: AnswerLine


# raw fields a reader may hand the projection, per source (the allow-list: nothing else of a record is looked at)
RAW_FIELDS = {
    "ledger": ("t", "why", "id", "event", "seat", "ranBy", "sha"),
    "verdict": ("t", "rel", "item", "subject", "class", "decision", "judge_keys", "art"),
    "commit": ("t", "sha", "class"),
    "marks": ("t", "type", "reason", "rel"),             # art-ledger digests and event ids: never read, never shown
    "art_install": ("t", "why", "seat", "rel"),
    "leftovers": ("t", "kind", "archive"),
    "release": ("t", "mod", "stage", "by"),
    "deletion": ("t", "mod", "shard_class", "kind", "was_open"),
    "store_act": ("t",),            # only the time: the act and its values go to the owner's file (delegated_digest)
}


# wordings seats logged before the class list was enforced: triage closes/drops are `scope`; a take of a free bridge
# was logged "bridge free" (9 acts on 30 Oct) and is the `bridge idle` class
_LABEL_ALIAS = {"backlog triage": "scope", "delegated backlog triage": "scope", "bridge free": "bridge idle"}


def class_of(why):
    """`delegated: art facing judge 2026-10-26, …` -> the policy class it starts with, else "unclassified". Reads the
    label, never copies it: the page shows only the closed class."""
    rest = str(why or "").strip()
    while rest.lower().startswith("delegated:"):
        rest = rest[len("delegated:"):].strip()
    if rest.lower().startswith("delegated backlog triage"):
        rest = "backlog triage"
    label = re.split(r"\s+[—–-]\s+|--|[—–;,(:\[]|\.\s|\s+per\s+|\s+\d{4}-\d{2}-\d{2}", rest,
                     maxsplit=1)[0].strip().rstrip(".").lower()
    label = _LABEL_ALIAS.get(label, label)
    for c in POLICY_CLASSES:
        if label == c or re.match(re.escape(c) + r"[\s/\-]", label):
            return c
    return "unclassified"


def decision_of(v):
    """A verdict's decision text -> (Decision, Pick|None). Prose and anything unknown -> OTHER (never copied)."""
    s = str(v or "").strip().upper()
    if s in Decision.__args__ and s not in ("PICK", "OTHER"):
        return s, None
    if s in Pick.__args__:
        return "PICK", s
    return "OTHER", None


def judges_of(keys):
    out = []
    if not isinstance(keys, (list, tuple, set, frozenset)):   # a malformed record names no judge (review r4)
        keys = ()
    for k in keys:
        fam = next((f for f in JudgeFamily.__args__ if str(k).lower().startswith(f)), None)
        if fam and fam not in out:
            out.append(fam)
    return tuple(out)


def _verbs():
    try:
        from rimflow import model
        return frozenset(model.VERBS)
    except Exception:  # noqa: BLE001 - without the verb list every verb reads "other"
        return frozenset()


def _resolve(resolve, cands):
    """-> {candidate: full sha} from the injected resolver; no resolver, or one that fails, proves nothing."""
    cs = [c for c in dict.fromkeys(str(x).strip().lower() for x in cands if x) if C.CAND_RE.match(c)]
    if not resolve or not cs:
        return {}
    try:
        got = resolve(cs) or {}
    except Exception:  # noqa: BLE001 - an unavailable resolver refuses every sha
        return {}
    # a commit that resolves proves provenance, not that its shown prefix names no account (GPT r4 H1): such a sha
    # is treated as unresolved, so the caller drops and counts it
    return {c: f for c, f in got.items() if c in cs and isinstance(f, str) and re.fullmatch(r"[0-9a-f]{40}", f)
            and f.startswith(c) and not C.account_in(f[:12]) and not C.account_in(f) and not C.account_in(c)}


_PICK_IN = re.compile(r"\b(?i:route|option|pick|choice|chose|choose|chosen)\s+([A-H])\b")


def commit_decision(text):
    """A Delegated: commit line -> (Decision, Pick|None): `... route B` -> PICK B; exactly one Decision word in capitals
    (ACCEPT, KEEP ...) -> that word; else OTHER. The line itself is never copied."""
    t = str(text or "")
    m = _PICK_IN.search(t)
    if m:
        return "PICK", m.group(1)
    words = set(re.findall(r"\b[A-Z][A-Z_]{2,}\b", t)) & (set(Decision.__args__) - {"PICK", "OTHER"})
    return (words.pop(), None) if len(words) == 1 else ("OTHER", None)


def _by(v):
    return v if v in By.__args__ else None


def _names_hidden(s, hidden):
    q = C.squash(s)
    return any(C.squash(h) and C.squash(h) in q for h in hidden or ())


def _record(src, raw, verbs, ids, resolved):
    """-> (fields, withheld_record, dropped_fields). An item id shows only when ids knows it and does not hide it
    (ids None: identity unavailable, the record is withheld); any other unsafe or unproven value drops that field.
    Values are mapped to closed sets here, never copied as text."""
    r = {k: raw.get(k) for k in RAW_FIELDS[src] if k in raw}
    f, dropped = {"source": src, "t": r.get("t")}, 0
    hidden = ids.hidden if ids is not None else ()

    def sha(v):
        nonlocal dropped
        if v in (None, ""):
            return
        full = resolved.get(str(v).strip().lower())
        if full:
            f["sha"] = full
        else:
            dropped += 1

    def name(key, v):
        nonlocal dropped
        if v in (None, ""):
            return
        root, trimmed = (None, True) if ids is None or not isinstance(v, str) else C.registered_name(v, ids.known)
        if root is None or _names_hidden(v, hidden):
            dropped += 1
        else:
            f[key] = root               # the registry's name, never the source's text; a dropped suffix counts
            dropped += int(trimmed)

    def ev(paths):
        nonlocal dropped
        ok = []
        for p in paths:
            # a populated non-string path (0, False) is refused and counted, never read as absent (review r8)
            shown, refused = C.evidence_view(p, hidden) if isinstance(p, str) and p else (None, p not in (None, ""))
            if shown and ids is None and not shown.endswith("/"):
                shown, refused = shown.rsplit("/", 1)[0] + "/", True
            if shown and C.evidence_problem(shown):        # e.g. an account in the displayed root: dropped, counted
                shown, refused = None, True
            dropped += int(refused)
            if shown and len(ok) < 4:
                ok.append(shown)
        if ok:
            f["evidence"] = tuple(ok)

    def stem(rel):
        if rel is not None and not isinstance(rel, str):
            return rel                  # a populated non-string path (0, False) reaches name(), which refuses and counts it (r9)
        b = str(rel or "").replace("\\", "/").rsplit("/", 1)[-1]
        return b.rsplit(".", 1)[0] if "." in b else b

    iid = r.get("id") if src == "ledger" else r.get("item") if src == "verdict" else None
    if iid not in (None, ""):
        if not _digest_id_ok(iid, ids):      # unknown, hidden, unsafe, or an account across its edge
            return None, True, 0
        f["item"] = iid
    if src == "ledger":
        f["cls"] = class_of(r.get("why"))
        verb = r.get("event")
        f["verb"] = verb if isinstance(verb, str) and verb in verbs else "other"
        f["by"] = _by(r.get("ranBy")) or _by(r.get("seat"))
        dropped += _refused(r.get("ranBy") or r.get("seat"), f["by"])
        sha(r.get("sha"))
    elif src == "verdict":
        art = bool(r.get("art"))
        f["cls"] = "art" if art else class_of("delegated: " + str(r.get("class") or ""))
        name("subject", r.get("subject"))
        f["decision"], pick = decision_of(r.get("decision"))
        if pick:
            f["pick"] = pick
        f["judge"] = judges_of(r.get("judge_keys"))
        ev([r.get("rel")])
    elif src == "commit":
        line = str(r.get("class") or "")
        f["cls"] = class_of("delegated: " + line)
        f["decision"], pick = commit_decision(line)
        if pick:
            f["pick"] = pick
        f["by"] = "git"
        sha(r.get("sha"))
    elif src == "marks":
        f["cls"] = "art marks"
        typ, reason = r.get("type"), r.get("reason")
        typ, reason = (x if isinstance(x, str) else None for x in (typ, reason))   # a list is unhashable (r4)
        if typ not in ("ban", "unban", "ban_hit", "live"):
            return None, True, 0        # an unknown mark is withheld, never read as an install over a keep (r6)
        f["action"] = {"ban": "banned", "unban": "unbanned", "ban_hit": "ban_hit"}.get(typ) or (
            {"archive": "archived", "restore-archive": "restored", "x-delete": "x_removed"}.get(reason,
                                                                                                "installed_over_keep"))
        f["by"] = "art_pipeline" if typ == "ban_hit" else "art_enact"
        name("subject", stem(r.get("rel")))
    elif src == "art_install":
        f["cls"] = class_of(r.get("why"))
        f["action"] = "installed"
        f["by"] = _by(r.get("seat"))
        dropped += _refused(r.get("seat"), f["by"])
        name("subject", stem(r.get("rel")))
    elif src == "leftovers":
        f["cls"] = "leftovers"
        k = r.get("kind")
        f["kind"] = k if k in LeftKind.__args__ else "other"
        f["by"] = "leftovers"
        ev([r.get("archive")])
    elif src == "release":
        f["cls"] = "ceiling release"
        m, sg = r.get("mod"), r.get("stage")
        if isinstance(m, str) and m in _mod_domain():
            f["mod"] = m
        else:
            dropped += int(m not in (None, ""))
        if isinstance(sg, str) and sg in ReleaseStage.__args__:
            f["stage"] = sg
        else:
            dropped += int(sg not in (None, ""))
        f["by"] = _by(r.get("by"))
        dropped += _refused(r.get("by"), f["by"])
    elif src == "deletion":
        f["cls"] = "ledger deletion"
        m, sc, k, wo = r.get("mod"), r.get("shard_class"), r.get("kind"), r.get("was_open")
        for key, val, dom in (("mod", m, _mod_domain()), ("shard_class", sc, ShardClass.__args__),
                              ("entry_kind", k, EntryKind.__args__)):
            if isinstance(val, str) and val in dom:
                f[key] = val
            else:
                dropped += int(val not in (None, ""))     # an unknown value is withheld and counted, never shown
        if isinstance(wo, bool):
            f["was_open"] = "was open" if wo else "was not open"
    elif src == "store_act":
        f["cls"] = "store act"
    return {k: v for k, v in f.items() if v is not None}, False, dropped


def project_owner_asks(asks, ids):
    """asks: [{"id", "filed" (aware datetime or None), "age_hours", "state", "needs", "blocked", "waiting", "chain"}]
    (delegated_digest.owner_asks), or None when the ledger did not read. -> the OwnerAsks data, oldest first. An id
    outside the page identity is withheld and counted; an ask with no filing time or an unknown state/needs is
    malformed and counted. Nothing but these closed fields is read."""
    if asks is None:
        return {"state": "unmeasured"}
    out, held, bad = [], 0, 0
    for a in asks:
        if not _digest_id_ok(a.get("id"), ids):
            held += 1
            continue
        f = a.get("filed")
        if (not isinstance(f, dt.datetime) or f.tzinfo is None or a.get("state") not in State.__args__
                or a.get("needs") not in Needs.__args__):
            bad += 1
            continue
        out.append({"id": a["id"], "filed": f, "age_hours": int(a.get("age_hours") or 0), "state": a["state"],
                    "needs": a["needs"], "blocked": bool(a.get("blocked")), "waiting": int(a.get("waiting") or 0),
                    "chain": int(a.get("chain") or 0)})
    out.sort(key=lambda d: (d["filed"], d["id"]))
    return {"state": "measured", "asks": tuple(out), "withheld": held, "malformed": bad}


MONITOR_COUNTS = ("bundle_runs", "bundle_of_one_runs", "single_runs", "set_downs", "prev_set_downs", "not_sincere",
                  "sincere", "could_not_judge", "backward_moves", "born", "closed", "bundle_born", "bundle_closed",
                  "polish_changes", "polish_findings", "polish_files_ripe", "polish_files_regressed", "plain_files_ripe",
                  "plain_files_regressed")


def project_monitor(m):
    """m: work_bundle_monitor.digest_fields() (a dict of the closed counts, the date and the report path), or None when
    it could not be read. A count that is not a whole number reads UNMEASURED; a report path of any other shape is not
    carried. Nothing but these closed fields is read."""
    if not isinstance(m, dict) or m.get("state") != "measured":
        return {"state": "unmeasured"}
    out = {"state": "measured"}
    d = m.get("date")
    if isinstance(d, str) and re.fullmatch(r"20\d\d-(0[1-9]|1[0-2])-(0[1-9]|[12]\d|3[01])", d):
        out["date"] = d
    for k in MONITOR_COUNTS:
        v = m.get(k)
        if type(v) is int and 0 <= v <= C.COUNT_MAX:
            out[k] = v
    if type(m.get("born_line_crossed")) is bool:
        out["born_line_crossed"] = m["born_line_crossed"]
    r = m.get("report")
    if isinstance(r, str) and re.fullmatch(r"[A-Z]:\\ClaudeWork\\rimmandrake\\work_bundle_monitor\\report_20\d\d-\d\d-\d\d\.md", r):
        out["report"] = r
    return out


ANSWER_COUNTS = ("messages", "no_answer", "first_median_s", "first_p90_s", "over_one_min", "done_median_s")


def project_answer(a):
    """a: answer_first.digest_fields() (the closed counts and the day), or None when it could not be read. A count that
    is not a whole number reads UNMEASURED. Nothing but these closed fields is read."""
    if not isinstance(a, dict) or a.get("state") != "measured":
        return {"state": "unmeasured"}
    out = {"state": "measured"}
    d = a.get("date")
    if isinstance(d, str) and re.fullmatch(r"20\d\d-(0[1-9]|1[0-2])-(0[1-9]|[12]\d|3[01])", d):
        out["date"] = d
    for k in ANSWER_COUNTS:
        v = a.get(k)
        if type(v) is int and 0 <= v <= C.COUNT_MAX:
            out[k] = v
    return out


def project_digest(date, floor, cut, raw, status, ids=None, resolve=None, asks=None, monitor=None, answer=None):
    """THE way to make a DigestPage. raw: [{"source": <Source>, <RAW_FIELDS of it>...}] (readers extract these from
    the records); status: {source: {"state", "fault", "malformed", "all_time"?, "newest"?}}; ids: Identity, or None
    when the ledger could not be read (every record naming an item is then withheld: fail closed); resolve: the sha
    resolver (blind_core.git_resolver), None = no sha is shown; asks: the open OWNER items (project_owner_asks; None =
    UNMEASURED). Withheld records and dropped fields are counted per source. Raises ValueError only on a programming
    error (a bad time or source)."""
    verbs = _verbs()
    ids = _identity(ids)
    per = {s: {"records": 0, "withheld": 0, "fields_withheld": 0} for s in SOURCES}
    for r in raw:
        if r.get("source") not in per:
            raise ValueError("unknown source %r" % (r.get("source"),))
    resolved = _resolve(resolve, [r.get("sha") for r in raw if r.get("source") in ("ledger", "commit")])
    recs = []
    for r in raw:
        src = r["source"]
        fields, held, dropped = _record(src, r, verbs, ids, resolved)
        if held:
            per[src]["withheld"] += 1
            continue
        per[src]["fields_withheld"] += dropped
        per[src]["records"] += 1
        recs.append(fields)
    recs.sort(key=lambda d: d["t"], reverse=True)
    sources = []
    for s in SOURCES:
        st = status.get(s) or {"state": "unmeasured", "fault": "error", "malformed": 0}
        d = dict(per[s], source=s, state=st["state"], fault=st["fault"], malformed=st.get("malformed", 0))
        for k in ("all_time", "newest"):
            if st.get(k) is not None:
                d[k] = st[k]
        sources.append(d)
    return _issue(DigestPage, {"schema": SCHEMA, "date": date, "floor": floor, "cut": cut, "records": tuple(recs),
                               "sources": tuple(sources), "owner_asks": project_owner_asks(asks, ids),
                               "monitor": project_monitor(monitor), "answer_first": project_answer(answer)}, ids)


# -------------------------------------------------------------------------------------- queue / item ------
class QueueItem(_Closed):
    id: ItemId
    state: State
    blocked: bool
    kind: Optional[Kind] = None
    needs: Needs
    row: Optional[Row] = None


class QueueSection(_Closed):
    title: SectionTitle
    items: tuple[QueueItem, ...]


class BlindQueue(_Closed):
    seat: Seat
    withheld: Count
    fields_withheld: Count
    sections: tuple[QueueSection, ...]


class NoteRef(_Closed):
    t: Optional[Time] = None
    seat: Optional[Seat] = None
    refs: tuple[ItemId, ...] = ()
    shas: tuple[Sha, ...] = ()


class ItemEvent(_Closed):
    t: Optional[Time] = None
    verb: LedgerVerb
    seat: Optional[Seat] = None


class BlindItemPage(_Closed):
    id: Optional[ItemId] = None
    withheld: bool = False
    state: Optional[State] = None
    blocked: bool = False
    kind: Optional[Kind] = None
    owner: Optional[Seat] = None
    needs: Optional[Needs] = None
    closed_sha: Optional[Sha] = None
    superseded_by: Optional[ItemId] = None
    superseded_withheld: bool = False
    fields_withheld: Count = 0
    notes_total: Count = 0
    category: Optional[NoteCategory] = None
    notes_matching: Optional[Count] = None
    notes: tuple[NoteRef, ...] = ()
    events_total: Count = 0
    events: tuple[ItemEvent, ...] = ()


def _section_title(t):
    t = str(t or "").split(" — ")[0].strip()
    return t if t in SectionTitle.__args__ else "OTHER"


def _time(ts):
    try:
        d = dt.datetime.fromisoformat(str(ts).replace("Z", "+00:00"))
    except (TypeError, ValueError):
        return None
    if d.tzinfo is None:
        return None
    try:
        return d.astimezone(dt.timezone.utc)
    except (OverflowError, ValueError):     # parses, but UTC is out of range (0001-01-01T00:00+01:00): review r8
        return None


def _refused(v, shown=None):
    """1 when a POPULATED field was refused (shown is None), else 0: a dropped field is counted (module docstring)."""
    return int(v not in (None, "") and shown is None)


def _account_edge(iid):
    """Could `iid` and a neighbouring word on its line spell an account (the page gate matches accounts per LINE,
    squashed)? True when the id's squashed end is a 4+ character start of an account key, or its start a 4+ character
    end of one: `..._TO_<name>` + ` note` squashes to an account key, and the gate then refused the WHOLE digest
    (OWNER_ASKS_MEASURE_AGE_IN_DIGEST, 2026-11-04). Such an id is withheld and counted, never shown. A registry
    that does not read refuses the id (fail closed)."""
    try:
        q, keys = C.squash(iid), [k for k in C.account_keys() if len(k) > 4]
    except Exception:  # noqa: BLE001 - RegistryUnavailable and the like: never show what cannot be checked
        return True
    return any(q.endswith(k[:n]) or q.startswith(k[-n:]) for k in keys for n in range(4, len(k)))


def _id_ok(iid, ids):
    ids = _identity(ids)
    return (ids is not None and isinstance(iid, str) and iid in ids.known and iid not in ids.hidden
            and not C.item_id_problem(iid))


def _digest_id_ok(iid, ids):
    """The digest's id rule: _id_ok, and no account across the id's edge. Digest lines put free words beside an id
    (`**ID** note by BENCH`), so the per-line gate can join them; queue rows are cells and keep _id_ok."""
    return _id_ok(iid, ids) and not _account_edge(iid)


def project_queue(seat, groups, ids, withheld=()):
    """groups: [(section title, [rimflow Item])] in the queue's order; ids: Identity (None: identity unavailable,
    every row is withheld); withheld: ids of the seat's open withheld items the caller knows of. The page counts the
    union of those and every row met in groups that is not shown (each once). The kind is a closed enum (else
    "other"), the row a 1-2 digit number (else dropped and counted). Titles, reasons and summaries are never read."""
    sections, held, dropped = [], set(), 0
    for title, items in groups:
        tt = _section_title(title)
        rows = []
        for it in items:
            if not _id_ok(it.id, ids):
                held.add(str(it.id))
                continue
            row = {"id": it.id, "state": it.state, "blocked": bool(it.blocked), "needs": it.needs}
            if it.kind not in (None, ""):
                row["kind"] = _kind(it.kind)
            if it.row not in (None, ""):
                if re.fullmatch(r"[0-9]{1,2}", str(it.row)):
                    row["row"] = str(it.row)
                else:
                    dropped += 1
            rows.append(row)
        if rows and tt:
            sections.append({"title": tt, "items": tuple(rows)})
    return _issue(BlindQueue, {"seat": seat, "withheld": len(held | {str(i) for i in withheld}),
                               "fields_withheld": dropped, "sections": tuple(sections)}, ids)


_REF_RE = re.compile(r"(?<![A-Za-z0-9._-])[A-Za-z][A-Za-z0-9._-]{2,}")   # whole tokens only: 0X is not X (r3)
_SHA_IN = re.compile(r"(?i)(?<![\w-])[0-9a-f]{7,40}(?![\w-])")  # a candidate only: shown ONLY when it resolves to a commit
#        (7: git's short sha, as C.CAND_RE; BLIND_REFS_WIDEN_SHORT_SHA_HIDDEN; any case, lowered: review r7)


def _sha_like(m):
    """Is an UNRESOLVED candidate counted as a withheld sha? 10+ chars: yes (as before). 7-9 chars: only when it mixes
    digits and letters; an all-digit number (a date, a count) or an all-letter word ("defaced") is not a sha."""
    return len(m) >= 10 or (any(c.isdigit() for c in m) and any(c.isalpha() for c in m))


def category_match(text, category):
    """Does a note start with the closed category, at a word boundary ("CUT" matches "CUT LIST: ...", not "CUTTER")?"""
    t = str(text or "").lstrip()
    return t.startswith(category) and (len(t) == len(category) or not (t[len(category)].isalnum()
                                                                        or t[len(category)] == "_"))


def project_item(it, notes, others, ids, last=10, category=None, resolve=None):
    """One item page. notes / others: its ledger events (dicts) in order; ids: Identity (None: the page is withheld);
    category: one of NOTE_CATEGORIES or None (any other value raises: no free-text filter, no count oracle); resolve:
    the sha resolver (None: no sha shown). A note's TEXT never reaches the page: only its time, seat, the known
    non-withheld item ids it names and the commits its shas resolve to."""
    if category is not None and category not in NOTE_CATEGORIES:
        raise ValueError("a blind note filter is one of NOTE_CATEGORIES")
    if not _id_ok(it.id, ids):
        return _issue(BlindItemPage, {"withheld": True})
    d = {"id": it.id, "state": it.state, "blocked": bool(it.blocked), "needs": it.needs, "fields_withheld": 0}
    if it.owner in Seat.__args__:
        d["owner"] = it.owner
    d["fields_withheld"] += _refused(it.owner, d.get("owner"))
    if it.kind:
        d["kind"] = _kind(it.kind)
    d["notes_total"] = len(notes)
    match = [n for n in notes if category_match(n.get("text"), category)] if category else notes
    if category:
        d["category"], d["notes_matching"] = category, len(match)
    shown = match[-last:] if last else match
    cands = [it.closed_sha] + [m.lower() for n in shown for m in _SHA_IN.findall(str(n.get("text") or ""))]
    resolved = _resolve(resolve, cands)
    if it.closed_sha:
        full = resolved.get(str(it.closed_sha).strip().lower())
        if full:
            d["closed_sha"] = full
        else:
            d["fields_withheld"] += 1
    if it.superseded_by:
        if _id_ok(it.superseded_by, ids):
            d["superseded_by"] = it.superseded_by
        else:
            d["superseded_withheld"] = True
            d["fields_withheld"] += 1
    refs = []
    for n in shown:
        text = str(n.get("text") or "")
        rid, hid = [], set()
        for w in _REF_RE.findall(text):
            w = w.rstrip("._-")              # "see X." names X: sentence punctuation is not the id (review night r2)
            if w == it.id or w in rid:
                continue
            if _id_ok(w, ids):
                rid.append(w)
            elif ids is not None and (w in ids.known or w in ids.hidden):
                hid.add(w)                   # a known id withheld (hidden): dropped and counted, never named
        found = list(dict.fromkeys(m.lower() for m in _SHA_IN.findall(text)))      # distinct candidates per note (the count policy)
        shas = tuple(dict.fromkeys(resolved[m] for m in found if m in resolved))
        d["fields_withheld"] += (sum(m not in resolved and _sha_like(m) for m in found) + max(0, len(shas) - 6)
                                 + max(0, len(rid) - 12) + len(hid))
        shas = shas[:6]
        ref = {"refs": tuple(rid[:12]), "shas": shas}
        t = _time(n.get("ts"))
        if t:
            ref["t"] = t
        if n.get("seat") in Seat.__args__:
            ref["seat"] = n["seat"]
        d["fields_withheld"] += _refused(n.get("ts"), t) + _refused(n.get("seat"), ref.get("seat"))
        refs.append(ref)
    d["notes"] = tuple(refs)
    verbs = _verbs()
    d["events_total"] = len(others)
    evs = []
    for e in (others[-last:] if last else others):
        v = e.get("event")
        x = {"verb": v if isinstance(v, str) and v in verbs else "other"}
        t = _time(e.get("ts"))
        if t:
            x["t"] = t
        if e.get("seat") in Seat.__args__:
            x["seat"] = e["seat"]
        d["fields_withheld"] += _refused(e.get("ts"), t) + _refused(e.get("seat"), x.get("seat"))
        evs.append(x)
    d["events"] = tuple(evs)
    return _issue(BlindItemPage, d, ids)


# ------------------------------------------------------------------------------------------- note ---------
class BlindNote(_Closed):
    role: NoteRole
    outcome: NoteOutcome
    mode: Optional[NoteMode] = None
    run: bool = False                  # the record named a unit: rendered as the word "run", never the unit name


def project_note(b):
    """The dispatcher's blind note as the closed model (its stdlib twin is blind_core.note_text, which the 2-minute
    tick uses). -> BlindNote, or None when the record is not closed. The unit is checked, never kept."""
    if C.note_problem(b):
        return None
    d = {k: b[k] for k in ("role", "outcome", "mode") if b.get(k) is not None}
    d["run"] = b.get("unit") is not None
    return _issue(BlindNote, d)


def render_note(n):
    n, _ids = _issued(n, BlindNote)
    b = {k: v for k, v in (("role", n.role), ("outcome", n.outcome), ("mode", n.mode)) if v is not None}
    if n.run:
        b["unit"] = "rm-role-%s-1" % n.role.lower()      # note_text never renders the unit; it only says "run"
    t = C.note_text(b)                                   # written through blind_core.Page: gated, fails closed
    if t is None:
        raise ValueError("blind page guard refused the note")
    return _guard(t)


_SPLIT = re.compile(r"[\s|*()\[\],:;·—→+=#/×'\"!?<>]+")


_GUARD_SHA = re.compile(r"^(?=[0-9a-f]*[a-f])(?=[0-9a-f]*[0-9])[0-9a-f]{7,40}$")   # a rendered sha (hex, mixed)
_GUARD_SHA_AT = re.compile(r"\b(sha|git) [0-9a-f]{12}\b")             # a rendered (resolved) sha, by its label
_GUARD_GROUPED = re.compile(r"\d,\d{3}(?!\d)")                                    # 45,000: never a count we print
_GUARD_COUNT = re.compile(r"^[0-9]{1,6}$")                                          # a count the program computed


def page_problem(text):
    """The final guard, independent of the models: every word of a rendered page passes blind_core.ident_problem
    (backticked evidence paths pass evidence_problem instead). -> None, or the first refused word's closed reason
    (never the word). A renderer that trips this raises instead of returning a page: it fails closed."""
    for p in re.findall(r"`([^`]*)`", text):
        if C.evidence_problem(p):
            return "evidence path"
    if _GUARD_GROUPED.search(text):
        return "word: number"
    body = re.sub(r"`[^`]*`", " ", text)
    if any(C.account_in(m.group(0).split(" ")[1]) for m in _GUARD_SHA_AT.finditer(body)):
        return "word: account_name"        # a labelled sha is exempt from the word grammar, never from accounts (r4 H1)
    body = _GUARD_SHA_AT.sub(r"\1", body)   # a sha the renderer printed after its label may be all digits (0.4% of shas)
    for w in _SPLIT.split(body):
        w = w.strip(".-")
        if not w or _GUARD_SHA.match(w) or _GUARD_COUNT.match(w):
            if w and C.account_in(w):
                return "word: account_name"
            continue
        r = C.ident_problem(w, 140)
        if r:
            return "word: %s" % r
    return None


def _guard(text):
    r = page_problem(text)
    if r:
        raise ValueError("blind page guard refused the page (%s)" % r)
    return text


# ------------------------------------------------------------------------------------------ render -------
# Every renderer writes through blind_core.Page (the allowlist renderer): template words from TEMPLATE_VOCAB only,
# labels from the registered domains only, ids and names through the page's Identity, numbers of a declared measure,
# and a sha or path as an opaque handle E<n>, never raw. A value no emitter accepts cannot reach a page; the finished
# page then passes Page.text()'s whole-page gate and, as a second, older layer, page_problem.
TEMPLATE_VOCAB = frozenset("""
a agent all alone an and any as at be beginning blind BLOCKED Built by call calls category check class classes
closed commit could count counted decisions delegated Delegated delegation_policy digest E each empty events every
Every evidence field fields file first from git grouped handle handles hold ids Ids in Instrument is it item its
judge judges kind kinds line logged malformed may md measured names needs never newest no No not notes number ones
only open Operations or other overturn owner page path policy program queue reach reaches read reasons record
records refs resolves row rows s say seat see sha shown so some source sources state states summaries superseded
text the this time times titles to To took unassigned under UNMEASURED UTC verb view window withheld without words
you
Open asks oldest age days hours since filed wait waiting direct live chain blocks reaches Visibility default applied
recommended decide yes how many whose The This Withheld ask block cut items ledger of on one
Temporary Work Bundle Monitor bundle bundles runs single ticket set downs day before judged sincere SINCERE NOT JUDGE
COULD backward moves report Conductor reads full monitor
Answer typed message messages his median nine ten within minute finished work answered seconds transcripts
tickets born polish changes fresh reader findings ripe files with regressed without LINE CROSSED per over two
store act acts setting after undo command store_acts date ops_watch folder last Each who
""".split())
SRC_LABELS = ("ledger events", "judge verdict files", "Delegated commits", "art mark acts", "delegated art installs",
              "leftover deletions", "ceiling releases", "ledger deletions", "store acts")
_SRC_LABEL = dict(zip(SOURCES, SRC_LABELS))
_VERB_DOMAIN = []


def _verb_domain():
    if not _VERB_DOMAIN:
        _VERB_DOMAIN.append(tuple(sorted(_verbs() | {"other"})))
    return _VERB_DOMAIN[0]


_MOD_DOMAIN_CACHE = {}


def _mod_domain():
    """The mods a ceiling release may name: the advancing list from the control store (release refuses any other)."""
    rf = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "rimflow")
    if rf not in sys.path:
        sys.path.insert(0, rf)
    import control as CTL
    try:
        mods = CTL.advancing_mods()
    except (CTL.Unreadable, CTL.Refused, OSError, ValueError):
        mods = []
    dom = tuple(sorted(m for m in mods if isinstance(m, str) and re.fullmatch(r"[A-Za-z]{2,40}", m)))
    return _MOD_DOMAIN_CACHE.setdefault(dom, dom)


def _page(ids, mod_dom=None):
    """A Page for one blind render: the registered domains, and the Identity the projection used (None: no item id
    and no name can be written)."""
    mods = _mod_domain() if mod_dom is None else mod_dom
    enums = (Source.__args__, DigestClass.__args__, Decision.__args__, Pick.__args__, MarkAction.__args__,
             JudgeFamily.__args__, By.__args__, LeftKind.__args__, SourceFault.__args__, Seat.__args__,
             State.__args__, Needs.__args__, Kind.__args__, SectionTitle.__args__, NoteCategory.__args__, SRC_LABELS,
             _verb_domain(), ReleaseStage.__args__, mods, ShardClass.__args__,
             EntryKind.__args__, WasOpen.__args__)
    if ids is None:
        return C.Page(TEMPLATE_VOCAB, enums)
    return C.Page(TEMPLATE_VOCAB, enums, item_ok=lambda i: _id_ok(i, ids),
                  name_ok=lambda n: C.registered_name(n, ids.known) == (n, False) and not _names_hidden(n, ids.hidden))


def _rec_line(P, r, mod_dom=None):
    P.lit("- ")
    P.time(r.t, "hm")
    P.lit(" ")
    P.enum(r.source, Source.__args__)
    if r.item:
        P.lit(" **")
        P.item(r.item)
        P.lit("**")
    if r.subject:
        P.lit(" ")
        P.name(r.subject)
    if r.verb:
        P.lit(" ")
        P.enum(r.verb, _verb_domain())
    if r.decision:
        P.lit(" ")
        P.enum(r.decision, Decision.__args__)
        if r.pick:
            P.lit(" ")
            P.enum(r.pick, Pick.__args__)
    if r.action:
        P.lit(" ")
        P.enum(r.action, MarkAction.__args__)
    if r.kind:
        P.lit(" ")
        P.enum(r.kind, LeftKind.__args__)
    if r.mod:
        P.lit(" ")
        P.enum(r.mod, _mod_domain() if mod_dom is None else mod_dom)
    if r.stage:
        P.lit(" at ")
        P.enum(r.stage, ReleaseStage.__args__)
    if r.shard_class:
        P.lit(" ")
        P.enum(r.shard_class, ShardClass.__args__)
    if r.entry_kind:
        P.lit(" ")
        P.enum(r.entry_kind, EntryKind.__args__)
    if r.was_open:
        P.lit(" ")
        P.enum(r.was_open, WasOpen.__args__)
    if r.judge:
        P.lit(" judge ")
        for k, j in enumerate(r.judge):
            if k:
                P.lit("+")
            P.enum(j, JudgeFamily.__args__)
    if r.by:
        P.lit(" by ")
        P.enum(r.by, By.__args__)
    if r.sha:
        P.lit(" git " if r.source == "commit" else " sha ")
        P.handle("sha", r.sha)
    if r.evidence:
        P.lit(" evidence")
        for p in r.evidence:
            P.lit(" ")
            P.handle("path", C.evidence_native(p))
    P.lit("\n")


def _answer_section(P, a):
    """The answer-first line of the day before the digest: how long his typed messages waited for the first line of
    the Conductor's answer, apart from the finished work (answer_first.py; whole seconds and counts only)."""
    P.lit("## Answer first\n\n")
    if a.state != "measured" or a.messages is None:
        P.lit("UNMEASURED: the Conductor transcripts could not be read. This is UNMEASURED, not empty.\n\n")
        return
    if a.date:
        P.date(a.date)
        P.lit(": ")
    if a.messages == 0:
        P.lit("no typed message of his (measured).\n\n")
        return
    P.num(a.messages, "answer_count")
    P.lit(" typed message(s) of his; first line median ")
    for label, v in ((None, a.first_median_s), (" s, nine in ten within ", a.first_p90_s)):
        if label:
            P.lit(label)
        if v is None:
            P.lit("UNMEASURED")
        else:
            P.num(v, "answer_seconds")
    P.lit(" s, over one minute ")
    if a.over_one_min is None:
        P.lit("UNMEASURED")
    else:
        P.num(a.over_one_min, "answer_count")
    P.lit("; finished work median ")
    if a.done_median_s is None:
        P.lit("UNMEASURED")
    else:
        P.num(a.done_median_s, "answer_seconds")
        P.lit(" s")
    P.lit("; not answered ")
    if a.no_answer is None:
        P.lit("UNMEASURED")
    else:
        P.num(a.no_answer, "answer_count")
    P.lit(".\n\n")


def _monitor_section(P, m):
    """The Temporary Work Bundle Monitor's one line: the day's counts and the report as a handle (the Conductor reads
    the full report; no token figure is on this page)."""
    P.lit("## Temporary Work Bundle Monitor\n\n")
    if m.state != "measured":
        P.lit("UNMEASURED: the monitor could not be read. This is UNMEASURED, not empty.\n\n")
        return

    def n(v):
        if v is None:
            P.lit("UNMEASURED")
        else:
            P.num(v, "monitor_count")
    if m.date:
        P.date(m.date)
        P.lit(": ")
    for k, (label, v) in enumerate((("bundle runs ", m.bundle_runs), ("bundles of one ", m.bundle_of_one_runs),
                                    ("single ticket runs ", m.single_runs))):
        P.lit((", " if k else "") + label)
        n(v)
    P.lit("; set downs ")
    n(m.set_downs)
    if m.prev_set_downs is not None:
        P.lit(" (the day before ")
        n(m.prev_set_downs)
        P.lit(")")
    P.lit("; judged NOT SINCERE ")
    n(m.not_sincere)
    P.lit(", SINCERE ")
    n(m.sincere)
    P.lit(", COULD NOT JUDGE ")
    n(m.could_not_judge)
    P.lit("; backward moves ")
    n(m.backward_moves)
    P.lit("; tickets born ")
    n(m.born)
    P.lit(", closed ")
    n(m.closed)
    P.lit(" (bundle runs born ")
    n(m.bundle_born)
    P.lit(", closed ")
    n(m.bundle_closed)
    P.lit(")")
    if m.born_line_crossed:
        P.lit(", LINE CROSSED: bundle runs born per closed over one on two days")
    P.lit("; polish changes ")
    n(m.polish_changes)
    P.lit(", fresh reader findings ")
    n(m.polish_findings)
    P.lit("; ripe files with polish regressed ")
    n(m.polish_files_regressed)
    P.lit(" of ")
    n(m.polish_files_ripe)
    P.lit(", without polish ")
    n(m.plain_files_regressed)
    P.lit(" of ")
    n(m.plain_files_ripe)
    P.lit("; the Conductor reads the full report ")
    if m.report:
        P.handle("path", m.report)
    else:
        P.lit("UNMEASURED")
    P.lit(".\n\n")


def _asks_section(P, oa):
    """The open OWNER asks (OWNER_ASKS_MEASURE_AGE_IN_DIGEST, D4(a)): a snapshot at the cut, oldest first. Visibility
    only: the page states that no default is applied or recommended."""
    seat = "OWNER"
    P.lit("## Open ")
    P.enum(seat, Seat.__args__)
    P.lit(" asks")
    if oa.state != "measured":
        P.lit(" UNMEASURED\n\nThe ledger could not be read: no ask is shown or counted. This is UNMEASURED, not "
              "empty.\n\n")
        return
    P.lit(" ")
    P.num(len(oa.asks), "owner_asks")
    P.lit("\n\nEvery open item on the ")
    P.enum(seat, Seat.__args__)
    P.lit(" seat at the cut, oldest first: its age since filed, and how many open items wait on it (direct: a live "
          "block names it; chain: a chain of live blocks reaches it, direct ones in). Visibility only: no default is "
          "applied or recommended; you decide each one. Withheld: ")
    P.num(oa.withheld, "withheld")
    P.lit("; malformed: ")
    P.num(oa.malformed, "malformed")
    P.lit(".\n\n")
    if not oa.asks:
        P.lit("No open ")
        P.enum(seat, Seat.__args__)
        P.lit(" item.\n\n")
        return
    P.lit("| item | filed | age days | age hours | state | needs | BLOCKED | waiting direct | waiting chain |\n"
          "|---|---|---|---|---|---|---|---|---|\n")
    for a in oa.asks:
        P.lit("| ")
        P.item(a.id)
        P.lit(" | ")
        P.time(a.filed, "iso")
        P.lit(" | ")
        P.num(a.age_hours // 24, "age_days")
        P.lit(" | ")
        P.num(a.age_hours, "age_hours")
        P.lit(" | ")
        P.enum(a.state, State.__args__)
        P.lit(" | ")
        P.enum(a.needs, Needs.__args__)
        P.lit(" | yes | " if a.blocked else " | no | ")
        P.num(a.waiting, "waiting")
        P.lit(" | ")
        P.num(a.chain, "waiting_chain")
        P.lit(" |\n")
    P.lit("\n")


def render_digest(page):
    """DigestPage -> markdown (a blind_core.Rendered: .handles maps each E<n> to its sha or path), written through
    the allowlist Page. Records grouped by class, newest first."""
    page, ids = _issued(page, DigestPage)
    mod_dom = _mod_domain()
    P = _page(ids, mod_dom)
    total = len(page.records)
    blind = [s for s in page.sources if s.state != "measured"]
    P.lit("# Delegated calls digest ")
    P.date(page.date)
    P.lit("\n\nEvery call an agent took without you under delegation_policy.md from ")
    if page.floor is None:
        P.lit("the beginning")
    else:
        P.time(page.floor, "iso")
    P.lit(" to ")
    P.time(page.cut, "iso")
    P.lit(" UTC, grouped by class, newest first. Built by a program from the records; every count is measured. Ids, "
          "classes, decisions, judges, times and evidence handles only: no record text, sha or path reaches this "
          "page; a handle (E and a number) names a commit or a file, and Operations alone resolves it. To overturn a "
          "line, say so in any words.\n\n**")
    P.num(total, "records")
    P.lit(" delegated record(s)")
    if blind:
        P.lit(" from the measured sources; UNMEASURED, so not counted: ")
        for k, s in enumerate(blind):
            if k:
                P.lit(", ")
            P.enum(_SRC_LABEL[s.source], SRC_LABELS)
    P.lit("**\n\n| source | state | records | malformed | withheld | fields withheld | all time |\n"
          "|---|---|---|---|---|---|---|\n")
    for s in page.sources:
        P.lit("| ")
        P.enum(_SRC_LABEL[s.source], SRC_LABELS)
        P.lit(" | ")
        if s.state == "measured":
            P.lit("measured")
            if s.fault != "none":
                P.lit(", ")
                P.enum(s.fault, SourceFault.__args__)
            P.lit(" | ")
            P.num(s.records, "records")
        else:
            P.lit("UNMEASURED ")
            P.enum(s.fault, SourceFault.__args__)
            P.lit(" | UNMEASURED")
        for v, m in ((s.malformed, "malformed"), (s.withheld, "withheld"), (s.fields_withheld, "fields_withheld")):
            P.lit(" | ")
            P.num(v, m)
        P.lit(" | ")
        if s.all_time is None:
            P.lit("-")
        else:
            P.num(s.all_time, "all_time")
        P.lit(" |\n")
    P.lit("\n")
    if total == 0 and len(blind) == len(page.sources):
        P.lit("No source could be read: this window is UNMEASURED, not empty.\n\n")
    elif total == 0:
        newest = max((s.newest for s in page.sources if s.newest and s.state == "measured"), default=None)
        P.lit("No delegated record in the measured sources; the UNMEASURED ones may hold some. " if blind else
              "No delegated record in the window. ")
        P.lit("Instrument check: the measured sources see ")
        P.num(sum(s.all_time or 0 for s in page.sources if s.state == "measured"), "all_time")
        P.lit(" delegated record(s) in all time, the newest at ")
        if newest:
            P.time(newest, "iso")
        else:
            P.lit("-")
        P.lit(".\n\n")
    _asks_section(P, page.owner_asks)
    _monitor_section(P, page.monitor)
    _answer_section(P, page.answer_first)
    groups = {}
    for r in page.records:
        groups.setdefault(r.cls, []).append(r)
    for cls in sorted(groups, key=lambda k: (-len(groups[k]), k)):
        rs = groups[cls]
        P.lit("## ")
        P.enum(cls, DigestClass.__args__)
        P.lit(" ")
        P.num(len(rs), "class_records")
        P.lit(" record(s)")
        if cls == "unclassified":
            P.lit(" (no policy class logged)")
        P.lit("\n\n")
        if cls == "store act":      # the count and the place only: a value of a setting may be an account figure
            P.num(len(rs), "class_records")
            P.lit(" store act(s) since the last digest. Each act, with its setting, before, after, who and undo "
                  "command, is in the owner file store_acts of this date in the ops_watch owner folder.\n\n")
            continue
        for r in rs:
            _rec_line(P, r, mod_dom)
        P.lit("\n")
    return _guard(P.text())


def render_queue(q):
    q, ids = _issued(q, BlindQueue)
    P = _page(ids)
    P.lit("# ")
    P.enum(q.seat, Seat.__args__)
    P.lit(" queue blind view\n\nIds, states, kinds, needs and rows only: titles, reasons and summaries never reach "
          "this view. ")
    P.num(q.withheld, "withheld")
    P.lit(" open item(s) withheld, ")
    P.num(q.fields_withheld, "fields_withheld")
    P.lit(" field(s) withheld.\n\n")
    for s in q.sections:
        P.lit("## ")
        P.enum(s.title, SectionTitle.__args__)
        P.lit(" ")
        P.num(len(s.items), "section_items")
        P.lit("\n\n")
        for i in s.items:
            P.lit("- **")
            P.item(i.id)
            P.lit("** state ")
            P.enum(i.state, State.__args__)
            if i.blocked:
                P.lit(" BLOCKED")
            P.lit(" kind ")
            P.enum(i.kind or "task", Kind.__args__)
            P.lit(" needs ")
            P.enum(i.needs, Needs.__args__)
            P.lit(" row ")
            if i.row:
                P.num(int(i.row), "row")
            else:
                P.lit("unassigned")
            P.lit("\n")
        P.lit("\n")
    return _guard(P.text())


def render_item(p):
    p, ids = _issued(p, BlindItemPage)
    P = _page(ids)
    if p.withheld:
        P.lit("withheld from the blind view: Operations alone\n")
        return _guard(P.text())
    P.item(p.id)
    P.lit(" state ")
    P.enum(p.state, State.__args__)
    if p.blocked:
        P.lit(" BLOCKED")
    P.lit(" kind ")
    P.enum(p.kind or "task", Kind.__args__)
    P.lit(" owner ")
    if p.owner:
        P.enum(p.owner, Seat.__args__)
    else:
        P.lit("-")
    P.lit(" needs ")
    P.enum(p.needs, Needs.__args__)
    P.lit("\n")
    if p.closed_sha:
        P.lit("closed at sha ")
        P.handle("sha", p.closed_sha)
        P.lit("\n")
    if p.superseded_by or p.superseded_withheld:
        P.lit("superseded by ")
        if p.superseded_by:
            P.item(p.superseded_by)
        else:
            P.lit("a withheld item")
        P.lit("\n")
    if p.fields_withheld:
        P.num(p.fields_withheld, "fields_withheld")
        P.lit(" field(s) withheld\n")
    P.lit("notes ")
    P.num(p.notes_total, "notes_total")
    P.lit(" in all")
    if p.notes_matching is not None:
        P.lit(", ")
        P.num(p.notes_matching, "notes_matching")
        P.lit(" in category ")
        P.enum(p.category, NoteCategory.__args__)
    P.lit("; shown ")
    P.num(len(p.notes), "notes_shown")
    P.lit(", as the item ids and commit handles each names, never its text\n")
    for n in p.notes:
        P.lit("- ")
        if n.t:
            P.time(n.t, "iso")
        else:
            P.lit("-")
        P.lit(" ")
        if n.seat:
            P.enum(n.seat, Seat.__args__)
        else:
            P.lit("-")
        P.lit(" refs ")
        for k, r in enumerate(n.refs):
            if k:
                P.lit(" ")
            P.item(r)
        if not n.refs:
            P.lit("-")
        P.lit(" ")
        for k, s in enumerate(n.shas):
            P.lit(" sha " if k else "sha ")
            P.handle("sha", s)
        if not n.shas:
            P.lit("no sha")
        P.lit("\n")
    P.lit("other events ")
    P.num(p.events_total, "events_total")
    P.lit("; shown ")
    P.num(len(p.events), "events_shown")
    P.lit(" as time, verb, seat\n")
    for e in p.events:
        P.lit("- ")
        if e.t:
            P.time(e.t, "iso")
        else:
            P.lit("-")
        P.lit(" ")
        P.enum(e.verb, _verb_domain())
        P.lit(" ")
        if e.seat:
            P.enum(e.seat, Seat.__args__)
        else:
            P.lit("-")
        P.lit("\n")
    return _guard(P.text())
