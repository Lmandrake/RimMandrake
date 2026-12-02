#!/usr/bin/env python3
"""Offline selftest for src/RimMandrake/Utils/settings_audit.py (no game, no live stamps).

Covers:
  - `--json` emits valid JSON (stdout and `--out`) with summary + scanned mod rows
  - default (no `--json`) emits the Markdown report
  - `compile_set` respects EnableDefaultCompileItems=false and Include/Remove document order
  - `defaults_check` flags init-vs-Scribe mismatch and honours negative migration sentinels
  - `project_stamps` resolves Source/<Sub>/ csprojs and narrows by <AssemblyName>
"""
import atexit as _st_atexit, os as _st_os, shutil as _st_shutil, tempfile as _st_tempfile  # noqa: E401
_st_tempfile.tempdir = _st_os.environ["TMPDIR"] = _st_tempfile.mkdtemp(prefix="st_selftest_settings_audit_")
_st_atexit.register(_st_shutil.rmtree, _st_tempfile.tempdir, True)

import json
import os
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import settings_audit as SA  # noqa: E402

PASS, FAIL = [], []


def case(name, fn):
    try:
        fn()
        PASS.append(name)
        print("ok    %s" % name)
    except AssertionError as exc:
        FAIL.append(name)
        print("FAIL  %s\n        %s" % (name, exc))
    except Exception as exc:  # noqa: BLE001
        FAIL.append(name)
        print("FAIL  %s\n        unexpected %r" % (name, exc))


def _make_fake_repo():
    root = tempfile.mkdtemp(prefix="repo_")
    stamp = os.path.join(root, "src", "RimMandrake", "Utils", "dll_source_stamp.py")
    os.makedirs(os.path.dirname(stamp), exist_ok=True)
    with open(stamp, "w", encoding="utf-8") as fh:
        fh.write("print('MATCH src/RimMandrake/ShipMemory/Assemblies/ShipMemory.dll')\n")
    mod_src = os.path.join(root, "src", "RimMandrake", "ShipMemory", "Source")
    os.makedirs(mod_src, exist_ok=True)
    with open(os.path.join(mod_src, "ShipMemory.csproj"), "w", encoding="utf-8") as fh:
        fh.write(
            "<Project><PropertyGroup><AssemblyName>ShipMemory</AssemblyName></PropertyGroup></Project>\n"
        )
    with open(os.path.join(mod_src, "ShipMemoryMod.cs"), "w", encoding="utf-8") as fh:
        fh.write(
            "using Verse;\n"
            "public class ShipMemorySettings : ModSettings {\n"
            "  public static bool enabled = true;\n"
            "  public override void ExposeData() {\n"
            "    Scribe_Values.Look(ref enabled, \"enabled\", true);\n"
            "  }\n"
            "}\n"
            "public class ShipMemoryMod : Mod {\n"
            "  void Draw() { SettingsKit.Draw(); }\n"
            "}\n"
        )
    return root


def t_json_flag_emits_valid_json_with_rows_and_summary():
    root = _make_fake_repo()
    r = subprocess.run(
        [sys.executable, os.path.join(HERE, "settings_audit.py"), "--root", root, "--json"],
        capture_output=True, text=True, timeout=30,
    )
    assert r.returncode == 0, "rc=%d stderr=%r" % (r.returncode, r.stderr)
    try:
        data = json.loads(r.stdout)
    except ValueError as exc:
        raise AssertionError("--json did not emit valid JSON (%s); stdout starts: %r"
                             % (exc, r.stdout[:120]))
    assert isinstance(data, dict) and "rows" in data and "summary" in data, data.keys()
    assert data["summary"]["csproj_scanned"] == 1, data["summary"]
    assert data["summary"]["with_settings"] == 1, data["summary"]
    assert data["summary"]["ok"] == 1 and data["summary"]["fail"] == 0, data["summary"]
    assert len(data["rows"]) == 1 and data["rows"][0]["mod"] == "RimMandrake/ShipMemory", data["rows"]

    out_file = os.path.join(root, "audit.json")
    r2 = subprocess.run(
        [sys.executable, os.path.join(HERE, "settings_audit.py"), "--root", root, "--json", "--out", out_file],
        capture_output=True, text=True, timeout=30,
    )
    assert r2.returncode == 0, "rc=%d stderr=%r" % (r2.returncode, r2.stderr)
    with open(out_file, encoding="utf-8") as fh:
        written = json.load(fh)
    assert written == data, "stdout JSON and --out JSON diverged"


def t_markdown_output_unchanged_without_json_flag():
    root = _make_fake_repo()
    r = subprocess.run(
        [sys.executable, os.path.join(HERE, "settings_audit.py"), "--root", root],
        capture_output=True, text=True, timeout=30,
    )
    assert r.returncode == 0, "rc=%d stderr=%r" % (r.returncode, r.stderr)
    assert r.stdout.startswith("# Settings audit (offline, static)"), r.stdout[:120]
    assert "| RimMandrake/ShipMemory | OK | True |" in r.stdout, r.stdout


def t_compile_set_honours_include_remove_order():
    d = tempfile.mkdtemp(prefix="csproj_")
    for fn in ("A.cs", "B.cs", "C.cs"):
        open(os.path.join(d, fn), "w", encoding="utf-8").write("")
    cs = os.path.join(d, "Mod.csproj")
    with open(cs, "w", encoding="utf-8") as fh:
        fh.write(
            "<Project><ItemGroup>"
            "<Compile Remove=\"*.cs\" />"
            "<Compile Include=\"B.cs\" />"
            "</ItemGroup></Project>\n"
        )
    edci_false, files = SA.compile_set(cs)
    names = sorted(os.path.basename(p) for p in files)
    assert not edci_false and names == ["B.cs"], (edci_false, names)


def t_defaults_check_catches_drift_and_accepts_negative_sentinel():
    src = (
        "public static float rate = 1.5f;\n"
        "public static int days = 3;\n"
        "public static bool flag = true;\n"
        "// settings-audit: sentinel days\n"
        "Scribe_Values.Look(ref days, \"days\", -1);\n"
        "Scribe_Values.Look(ref rate, \"rate\", 2.0f);\n"
        "Scribe_Values.Look(ref flag, \"flag\", true);\n"
    )
    n, bad = SA.defaults_check(src)
    assert n == 3, n
    assert len(bad) == 1 and bad[0].startswith("rate:"), bad


def t_project_stamps_matches_source_subdir_and_assembly_name():
    stamps = {
        "src/RimMandrake/MyMod/Assemblies/MyMod.dll": ["MATCH"],
        "src/RimMandrake/MyMod/Assemblies/Other.dll": ["MISMATCH"],
    }
    got = SA.project_stamps(
        stamps,
        "src/RimMandrake/MyMod/Source/Sub",
        "<Project><PropertyGroup><AssemblyName>MyMod</AssemblyName></PropertyGroup></Project>",
    )
    assert got == ["src/RimMandrake/MyMod/Assemblies/MyMod.dll"], got


if __name__ == "__main__":
    for k, v in sorted(globals().items()):
        if k.startswith("t_"):
            case(k[2:], v)
    print("\n%d/%d passed" % (len(PASS), len(PASS) + len(FAIL)))
    sys.exit(1 if FAIL else 0)
