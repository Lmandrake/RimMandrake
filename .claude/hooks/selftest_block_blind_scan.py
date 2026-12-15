#!/usr/bin/env python3
"""Selftest for block_blind_scan.py.

⭐ The failure mode this guards against is not "the hook misses a scan" — it is
**"the hook refuses something legitimate and gets switched off."** The analysis
said it plainly: enforcement without a cheap alternative is an obstacle, and
obstacles get routed around. So most of the cases below are ALLOW cases.

    python3 .claude/hooks/selftest_block_blind_scan.py
"""
import importlib.util
import json
import os
import subprocess
import sys
import tempfile

HOOK = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                    "block_blind_scan.py")
# three levels: .claude/hooks/<file> -> .claude/hooks -> .claude -> the repo
REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

PASS, FAIL = [], []

DUMP = ("/mnt/c/Users/Mandrake/AppData/LocalLow/Ludeon Studios/"
        "RimWorld by Ludeon Studios/DefDump")


def run(cmd, env=None, cwd=None):
    e = dict(os.environ)
    e.pop("MEASURE_ALLOW_SCAN", None)
    e["CLAUDE_PROJECT_DIR"] = REPO
    if env:
        e.update(env)
    p = subprocess.run(
        [sys.executable, HOOK],
        input=json.dumps({"tool_name": "Bash", "tool_input": {"command": cmd},
                          **({"cwd": cwd} if cwd else {})}),
        capture_output=True, text=True, env=e)
    if not p.stdout.strip():
        return None
    return json.loads(p.stdout)


def case(name, fn):
    try:
        fn()
        PASS.append(name)
        print("ok    %s" % name)
    except AssertionError as e:
        FAIL.append(name)
        print("FAIL  %s\n        %s" % (name, e))


def denied(cmd, env=None, cwd=None):
    out = run(cmd, env, cwd)
    assert out is not None, "allowed, should have been denied: %s" % cmd
    return out["hookSpecificOutput"]["permissionDecisionReason"]


def allowed(cmd, env=None, cwd=None):
    out = run(cmd, env, cwd)
    assert out is None, "DENIED, should have been allowed: %s\n%s" % (
        cmd, out["hookSpecificOutput"]["permissionDecisionReason"][:300])


# --------------------------------------------------------------------------
# the three scans that actually produced wrong numbers
# --------------------------------------------------------------------------

def t_grep_on_a_savegame_is_refused():
    why = denied("grep -c Desert '/x/Saves/Ash.rws'")
    assert "compressed grid" in why, why
    assert "savemap.py" in why, why


def t_strings_on_an_assembly_is_refused():
    why = denied("strings -a -el src/x/1.6/Assemblies/JawaBench.dll | wc -l")
    assert "metadata" in why, why


def t_grep_on_the_def_dump_is_refused():
    why = denied("grep -o AbilityDef '%s/defs/ThingDef.json' | wc -l" % DUMP)
    assert "measure count" in why, why


def t_a_scan_of_the_mod_list_file_is_refused():
    # ModsConfig.xml holds two lists; a bare <li> count read 580 against a true 575 (rimworld-deploy skill).
    cfg = "/mnt/c/Users/x/AppData/LocalLow/Ludeon Studios/RimWorld by Ludeon Studios/Config/ModsConfig.xml"
    for cmd in ("grep -c '<li>' '%s'" % cfg, "grep -q ludeon.rimworld.ideology ModsConfig.xml",
                "cat '%s' | wc -l" % cfg, "awk '/<li>/' ModsConfig_small.xml"):
        why = denied(cmd)
        assert "knownExpansions" in why and "Use instead:" in why, (cmd, why)
    denied("grep -c '<li>' '/x/Saves/Ash.rws'")      # a `<`-led pattern is not a redirect
    allowed("python3 -c 'import xml.etree.ElementTree as ET' ModsConfig.xml")
    allowed("grep -c ModsConfig notes.md")


def t_a_refusal_always_names_the_instrument_to_use_instead():
    for cmd in ("grep x '/a/b.rws'",
                "wc -l world/ASHKARR_WORLDMAP_tiles.csv",
                "grep -c Error /x/Player.log"):
        why = denied(cmd)
        assert "Use instead:" in why, (cmd, why)


# --------------------------------------------------------------------------
# ALLOW — the cases that decide whether anyone leaves this hook switched on
# --------------------------------------------------------------------------

def t_ordinary_greps_are_untouched():
    for cmd in ("grep -rn 'weaponTags' src/Jawa",
                "grep TODO README.md",
                "rg --files-with-matches Jawa src/",
                "wc -l infrastructure/state/V1.md",
                "cat CLAUDE.md | grep owner"):
        allowed(cmd)


def t_the_real_instruments_may_name_the_artifact():
    allowed("python3 ~/.claude/skills/measuring-large-artifacts/scripts/measure/cli.py count ThingDef")
    allowed("measure count ThingDef")
    allowed("python3 src/RimMandrake/Utils/rimbench/savemap.py '/x/Ash.rws'")
    allowed("python3 src/RimMandrake/Utils/harvest_log.py /x/Player.log")


def t_an_explicit_override_gets_through():
    allowed("grep -c Desert '/x/Saves/Ash.rws'", env={"MEASURE_ALLOW_SCAN": "1"})
    allowed("MEASURE_ALLOW_SCAN=1 grep -c Desert '/x/Saves/Ash.rws'")


def t_a_pattern_is_never_mistaken_for_a_path():
    """`grep -e '*.rws' file.txt` searches for a STRING, and must not be denied."""
    allowed("grep -e 'Ash.rws' notes.txt")
    allowed("grep --include=*.rws -rn foo src/")


def t_a_pattern_flag_does_not_skip_the_target():
    """When -e/-f/--regexp/--expression supplies the pattern, the first positional
    token is the target file, not a second pattern to skip."""
    denied("grep -e Desert '/x/Saves/Ash.rws'")
    denied("grep -e foo -e bar '/x/Saves/Ash.rws'")
    denied("grep --regexp=Desert '/x/Saves/Ash.rws'")
    denied("grep -eDesert '/x/Saves/Ash.rws'")
    denied("grep -f pats.txt '/x/Saves/Ash.rws'")
    denied("grep --file=pats.txt '/x/Saves/Ash.rws'")
    denied("grep -e 'Ash.rws' '/x/Saves/Ash.rws'")
    denied("sed -e 's/a/b/' '/x/Saves/Ash.rws'")
    denied("sed --expression='s/a/b/' '/x/Saves/Ash.rws'")
    denied("awk -f prog.awk '/x/Saves/Ash.rws'")
    allowed("grep -e 'Ash.rws' notes.txt")
    allowed("grep --regexp=Ash.rws notes.txt")
    allowed("sed -e 's/save.rws/x/' notes.txt")


def t_non_scanners_are_untouched():
    for cmd in ("ls -la '/x/Saves/Ash.rws'",
                "cp '/x/Saves/Ash.rws' /backup/",
                "du -sh '%s'" % DUMP,
                "stat /x/Player.log"):
        allowed(cmd)


def t_a_non_bash_tool_is_ignored():
    p = subprocess.run(
        [sys.executable, HOOK],
        input=json.dumps({"tool_name": "Read",
                          "tool_input": {"file_path": "/x/Ash.rws"}}),
        capture_output=True, text=True,
        env=dict(os.environ, CLAUDE_PROJECT_DIR=REPO))
    assert not p.stdout.strip(), p.stdout


def t_it_fails_open_on_garbage():
    p = subprocess.run([sys.executable, HOOK], input="not json at all",
                       capture_output=True, text=True,
                       env=dict(os.environ, CLAUDE_PROJECT_DIR=REPO))
    assert p.returncode == 0, p.returncode
    assert not p.stdout.strip(), p.stdout


def t_a_compound_command_is_caught_in_any_position():
    denied("cd /tmp && grep -c foo '/x/Ash.rws'")
    denied("echo hi; strings /x/y.dll")


# --------------------------------------------------------------------------
# red team, 2026-08-21 — nine scans got through and three legitimate commands
# were refused. Every one of them is pinned here.
# --------------------------------------------------------------------------

def t_evasions_that_used_to_work_are_closed():
    denied("grep -rc Desert '%s/'" % DUMP)                 # -r over the directory
    denied("grep -c foo /x/save.RWS")                      # uppercase extension
    denied("strings /x/Mods/J.DLL")                        # uppercase extension
    denied('bash -c "grep -c biome /x/save.rws"')          # one quote deep
    denied("zgrep -c foo /x/save.rws")                     # not a listed scanner
    denied("cat /x/save.rws | grep -c biome")              # path and tool split
    denied("grep -c biome /x/save.rws # per rimbench")     # comment as an alibi


def t_the_four_sibling_forms_are_refused():
    """HOOKS_SCANGUARD_WIDEN_FOUR_SIBLINGS_SLIP: measured allowed 2026-11-07; each form is a scan of the artifact."""
    denied('bash -lc "grep -c biome /x/save.rws"')         # a login shell, one quote deep
    denied("sleep 1 & grep -c biome /x/save.rws")          # after a background &
    denied("(grep -c biome /x/save.rws)")                  # a subshell
    denied("x=$(grep -c biome /x/save.rws)")               # a command substitution
    denied("echo `grep -c biome /x/save.rws`")             # the backtick form of the same
    denied('echo "$(grep -c "a|b" /x/save.rws)"')         # the inner command has its own quotes
    denied('echo "`grep -c biome /x/save.rws`"')
    allowed('bash -lc "grep -c foo README.md"')
    allowed("sleep 1 & grep -c foo README.md")
    allowed("(grep -c foo README.md)")
    allowed("echo `grep -c foo README.md`")
    allowed("echo '$(grep -c biome /x/save.rws) `grep -c biome /x/save.rws`'")
    allowed(r'echo "\$(grep -c biome /x/save.rws) \`grep -c biome /x/save.rws\`"')
    allowed("args=(grep -c biome /x/save.rws)")
    allowed("echo hi 2>&grep -c biome /x/save.rws")
    allowed("echo $(grep -c biome /x/save.rws")             # an unclosed substitution runs nothing
    allowed("x=$(grep -c foo README.md); (wc -l CHANGELOG.md) & true")   # ordinary greps in those forms stay free


def t_a_relative_path_is_resolved_against_the_shell_cwd():
    """`cd DefDump && grep -c X defs/ThingDef.json` names no absolute path.

    Without the shell's cwd the hook cannot classify it, and this was the
    easiest evasion of all — it is what a person naturally types."""
    denied("grep -c ThingDef defs/ThingDef.json", cwd=DUMP)


def t_a_search_pattern_is_never_mistaken_for_the_target():
    """These refusals were UNEARNED, and unearned refusals get a guard turned
    off. The pattern only LOOKS like a path."""
    allowed('grep -c "world/tiles.csv" /home/u/notes.txt')
    allowed('grep "*.dll" README.md')
    allowed("wc -l my_notes_about_Player.log")
    allowed("grep -c 'save.rws' CHANGELOG.md")


def t_the_instrument_allowlist_matches_tokens_not_substrings():
    """A trailing comment naming a tool must not wave a scan through, but the
    real tool must still be allowed."""
    allowed("python3 src/RimMandrake/Utils/rimbench/savemap.py '/x/Ash.rws'")
    denied("grep -c biome /x/save.rws  # rimbench says 233")


def t_a_bare_filename_with_no_directory_is_still_the_artifact():
    """`strings Assembly-CSharp.dll` evaded the guard: "looks like a path" was
    defined as "has a separator", so the commonest way people actually type it
    walked straight through. Found while fixing the skills that teach it."""
    denied("strings -a Assembly-CSharp.dll | grep QuestParts")
    denied("grep -c biome save.rws")
    denied("wc -l Player.log")
    # …but a bare name with no registered extension is still nobody's business
    allowed("wc -l notes.txt")
    allowed("grep -c TODO README.md")


# --------------------------------------------------------------------------
# HOOKS_BLINDSCAN_TUNE_DRIVE_D_IMPORT_TOLL: the skill import costs ~90 ms, so
# only a command naming a scanner or reader may pay it.
# --------------------------------------------------------------------------

def _imports_skill(cmd):
    """Run the hook against a fake skill that records being imported, then dies."""
    with tempfile.TemporaryDirectory() as home:
        pkg = os.path.join(home, "scripts", "measure")
        os.makedirs(pkg)
        marker = os.path.join(home, "imported")
        with open(os.path.join(pkg, "__init__.py"), "w") as f:
            f.write("open(%r, 'w').close()\nraise ImportError('fake')\n" % marker)
        assert run(cmd, env={"MEASURE_SKILL_HOME": home}) is None, cmd
        return os.path.exists(marker)


def t_a_command_with_no_scanner_never_imports_the_skill():
    for cmd in ("ls -la src", "git status", "echo grep", "cd /tmp && ls",
                "python3 x.py grep cat", "cp '/x/Saves/Ash.rws' /backup/",
                "echo 'unbalanced"):
        assert not _imports_skill(cmd), "imported for: %s" % cmd


def t_a_scanner_or_reader_in_any_position_imports_the_skill():
    """The positive half: the marker can see an import, so no-import means something."""
    for cmd in ("grep x y", "cat y", "ls; wc -l y", "ls | sed s/a/b/",
                "FOO=1 grep x y", "/usr/bin/grep x y", "xargs grep x",
                "env rg x", 'bash -c "tail y"'):
        assert _imports_skill(cmd), "no import for: %s" % cmd


def t_a_scanner_behind_a_quoted_separator_imports_the_skill():
    """The gate walks the same segments, so a miss here would be a miss in offence()."""
    for cmd in ('grep "a|b" y', 'grep -c "a;b" y', "grep 'a&&b' y",
                'bash -c "cd /tmp && tail y"'):
        assert _imports_skill(cmd), "no import for: %s" % cmd


def t_a_separator_inside_quotes_runs_no_command_and_imports_nothing():
    for cmd in ('echo "a; grep b; c"', "git commit -m 'x && wc -l y'",
                "python3 x.py 'a | sed s/a/b/'", "ls # then grep x y"):
        assert not _imports_skill(cmd), "imported for: %s" % cmd


# --------------------------------------------------------------------------
# HOOKS_SCANGUARD_FIX_QUOTED_PIPE_SLIPS_PAST: segments() split on separators
# before reading quotes, so the pieces failed shlex and were skipped unseen.
# --------------------------------------------------------------------------

def t_a_separator_inside_a_quoted_argument_does_not_hide_the_scan():
    denied('grep "a|b" /x/save.rws')
    denied('grep -c "a;b" Player.log')
    denied('bash -c "cd /tmp && grep -c biome /x/save.rws"')
    denied("grep -E 'a||b' /x/y.dll")
    denied('cat /x/save.rws | grep -c "a|b"')              # reader, then quoted pipe
    denied(r'grep a\|b /x/save.rws')                       # escaped, not quoted
    denied('grep -c "a\\"|b" /x/save.rws')                 # escaped quote stays inside


def t_a_quoted_separator_is_not_a_command_of_its_own():
    """The same bug refused text that only MENTIONED a scan, and a refusal nobody
    earned is what gets a guard switched off."""
    allowed('git commit -m "x; grep -c foo Player.log; y"')
    allowed("echo 'then | wc -l /x/save.rws'")
    allowed('python3 x.py "a && strings /x/y.dll"')


def t_a_comment_ends_at_its_newline_and_runs_nothing():
    """An apostrophe in a comment opens no quote, and a comment is no alibi or scan."""
    denied("echo hi # don't\ngrep -c biome /x/save.rws")
    denied("grep -c biome /x/save.rws # measure says so")
    denied("grep -c biome /x/save.rws # it's fine")
    allowed("ls # then grep -c biome /x/save.rws")
    denied('grep "#a|b" /x/save.rws')                      # a quoted # is no comment
    allowed("echo a#b; wc -l notes.txt")


def t_a_line_continuation_joins_one_command():
    denied("grep -c biome \\\n  /x/save.rws")
    denied('grep "a|b" \\\n  /x/save.rws')


def t_a_heredoc_body_cannot_swallow_what_follows_it():
    """An apostrophe in a body is text. The quote-aware split must not read it as an
    open quote and carry it over the real command after the terminator."""
    denied("cat <<EOF\ndon't\nEOF\ngrep -c biome /x/save.rws")
    denied("cat <<'EOF' > a.txt\ndon't\nEOF\ngrep -c biome /x/save.rws")
    denied("cat <<-EOF\n\tdon't\n\tEOF\ngrep -c biome /x/save.rws")
    denied("bash <<EOF\ngrep -c biome /x/save.rws\nEOF")   # a body still gets read
    allowed("cat <<'EOF' > a.txt\ndon't\nEOF\nls")
    allowed('grep -c x notes.txt <<< "a|b"')


def t_an_unbalanced_quote_falls_back_to_the_plain_split():
    """Bash would refuse this line, but a misread quote must never blind the guard."""
    denied("echo it's; grep -c biome /x/save.rws")


def t_a_reader_feeds_only_the_scanner_piped_from_it():
    """`cat save.rws | grep` is one scan. `tail Player.log; grep TODO README.md` is two commands that share no data, and
    refusing the second was an unearned refusal (the reader's artifact leaked across `;`, `&&`, `||`, `&` and a newline)."""
    for sep in (";", "&&", "||", "&", "\n"):
        allowed("tail -n 50 /x/Player.log %s grep TODO README.md" % sep)
        allowed("head /x/save.rws %s wc -l notes.txt" % sep)
    allowed("cat /x/save.rws > /tmp/o; grep -c x notes.txt")
    denied("cat /x/save.rws | grep -c biome")
    denied("cat /x/save.rws |& grep -c biome")
    denied("tail /x/Player.log; cat /x/save.rws | grep -c biome")      # a later pipe still joins its own reader
    denied("cat notes.txt; cat /x/save.rws | grep -c biome")


def t_a_failing_skill_import_fails_open():
    """_imports_skill's fake raises, and run() asserts the hook still allowed it."""
    assert _imports_skill("grep -c Desert '/x/Saves/Ash.rws'")


def t_an_absent_skill_fails_open():
    with tempfile.TemporaryDirectory() as home:
        out = run("grep -c Desert '/x/Saves/Ash.rws'",
                  env={"MEASURE_SKILL_HOME": home, "HOME": home})
    assert out is None, out


def t_the_tool_list_covers_everything_the_skill_gates_on():
    """A tool the skill adds and this list lacks would silently go unguarded."""
    spec = importlib.util.spec_from_file_location("block_blind_scan", HOOK)
    hook = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(hook)
    art = hook.load_artifacts()
    assert art is not None, "the skill did not load, so this cannot be checked"
    lost = (set(art.BLIND_SCANNERS) | set(art.READERS)) - hook.SCAN_TOOLS
    assert not lost, "add to SCAN_TOOLS: %s" % sorted(lost)


def main():
    for test in (
        t_a_bare_filename_with_no_directory_is_still_the_artifact,
        t_a_command_with_no_scanner_never_imports_the_skill,
        t_a_comment_ends_at_its_newline_and_runs_nothing,
        t_a_compound_command_is_caught_in_any_position,
        t_a_failing_skill_import_fails_open,
        t_a_reader_feeds_only_the_scanner_piped_from_it,
        t_a_heredoc_body_cannot_swallow_what_follows_it,
        t_a_line_continuation_joins_one_command,
        t_a_non_bash_tool_is_ignored,
        t_a_pattern_flag_does_not_skip_the_target,
        t_a_pattern_is_never_mistaken_for_a_path,
        t_a_quoted_separator_is_not_a_command_of_its_own,
        t_a_refusal_always_names_the_instrument_to_use_instead,
        t_a_scan_of_the_mod_list_file_is_refused,
        t_a_relative_path_is_resolved_against_the_shell_cwd,
        t_a_scanner_behind_a_quoted_separator_imports_the_skill,
        t_a_scanner_or_reader_in_any_position_imports_the_skill,
        t_a_search_pattern_is_never_mistaken_for_the_target,
        t_a_separator_inside_a_quoted_argument_does_not_hide_the_scan,
        t_a_separator_inside_quotes_runs_no_command_and_imports_nothing,
        t_an_absent_skill_fails_open,
        t_an_explicit_override_gets_through,
        t_an_unbalanced_quote_falls_back_to_the_plain_split,
        t_evasions_that_used_to_work_are_closed,
        t_grep_on_a_savegame_is_refused,
        t_grep_on_the_def_dump_is_refused,
        t_it_fails_open_on_garbage,
        t_non_scanners_are_untouched,
        t_ordinary_greps_are_untouched,
        t_strings_on_an_assembly_is_refused,
        t_the_four_sibling_forms_are_refused,
        t_the_instrument_allowlist_matches_tokens_not_substrings,
        t_the_real_instruments_may_name_the_artifact,
        t_the_tool_list_covers_everything_the_skill_gates_on,
    ):
        case(test.__name__[2:], test)
    print("\n%d/%d passed" % (len(PASS), len(PASS) + len(FAIL)))
    return 1 if FAIL else 0


if __name__ == "__main__":
    sys.exit(main())
