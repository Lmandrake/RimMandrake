#!/usr/bin/env python3
"""Offline fixtures for the Tweak boundary."""
from contextlib import contextmanager, nullcontext
import json
from pathlib import Path
import subprocess
import sys
import tempfile

import tweak as T
import control as C


MOD = "Example"
CONCEPT = f"design/concepts/{MOD}"
SOURCE = f"src/RimMandrake/{MOD}"
DEF = f"{SOURCE}/Defs/Rate.xml"
TEST = f"{SOURCE}/selftest_rate.py"
TABLE = f"{CONCEPT}/version/test_table.json"
STAGE = f"{CONCEPT}/version/stage_record.json"
VERSION = f"{CONCEPT}/version/VERSION.json"
POLISH = f"{CONCEPT}/version/polish.md"
EXAM = f"{CONCEPT}/exam.json"
HOLD = "src/RimMandrake/rimflow/mod_owner_hold.json"


def put(root, path, data):
    f = root / path
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text(data if isinstance(data, str) else json.dumps(data), encoding="utf-8")


def git(root, *args):
    return subprocess.check_output(["git", "-C", str(root), *args], text=True).strip()


def commit(root, subject, *paths):
    git(root, "add", "--", *paths)
    git(root, "commit", "-qm", subject)
    return git(root, "rev-parse", "HEAD")


@contextmanager
def fixture(*, live_paths=None):
    with tempfile.TemporaryDirectory(prefix="rm-tweak-fixture-") as tmp:
        root = Path(tmp)
        git(root, "init", "-q")
        git(root, "config", "user.name", "Fixture")
        git(root, "config", "user.email", "fixture@example.invalid")
        tests = {"RATE": {"kind": "offline", "reads": [DEF], "file": TEST, "command": "python3 " + TEST}}
        if live_paths:
            tests["WALK"] = {"kind": "live_minimal", "stage": 6, "reads": live_paths}
        for path, data in {
            DEF: "<Defs><ThingDef><defName>Example</defName><rate>2</rate></ThingDef></Defs>",
            TEST: "assert True\n",
            TABLE: {"bars": [], "tests": tests},
            VERSION: {"state": "locked", "version": "0.2.0", "scope_answer": "OWNER:1"},
            POLISH: "# Polish list\n\n- Check the rate\n- Keep this entry\n",
            STAGE: {"stage": "passed", "moves": [{"to": "passed"}]},
            EXAM: {"state": "signed"},
            HOLD: {"holds": []},
        }.items():
            put(root, path, data)
        base = commit(root, "fixture", DEF, TEST, TABLE, VERSION, STAGE, POLISH, EXAM, HOLD)
        git(root, "tag", "mod/Example/v0.2.0", base)
        yield root, base


def refuses(call, reason):
    try:
        call()
    except T.Refused as exc:
        assert reason in str(exc), (reason, str(exc))
    else:
        raise AssertionError("accepted a planted fault: " + reason)


def tune(root):
    put(root, DEF, (root / DEF).read_text().replace(">2<", ">3<"))
    return commit(root, "tune", DEF)


def t_directional_art_keeps_existing_building():
    """A selected four-view replacement can turn a footprint, but cannot change mechanics."""
    with fixture(live_paths=[DEF]) as (root, _):
        old = '<Defs><ThingDef><defName>Example</defName><size>(2,4)</size><graphicData><texPath>Things/Example</texPath><graphicClass>Graphic_Single</graphicClass><drawSize>(3,3)</drawSize></graphicData><rate>2</rate></ThingDef></Defs>'
        old = old.replace('</graphicData>', '</graphicData>\n    ')
        put(root, DEF, old)
        scatter = SOURCE + '/Defs/Scatter.xml'
        put(root, scatter, '<Defs><ThingDef><size>(2,4)</size></ThingDef></Defs>')
        table = json.loads((root / TABLE).read_text())
        table['tests']['RATE']['reads'].append(scatter)
        put(root, TABLE, table)
        base = commit(root, "existing building", DEF, scatter, TABLE)
        new = old.replace('(2,4)', '(4,2)').replace('Graphic_Single', 'Graphic_Multi').replace('(3,3)', '(5.3,5.3)').replace('</graphicData>', '<drawOffsetSouth>(0,0,1)</drawOffsetSouth></graphicData>')
        put(root, DEF, new)
        put(root, scatter, '<Defs><ThingDef><size>(4,2)</size></ThingDef></Defs>')
        paths = []
        # A real PNG header, the same fixture that path_kind's existing art check reads.
        png = b'\x89PNG\r\n\x1a\n\x00\x00\x00\x0dIHDR' + (768).to_bytes(4, 'big') * 2 + bytes(9)
        for side in ('north', 'east', 'south', 'west'):
            path = SOURCE + '/Textures/Things/Example_' + side + '.png'
            (root / path).parent.mkdir(parents=True, exist_ok=True)
            (root / path).write_bytes(png)
            paths.append(path)
        candidate = commit(root, "selected facings", DEF, scatter, *paths)
        assert T.path_kind(root, MOD, base, candidate, DEF) == 'visual'
        for path in paths:
            assert T.path_kind(root, MOD, base, candidate, path) == 'art'
        assert T.plan(root, MOD, base, candidate).kinds[DEF] == 'visual'
        for fault in (new.replace('<rate>2', '<rate>3'), new.replace('(4,2)', '(5,2)'),
                      new.replace('Things/Example', 'Things/Other'), new.replace('(5.3,5.3)', '(5.3,3.0)')):
            put(root, DEF, fault)
            bad = commit(root, "mechanical change", DEF)
            refuses(lambda: T.path_kind(root, MOD, base, bad, DEF), 'file shape')
        put(root, DEF, new)
        incomplete = paths[:-1]
        git(root, 'rm', '--', paths[-1])
        bad = commit(root, 'missing west', DEF)
        refuses(lambda: T.path_kind(root, MOD, base, bad, incomplete[0]), 'outside this mod')


def t_art_record_and_foreign_offline_check_travel_with_art():
    with fixture() as (root, base):
        record = 'infrastructure/state/art/events/ART_FIXTURE.jsonl'
        first = '{"type":"live","mod":"src/RimMandrake/Example"}\n'
        put(root, record, first)
        foreign = 'design/concepts/Other/version/test_table.json'
        put(root, foreign, {'tests': {'CORD': {'kind': 'offline', 'reads': [DEF], 'file': TEST, 'command': 'python3 ' + TEST}}})
        candidate = commit(root, 'art record and census', record, foreign)
        assert T.path_kind(root, MOD, base, candidate, record) == 'art_record'
        T.refuse_pipeline([record], {'pipeline_files': [], 'tests': [{'any_change': True, 'inputs': ['infrastructure/state/art/events/*.jsonl']}]})
        checks = T.matching_other_checks(root, MOD, candidate, [DEF])
        assert checks['Other::CORD']['file'] == TEST
        put(root, record, first + '{"type":"variant","mod":"src/RimMandrake/Example"}\n')
        appended = commit(root, 'append install record', record)
        assert T.path_kind(root, MOD, candidate, appended, record) == 'art_record'
        for body, needle in (
            ('{"type":"variant","mod":"src/RimMandrake/Example"}\n', 'rewrites'),
            (first + '{"type":"live","mod":"src/RimMandrake/Other"}\n', 'install art record'),
            (first + '{"type":"purge","mod":"src/RimMandrake/Example"}\n', 'install art record'),
        ):
            put(root, record, body)
            bad = commit(root, 'bad record', record)
            refuses(lambda b=bad: T.path_kind(root, MOD, candidate, b, record), needle)
        put(root, foreign, {'tests': {'CORD': {'kind': 'live_minimal', 'reads': [DEF], 'file': TEST, 'command': 'python3 ' + TEST}}})
        bad_live = commit(root, 'foreign live check', foreign)
        refuses(lambda: T.matching_other_checks(root, MOD, bad_live, [DEF]), 'CORD')


def t_flowworks_source_guard_runs_at_tweak_door():
    from unittest.mock import patch
    path = 'src/RimMandrake/FlowWorks/Defs/Machinery/Works.xml'
    guard = 'src/RimMandrake/Utils/selftest_flowworks_source_patterns.py'
    cfg = {'pipeline_files': [], 'tests': [{'test': guard, 'any_change': True, 'inputs': ['src/RimMandrake/FlowWorks/Defs/*.xml']}]}
    T.refuse_pipeline([path], cfg)
    with fixture() as (root, base):
        assert 'flowworks_source_patterns' in T.check_names(root, base, base, [path])
        assert T.scoped_input('src/RimMandrake/GimmeSomeSlack/Source/Link.cs', ['flowworks_source_patterns'])
        calls = []
        draft = T.Plan(MOD, '0.2.0', 'passed', base, base, [path], {}, {}, set(), [])
        with patch.object(T, 'blob', return_value=b'<Defs/>'), patch.object(T, 'input_checkout', return_value=nullcontext(root)), \
                patch.object(T, 'run_one', side_effect=lambda r, n, spec: calls.append(spec['file'])):
            T.scoped_checks(root, draft)
        assert guard in calls
    cfg['pipeline_files'] = [path]
    refuses(lambda: T.refuse_pipeline([path], cfg), 'Pipeline paths')
    cfg['pipeline_files'] = []
    cfg['tests'].append({'test': 'other.py', 'any_change': True, 'inputs': [path]})
    refuses(lambda: T.refuse_pipeline([path], cfg), 'Pipeline paths')


def t_native_compiled_checks_stay_offline():
    old = "class Size { public static readonly int[] Footprint = { 2, 4 }; }"
    assert T.small_csharp(old.encode(), old.replace("2, 4", "4, 2").encode())
    assert not T.small_csharp(old.encode(), old.replace("Footprint", "Other").encode())
    from unittest.mock import patch
    with tempfile.TemporaryDirectory() as room:
        home = Path(room)
        (home / '.dotnet').mkdir()
        (home / '.dotnet/dotnet').touch()
        (home / '.nuget/packages').mkdir(parents=True)
        result = subprocess.CompletedProcess([], 0, 'PASS fixture\n', '')
        def checked_process(argv, **kwargs):
            Path(argv[argv.index('-o') + 1]).write_text('1 +++ exited with 0 +++\n')
            return result
        with patch.object(T.Path, 'home', return_value=home), patch.object(T.subprocess, 'run', side_effect=checked_process) as run, \
                patch.object(T.JC, 'test_build', return_value='fixture'):
            T.run_one(home, 'fixture', {'command': 'python3 check.py'})
        argv = run.call_args.args[0]
        assert '--unshare-all' in argv and '--clearenv' in argv
        assert ['--ro-bind', str(home / '.dotnet'), '/dotnet'] == argv[argv.index(str(home / '.dotnet')) - 1:argv.index(str(home / '.dotnet')) + 2]
        assert '--bind' not in argv and 'RM_NATIVE_DOTNET' in argv and 'NUGET_PACKAGES' in argv
        draft = T.Plan(MOD, '0.2.0', 'passed', '', '', [], {}, {'C': {'command': 'python3 selftest_flowworks_stock.py --only WorksFootprint*'}}, set(), [])
        assert T.proof_inputs(draft, 'src/RimMandrake/_Shared/SlackGeometry/CordMath.cs')
        assert not T.proof_inputs(draft, 'src/Other/Textures/unrelated.png')


def t_related_local_fixes_share_one_tweak():
    assert T.scalar_shape(b'<size>(2,4)</size>') == T.scalar_shape(b'<size>(4,2)</size>')
    assert T.scalar_shape(b'<size>(2,4)</size>') != T.scalar_shape(b'<size>(2,4,1)</size>')
    with fixture() as (root, _):
        sources = [SOURCE + '/Source/' + name + '.cs' for name in ('Rail', 'Feed')]
        dll, stamp = SOURCE + '/Assemblies/Example.dll', SOURCE + '/Assemblies/Example.dll.srchash'
        old = 'class Draw { public static int Value() { return 1; } }'
        for path in sources:
            put(root, path, old)
        put(root, dll, 'old DLL')
        put(root, stamp, 'old stamp')
        table = json.loads((root / TABLE).read_text())
        table['tests']['RATE']['reads'] += sources
        put(root, TABLE, table)
        base = commit(root, 'related drawing inputs', *sources, dll, stamp, TABLE)
        for path in sources:
            put(root, path, old.replace('return 1', 'return 2'))
        put(root, dll, 'new DLL')
        put(root, stamp, 'new stamp')
        candidate = commit(root, 'one selected appearance', *sources, dll, stamp)
        draft = T.plan(root, MOD, base, candidate)
        assert [draft.kinds[p] for p in sources] == ['csharp', 'csharp']


def t_planned_support_check_keeps_its_owed_work():
    with fixture() as (root, _):
        table = json.loads((root / TABLE).read_text())
        planned = {'kind': 'offline', 'file': '(specified, Stage 3)', 'reads': [DEF],
                   'owed_under': 'RIMMANDRAKE_BUILD_FUTURE_CHECK', 'runs_today': {'ran': False}}
        table['tests']['FUTURE'] = dict(planned)
        put(root, TABLE, table)
        base = commit(root, 'planned support', TABLE)
        candidate = tune(root)
        assert set(T.plan(root, MOD, base, candidate).checks) == {'RATE'}
        # A planned support check grants no evidence on its own when no runnable check covers the change.
        solo = json.loads((root / TABLE).read_text())
        solo['tests'].pop('RATE')
        put(root, TABLE, solo)
        put(root, DEF, '<Defs><ThingDef><defName>Example</defName><rate>2</rate></ThingDef></Defs>')
        base = commit(root, 'planned support grants no evidence', TABLE, DEF)
        candidate = tune(root)
        refuses(lambda: T.plan(root, MOD, base, candidate), 'no offline check that reads the change')
        # Missing owed-work ticket or an already-run support check with no command still refuses.
        for bad_spec in ({**planned, 'owed_under': ''}, {**planned, 'runs_today': {'ran': True, 'rc': 1}}):
            bad_table = json.loads((root / TABLE).read_text())
            bad_table['tests']['RATE'] = {'kind': 'offline', 'reads': [DEF], 'file': TEST, 'command': 'python3 ' + TEST}
            bad_table['tests']['FUTURE'] = bad_spec
            put(root, TABLE, bad_table)
            put(root, DEF, '<Defs><ThingDef><defName>Example</defName><rate>2</rate></ThingDef></Defs>')
            base = commit(root, 'support check must stay unrun and owed', TABLE, DEF)
            candidate = tune(root)
            refuses(lambda: T.plan(root, MOD, base, candidate), 'no runnable offline command')
        table['bars'] = [{'id': 'real_bar', 'offline_decides': ['FUTURE']}]
        put(root, TABLE, table)
        put(root, DEF, '<Defs><ThingDef><defName>Example</defName><rate>2</rate></ThingDef></Defs>')
        base = commit(root, 'a decider must run', TABLE, DEF)
        candidate = tune(root)
        refuses(lambda: T.plan(root, MOD, base, candidate), 'no runnable offline command')


def t_candidate_reaches_isolated_checkout():
    with fixture() as (root, base):
        work = root / '.git' / 'independent'
        work.mkdir()
        git(work, 'init', '-q')
        git(work, 'fetch', '-q', str(root), base)
        git(work, 'checkout', '-q', '--detach', base)
        put(root, DEF, '<Defs><ThingDef><rate>3</rate></ThingDef></Defs>')
        candidate = T.candidate_commit(root, base, [DEF], root / '.git')
        missing = subprocess.run(['git', '-C', str(work), 'cat-file', '-e', candidate], capture_output=True)
        assert missing.returncode != 0
        T.copy_candidate_objects(root, work, candidate)
        assert T.blob(work, candidate, DEF) == (root / DEF).read_bytes()


def t_live_delta_does_not_reopen_walk():
    with fixture(live_paths=[DEF]) as (root, base):
        new = tune(root)
        refuses(lambda: T.plan(root, MOD, base, new), "WALK")
    with fixture(live_paths=[f"{SOURCE}/Defs/Other.xml"]) as (root, base):
        new = tune(root)
        plan = T.plan(root, MOD, base, new)
        assert set(plan.checks) == {"RATE"}
        assert plan.paths == [DEF]


OWNER_WALK = {"kind": "look", "stage": "8", "file": None, "reads": [], "support_only": True, "command": "owner walk"}


def t_owner_walk_look_does_not_refuse_a_tweak():
    """The row of the user's own walk (LOOK_STAGE8) declares nothing by design. It refused each Tweak of each mod that
    has the row (seen 2026-12-11: UtilityCreatures, a change of two listPriority values). Another live or look row that
    declares nothing still refuses."""
    with fixture() as (root, base):
        table = json.loads((root / TABLE).read_text())
        table["tests"]["LOOK_STAGE8"] = dict(OWNER_WALK)
        put(root, TABLE, table)
        base = commit(root, "the walk row", TABLE)
        new = tune(root)
        plan = T.plan(root, MOD, base, new)
        assert set(plan.checks) == {"RATE"}, plan.checks
    with fixture() as (root, base):
        table = json.loads((root / TABLE).read_text())
        table["tests"]["LOOK_OTHER"] = dict(OWNER_WALK, command="python3 look.py")
        put(root, TABLE, table)
        base = commit(root, "a look row that declares nothing", TABLE)
        new = tune(root)
        refuses(lambda: T.plan(root, MOD, base, new), "LOOK_OTHER")


def t_offline_delta_keeps_certificate():
    with fixture() as (root, base):
        new = tune(root)
        plan = T.plan(root, MOD, base, new)
        assert set(plan.checks) == {"RATE"}
        import judge_certificate as JC
        test = plan.checks["RATE"]
        build = JC.test_build(str(root), test)
        reading = {"ran": True, "rc": 0, "result": "PASS", "build": build, "command": test["command"]}
        rec = {"schema": 1, "id": "one", "mod": MOD, "version": "0.2.0", "reads": ["gemini"],
               "paths": [DEF], "offline": {"RATE": reading}, "subject": "Tune rate"}
        put(root, f"{CONCEPT}/version/tweaks/one.json", rec)
        receipt = commit(root, "receipt", f"{CONCEPT}/version/tweaks/one.json")
        assert JC.effective_stamp(str(root), MOD, "RATE", test, build) == reading
        failed = {"ran": True, "rc": 1, "result": "FAIL", "build": build, "command": test["command"]}
        assert JC.effective_stamp(str(root), MOD, "RATE", dict(test, runs_today=failed), build) == failed
        assert T.certificate_stamp(root, MOD, "RATE", test, "planted-fingerprint") is None
        assert not json.loads((root / TABLE).read_text())["tests"]["RATE"].get("runs_today")
        assert git(root, "rev-parse", receipt + "^") == new


def t_version_and_exam_bytes_stand():
    with fixture() as (root, base):
        for path in (VERSION, STAGE, EXAM, TABLE):
            git(root, "checkout", "-q", "--detach", base)
            put(root, path, {"planted": True})
            new = commit(root, "planted", path)
            refuses(lambda: T.plan(root, MOD, base, new), "full pipeline")
        git(root, "checkout", "-q", "--detach", base)
        new = tune(root)
        T.plan(root, MOD, base, new)
        assert git(root, "diff", base, new, "--", VERSION, STAGE, EXAM, TABLE) == ""
        assert git(root, "rev-parse", "mod/Example/v0.2.0") == base


def t_polish_entries_leave_with_tweak():
    with fixture() as (root, base):
        check = f"{CONCEPT}/checks/selftest_rate.py"
        put(root, check, f"READS = ({DEF!r},)\n")
        kept = "# Polish list\n\n- Keep this entry\n  - Keep this nested entry\n"
        put(root, POLISH, kept + "  - Remove this completed nested entry\n- Remove this completed entry\n")
        base = commit(root, "list open polish", POLISH)
        put(root, POLISH, kept)
        removed = commit(root, "remove the completed polish line", POLISH)
        admissible = commit(root, "add the check", check)
        assert set(T.plan(root, MOD, base, admissible).checks) == {check}
        refuses(lambda: T.plan(root, MOD, base, removed), POLISH)
        for content in (kept + "- New entry\n", kept + "  - New nested entry\n",
                        kept.replace("# Polish list", "# Other heading"), ""):
            put(root, POLISH, content)
            edited = commit(root, "change more than polish entries", POLISH)
            refuses(lambda: T.plan(root, MOD, base, edited), POLISH)


def t_significant_repair_gets_one_fresh_read():
    calls = []
    verdicts = iter([{"decision": "fix", "case": "example", "repair": "delta", "plant": "fault", "check": "RATE"},
                     {"decision": "pass"}])

    def reader(provider, packet):
        calls.append((provider, packet))
        return next(verdicts)

    def repair(verdict):
        assert verdict["plant"] == "fault"
        calls.extend(["RED", "GREEN"])
        return {"files": {DEF: "repair-only"}}

    all_open = lambda p: (True, f"yes: {p} open")
    assert T.review("codex", "initial-only", reader, repair, allowed=all_open) == ["gemini", "claude"]
    assert calls == [("gemini", "initial-only"), "RED", "GREEN", ("claude", {"files": {DEF: "repair-only"}})]
    calls.clear()
    fault = {"decision": "fix", "case": "example", "repair": "delta", "plant": "fault", "check": "RATE"}
    verdicts = iter([fault, fault])
    flags = []
    refuses(lambda: T.review("codex", "initial-only", reader, repair, flags.append, allowed=all_open), "third")
    assert flags == ["example"] and len([c for c in calls if isinstance(c, tuple)]) == 2
    with fixture() as (root, base):
        path = f"{CONCEPT}/checks/selftest_added.py"
        put(root, path, f"READS = ({DEF!r},)\nassert 1 == 1, 'fixed calculation'\n")
        new = T.candidate_commit(root, base, [path], root / ".git")
        draft = T.plan(root, MOD, base, new)
        fix = f"diff --git a/{path} b/{path}\n--- a/{path}\n+++ b/{path}\n"
        fix += "@@ -2 +2 @@\n-assert 1 == 1, 'fixed calculation'\n+assert 2 == 2, 'fixed calculation'\n"
        plant = fix.split("@@", 1)[0] + "@@ -2 +2 @@\n-assert 2 == 2, 'fixed calculation'\n"
        plant += "+assert 2 == 1, 'fixed calculation'\n"
        repaired, check_rows, seen = T.draft_repair(root, draft, {"repair": fix, "plant": plant, "check": path})
        assert check_rows[path]["rc"] == 0 and repaired.candidate != new
        assert seen["files"][path].splitlines() == [f"READS = ({DEF!r},)", "assert 2 == 2, 'fixed calculation'"]
        assert "diff --git" not in json.dumps(seen) and "assert 2 == 1" not in json.dumps(seen)
        assert path in seen["checks"]

        # Even after a Codex first reader, the reread starts from a clean prepared session.
        from unittest.mock import patch
        refusal = {"decision": "refuse", "case": "a wider read is required"}
        with patch.object(T.FRB, "record_store", return_value=root / "reader-store"), \
                patch.object(T.FRB, "read_with_codex", return_value=("new-session", refusal)) as reader:
            def read(provider, material):
                if isinstance(material, str):
                    return fault
                assert provider == "codex"
                return T.read_repair(root, provider, material)[0]

            no_claude = lambda p: (p != "claude", "NO: claude closed" if p == "claude" else f"yes: {p}")
            refuses(lambda: T.review("gemini", "initial", read, lambda _: seen, allowed=no_claude), refusal["case"])
        assert reader.call_args.args[1] == seen
        assert T.FRB.read_record(root / ".git" / "tweak-fresh-read.json")["decision"] == "refuse"

    with fixture() as (root, _):
        import fresh_reader
        test = f"{CONCEPT}/checks/selftest_new.py"
        row = {"schema": 1, "id": "fixture", "mod": MOD, "subject": "polish: Review", "paths": [DEF, test],
               "reads": ["codex", "codex"], "offline": {}}
        row["fresh_read"] = T.FRB.write_record(root / ".git/fresh-result.json", {
            "provider": "codex", "decision": "pass", "packet_sha256": T.FRB.digest({}),
        })
        receipt = T.receipt_path(MOD, row["id"])
        put(root, receipt, row)
        put(root, test, "assert True")
        put(root, DEF, "<fixture/>")
        git(root, "add", "--", receipt, test, DEF)
        git(root, "commit", "-qm", row["subject"], "-m", "Made-in-session: maker")
        sha = git(root, "rev-parse", "HEAD")
        git(root, "update-ref", "refs/remotes/origin/main", sha)
        assert fresh_reader.unread_fix_commands(root, root / "empty-store", "maker") == []



def t_one_receipt_without_a_ticket():
    with fixture() as (root, base):
        assert T.page_lines(root, MOD) == []
        for ident in ("one", "two"):
            path = f"{CONCEPT}/version/tweaks/{ident}.json"
            put(root, path, {"schema": 1, "id": ident, "mod": MOD, "version": "0.2.0", "subject": ident,
                             "paths": [DEF], "reads": ["gemini"], "offline": {}, "visual": True})
            assert not T.reviewed_commit(root, MOD, commit(root, ident, path))
        assert sum(s.startswith("Tweak ") for s in T.page_lines(root, MOD)) == 2
        assert len(T.visual_offers(root, MOD, T.receipts(root, MOD))) == 2
        assert sum("optional" in s for s in T.page_lines(root, MOD)) == 0
        put(root, f"{CONCEPT}/version/walk_stage.json", {"stations": []})
        assert sum("optional" in s for s in T.page_lines(root, MOD)) == 1
        assert T.receipt_at(root, MOD, "one", "HEAD")
        assert not (root / "infrastructure").exists()
        assert git(root, "diff", base, "HEAD", "--", STAGE, VERSION, EXAM) == ""
        ident = "same-commit"
        path = T.receipt_path(MOD, ident)
        put(root, path, {"schema": 1, "id": ident, "mod": MOD, "version": "0.2.0", "subject": ident,
                         "paths": [DEF], "reads": ["gemini"], "offline": {}})
        put(root, DEF, "<Defs/>")
        sha = commit(root, ident, path, DEF)
        assert T.reviewed_commit(root, MOD, sha)


def t_holds_and_parallel_writers_fence_publish():
    import control_settings as S
    with fixture() as (root, base):
        db = str(root / "control.db")
        C.init(db)
        S.set_values({"mod_pipeline.advancing": [MOD]}, "fixture advancing list", p=db)
        T.require_idle(root, MOD, "passed", db=db)
        refuses(lambda: T.require_idle(root, "OtherMod", "passed", db=db), "not on the advancing list")
        T.require_idle(root, "OtherMod", "passed", db=db, art_only=True)
        C.switch("all", True, "planted stop", p=db)
        refuses(lambda: T.require_idle(root, MOD, "passed", db=db), "planted stop")
        C.switch("all", False, "fixture lift", p=db)
        C.hold_owner(MOD, "planted owner hold", date="2026-12-01", p=db)
        refuses(lambda: T.require_idle(root, MOD, "passed", db=db), "planted owner hold")
        C.lift_owner(MOD, "lifted for test", p=db)
        spec = {"family": "probe", "unit": "builder", "mod": MOD}
        assert C.admit(spec, p=db)["ok"]
        refuses(lambda: T.require_idle(root, MOD, "passed", db=db), "builder")
        with T.mod_lock(MOD, directory=root):
            refuses(lambda: take_lock(root), "another Tweak")
        new = tune(root)
        plan = T.plan(root, MOD, base, new)
        T.check_drift(root, plan, base)
        put(root, EXAM, {"state": "moved"})
        moved = commit(root, "peer edit", EXAM)
        refuses(lambda: T.check_drift(root, plan, moved), "changed")


def t_compiled_groups_share_one_build():
    from types import SimpleNamespace
    script = 'src/RimMandrake/FlowWorks/selftest_flowworks_stock.py'
    with fixture() as (root, base):
        specs = {name: {'file': script, 'command': 'python3 ' + script + ' --only ' + pattern}
                 for name, pattern in [('A', 'A*,Shared*'), ('B', 'B*,Shared*')]}
        draft = SimpleNamespace(mod=MOD, base=base, candidate=base, checks=specs)
        saved = T.input_checkout, T.imported_check_code, T.run_one, T.JC.test_build
        calls = []
        mode = 'pass'
        def fake_run(tree, name, spec, *, output=None):
            calls.append((name, spec['command']))
            if mode == 'red':
                raise T.Refused('planted compiled failure')
            if mode == 'missing' and name == 'B':
                raise T.Refused('no B case')
            if output is not None:
                output.update(stdout='ok    A_one\n' if mode == 'missing' else 'ok    A_one\nok    B_two\nok    Shared_one\n', stderr='')
            return {'ran': True, 'rc': 0, 'result': 'PASS', 'last': 'PASS', 'command': spec['command'],
                    'build': 'batch', 'seconds': 1.0, 'at': '2026-12-12T00:00:00Z', 'margins': []}
        try:
            T.input_checkout = lambda *args: nullcontext(root)
            T.imported_check_code = lambda *args: set()
            T.run_one = fake_run
            T.JC.test_build = lambda root, spec, **kw: T.sha256(spec['command'].encode()).hexdigest()[:20]
            rows = T.proof_runs(root, draft)
            assert len(calls) == 1, calls
            for name in ('A', 'B'):
                assert rows[name]['command'] == specs[name]['command']
                assert rows[name]['build'] == T.JC.test_build(root, specs[name])
                assert rows[name]['batch'] == calls[0][1]
                assert rows[name]['last'] == 'ok    Shared_one'
            mode = 'missing'
            calls.clear()
            refuses(lambda: T.proof_runs(root, draft), 'no B case')
            assert len(calls) == 2, calls
            mode = 'red'
            refuses(lambda: T.proof_runs(root, draft), 'planted compiled failure')
        finally:
            T.input_checkout, T.imported_check_code, T.run_one, T.JC.test_build = saved


def t_offline_python_imports_reach_the_proof():
    helper = 'src/RimMandrake/Utils/tweak_fixture_helper.py'
    leaf = 'src/RimMandrake/rimflow/tweak_fixture_leaf.py'
    with fixture() as (root, _):
        put(root, TEST, "from pathlib import Path\nimport sys\nsys.path.insert(0, str(Path(__file__).parents[1] / 'Utils'))\nfrom tweak_fixture_helper import rate\nassert rate() == '3'\n")
        put(root, helper, "from pathlib import Path\nimport sys\nsys.path.insert(0, str(Path(__file__).parents[1] / 'rimflow'))\nfrom tweak_fixture_leaf import rate\n")
        put(root, leaf, "from pathlib import Path\nimport xml.etree.ElementTree as E\ndef rate():\n    return E.parse(Path(__file__).parents[1] / 'Example/Defs/Rate.xml').findtext('.//rate')\n")
        base = commit(root, 'imported proof helpers', TEST, helper, leaf)
        candidate = tune(root)
        draft = T.plan(root, MOD, base, candidate)
        assert T.proof_runs(root, draft)['RATE']['rc'] == 0
        assert {helper, leaf} <= T.imported_check_code(root, draft)


def t_unexecuted_import_is_not_a_measured_input():
    helper = 'src/RimMandrake/Utils/tweak_import_helper.py'
    unused = 'src/RimMandrake/rimflow/tweak_unused_helper.py'
    with fixture() as (root, _):
        put(root, TEST, 'from tweak_import_helper import check\ncheck()\n')
        put(root, helper, 'def check():\n    return dispatch()\ndef dispatch():\n    return True\ndef unused():\n    import tweak_unused_helper\n    return tweak_unused_helper.VALUE\n')
        put(root, unused, 'VALUE = 1\ndef dispatch():\n    return VALUE\n')
        base = commit(root, 'used and unused imports', TEST, helper, unused)
        original = (root / DEF).read_text()
        candidate = tune(root)
        draft = T.plan(root, MOD, base, candidate)
        assert unused in T.imported_check_code(root, draft), 'must still materialize conservative closure'
        assert helper in T.imported_check_code(root, draft)
        put(root, DEF, original)
        put(root, unused, 'VALUE = 2\ndef dispatch():\n    return VALUE\n')
        moved = commit(root, 'unused import changed', DEF, unused)
        T.check_drift(root, draft, moved)
        put(root, helper, 'def check():\n    return dispatch()\ndef dispatch():\n    return True\ndef unused():\n    return False\n')
        moved = commit(root, 'unused function changed', helper)
        T.check_drift(root, draft, moved)
        put(root, helper, 'def check():\n    return dispatch()\ndef dispatch():\n    return False\n')
        moved = commit(root, 'used import changed', helper)
        refuses(lambda: T.check_drift(root, draft, moved), 'changed')


def t_completed_proof_uses_actual_file_reads():
    helper = 'src/RimMandrake/Utils/read_helper.py'
    carrier = 'src/RimMandrake/Utils/read_carrier.py'
    unused = 'src/RimMandrake/rimflow/read_idle.py'
    child = 'src/RimMandrake/rimflow/read_child.py'
    with fixture() as (root, _):
        put(root, TEST, "import sys, subprocess\nsys.path[:0] = ['src/RimMandrake/Utils', 'src/RimMandrake/rimflow']\nimport read_helper, read_carrier\nread_helper.check()\nread_carrier.active()\ntry:\n    import read_new\nexcept ImportError:\n    pass\nsubprocess.run(['/bin/cat', '" + child + "'], check=True, capture_output=True)\n")
        put(root, helper, 'def check():\n    return dispatch()\ndef dispatch():\n    return True\n')
        put(root, carrier, 'def active():\n    return True\ndef dispatch():\n    import read_idle, read_child\n    return read_idle.VALUE\n')
        put(root, unused, 'VALUE = 1\n')
        put(root, child, 'VALUE = 1\n')
        native = SOURCE + '/native_selftest.py'
        sdk = SOURCE + '/fake_sdk.py'
        project = SOURCE + '/Demo.csproj'
        put(root, native, (T.ROOT / 'src/RimMandrake/FlowWorks/native_selftest.py').read_text())
        put(root, project, '<Project/>')
        put(root, sdk, '#!/usr/bin/python3\nimport sys\nfrom pathlib import Path\np=Path(sys.argv[sys.argv.index("--project")+1])\nassert p.read_text() == "<Project/>"\n(p.parent / "generated.txt").write_text("output")\n')
        (root / sdk).chmod(0o755)
        put(root, TEST, (root / TEST).read_text() + '\nimport os\nos.environ["RM_NATIVE_DOTNET"] = "/repo/' + sdk + '"\nfrom native_selftest import run\nr=run("/repo", "/repo/' + project + '")\nassert r.returncode == 0, r.stderr\n')
        table = json.loads((root / TABLE).read_text())
        table['tests']['RATE']['reads'].extend([sdk, project])
        put(root, TABLE, table)
        base = commit(root, 'actual read fixture', TEST, helper, carrier, unused, child, native, sdk, project, TABLE)
        original = (root / DEF).read_text()
        candidate = tune(root)
        draft = T.plan(root, MOD, base, candidate)
        T.proof_runs(root, draft)
        put(root, DEF, original)
        put(root, unused, 'VALUE = 2\n')
        clean = commit(root, 'unread helper edit', DEF, unused)
        T.check_drift(root, draft, clean)
        unrelated = 'src/RimMandrake/Utils/read_unrelated_new.py'
        put(root, unrelated, 'VALUE = 1\n')
        clean = commit(root, 'new file outside the materialized closure', unrelated)
        T.check_drift(root, draft, clean)
        for path in (helper, child):
            git(root, 'checkout', '-q', '--detach', clean)
            put(root, path, (root / path).read_text() + '\n# changed input\n')
            moved = commit(root, 'actual input edit', path)
            refuses(lambda: T.check_drift(root, draft, moved), path)
        git(root, 'checkout', '-q', '--detach', clean)
        # A failed file lookup matters: a new file may change import resolution.
        added = 'src/RimMandrake/Utils/read_new.py'
        put(root, added, 'VALUE = 1\n')
        moved = commit(root, 'new file in enumerated module directory', added)
        refuses(lambda: T.check_drift(root, draft, moved), added)
        trace = root / '.git/missing-trace'
        refuses(lambda: T.read_trace(trace), 'Cannot read')
        trace.write_text('1 openat(AT_FDCWD</repo>, "used.py", O_RDONLY) = 3</repo/used.py>\n')
        refuses(lambda: T.read_trace(trace), 'footer')
        trace.write_text('1 readlink("unknown.py", 0, 1) = -1 EINVAL\n1 +++ exited with 0 +++\n')
        refuses(lambda: T.read_trace(trace), 'resolve')


def t_offline_failure_keeps_full_output():
    from unittest.mock import patch
    with fixture() as (root, _), patch.object(T, 'ROOT', root):
        spec = {'file': TEST, 'command': "python3 -c \"import sys; print('FAIL actual case'); print('batch summary'); print('stderr trace', file=sys.stderr); raise SystemExit(1)\""}
        try:
            T.run_one(root, 'failure output', spec)
        except T.Refused as exc:
            message = str(exc)
        else:
            raise AssertionError('accepted a failing offline check')
        logs = list((root / 'Transient/tweak_failures').glob('*.log'))
        assert len(logs) == 1, 'the failed check lost its complete output'
        assert 'did not pass offline' in message and 'FAIL actual case' in message, message
        assert 'batch summary' not in message and str(logs[0]) in message, message
        text = logs[0].read_text()
        assert spec['command'] in text and 'FAIL actual case\nbatch summary' in text and 'stderr trace' in text, text


def t_offline_numpy_stays_read_only():
    import site
    if not (Path(site.getusersitepackages()) / 'numpy').is_dir():
        return
    with fixture() as (root, _):
        source = ("import numpy as np\nfrom PIL import Image\nimport PIL\n"
                  "assert int(np.arange(4).sum()) == 6\n"
                  "assert Image.new('RGBA', (2,2), (1,2,3,4)).getpixel((0,0)) == (1,2,3,4)\n"
                  "from pathlib import Path\nimport tempfile, errno, os\n"
                  "for package in (np, PIL):\n"
                  "    try:\n        fd, path = tempfile.mkstemp(dir=Path(package.__file__).parent)\n"
                  "    except OSError as error:\n        assert error.errno == errno.EROFS, str(error)\n"
                  "    else:\n        os.close(fd)\n        os.unlink(path)\n        raise AssertionError('Package mount is writable')\n")
        put(root, TEST, source)
        commit(root, 'NumPy and Pillow offline check', TEST)
        T.run_one(root, 'PYTHON_PACKAGES', {'file': TEST, 'command': 'python3 ' + TEST})


def t_scoped_checker_imports_are_measured_inputs():
    entry = 'src/RimMandrake/Utils/selftest_flowworks_source_patterns.py'
    helper = 'src/RimMandrake/Utils/scoped_helper.py'
    nested = 'src/RimMandrake/rimflow/nested_helper.py'
    unrelated = 'src/RimMandrake/Utils/account_plan.py'
    control = 'src/RimMandrake/rimflow/control.py'
    publish = 'src/RimMandrake/Utils/publish.py'
    original_names = T.check_names
    T.check_names = lambda *args: ['flowworks_source_patterns']
    try:
        with fixture() as (root, _):
            for path, text in ((entry, 'import scoped_helper\nscoped_helper.check()\n'),
                               (helper, 'import nested_helper\ndef check():\n    return nested_helper.VALUE\n'),
                               (nested, 'VALUE = 1\n'), (unrelated, 'VALUE = 1\n'),
                               (control, 'VALUE = 1\n'), (publish, 'VALUE = 1\n')):
                put(root, path, text)
            base = commit(root, 'checker and bootstrap code', entry, helper, nested, unrelated, control, publish)
            original = (root / DEF).read_text()
            candidate = tune(root)
            draft = T.plan(root, MOD, base, candidate)
            put(root, DEF, original)
            put(root, unrelated, 'VALUE = 2\n')
            clean = commit(root, 'unrelated utility', DEF, unrelated)
            T.check_drift(root, draft, clean)
            for path, updated in (
                (control, 'VALUE = 2\n'),
                (publish, 'VALUE = 2\n'),
                (entry, 'import scoped_helper\nscoped_helper.check()\nNEW_VALUE = 2\n'),
                (helper, 'import nested_helper\ndef check():\n    return nested_helper.VALUE + 1\n'),
                (nested, 'VALUE = 2\n'),
            ):
                git(root, 'checkout', '-q', '--detach', clean)
                put(root, path, updated)
                moved = commit(root, 'checker dependency', path)
                refuses(lambda m=moved: T.check_drift(root, draft, m), path)
    finally:
        T.check_names = original_names


def t_declared_reads_never_cancel_critical_runner_watches():
    control = 'src/RimMandrake/rimflow/control.py'
    with fixture() as (root, _):
        put(root, control, 'VALUE = 1\n')
        table = json.loads((root / TABLE).read_text())
        table['tests']['RATE']['reads'].append(control)
        put(root, TABLE, table)
        base = commit(root, 'explicit critical input', control, TABLE)
        original = (root / DEF).read_text()
        candidate = tune(root)
        draft = T.plan(root, MOD, base, candidate)
        put(root, DEF, original)
        put(root, control, 'VALUE = 2\n')
        moved = commit(root, 'critical input update', DEF, control)
        refuses(lambda: T.check_drift(root, draft, moved, False, False), 'changed')


def t_unmeasured_imports_refresh_before_proof():
    helper = 'src/RimMandrake/Utils/proof_helper.py'
    with fixture() as (root, _):
        put(root, TEST, 'from proof_helper import check\ncheck()\n')
        put(root, helper, 'def check():\n    return True\n')
        base = commit(root, 'proof helper', TEST, helper)
        original = (root / DEF).read_text()
        candidate = tune(root)
        draft = T.plan(root, MOD, base, candidate)
        put(root, DEF, original)
        put(root, helper, 'def check():\n    return False\n')
        moved = commit(root, 'helper update before proof', DEF, helper)
        T.check_drift(root, draft, moved, False, False)
        refuses(lambda: T.check_drift(root, draft, moved), 'changed')
        put(root, DEF, original.replace('>2<', '>4<'))
        moved = commit(root, 'candidate parent update', DEF)
        refuses(lambda: T.check_drift(root, draft, moved, False, False), 'changed')


def t_setup_main_is_local_to_its_module():
    used = 'src/RimMandrake/Utils/used_helper.py'
    idle = 'src/RimMandrake/Utils/idle_helper.py'
    with fixture() as (root, _):
        put(root, TEST, 'import used_helper\nimport idle_helper\ndef main():\n    return used_helper.check()\nif __name__ == \"__main__\":\n    main()\n')
        put(root, used, 'def check():\n    return True\n')
        put(root, idle, 'def main():\n    return 1\nif __name__ == \"__main__\":\n    main()\n')
        base = commit(root, 'separate main functions', TEST, used, idle)
        original = (root / DEF).read_text()
        candidate = tune(root)
        draft = T.plan(root, MOD, base, candidate)
        put(root, DEF, original)
        put(root, idle, 'def main():\n    return 2\nif __name__ == \"__main__\":\n    main()\n')
        moved = commit(root, 'idle main edit', DEF, idle)
        T.check_drift(root, draft, moved)
        put(root, idle, 'def main():\n    return 2\nif __name__ == "__main__":\n    raise SystemExit(main())\n')
        moved = commit(root, 'idle guarded body edit', idle)
        T.check_drift(root, draft, moved)
        put(root, TEST, 'import used_helper\nif __name__ == "__main__":\n    raise SystemExit(used_helper.check())\n')
        moved = commit(root, 'executed script guarded body edit', TEST)
        refuses(lambda: T.check_drift(root, draft, moved), TEST)



def t_imported_module_setup_calls_are_measured():
    helper = 'src/RimMandrake/Utils/init_helper.py'
    leaf = 'src/RimMandrake/Utils/init_leaf.py'
    with fixture() as (root, _):
        put(root, TEST, 'import init_helper\n')
        put(root, helper, 'from init_leaf import configure\nconfigure()\n')
        put(root, leaf, 'def configure():\n    return True\n')
        base = commit(root, 'module initialization fixture', TEST, helper, leaf)
        original = (root / DEF).read_text()
        candidate = tune(root)
        draft = T.plan(root, MOD, base, candidate)
        put(root, DEF, original)
        put(root, leaf, 'def configure():\n    return False\n')
        moved = commit(root, 'changed setup function', DEF, leaf)
        refuses(lambda: T.check_drift(root, draft, moved), 'changed')


def t_unmeasured_scoped_checks_read_the_new_candidate():
    from unittest.mock import patch
    peer = 'src/RimMandrake/Peer/Source/Kernel.cs'
    with fixture() as (root, _), patch.object(T, 'check_names', return_value=['static_game_state']), \
            patch.object(T.static_game_state, 'ROOTS', ('src/RimMandrake/Peer/Source',)):
        put(root, peer, 'class Kernel {}')
        base = commit(root, 'peer census input', peer)
        original = (root / DEF).read_text()
        candidate = tune(root)
        draft = T.plan(root, MOD, base, candidate)
        put(root, DEF, original)
        put(root, peer, 'class Kernel { int value; }')
        moved = commit(root, 'peer input before measurements', DEF, peer)
        T.check_drift(root, draft, moved, scoped_measured=False)
        refuses(lambda: T.check_drift(root, draft, moved), 'changed')
        put(root, DEF, original.replace('>2<', '>4<'))
        moved = commit(root, 'actual candidate input changed', DEF)
        refuses(lambda: T.check_drift(root, draft, moved, scoped_measured=False), 'changed')


def t_scoped_checks_refresh_after_offline_proof():
    from unittest.mock import patch
    peer = 'src/RimMandrake/Peer/Source/Kernel.cs'
    with fixture() as (root, _), patch.object(T, 'check_names', return_value=['static_game_state']), \
            patch.object(T.static_game_state, 'ROOTS', ('src/RimMandrake/Peer/Source',)):
        put(root, peer, 'class Kernel {}')
        base = commit(root, 'peer census input', peer)
        original = (root / DEF).read_text()
        candidate = tune(root)
        draft = T.plan(root, MOD, base, candidate)
        put(root, DEF, original)
        put(root, peer, 'class Kernel { int value; }')
        moved = commit(root, 'peer edit during offline proof', DEF, peer)
        T.write_candidate(root, root, draft)
        fresh = T.refresh_scoped_candidate(root, draft, moved)
        assert T.blob(root, fresh.candidate, peer) == (root / peer).read_bytes()
        assert T.blob(root, fresh.candidate, DEF) == T.blob(root, candidate, DEF)
        put(root, peer, 'class Kernel { int another; }')
        moved_again = commit(root, 'peer edit after census measurement', peer)
        refuses(lambda: T.check_drift(root, fresh, moved_again), 'changed')
        put(root, DEF, original.replace('>2<', '>4<'))
        moved_again = commit(root, 'changed actual proof input', DEF)
        refuses(lambda: T.refresh_scoped_candidate(root, draft, moved_again), 'changed')


def t_unread_utility_data_does_not_change_tweak_inputs():
    from unittest.mock import patch
    unrelated = 'src/RimMandrake/Utils/boundary_pages.d/peer.boundary.md.json'
    baseline = 'src/RimMandrake/Utils/art/drawn_art_ruled_baseline.json'
    with fixture() as (root, _), patch.object(T, 'check_names', return_value=['drawn_art_ruled']):
        put(root, unrelated, '{}')
        put(root, baseline, '{"keys": []}')
        base = commit(root, 'utility data', unrelated, baseline)
        original = (root / DEF).read_text()
        candidate = tune(root)
        draft = T.plan(root, MOD, base, candidate)
        put(root, DEF, original)
        put(root, unrelated, '{"peer": true}')
        moved = commit(root, 'unread utility data', DEF, unrelated)
        T.check_drift(root, draft, moved)
        put(root, baseline, '{"keys": ["new-debt"]}')
        moved = commit(root, 'checker baseline changed', baseline)
        refuses(lambda: T.check_drift(root, draft, moved), 'changed')


def t_unread_authoring_scripts_do_not_change_mod_inputs():
    peer = SOURCE + '/northstar/selftest_peer.py'
    production = SOURCE + '/Source/Shipping.cs'
    with fixture() as (root, _):
        put(root, peer, 'VALUE = 1\n')
        put(root, production, 'class Shipping {}')
        base = commit(root, 'authoring and production files', peer, production)
        original = (root / DEF).read_text()
        candidate = tune(root)
        draft = T.plan(root, MOD, base, candidate)
        put(root, DEF, original)
        put(root, peer, 'VALUE = 2\n')
        moved = commit(root, 'unread authoring script', DEF, peer)
        T.check_drift(root, draft, moved, False, False)
        T.check_drift(root, draft, moved)
        draft.watch.add(peer)
        refuses(lambda: T.check_drift(root, draft, moved), 'changed')
        draft.watch.remove(peer)
        put(root, production, 'class Shipping { int value; }')
        moved = commit(root, 'shipping code', production)
        refuses(lambda: T.check_drift(root, draft, moved, False, False), 'changed')
        refuses(lambda: T.check_drift(root, draft, moved), 'changed')


def t_unread_walk_notes_do_not_change_tweak_inputs():
    doc = CONCEPT + '/version/walk_brief/station_principles.md'
    with fixture() as (root, _):
        put(root, doc, 'Initial station notes')
        base = commit(root, 'walk prose', doc)
        original = (root / DEF).read_text()
        candidate = tune(root)
        draft = T.plan(root, MOD, base, candidate)
        put(root, DEF, original)
        put(root, doc, 'Peer walk notes')
        moved = commit(root, 'peer notes', DEF, doc)
        T.check_drift(root, draft, moved)
        for path, payload in (
            (VERSION, {'moved': True}),
            (STAGE, {'moved': True}),
            (EXAM, {'moved': True}),
            (CONCEPT + '/checks/selftest_peer.py', f'READS = ({DEF!r},)\n'),
            (DEF, original.replace('>2<', '>4<')),
        ):
            git(root, 'checkout', '-q', '--detach', moved)
            put(root, path, payload)
            changed = commit(root, 'peer deciding input', path)
            refuses(lambda c=changed: T.check_drift(root, draft, c), path)
    with fixture() as (root, _):
        put(root, doc, 'Read by the selected check')
        table = json.loads((root / TABLE).read_text())
        table['tests']['RATE']['reads'].append(doc)
        put(root, TABLE, table)
        base = commit(root, 'declared prose input', doc, TABLE)
        original = (root / DEF).read_text()
        candidate = tune(root)
        draft = T.plan(root, MOD, base, candidate)
        put(root, DEF, original)
        put(root, doc, 'Changed declared input')
        moved = commit(root, 'peer changes a read input', DEF, doc)
        refuses(lambda: T.check_drift(root, draft, moved), 'changed')


def t_green_evidence_refresh_keeps_measured_inputs():
    with fixture() as (root, _):
        table = json.loads((root / TABLE).read_text())
        table['tests']['RATE']['runs_today'] = {'ran': True, 'rc': 0, 'result': 'PASS', 'build': 'before'}
        put(root, TABLE, table)
        base = commit(root, 'passing evidence', TABLE)
        original = (root / DEF).read_text()
        candidate = tune(root)
        draft = T.plan(root, MOD, base, candidate)
        put(root, DEF, original)
        table['tests']['RATE']['runs_today'].update(build='after', seconds=1.8, at='2026-12-12T18:18:22Z')
        put(root, TABLE, table)
        refreshed = commit(root, 'peer green evidence', DEF, TABLE)
        T.check_drift(root, draft, refreshed)
        for fault in ('command', 'red', 'unmeasured', 'bars', 'unreadable'):
            changed = json.loads(json.dumps(table))
            if fault == 'command':
                changed['tests']['RATE']['command'] += ' --changed'
            elif fault == 'red':
                changed['tests']['RATE']['runs_today'].update(rc=1, result='FAIL')
            elif fault == 'unmeasured':
                changed['tests']['RATE']['runs_today']['rc'] = False
            elif fault == 'bars':
                changed['bars'].append({'id': 'changed'})
            put(root, TABLE, '{unreadable' if fault == 'unreadable' else changed)
            moved = commit(root, fault, TABLE)
            refuses(lambda: T.check_drift(root, draft, moved), 'changed')
    with fixture() as (root, base):
        original = (root / DEF).read_text()
        candidate = tune(root)
        draft = T.plan(root, MOD, base, candidate)
        put(root, DEF, original)
        table = json.loads((root / TABLE).read_text())
        table['tests']['RATE']['runs_today'] = {'ran': True, 'rc': 0, 'result': 'PASS', 'build': 'after'}
        put(root, TABLE, table)
        moved = commit(root, 'unrun base becomes passing', DEF, TABLE)
        refuses(lambda: T.check_drift(root, draft, moved), 'changed')


def t_ordered_fix_passes_a_switched_off_mod():
    """Item RIMMANDRAKE_LET_ORDERED_FIX_PASS_GATES_ON_SWITCHED_OFF_MOD: ./tweak refused the FlowWorks guard that the
    owner ordered, because `pipe off FlowWorks` stood and FlowWorks is not on the advancing list (2026-12-05). A Tweak
    inside a run whose launch carries the order, or the Conductor window's --ordered WHY, passes the mod's control off
    and the advancing list, and the landing fence records who ordered it and why. A Tweak with no order is refused;
    his owner hold still refuses; a launched run's own --ordered is refused."""
    import os
    from unittest.mock import patch
    import control_settings as S
    order = {"why": "Conductor: the owner ordered the guard landed now", "by": "conductor"}
    with fixture() as (root, base):
        db = str(root / "control.db")
        C.init(db)
        S.set_values({"mod_pipeline.advancing": ["Ignition"]}, "fixture advancing list", p=db)
        C.switch(f"mod:{MOD}", True, "his word: Example waits", p=db)
        none = {"RIMFLOW_SEAT": "", "AGENT_SEAT": ""}
        refuses(lambda: T.require_idle(root, MOD, "passed", db=db, env=none), "his word: Example waits")
        refuses(lambda: T.require_idle(root, MOD, "passed", db=db, env=none), "./tweak --ordered")   # the path to pass
        hand = T.require_idle(root, MOD, "passed", db=db, hand="the owner said land it", env={"RIMFLOW_SEAT": "BENCH"})
        assert hand and hand["order"]["by"] == "conductor", hand
        with patch.dict(os.environ, {"RM_ROLE_UNIT": ""}):
            assert C.admit({"family": "detached", "unit": "rm-detached-bench-fixer-1", "mod": MOD,
                            "ordered_fix": order}, p=db)["ok"]
            assert C.admit({"family": "detached", "unit": "rm-detached-bench-plain-1", "item": "X"}, p=db)["ok"]
        mine = {"RM_ROLE_UNIT": "rm-detached-bench-fixer-1"}
        got = T.require_idle(root, MOD, "passed", db=db, env=mine)
        assert got and got["order"]["why"] == order["why"] and f"mod:{MOD}" in got["passed"], got
        assert any("advancing" in x for x in got["passed"]), got
        refuses(lambda: T.require_idle(root, MOD, "passed", db=db, env={"RM_ROLE_UNIT": "rm-detached-bench-plain-1"}),
                "his word: Example waits")
        refuses(lambda: T.require_idle(root, MOD, "passed", db=db, hand="beside the fixer", env={"RIMFLOW_SEAT": "BENCH"}),
                "rm-detached-bench-fixer-1 already holds")
        refuses(lambda: T.require_idle(root, MOD, "passed", db=db, hand="I order myself",
                                       env={"RM_ROLE_UNIT": "rm-detached-bench-plain-1"}), "--ordered-fix")
        with C.txn(db) as conn:
            T.control_read(root, MOD, "passed", conn, env=mine, record=True)
        acts = [dict(a) for a in C._q("SELECT * FROM acts WHERE kind='ordered_fix'", p=db)]
        tweak_acts = [a for a in acts if '"gate": "tweak"' in a["after"]]
        assert len(tweak_acts) == 1 and tweak_acts[0]["why"] == order["why"] and tweak_acts[0]["scope"] == f"mod:{MOD}", acts
        C.hold_owner(MOD, "planted owner hold", date="2026-12-05", p=db)
        refuses(lambda: T.require_idle(root, MOD, "passed", db=db, env=mine), "planted owner hold")


def take_lock(root):
    with T.mod_lock(MOD, directory=root):
        pass


def t_scoped_door_lands_only_tweak_and_receipt():
    from unittest.mock import patch
    with fixture() as (root, base):
        remote = root / ".git" / "origin.git"
        git(root, "init", "-q", "--bare", str(remote))
        git(root, "remote", "add", "origin", str(remote))
        git(root, "push", "-q", "origin", "HEAD:refs/heads/main")
        hook = root / ".git/hooks/pre-push"
        hook.write_text('#!/bin/sh\necho called >> .git/push-proof\n')
        hook.chmod(0o755)
        tune(root)
        put(root, POLISH, "# Polish list\n\n- Keep this entry\n")
        new = commit(root, "remove the completed polish line", POLISH)
        draft = T.plan(root, MOD, base, new)
        row = {"id": "test"}
        with patch.object(T.P, "door_checks", side_effect=AssertionError("ordinary door")), \
                patch.object(T.P, "full_head_tree", side_effect=AssertionError("full tree")), \
                patch.object(T.P, "pipeline_cfg", return_value={}), \
                patch.object(T.P, "RM_ROOT", str(root / ".git")), \
                patch.object(T.C, "txn", return_value=nullcontext()), \
                patch.object(T, "control_read"):
            with patch.object(T, "scoped_checks", side_effect=T.Refused("planted XML failure")):
                refuses(lambda: T.land(root, root, draft, row, "Fixture"), "planted XML failure")
            assert git(root, "rev-parse", "origin/main") == base
            with patch.object(T, "scoped_checks"):
                sha = T.land(root, root, draft, row, "polish: tune the rate")
            assert git(remote, "rev-parse", "refs/heads/main") == sha
            assert sorted(T.changes(root, base, sha)) == sorted([DEF, POLISH, T.receipt_path(MOD, "test")])
            assert git(root, "log", "-1", "--format=%s", sha) == "polish: tune the rate"
            assert (root / ".git/push-proof").read_text() == "called\n"


def t_scoped_checks_follow_inputs():
    from unittest.mock import patch
    with fixture() as (root, base):
        settings = "src/RimMandrake/GimmeSomeSlack/Source/Aerial/AerialSettings.cs"
        other = "src/RimMandrake/GimmeSomeSlack/Source/Other.cs"
        selftest = "src/RimMandrake/GimmeSomeSlack/Source/SelfTest/Test.cs"
        unrelated = "src/RimMandrake/Unknown/Source/Other.cs"
        png = SOURCE + "/Textures/Example.png"
        for path in (settings, other, selftest, unrelated, png):
            put(root, path, "namespace Old;\n")
        base = commit(root, "inputs", settings, other, selftest, unrelated, png)
        put(root, other, "namespace New;\n")
        new = commit(root, "namespace", other)
        assert T.check_names(root, base, new, [other]) == ["static_game_state", "launch_gate"]
        assert T.check_names(root, base, new, [settings]) == ["static_game_state", "settings_screens"]
        assert T.check_names(root, base, new, [selftest, unrelated]) == []
        assert T.check_names(root, base, new, [png]) == ["standin_shadowed", "drawn_art_ruled"]
        candidate = tune(root)
        with patch.object(T, "run_one", side_effect=AssertionError("unrelated subprocess")):
            T.scoped_checks(root, T.plan(root, MOD, new, candidate))
        put(root, DEF, "<broken>")
        broken = commit(root, "malformed", DEF)
        draft = T.Plan(MOD, "0.2.0", "passed", new, broken, [DEF], {}, {}, set(), [])
        refuses(lambda: T.scoped_checks(root, draft), DEF)


def t_pipeline_paths_use_ordinary_publish():
    listed = SOURCE + "/Tools/listed.py"
    any_change = SOURCE + "/Tools/watched.py"
    cfg = {"pipeline_files": [listed], "tests": [{"any_change": True, "inputs": [any_change]}]}
    assert T.standalone(MOD, f"{CONCEPT}/checks/selftest_probe.py")
    T.refuse_pipeline([f"{CONCEPT}/checks/selftest_probe.py"], cfg)
    for path in (listed, any_change):
        refuses(lambda: T.refuse_pipeline([path], cfg), path)
        refuses(lambda: T.refuse_pipeline([path], cfg), "./publish")


def t_deploy_reads_the_landed_change():
    from unittest.mock import patch
    with fixture() as (root, base):
        props = 'src/Directory.Build.props'
        put(root, props, '<Project><PropertyGroup><RimWorldExpectedVersion>1.7</RimWorldExpectedVersion></PropertyGroup></Project>')
        base = commit(root, 'game version input', props)
        new = tune(root)
        with T.input_checkout(root, base, T.deploy_inputs(root, base, MOD)[1]) as tree:
            import game_version
            assert game_version.expected(tree / props) == '1.7'
        with patch.object(T, "deploy_inputs", return_value=(["--mod", MOD], lambda p: p == DEF)):
            calls = []

            def inspect(argv, *, cwd, **kwargs):
                assert git(cwd, "rev-parse", "HEAD") == base
                assert (cwd / DEF).read_bytes() == T.blob(root, base, DEF)
                assert argv[-4:] == ["--instance", "ArchSmall", "--mod", MOD] or argv[-1] == "--apply"
                calls.append(argv[-1] == "--apply")
                if argv[-1] == "--apply":
                    return subprocess.CompletedProcess(argv, 0)
                return subprocess.CompletedProcess(argv, 1, "Drift found. Re-run with --apply to deploy.\n", "")

            with patch.object(T, "deploy_process", side_effect=inspect):
                T.deploy(root, base, MOD, "ArchSmall")
            assert calls == [False, True]
            for stdout in ("could not find the Mods folder\n",
                           "DEF GUARD: --apply of this plan would be REFUSED\n"
                           "Drift found. Re-run with --apply to deploy.\n"):
                with patch.object(T, "deploy_process", return_value=subprocess.CompletedProcess([], 1, stdout, "")) as run:
                    refuses(lambda: T.deploy(root, new, MOD, "ArchSmall"), "already published")
                assert run.call_count == 1
        assert T.deploy_inputs(root, new, MOD)[1]("src/DEPLOY_HOLD.txt")
        ident = T.tweak_id(root, base, new, [DEF])
        receipt = T.receipt_path(MOD, ident)
        put(root, receipt, {"schema": 1, "id": ident, "mod": MOD, "subject": "Fixture", "paths": [DEF],
                            "reads": ["gemini"], "offline": {}})
        git(root, "reset", "-q", "--soft", base)
        sha = commit(root, "tweak: Fixture", DEF, receipt)
        assert T.landed_tweak(root, MOD, "Fixture", sha, [DEF]) == sha
        assert T.landed_tweak(root, MOD, "Another subject", sha, [DEF]) is None


def t_resume_deploy_preserves_art_exemption():
    from unittest.mock import patch
    import control_settings as S

    with fixture() as (root, _):
        db = str(root / "control.db")
        C.init(db)
        S.set_values({"mod_pipeline.advancing": ["Ignition"]}, "fixture advancing list", p=db)
        png = SOURCE + "/Textures/Example.png"
        header = b"\x89PNG\r\n\x1a\n\x00\x00\x00\x0dIHDR" + (1).to_bytes(4, "big") * 2
        (root / png).parent.mkdir()
        (root / png).write_bytes(header + b"0" * 9)
        commit(root, "original texture", png)
        (root / png).write_bytes(header + b"1" * 9)
        ident = "a" * 64
        receipt = T.receipt_path(MOD, ident)
        put(root, receipt, {"schema": 1, "id": ident, "mod": MOD, "subject": "Approved art",
                            "paths": [png], "reads": ["gemini"], "offline": {}})
        landed = commit(root, "land approved art and receipt", png, receipt)
        with patch.dict(T.os.environ, {"RM_CONTROL_DB": db}), patch.object(T, "deploy") as deploy:
            assert T.landed_tweak(root, MOD, "Approved art", landed, [png]) == landed
            T.resume_deploy(root, MOD, "ArchSmall", landed, landed, [png])
            deploy.assert_called_once_with(root, landed, MOD, "ArchSmall")


def t_reader_is_never_the_maker():
    all_open = lambda p: (True, f"yes: {p} open")
    for maker in T.READERS:
        picked = T.pick_reader(maker, allowed=all_open)
        assert picked != maker and picked in T.READERS, (maker, picked)
        only_maker = lambda p, m=maker: (p == m, f"yes: {p}" if p == m else f"NO: {p} closed")
        refuses(lambda m=maker, fn=only_maker: T.pick_reader(m, allowed=fn), maker)
    # Second read after repair prefers a provider that made neither the change nor the repair.
    assert T.pick_reader("codex", repairer="gemini", allowed=all_open) == "claude"
    assert T.pick_reader("gemini", repairer="codex", allowed=all_open) == "claude"
    assert T.pick_reader("claude", repairer="codex", allowed=all_open) == "gemini"
    # When the third provider is closed, fallback uses the repairer in a fresh session, never the maker.
    no_claude = lambda p: (p != "claude", "NO: claude draining" if p == "claude" else f"yes: {p}")
    assert T.pick_reader("codex", repairer="gemini", allowed=no_claude) == "gemini"
    assert T.pick_reader("gemini", repairer="codex", allowed=no_claude) == "codex"


def t_reader_respects_the_account_plan():
    from unittest.mock import patch
    import account_plan as AP

    assert T.READERS == ("codex", "gemini", "claude")
    seen = []

    def codex_closed(provider):
        seen.append(provider)
        if provider == "codex":
            return False, "NO: codex has 20% left, at or under its 25% line"
        return True, f"yes: {provider} open"

    assert T.pick_reader("claude", allowed=codex_closed) == "gemini"
    assert seen == ["codex", "gemini"]

    both_closed = lambda p: (
        (True, "yes: steven open") if p == "claude" else (False, f"NO: {p} under line")
    )
    assert T.pick_reader("codex", allowed=both_closed) == "claude"

    # COULD NOT LOOK is never treated as allowed.
    unreadable_codex = lambda p: (
        (False, "COULD NOT LOOK: codex meter failed") if p == "codex" else (True, f"yes: {p}")
    )
    assert T.pick_reader("claude", allowed=unreadable_codex) == "gemini"

    # Real provider_allowed maps codex -> meter_answer('codex', slow=True), gemini -> meter_answer('agy'), claude -> launch_gate().
    with patch.object(AP, "meter_answer", side_effect=[
        (AP.NO, "NO: codex at line"),
        (AP.OK, "yes: agy over line"),
        (AP.COULD_NOT_LOOK, "COULD NOT LOOK: agy stale"),
    ]) as meter, patch.object(AP, "launch_gate", side_effect=[
        (AP.OK, "yes: steven live", "decider"),
        (AP.NO, "NO: steven draining", "decider"),
    ]) as gate:
        assert T.provider_allowed("codex") == (False, "NO: codex at line")
        assert T.provider_allowed("gemini") == (True, "yes: agy over line")
        assert T.provider_allowed("gemini") == (False, "COULD NOT LOOK: agy stale")
        assert T.provider_allowed("claude") == (True, "yes: steven live")
        assert T.provider_allowed("claude") == (False, "NO: steven draining")
    assert meter.call_args_list[0].args == ("codex",) and meter.call_args_list[0].kwargs == {"slow": True}
    assert meter.call_args_list[1].args == (AP.AGY,)
    assert gate.call_count == 2


def t_closed_readers_are_named_with_reasons():
    reasons = {
        "codex": (False, "NO: codex has 20% left, at or under its 25% line"),
        "gemini": (False, "NO: agy has 10% left, at or under its 15% line"),
        "claude": (False, "COULD NOT LOOK: live account unknown"),
    }
    retry = "./tweak Example -m 'Tune rate' src/RimMandrake/Example/Defs/Rate.xml"
    try:
        T.review("codex", "patch", lambda *_: (_ for _ in ()).throw(AssertionError("called")),
                 lambda _: {}, allowed=lambda p: reasons[p], retry=retry)
    except T.Refused as exc:
        msg = str(exc)
    else:
        raise AssertionError("accepted review with all readers closed")
    for needle in ("codex", "maker", "gemini", "agy has 10% left", "claude", "COULD NOT LOOK", retry):
        assert needle in msg, (needle, msg)

    # Also refuses on a second read when remaining readers are closed.
    fault = {"decision": "fix", "case": "bug", "repair": "r", "plant": "p", "check": "RATE"}
    calls = []

    def first_open_then_closed(provider):
        if not calls and provider == "gemini":
            return True, "yes: agy open"
        return reasons[provider]

    def read_once(provider, packet):
        calls.append(provider)
        return fault

    refuses(lambda: T.review("codex", "patch", read_once, lambda _: {"files": {}},
                             allowed=first_open_then_closed, retry=retry), retry)
    assert calls == ["gemini"]


def t_receipt_records_the_reader():
    from unittest.mock import patch
    base = {"schema": 1, "id": "rec1", "mod": MOD, "subject": "Tune", "paths": [DEF], "offline": {}}
    code_base = {**base, "paths": [SOURCE + "/Source/rate.py"]}
    cs_path = SOURCE + "/Source/Mod.cs"
    cs_base = {**base, "paths": [cs_path, SOURCE + "/Assemblies/Mod.dll", SOURCE + "/Assemblies/Mod.dll.srchash"]}
    for provider in T.READERS:
        assert T.valid_receipt({**base, "reads": [provider]}, MOD, "rec1"), provider
        assert T.valid_receipt({**code_base, "reads": [provider]}, MOD, "rec1"), provider
    assert T.valid_receipt({**base, "reads": []}, MOD, "rec1")
    assert T.valid_receipt({**code_base, "reads": []}, MOD, "rec1")
    assert T.valid_receipt({**cs_base, "reads": [], "unread": [cs_path]}, MOD, "rec1")
    assert not T.valid_receipt({**cs_base, "reads": [], "unread": [DEF]}, MOD, "rec1")
    assert not T.valid_receipt({**base, "reads": ["unknown"]}, MOD, "rec1")
    assert not T.valid_receipt({**base, "maker": "claude", "reads": ["claude"]}, MOD, "rec1")
    assert T.valid_receipt({**base, "maker": "codex", "reads": ["claude"]}, MOD, "rec1")

    with fixture() as (root, _):
        for reader in T.READERS:
            sealed = T.FRB.write_record(root / f".git/fresh-{reader}.json", {
                "provider": reader, "decision": "pass", "packet_sha256": T.FRB.digest({"files": {}}),
            })
            assert T.valid_receipt({**base, "reads": ["gemini", reader], "fresh_read": sealed}, MOD, "rec1")
            other = [p for p in T.READERS if p != reader][0]
            assert not T.valid_receipt({**base, "reads": ["gemini", other], "fresh_read": sealed}, MOD, "rec1")

        # Second read on a snapshot for claude or gemini runs that provider (never read_with_codex) and seals its name.
        with patch.object(T.FRB, "read_with_codex", side_effect=AssertionError("called codex for claude")), \
                patch.object(T, "reader_process", return_value=subprocess.CompletedProcess([], 0, '{"decision":"pass"}', "")) as run:
            verdict, receipt = T.read_repair(root, "claude", {"files": {DEF: "<Defs/>"}})
        assert verdict == {"decision": "pass"}
        assert receipt["provider"] == "claude" and T.FRB.sealed(receipt)
        argv = run.call_args.args[0]
        assert argv[0].rsplit("/", 1)[-1] == "claude_routed.sh" and "--tools" in argv and "--effort" in argv


def t_the_codex_tweak_reader_names_its_model():
    # 2026-12-20: a Codex call with no -m runs on the CLI default (GPT-6.3 Astra), too strong a model for review; the
    # tweak's Codex reader named none. It reads on the fresh reader's model (role fresh-reader, ./pipe model fresh-reader).
    from unittest.mock import patch
    seen = []

    def run(argv, **kw):
        seen.append(argv)
        return subprocess.CompletedProcess(argv, 0, stdout='{"decision": "pass"}', stderr="")

    with patch.object(T, "reader_process", side_effect=run), patch.object(T, "provider_allowed", return_value=(True, "yes")), \
            patch.object(T.FRB, "_reader_model", return_value="gpt-test-sol"):
        T.provider_read("codex", "a patch")
    assert len(seen) == 1 and "-m" in seen[0], seen
    assert seen[0][seen[0].index("-m") + 1] == "gpt-test-sol", seen


def t_the_gemini_patch_review_begins_with_its_title():
    # Gemini's list shows a conversation by its first line (the owner's question of 2026-12-22).
    from unittest.mock import patch
    seen = []

    def run(argv, **kw):
        seen.append(argv)
        return subprocess.CompletedProcess(argv, 0, stdout='{"decision": "pass"}', stderr="")

    with patch.object(T, "reader_process", side_effect=run):
        T.provider_read("gemini", "a patch")
    said = seen[0][seen[0].index("--print") + 1].splitlines()
    assert said[0] == "Tweak review: blind read of one changed patch", said[0]
    assert said[1] == "Review only the changed patch below against the named promises.", said[1]


def t_tweak_starts_no_blind_read(flagged=False):
    # No Tweak asks for a blind reader; C# paths are marked unread on the receipt for the unread-code scan.
    from unittest.mock import patch
    import argparse
    import code_review_status
    import control_settings as S

    assert T.unread_csharp_paths([DEF]) == []
    assert T.unread_csharp_paths([SOURCE + "/Textures/Example.png", POLISH, SOURCE + "/Source/rate.py"]) == []
    cs = SOURCE + "/Source/Mod.cs"
    assert T.unread_csharp_paths([cs, SOURCE + "/Assemblies/Mod.dll"]) == [cs]
    assert T.valid_receipt({"schema": 1, "id": "rec1", "mod": MOD, "subject": "Fix",
                            "paths": [cs], "reads": [], "unread": [cs], "offline": {}}, MOD, "rec1")

    cs_path = SOURCE + "/Source/RateCalc.cs"
    dll_path = SOURCE + "/Assemblies/Example.dll"
    hash_path = SOURCE + "/Assemblies/Example.dll.srchash"
    cs_old = "namespace RimMandrake.Example {\n    public static class RateCalc {\n        public static int Value() { return 2; }\n    }\n}\n"
    cs_new = "namespace RimMandrake.Example {\n    public static class RateCalc {\n        public static int Value() { return 3; }\n    }\n}\n"

    for kind in ("def", "cs", "offline_failure"):
        with fixture() as (root, base):
            put(root, cs_path, cs_old)
            put(root, dll_path, "DLL-V1")
            put(root, hash_path, "v1\n")
            tbl = json.loads((root / TABLE).read_text(encoding="utf-8"))
            tbl["tests"]["RATE_CS"] = {"kind": "offline", "reads": [cs_path], "file": TEST, "command": "python3 " + TEST}
            put(root, TABLE, tbl)
            if kind == "offline_failure":
                put(root, TEST, f"from pathlib import Path\nassert '<rate>2</rate>' in Path({DEF!r}).read_text(), 'candidate rate rejected'\n")
            base = commit(root, "add csharp fixture", cs_path, dll_path, hash_path, TABLE, TEST)
            git(root, "branch", "-M", "main")
            remote = root / ".git" / "origin.git"
            git(root, "init", "-q", "--bare", str(remote))
            git(remote, "symbolic-ref", "HEAD", "refs/heads/main")
            git(root, "remote", "add", "origin", str(remote))
            git(root, "push", "-q", "origin", "main:refs/heads/main")

            db = str(root / ".git" / "control.db")
            C.init(db)
            S.seed_fixture_store(db, steps=["mod-pipeline-steering"])
            S.set_values({"mod_pipeline.advancing": [MOD]}, "fixture advancing list", p=db)
            if kind != "cs":
                put(root, DEF, (root / DEF).read_text().replace(">2<", ">3<"))
                edited = [DEF]
            else:
                put(root, cs_path, cs_new)
                put(root, dll_path, "DLL-V2")
                put(root, hash_path, "v2\n")
                edited = [cs_path, dll_path, hash_path]

            def make_scratch(_mod, r=root, rem=remote):
                work = r / ".git" / f"work-{kind}"
                git(r, "clone", "-q", "--no-local", str(rem), str(work))
                git(work, "remote", "set-url", "origin", str(rem))
                git(work, "config", "user.name", "Fixture")
                git(work, "config", "user.email", "fixture@example.invalid")
                return work

            args = argparse.Namespace(mod=MOD, message=f"Fix {kind}", maker="codex", deploy=None, ordered=None,
                                      paths=[str(root / p) for p in edited])
            with patch.dict(T.os.environ, {"RM_CONTROL_DB": db}), \
                    patch.object(T, "ROOT", root), \
                    patch.object(T, "scratch_checkout", side_effect=make_scratch), \
                    patch.object(T, "pipeline_at", return_value={}), \
                    patch.object(T.P, "pipeline_cfg", return_value={}), \
                    patch.object(T.P, "RM_ROOT", str(root / ".git")), \
                    patch.object(T, "scoped_checks", return_value=None), \
                    patch.object(code_review_status, "flags", return_value={cs_path} if flagged else set()), \
                    patch.object(T, "review", side_effect=AssertionError("Tweak must not call review")), \
                    patch.object(T, "pick_reader", side_effect=AssertionError("Tweak must not call pick_reader")), \
                    patch.object(T, "provider_read", side_effect=AssertionError("Tweak must not call provider_read")):
                if kind == "offline_failure":
                    refuses(lambda: T.run(root, args), "RATE did not pass offline (exit 1: AssertionError: candidate rate rejected)")
                else:
                    T.run(root, args)

            if kind == "offline_failure":
                assert git(remote, "rev-parse", "refs/heads/main") == base
                # a Tweak that did not land frees its proof checkout (it reads as stranded work to the pool alarm)
                # and keeps the candidate diff in Transient/tweak_proof/
                assert not (root / ".git" / f"work-{kind}").exists(), "failed Tweak left its proof checkout"
                saved = root / "Transient" / "tweak_proof" / f"work-{kind}.diff"
                assert saved.is_file() and b"<rate>3</rate>" in saved.read_bytes(), "candidate diff not saved"
                failure_logs = list((root / "Transient" / "tweak_failures").glob("*.log"))
                assert len(failure_logs) == 1, "offline failure log left the fixture root"
                continue
            git(root, "fetch", "-q", "origin", "main")
            head = git(root, "rev-parse", "origin/main")
            recs = [p for p in T.changes(root, base, head) if p.startswith(f"{CONCEPT}/version/tweaks/") and p.endswith(".json")]
            assert len(recs) == 1, recs
            rec = json.loads(T.blob(root, head, recs[0]))
            assert rec["reads"] == [], rec
            if kind == "cs":
                assert rec.get("unread") == [cs_path], rec
            else:
                assert "unread" not in rec, rec
                rate = tbl["tests"]["RATE"]
                build = T.JC.test_build(str(root), rate, as_run=True)
                reading = rec["offline"].get("RATE")
                assert reading is not None, "published receipt lost RATE"
                assert (reading["ran"], reading["rc"], reading["result"]) == (True, 0, "PASS"), reading
                assert (reading["command"], reading["build"]) == (rate["command"], build), reading


def mutants():
    from unittest.mock import patch

    land, deploy = T.land, T.deploy

    def land_without_rate(root, work, draft, row, message, hand=None):
        offline = dict(row["offline"])
        offline.pop("RATE", None)
        return land(root, work, draft, dict(row, offline=offline), message, hand=hand)

    def land_without_checks(*args):
        with patch.object(T, "scoped_checks"):
            return land(*args)

    def deploy_without_plan(*args):
        run = T.deploy_process

        def apply_only(argv, **kwargs):
            if argv[-1] == "--apply":
                return run(argv, **kwargs)
            return subprocess.CompletedProcess(argv, 0, "Everything in sync.\n", "")

        with patch.object(T, "deploy_process", side_effect=apply_only):
            return deploy(*args)

    def pick_allowing_maker(maker, *, repairer=None, allowed=None, retry=None):
        return maker

    def pick_ignoring_plan(maker, *, repairer=None, allowed=None, retry=None):
        return next(p for p in T.READERS if p != maker)

    def pick_without_reasons(maker, *, repairer=None, allowed=None, retry=None):
        raise T.Refused("no reader")

    for test, plant in (
        (t_scoped_door_lands_only_tweak_and_receipt, patch.object(T, "land", land_without_checks)),
        (t_scoped_checks_follow_inputs, patch.object(T, "SETTINGS", set())),
        (t_pipeline_paths_use_ordinary_publish, patch.object(T.land_door, "pipeline_hits", return_value=[])),
        (t_deploy_reads_the_landed_change, patch.object(T, "deploy", deploy_without_plan)),
        (t_reader_is_never_the_maker, patch.object(T, "pick_reader", pick_allowing_maker)),
        (t_reader_respects_the_account_plan, patch.object(T, "pick_reader", pick_ignoring_plan)),
        (t_closed_readers_are_named_with_reasons, patch.object(T, "pick_reader", pick_without_reasons)),
        (t_tweak_starts_no_blind_read, patch.object(T, "unread_csharp_paths", lambda _paths: [])),
        (t_tweak_starts_no_blind_read, patch.object(T, "proof_runs", return_value={})),
        (t_tweak_starts_no_blind_read, patch.object(T, "land", land_without_rate)),
    ):
        with plant:
            try:
                test()
            except AssertionError:
                print("RED planted fault", test.__name__)
            else:
                raise AssertionError("plant survived: " + test.__name__)


def t_flagged_code_tweak_keeps_weekly_flag():
    t_tweak_starts_no_blind_read(flagged=True)


def main():
    tests = (
        t_directional_art_keeps_existing_building,
        t_art_record_and_foreign_offline_check_travel_with_art,
        t_flowworks_source_guard_runs_at_tweak_door,
        t_native_compiled_checks_stay_offline,
        t_related_local_fixes_share_one_tweak,
        t_planned_support_check_keeps_its_owed_work,
        t_candidate_reaches_isolated_checkout,
        t_live_delta_does_not_reopen_walk,
        t_owner_walk_look_does_not_refuse_a_tweak,
        t_offline_delta_keeps_certificate,
        t_version_and_exam_bytes_stand,
        t_polish_entries_leave_with_tweak,
        t_significant_repair_gets_one_fresh_read,
        t_one_receipt_without_a_ticket,
        t_holds_and_parallel_writers_fence_publish,
        t_compiled_groups_share_one_build,
        t_offline_python_imports_reach_the_proof,
        t_unexecuted_import_is_not_a_measured_input,
        t_completed_proof_uses_actual_file_reads,
        t_offline_failure_keeps_full_output,
        t_offline_numpy_stays_read_only,
        t_scoped_checker_imports_are_measured_inputs,
        t_declared_reads_never_cancel_critical_runner_watches,
        t_unmeasured_imports_refresh_before_proof,
        t_setup_main_is_local_to_its_module,
        t_imported_module_setup_calls_are_measured,
        t_unmeasured_scoped_checks_read_the_new_candidate,
        t_scoped_checks_refresh_after_offline_proof,
        t_unread_utility_data_does_not_change_tweak_inputs,
        t_unread_authoring_scripts_do_not_change_mod_inputs,
        t_unread_walk_notes_do_not_change_tweak_inputs,
        t_green_evidence_refresh_keeps_measured_inputs,
        t_ordered_fix_passes_a_switched_off_mod,
        t_scoped_door_lands_only_tweak_and_receipt,
        t_scoped_checks_follow_inputs,
        t_pipeline_paths_use_ordinary_publish,
        t_deploy_reads_the_landed_change,
        t_resume_deploy_preserves_art_exemption,
        t_reader_is_never_the_maker,
        t_reader_respects_the_account_plan,
        t_closed_readers_are_named_with_reasons,
        t_receipt_records_the_reader,
        t_the_codex_tweak_reader_names_its_model,
        t_the_gemini_patch_review_begins_with_its_title,
        t_tweak_starts_no_blind_read,
        t_flagged_code_tweak_keeps_weekly_flag,
    )
    for test in tests:
        test()
        print("PASS", test.__name__, flush=True)


if __name__ == "__main__":
    main()
    if "--mutants" in sys.argv:
        mutants()
