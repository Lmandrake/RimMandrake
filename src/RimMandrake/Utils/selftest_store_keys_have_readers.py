#!/usr/bin/env python3
"""Every declared setting of the control store has a reader outside the tests (item
RIMMANDRAKE_WIRE_UNREAD_STORE_KEYS_AND_AWAY_HOOK; page design/specs/2026-11-29-one-control-store/boundary.md,
promise every-setting-has-a-reader).

The harm: a setting that no program reads is a knob that turns nothing. `./pipe set` takes the new value, records the
act and reports success, and the fleet goes on as before (2026-12-09 tunables census, synthesis rank 3: six testing.*
settings, among them testing.mutation.workers, had no reader; a change of any of them changed nothing).

The reading words are the strings and attribute names of the code of tracked Python files that are not tests (no
selftest_ / test_ name, not under fixtures/ or acceptance/, not control_settings.py, where the declarations are);
docstrings and comments are not code. A tracked shell script, systemd unit or timer adds each full setting name that
a line of it which is not a # comment holds (`./pipe settings x.y`). A setting is read when the reading words hold:
  - its full name (setting("x.y"), read_snapshot([...])), or the short name of the testing_policy.json param whose
    store_setting it is (TP.param("mutation.workers"));
  - every part of its key path in its old file, for a setting a migration step overlays on that file's shape
    (overlay_step: rules["presence"]["afk_min"]); the parts may sit in different files (the dispatcher reads
    sch["account_pick"], account_pick.py reads rule["rank"]);
  - a prefix of its name that ends at a dot or an underscore, given to a .startswith() call (a family read:
    name.startswith(prefix)), and the word after its last dot (list_dispatch.py reads
    "ticket_lane.kind_bundles.", kind_bundles.py reads "N_INSTALL"). A prefix held only as a plain string is no read.
An alias (control_settings.SETTING_ALIASES) is read when its canonical setting is: a set of the alias writes the
canonical one. A setting in EXEMPT is unread by a recorded decision.
fooled_by: the check reads names, not data flow. A setting whose words some file only writes, or holds for another
purpose (a common last part such as "enabled"), passes unread.

    python3 src/RimMandrake/Utils/selftest_store_keys_have_readers.py     exit 0: every setting has a reader;
                                                                           1: names each unread setting; 2: could not look
    python3 src/RimMandrake/Utils/selftest_store_keys_have_readers.py --planted   the planted cases only (a few seconds)
"""
import ast
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
RIMFLOW = ROOT / "src" / "RimMandrake" / "rimflow"
sys.path.insert(0, str(RIMFLOW))
os.environ["RM_CONTROL_UNSEEDED"] = "1"  # the declarations only: this test opens no store
import control_settings as CS  # noqa: E402
sys.path.insert(0, str(ROOT / "src" / "RimMandrake" / "Utils"))
import time_budget  # noqa: E402  the one call limit (a git call that hangs ends the scan as COULD NOT LOOK)

TEXT_SUFFIXES = (".sh", ".service", ".timer", ".bash")
SKIP_FILES = {"control_settings.py"}


def tracked(root):
    out = subprocess.run(["git", "-C", os.fspath(root), "ls-files", "-z"], capture_output=True, check=True,
                         timeout=time_budget.CALL_S).stdout
    return sorted(os.fsdecode(p) for p in out.split(b"\0") if p)


def is_production(path):
    p = Path(path)
    return not (p.name.startswith(("selftest_", "test_")) or "fixtures" in p.parts or "acceptance" in p.parts
                or p.name in SKIP_FILES)


def _names_in_code(text, filename):
    """-> (string constants, attribute names, startswith prefixes) of a module's code; docstrings are not code. A
    startswith prefix is a string given to a .startswith() call: a family read (names.startswith("a.b."))."""
    tree = ast.parse(text, filename=filename)
    docs = set()
    for node in ast.walk(tree):
        if isinstance(node, (ast.Module, ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)) and node.body:
            first = node.body[0]
            if isinstance(first, ast.Expr) and isinstance(first.value, ast.Constant) and isinstance(first.value.value, str):
                docs.add(id(first.value))
    strings, attrs, starts = set(), set(), set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Constant) and isinstance(node.value, str) and id(node) not in docs:
            strings.add(node.value)
        elif isinstance(node, ast.Attribute):
            attrs.add(node.attr)
        elif (isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and node.func.attr == "startswith"
              and node.args):
            arg = node.args[0]
            for c in (arg.elts if isinstance(arg, ast.Tuple) else [arg]):
                if isinstance(c, ast.Constant) and isinstance(c.value, str):
                    starts.add(c.value)
    return strings, attrs, starts


def short_names(root):
    """{store setting: testing_policy.json param name} for the params whose value lives in the store."""
    from settings_source import settings_path       # a test reads the frozen fixture copy, never the live file
    raw = json.loads(Path(settings_path(root / "src/RimMandrake/rimflow/testing_policy.json")).read_text(encoding="utf-8"))
    return {p["store_setting"]: n for n, p in raw.get("params", {}).items()
            if isinstance(p, dict) and "store_setting" in p}


# A setting that no program reads by design, each with the reason and its evidence. An entry here is a decision, not
# a repair: an unread setting is wired or deleted.
EXEMPT = {
    "mod_pipeline.local_generation":
        "the owner's park of local generation (owner 2026-12-07: \"No, we're not going to be using local models I don't "
        "think.\"). No program of this tree starts local generation (2026-12-11: no tracked launcher of ComfyUI, Flux, "
        "ollama or diffusers), so there is nothing to refuse; the first such launcher reads this setting.",
}


def _family_prefixes(name):
    """The prefixes by which a program reads a whole family of settings: 'a.b.c_' and 'a.b.' of 'a.b.c_d'."""
    out = set()
    for i, ch in enumerate(name):
        if ch == "." or (ch == "_" and "." in name[:i]):
            out.add(name[:i + 1])
    return out


def unread(root, decls, shorts, exempt=None):
    """-> the names of decls that no production file of root reads, in name order. A setting is read when a file holds
    its full name or its testing_policy.json short name; when a file gives a .startswith() call a prefix of its name
    that ends at a dot or an underscore (a family read) and some file holds the word after its last dot; or when
    every part of its key path in its old file (an overlaid step: rules["presence"]["afk_min"]) is held by some file.
    An alias (control_settings.SETTING_ALIASES) is read when its canonical setting is: a set of the alias writes it."""
    exempt = EXEMPT if exempt is None else exempt
    words = set()
    for d in decls.values():
        words |= {d.name, shorts.get(d.name, d.name), d.name.rsplit(".", 1)[-1]} | set(d.key) | _family_prefixes(d.name)
    seen = set()          # every string and attribute name of the production code that is one of the words
    started = set()       # every prefix that the production code gives to a .startswith() call
    for path in tracked(root):
        if not is_production(path) or not (path.endswith(".py") or path.endswith(TEXT_SUFFIXES)):
            continue
        try:
            text = (root / path).read_text(encoding="utf-8")
        except (FileNotFoundError, UnicodeDecodeError, IsADirectoryError):
            continue
        present = {w for w in words if w in text}
        if not present:
            continue
        if path.endswith(".py"):
            try:
                strings, attrs, starts = _names_in_code(text, path)
            except SyntaxError:
                continue
            seen |= present & (strings | attrs)
            started |= present & starts
        else:                                           # a shell line or a unit names a setting in full;
            code = "\n".join(ln for ln in text.splitlines() if not ln.lstrip().startswith("#"))   # comments are not
            seen |= {w for w in present if "." in w and w in code}

    def read(d):
        if d.name in seen or shorts.get(d.name) in seen or all(part in seen for part in d.key):
            return True
        return bool(started & _family_prefixes(d.name)) and d.name.rsplit(".", 1)[-1] in seen

    left = []
    for name, d in decls.items():
        if name in exempt:
            continue
        canonical = CS.SETTING_ALIASES.get(name, (name, 1))[0]
        if read(d) or (canonical != name and canonical in decls and read(decls[canonical])):
            continue
        left.append(name)
    return sorted(left)


def check(cond, what):
    print(("PASS  " if cond else "FAIL  ") + what)
    return bool(cond)


def planted():
    """The check is red on a planted unread setting, green on a planted read one."""
    ok = True
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        (root / "src/RimMandrake/rimflow").mkdir(parents=True)
        (root / "src/RimMandrake/rimflow/testing_policy.json").write_text(json.dumps({"params": {
            "pl.short": {"store_setting": "testing.pl.short_key"}}}))
        files = {
            "src/RimMandrake/rimflow/reader.py": 'import control_settings as S\nN = S.setting("plant.read_by_name")\n',
            "src/RimMandrake/rimflow/tp_reader.py": 'import testing_policy as TP\nN = TP.param("pl.short")\n',
            "src/RimMandrake/rimflow/overlay_reader.py": 'r = load()\nn = r["plant_shape"]["leaf"]\n',
            "src/RimMandrake/rimflow/family_reader.py": 'n = [k for k in NAMES if k.startswith("plant.family.")]\n',
            "src/RimMandrake/rimflow/not_a_family.py": 'GROUP = "loose."\nWORKERS = "workers"\n',
            "src/RimMandrake/rimflow/root_family.py": 'n = [k for k in NAMES if k.startswith("plant.")]\nLIMIT = "limit"\n',
            "src/RimMandrake/rimflow/family_leaf.py": 'LIMIT = "fam_leaf"\n',
            "src/RimMandrake/rimflow/doc_only.py": '"""plant.only_in_docstring"""\n# plant.only_in_comment\n',
            "src/RimMandrake/rimflow/selftest_reader.py": 'X = "plant.only_in_a_test"\n',
            "src/RimMandrake/rimflow/fixtures/f.py": 'X = "plant.only_in_a_fixture"\n',
            "infrastructure/units/pipe.sh": './pipe settings plant.read_by_shell\n# plant.only_in_a_unit_comment\n',
        }
        for rel, body in files.items():
            (root / rel).parent.mkdir(parents=True, exist_ok=True)
            (root / rel).write_text(body)
        subprocess.run(["git", "init", "-q", td], check=True)
        subprocess.run(["git", "-C", td, "add", "-A"], check=True)

        def decl(name, key):
            return CS.Declaration(name, CS.ValueType("int", bounds=(0, 9)), 2, "d", "e", "step", "s.json", key)

        decls = {n: decl(n, k) for n, k in (
            ("plant.read_by_name", ("plant.read_by_name",)),
            ("testing.pl.short_key", ("testing.pl.short_key",)),
            ("plant.overlaid", ("plant_shape", "leaf")),
            ("plant.read_by_shell", ("plant.read_by_shell",)),
            ("plant.only_in_docstring", ("plant.only_in_docstring",)),
            ("plant.only_in_comment", ("plant.only_in_comment",)),
            ("plant.only_in_a_test", ("plant.only_in_a_test",)),
            ("plant.only_in_a_fixture", ("plant.only_in_a_fixture",)),
            ("plant.overlaid_half", ("plant_shape", "absent_leaf")),
            ("plant.limit", ("plant.limit",)),
            ("loose.workers", ("loose.workers",)),
            ("plant.family.fam_leaf", ("plant.family.fam_leaf",)),
            ("plant.family.other_leaf", ("plant.family.other_leaf",)),
            ("plant.exempt", ("plant.exempt",)),
            ("plant.only_in_a_unit_comment", ("plant.only_in_a_unit_comment",)),
        )}
        got = unread(root, decls, short_names(root), exempt={"plant.exempt": "planted"})
        want = ["loose.workers", "plant.family.other_leaf", "plant.only_in_a_fixture", "plant.only_in_a_test", "plant.only_in_comment",
                "plant.only_in_a_unit_comment", "plant.only_in_docstring", "plant.overlaid_half"]
        ok &= check(got == sorted(want), "planted: the unread settings are named, the read ones are not (got %s)" % got)
    return ok


def main():
    ok = planted()
    if "--planted" in sys.argv[1:]:          # the door's half (selftest_control_settings.py); the tree scan is the row's
        return 0 if ok else 1
    try:
        names = unread(ROOT, CS.DECLARATIONS, short_names(ROOT))
    except (OSError, ValueError, subprocess.SubprocessError) as exc:
        print("COULD NOT LOOK: %s" % exc)
        return 2
    ok &= check(len(CS.DECLARATIONS) > 0, "the tree declares %d settings (looked)" % len(CS.DECLARATIONS))
    ok &= check(not names, "every declared setting has a reader outside the tests (%d unread)" % len(names))
    for n in names:
        print("      UNREAD %s (%s:%s): wire a reader or delete the declaration" % (
            n, CS.DECLARATIONS[n].source, ".".join(CS.DECLARATIONS[n].key)))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
