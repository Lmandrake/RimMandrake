#!/usr/bin/env python3
"""Selftest for rimflow/artifact.py — deterministic acceptance of game artifacts.

    python3 src/RimMandrake/rimflow/selftest_artifact.py

Verifies on throwaway directories and ledgers only (never the real ledger or registry):
  - an artifact with no readable defNames reports zero judged and never claims all cited names are present;
  - unjudged citations (prefixes outside the dump's namespaces) are never counted as present in the artifact;
  - JSON fallback reads defs/*.json when no sqlite db is present;
  - write=True registers the artifact, writes one TRANSIENT report, files one DANGLING item (never one per
    citation), never modifies cited docs, and is idempotent if run twice for the same acceptance id.
"""
import json
import os
import shutil
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
from rimflow import artifact, model  # noqa: E402

PASS, FAIL = [], []


def case(name, fn):
    try:
        fn()
        PASS.append(name)
        print("ok    %s" % name)
    except AssertionError as e:
        FAIL.append(name)
        print("FAIL  %s\n        %s" % (name, e))
    except Exception as e:  # noqa: BLE001
        FAIL.append(name)
        print("FAIL  %s\n        unexpected %s: %s" % (name, type(e).__name__, e))


def _setup_world(tmp):
    """Build a tiny throwaway repo root with design/ citations and a dump dir."""
    root = os.path.join(tmp, "repo")
    os.makedirs(os.path.join(root, "design"), exist_ok=True)
    os.makedirs(os.path.join(root, "src"), exist_ok=True)
    with open(os.path.join(root, "design", "doc.md"), "w", encoding="utf-8") as fh:
        fh.write(
            "Cited prefixed defs: `OuterRim_Present`, `OuterRim_Missing`.\n"
            "Cited unjudged C# classes: `CompProperties_EggLayer`, `LoadedModManager`.\n"
        )
    dump = os.path.join(tmp, "dump")
    os.makedirs(os.path.join(dump, "defs"), exist_ok=True)
    with open(os.path.join(dump, "manifest.json"), "w", encoding="utf-8") as fh:
        json.dump({"mods": ["a"]}, fh)
    with open(os.path.join(dump, "defs", "ThingDef.json"), "w", encoding="utf-8") as fh:
        json.dump({"defs": [
            {"defName": "OuterRim_Present"},
            {"defName": "OuterRim_ExtraOne"},
            {"defName": "OuterRim_ExtraTwo"},
        ]}, fh)
    return root, dump


def _with_sandbox(fn):
    tmp = tempfile.mkdtemp(prefix="selftest_artifact_")
    saved = (artifact.ROOT, artifact.REGISTRY, model.EVENTS, model.ITEMS, model.SHARD_DIR)
    try:
        root, dump = _setup_world(tmp)
        artifact.ROOT = root
        artifact.REGISTRY = os.path.join(tmp, "dumps", "REGISTRY.jsonl")
        model.EVENTS = os.path.join(tmp, "ledger", "events.jsonl")
        model.ITEMS = os.path.join(tmp, "items")
        model.SHARD_DIR = os.path.join(tmp, "ledger", "events")
        os.makedirs(os.path.dirname(model.EVENTS), exist_ok=True)
        fn(tmp, root, dump)
    finally:
        (artifact.ROOT, artifact.REGISTRY, model.EVENTS, model.ITEMS, model.SHARD_DIR) = saved
        shutil.rmtree(tmp, ignore_errors=True)


def _still_resolves_section(text):
    marker = "## ✅ Still resolves"
    assert marker in text, "missing Still resolves section:\n" + text
    return text.split(marker, 1)[1].strip()


def t_empty_provided_does_not_claim_citations_present():
    def run(tmp, root, _dump):
        empty = os.path.join(tmp, "empty_log.txt")
        with open(empty, "w", encoding="utf-8") as fh:
            fh.write("plain log\n")
        text, dangling, provided = artifact.accept(empty, "log", at="2026-12-02")
        assert provided == set() and dangling == {}, (provided, dangling)
        sec = _still_resolves_section(text)
        assert "are present in the artifact" not in sec, (
            "empty artifact falsely claimed cited names are present: %r" % sec)
        assert "no readable defNames" in sec.lower() or "not judged" in sec.lower(), sec
    _with_sandbox(run)


def t_unjudged_names_are_not_counted_as_present():
    def run(_tmp, _root, dump):
        text, dangling, provided = artifact.accept(dump, "dump", at="2026-12-02")
        assert set(dangling) == {"OuterRim_Missing"}, dangling
        assert "OuterRim_Present" in provided, provided
        sec = _still_resolves_section(text)
        # 4 cited names total: 2 judged (OuterRim_Present present, OuterRim_Missing dangling), 2 unjudged.
        # Only 1 is actually present; reporting "3 of 4 cited names are present" counts unjudged names as present.
        assert "3 of 4" not in sec, "unjudged names were counted as present: %r" % sec
        assert "1 of 2 judged" in sec and "1 of 4 cited names overall" in sec, sec
    _with_sandbox(run)


def t_write_registers_files_once_and_never_auto_fixes():
    def run(_tmp, root, dump):
        doc_path = os.path.join(root, "design", "doc.md")
        before = open(doc_path, encoding="utf-8").read()
        text, dangling, _ = artifact.accept(dump, "dump", official=True, by="bench", write=True, at="2026-12-02")
        assert set(dangling) == {"OuterRim_Missing"}, dangling
        assert open(doc_path, encoding="utf-8").read() == before, "accept must never auto-fix cited docs"
        assert os.path.isfile(artifact.REGISTRY), "registry not written"
        rows = [json.loads(ln) for ln in open(artifact.REGISTRY, encoding="utf-8") if ln.strip()]
        assert len(rows) == 1 and rows[0]["frozen"] is True and rows[0]["dangling"] == 1, rows
        assert "DANGLING_DUMP_2026_12_02_1" in text, text
        report = os.path.join(root, "TRANSIENT_artifact_accept_DUMP-2026-12-02.md")
        assert os.path.isfile(report), "report not written"
        assert os.path.isfile(os.path.join(model.ITEMS, "DANGLING_DUMP_2026_12_02_1.md")), "item prose not written"
        # Second accept on the same id does not crash when the item already exists.
        text2, _, _ = artifact.accept(dump, "dump", write=True, at="2026-12-02")
        assert "Filed **`DANGLING_DUMP_2026_12_02_1`**" not in text2, text2
    _with_sandbox(run)


def t_defnames_in_json_fallback():
    def run(_tmp, _root, dump):
        got = artifact.defnames_in(dump)
        assert got == {"OuterRim_Present", "OuterRim_ExtraOne", "OuterRim_ExtraTwo"}, got
    _with_sandbox(run)


CASES = [(k[2:], v) for k, v in sorted(globals().items()) if k.startswith("t_")]

if __name__ == "__main__":
    for name, fn in CASES:
        case(name, fn)
    print("\n%d/%d passed" % (len(PASS), len(PASS) + len(FAIL)))
    sys.exit(1 if FAIL else 0)
