"""Refresh the measurements and read view of an existing locked test table."""
import datetime
import json
import sys


def refresh(root, mod, *, write=True):
    version_dir = root / "design/concepts" / mod / "version"
    table_path = version_dir / "test_table.json"
    table = json.loads(table_path.read_text(encoding="utf-8"))
    version = json.loads((version_dir / "VERSION.json").read_text(encoding="utf-8"))["version"]
    locked = json.loads((version_dir / "locked_bars.json").read_text(encoding="utf-8"))["ids"]
    bars = table["bars"]
    ids = [bar["id"] for bar in bars]
    if table["version"] != version or len(ids) != len(locked) or set(ids) != set(locked):
        raise SystemExit(f"{table_path} does not cover the locked {mod} {version} bars")

    tests = table["tests"]
    for bar in bars:
        for tid in bar["decides"] + bar["supports"]:
            if tid not in tests:
                raise SystemExit(f"{bar['id']} names undefined test {tid}")

    sys.path.insert(0, str(root / "src/RimMandrake/rimflow"))
    from maturation import _test_runnable_today, compute_runnable_flags
    from preflight import RUNNABLE_FLAGS, run_command

    now = datetime.datetime.now().astimezone().isoformat(timespec="seconds")
    measurements = {}
    for test in tests.values():
        command = test.get("command")
        kind = test["kind"]
        if kind.startswith("live"):
            path = test.get("file")
            if path and (root / path).is_file():
                probe = dict(test)
                for key in ("runs_today", "entry_exists", "entry_written", "tier_defined"):
                    probe.pop(key, None)
                if probe.get("entry") == (root / path).name:
                    probe.pop("entry")
                test["entry_exists"] = _test_runnable_today(probe, root=root)
            continue
        if kind != "offline" or test.get("new") or not command:
            continue
        if command not in measurements:
            measurements[command] = run_command(root, command)
        result = measurements[command]
        test["runs_today"] = dict(result, ran=result["rc"] is not None, at=now, command=command)

    for bar in bars:
        for key in (*RUNNABLE_FLAGS, "any_decider_runnable_today", "not_runnable_today"):
            bar.pop(key, None)
    flag_tests = {
        tid: (dict(test, runs_today={"entry_exists": test["entry_exists"]})
              if test["kind"].startswith("live") and "entry_exists" in test else test)
        for tid, test in tests.items()
    }
    compute_runnable_flags(dict(table, tests=flag_tests), root=root)
    table["made"] = now
    if not write:
        return

    lines = [f"# {mod} {version}: test-and-stage table", "",
             f"Generated {now} from test_table.json.", "", "## Bars", "",
             "| Bar | Proves at | Decides | Supports | Runnable today |",
             "|---|---|---|---|---|"]
    for bar in bars:
        runnable = ("all" if bar["every_decider_runnable_today"] else
                    "some" if bar["any_test_runnable_today"] else "none")
        lines.append(f"| {bar['id']} | {bar.get('proves_at') or '-'} | "
                     f"{', '.join(bar['decides'])} | {', '.join(bar['supports']) or '-'} | {runnable} |")
    lines += ["", "## Tests", "", "| Test | Stage | Kind | File | Today |", "|---|---|---|---|---|"]
    for tid, test in tests.items():
        run = test.get("runs_today") or {}
        status = run.get("result") or run.get("why") or "UNRUN"
        lines.append(f"| {tid} | {test['stage']} | {test['kind']} | "
                     f"{test.get('file') or '-'} | {status.replace('|', '/')} |")
    table_path.write_text(json.dumps(table, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    (version_dir / "test_table.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
