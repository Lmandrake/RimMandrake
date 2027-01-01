#!/usr/bin/env python3
"""block_trap_commands.py, run as Claude Code runs it: each planted trap is refused (exit 2, its rule and route on
stderr), and each clean twin or mention passes (exit 0).

    python3 .claude/hooks/selftest_block_trap_commands.py
"""
import json
import os
import subprocess
import sys
import tempfile

HOOK = os.path.join(os.path.dirname(os.path.abspath(__file__)), "block_trap_commands.py")

ROUTES = {
    "pgrep-f-self": "add -A",
    "taskkill-im": "taskkill.exe /PID",
    "wslenv-missing": "WSLENV=$WSLENV:VAR",
    "tail-mnt": "stat -c %s",
    "hansolo-full-clone": "git clone --sparse",
    "find-disk-root": "-xdev",
    "pool-hand-clone": "~/rm/scratch/",
    "store-grep": "-J1",
    "home-walk": "command find",
    "history-search": "./lore",
    "journal-glob": "--since",
    "filter-reference-clone": "drop --filter",
    "link-delete": "remove the link itself",
}
# The pool root under this machine's home, handed to the hook as RM_POOL_ROOT (scratch_clone.pool_root reads it): the
# test's ~ and $HOME then name the pool on every machine, not only where the home is /home/mandrake.
POOL = os.path.join(os.path.expanduser("~"), "rm", "runs", "clones")

RED = [
    ("history-search", "git log -S'Anvil' --oneline"),
    ("history-search", "git log --all -G \"detonat\" -- design/ | head"),
    ("history-search", "cd ~/hansolo && git log -SKiln -- concepts/Factions/WORDS.md"),
    ("history-search", "timeout 600 git log --oneline -S Kiln -- 'design/*.md' src/x.py"),
    ("history-search", "git log -S Kiln -- src/RimMandrake/x/notes.md"),
    ("history-search", "git grep -l Kiln $(git rev-list --all)"),
    ("wslenv-missing", "RM_GAME_INSTANCE=b python.exe cli.py; echo WSLENV=RM_GAME_INSTANCE"),
    ("wslenv-missing", 'A=1 python.exe -c "import sys"; echo WSLENV=A'),
    ("wslenv-missing", "export WSLENV=A; WSLENV=B A=1 python.exe cli.py"),
    ("wslenv-missing", "WSLENV=A A=1 python.exe cli.py; A=2 python.exe cli.py"),
    ("wslenv-missing", "A=1 python.exe cli.py; export WSLENV=A"),
    ("pgrep-f-self", "while pgrep -f my_probe.py; do sleep 2; done"),
    ("pgrep-f-self", "kill $(pgrep -f 'lane2/plant_faults[.]py' | head -1)"),
    ("pgrep-f-self", "pkill -f 'claude -p'"),
    ("taskkill-im", "taskkill.exe /IM RimWorldWin64.exe /F"),
    ("taskkill-im", 'cmd.exe /c "taskkill /im dotnet.exe /f"'),
    ("wslenv-missing", "MODCHECK_SKIP_DEPLOY=1 python.exe src/RimMandrake/Utils/modcheck/cli.py run X"),
    ("wslenv-missing", "export RM_GAME_INSTANCE=b; cd /mnt/d/x && python.exe tool.py"),
    ("wslenv-missing", "WSLENV=$WSLENV:A A=1 B=2 dotnet.exe build"),
    ("tail-mnt", "tail -F /mnt/d/ClaudeWork/rimmandrake/serve.log"),
    ("tail-mnt", "inotifywait -m /mnt/d/ClaudeWork/x"),
    ("pgrep-f-self", "cat <<EOF > x\nbody\nEOF\npkill -f 'maxdepth 6 -name'"),
    ("hansolo-full-clone", "git clone -q --reference ~/hansolo git@github.com:Lmandrake/HanSolo.git HanSolo_digest"),
    ("hansolo-full-clone", "cd /x && git clone ~/hansolo mine 2>&1 | tail -3"),
    ("hansolo-full-clone", "git -C /x clone -b main https://github.com/Lmandrake/HanSolo mine"),
    # 2026-12-31: a 54 GB checkout passed as --no-checkout, filled by a later checkout of the same command
    ("hansolo-full-clone", "S=/x/h; git clone -q --shared --no-checkout ~/hansolo $S; cd $S; git fetch -q origin main; "
                           "git checkout -q -B main origin/main -- 2>&1 | tail -2"),
    ("hansolo-full-clone", "git clone -n ~/hansolo mine && git -C mine switch main"),
    # 2026-01-01: the next pull copied the lender's 14.8 GB into the clone
    ("filter-reference-clone", "D=/x/h; git clone -q --reference ~/hansolo --no-checkout --filter=blob:none \"$U\" $D && cd $D"),
    ("filter-reference-clone", "git -C /x clone --sparse --filter blob:none --reference-if-able=/x/bench u mine"),
    ("find-disk-root", "find / -name TerrainGrid.cs -not -path '/proc/*' 2>/dev/null"),
    ("find-disk-root", "cd /x && timeout 600 find / -type f \\( -name A.cs -o -name B.cs \\) -not -path '/proc/*'"),
    ("find-disk-root", "find -L // -type d -path '*Data/Core/Defs' | head -3"),
    ("find-disk-root", "find / -maxdepth 9 -name Assembly-CSharp.dll 2>/dev/null | head -5"),
    ("find-disk-root", "find / -maxdepth -name x"),
    ("find-disk-root", "timeout 60 ssh -o BatchMode=yes u@host 'ls -d /mnt/d/*rim* 2>/dev/null; find / -name A.dll | head -5'"),
    ("find-disk-root", "cd /x\nssh host \"grep -h 'M=' ~/a/*.sh | head -5; find / -maxdepth 9 -name A.dll -ipath '*r*'\""),
    ("find-disk-root", "ssh -p 22 host find / -name x"),
    ("find-disk-root", "ssh stevedesktop-wsl 'cd ~/x && ls; find /mnt/*/ -maxdepth 7 -name \"Faces_walk_12*\" 2>/dev/null | head'"),
    ("find-disk-root", "find /mnt/c/ /mnt/d/ -maxdepth 7 -name x"),
    ("find-disk-root", "find /mnt/d -xdev -name x"),
    ("find-disk-root", "timeout 60 bfs /mnt -name x"),
    ("pool-hand-clone", "git clone --sparse ~/hansolo " + POOL + "/hansolo_minds"),
    ("pool-hand-clone", "rm -rf ~/rm/runs/clones/h; time git clone -q --no-checkout --reference ~/hansolo u $HOME/rm/runs/clones/h"),
    ("pool-hand-clone", "cd " + POOL + " && (git clone -q --sparse url hansolo_minds_clone --depth 50 2>&1 | tail -2)"),
    ("pool-hand-clone", "cd ~/rm/runs && cd clones && H=x && { [ -d $H ] || git clone -q --sparse url $H; }"),
    ("pool-hand-clone", "cd " + POOL + " && git clone -q --sparse git@github.com:o/Repo.git > /tmp/log 2>&1"),
    ("pool-hand-clone", "git -C " + POOL + " clone --sparse url mine"),
    ("store-grep", "echo --- guardian; grep -rl \"e9d5128f11e\" ~/.codex*/sessions ~/.gemini 2>/dev/null | head"),
    ("store-grep", "grep -rlE 'order7_guard|x' /home/mandrake/.claude/projects /home/mandrake/rm"),
    ("store-grep", "cd /x && if grep -r -q pat $HOME/.claude; then echo y; fi"),
    ("store-grep", "n=$(grep -Rc pat \"$HOME/.codex/sessions\" | wc -l)"),
    ("store-grep", "grep -r pat ~"),
    ("store-grep", "timeout 60 rg -l pat ~/.codex_art2_w1/sessions"),
    ("store-grep", "rg --files ~ 2>/dev/null"),
    ("store-grep", "ssh stevedesktop-wsl 'rg --files -g AGENTS.md /home/mandrake'"),
    ("store-grep", "ssh u@host 'cd /x; rg pat ~/.claude/projects/'"),
    ("home-walk", "find /home/mandrake /home/mandrake/rmbig -maxdepth 6 -name gpt_door.py -o -maxdepth 6 -name codex_image.py"),
    ("home-walk", "cd /x && find ~ -name gpt_door.py 2>/dev/null | head"),
    ("home-walk", "if find -L $HOME -name x -quit; then echo y; fi"),
    ("home-walk", "timeout 60 bfs /home -name x"),
    ("home-walk", "ssh stevedesktop-wsl 'cd /x; bfs /home/mandrake -name x'"),
    ("journal-glob", "journalctl --user -u 'rm-nomadh*-keeper*' -u rm-idle-play-lane-nomadh3 --since 09:10 --no-pager -o cat | tail -30"),
    ("journal-glob", "cd /x; timeout 60 journalctl --user --unit='rm-x*' -n 5"),
    ("journal-glob", "journalctl --user-unit rm-nomadh3-keeper* -n 6 --no-pager 2>/dev/null | cut -c1-220"),
    ("journal-glob", "journalctl -urm-x* -n 5"),
    ("journal-glob", "ssh host 'date; journalctl --user -u \"rm-*\" -n 5'"),
]
GREEN = [
    "journalctl --user --since 09:15 --no-pager | grep -i 'nomad.*' | tail -10",
    "journalctl --user -u rm-artpiped -n 5 --no-pager; ls *.log",
    "systemctl --user list-units 'rm-nomad*'",
    "journalctl --user -u rm-artpiped --grep 'fail.*'",
    "echo \"journalctl -u 'rm-*'\"",
    "git log -S'def main' --oneline -- src/RimMandrake/Utils/publish.py",
    "git log -G timeout -- src/ skills/",
    "git log --oneline -5 -- design/",
    "git grep -n Kiln",
    "grep -rl pat ~/.claude/projects/-home-mandrake-rm-bench ~/.codex/sessions/2026/12/27",
    "grep -J1 -rl pat ~/.claude/projects",
    "rg -j1 pat ~/.codex/sessions",
    "/usr/bin/grep -rl pat ~/.claude/projects",
    "command grep -rl pat ~/.claude/projects",
    "timeout 60 grep -rl pat ~/.claude/projects",
    "ssh u@host 'grep -rl pat ~/.claude/projects'",
    "grep -l pat ~/.claude/projects/*/a.jsonl",
    "grep -rn '~/.codex/sessions' src/",
    "echo 'grep -r x ~/.claude/projects'",
    "pgrep -A -f my_probe.py",
    "pgrep -Af my_probe.py && echo up",
    "pgrep rimworld",
    'git grep -n "pgrep -f foo" -- "*.md"',
    "echo 'never taskkill /IM'",
    "taskkill.exe /PID 4242 /F",
    "WSLENV=$WSLENV:MODCHECK_SKIP_DEPLOY MODCHECK_SKIP_DEPLOY=1 python.exe cli.py",
    "RM_DATA_ROOT='D:\\ClaudeWork\\rimmandrake' WSLENV=RM_DATA_ROOT python.exe x.py",
    "A=1 python3 x.py",
    "tail -n 50 /mnt/d/ClaudeWork/x.log",
    "tail -F ~/rm/restart.log",
    "pkill -f my_job  # trap-ok: this command names no other process and holds no pattern twice",
    "ls /mnt/d | wc -l",
    "python3 - <<'E'\nimport subprocess\nsubprocess.run('taskkill /IM x.exe')  # pgrep -f y\nE\necho done",
    "cat > f.sh <<-EOF\n\tpkill -f foo\n\tEOF\nbash -n f.sh",
    "WSL_INTEROP=/run/WSL/1_interop timeout 5 /mnt/c/Windows/System32/cmd.exe /c ver",
    "export SIT_SHOW='D:\\x'; export WSLENV=\"${WSLENV:+$WSLENV:}SIT_SHOW\"; python.exe runner_sit.py Steve1",
    "export WSLENV=$WSLENV:RM_X/p; RM_X=/mnt/d/y python.exe a.py",
    "export WSLENV=A; WSLENV=$WSLENV:B A=1 B=2 python.exe cli.py",
    "git clone --sparse --reference ~/hansolo git@github.com:Lmandrake/HanSolo.git mine",
    "git clone --no-checkout ~/hansolo mine",
    "git clone --no-checkout ~/hansolo mine && git -C mine sparse-checkout set harness && git -C mine checkout main",
    "git clone --no-checkout ~/hansolo mine && git -C mine checkout origin/main -- harness",
    "git clone --no-checkout ~/hansolo mine; git -C ~/rm/bench checkout main",
    "git clone --reference ~/hansolo git@github.com:Lmandrake/Other.git mine",
    "git -C ~/hansolo log --oneline | grep clone",
    "git clone --sparse --filter=blob:none https://github.com/x/y z",
    "git clone --reference ~/rm/bench u mine && git -C mine log --grep=--filter",
    "echo 'git clone --reference a --filter=blob:none u'",
    "echo 'git clone git@github.com:Lmandrake/HanSolo.git x'",
    "find / -xdev -name provision.py",
    "find / -maxdepth 2 -type d -name Defs",
    "find /mnt/d -maxdepth 3 -name x",
    "find /mnt/*/ -maxdepth 2 -type d -name steamapps",
    "ssh host 'find /mnt/d/ClaudeWork /mnt/c/Users/x -name y'",
    "find / \\( -name a -o -name b \\) -xdev",
    "find / -maxdepth 9 -xdev -name x",
    "ssh host 'find / -xdev -name x; find ~/rm -name y'",
    "ssh host 'cat a; echo \"find / -name x\"' | grep 'find /'",
    "ssh host uptime; echo 'find / -name x'",
    "find /home/mandrake /mnt/d/ClaudeWork -maxdepth 3 -name x",
    "find . -name '*.py' -path '*/x/*'",
    "find ~/rm /mnt/d/ClaudeWork -name x",
    "find ~ -maxdepth 3 -name gpt_door.py",
    "find -j1 ~ -name x",
    "command find ~ -name x",
    "timeout 60 find /home/mandrake -name x",
    "ssh host 'find /home/mandrake -name x'",
    "grep -e 'rg --files|find /mnt|disk root' selftest_x.py",
    "echo 'find / -name x'; grep -rn 'find /' notes.md",
    "git clone --sparse url ~/rm/scratch/BENCH/hs",
    "cd " + POOL + "/RUN.det && git clone --sparse url Transient/hs",
    "cd " + POOL + "/RUN.det/Transient && git clone --sparse url hs",
    "cd " + POOL + " && git clone --sparse url $R/scratch/hs",
    "cd " + POOL + " && cd \"$R\" && git clone --sparse url hs",
    "cd " + POOL + " && ls && git log --oneline | grep clone",
    "echo 'git clone url " + POOL + "/x'",
]


def link_delete_cases():
    """Temporary installs and links into them. Nothing here is ever deleted by the hook: it reads the command's text and
    the links. -> the number of failed cases."""
    with tempfile.TemporaryDirectory() as tmp:
        t = os.path.realpath(tmp)
        steam = t + "/lib/steamapps/common/RimWorld"          # the install game_paths names (RM_STEAMAPPS)
        named = t + "/instances/b/game"                       # a named game's install (RM_INSTANCES_ROOT)
        other = t + "/lib2/steamapps/common/RimWorld"         # a Steam library that no variable names
        for root in (steam, named, other):
            os.makedirs(root + "/Data/Biotech")
            os.makedirs(root + "/Mods/OurMod")
            open(root + "/Data/Biotech/a.xml", "w").close()
        copy, copy_b, copy_o, plain = t + "/copy", t + "/copy_b", t + "/copy_o", t + "/plain"
        for d in (copy + "/Own/sub", copy_b, copy_o, plain + "/sub", t + "/empty"):
            os.makedirs(d)
        os.symlink(steam + "/Data", copy + "/Data")           # what `cp -as` left on 2027-01-01
        os.symlink(named + "/Data", copy_b + "/Data")
        os.symlink(other + "/Data", copy_o + "/Data")
        os.symlink(steam, t + "/gamelink")
        os.symlink(plain, t + "/plainlink")

        red = [
            "rm -rf {copy}/Data/Biotech",
            "rm -r -f {copy}/Data/Biotech",
            "rm --recursive --force {copy}/Data/Biotech",
            "timeout 60 rm -fR {copy}/Data/Biotech 2>&1 | tail -2",
            "cd {copy} && rm -rf Data/Biotech",
            "cd {copy}/Data && rm -rf Biotech",
            "C={copy}; rm -rf \"$C/Data/Biotech\"",
            "export C={t}; D=$C/copy\nrm -rf ${{D}}/Data/Biotech",
            "rm -rf {copy}/Data/*",
            "rm -rf {copy}/*/Biotech",
            "rm -rf {copy}/Data/{{Biotech,Royalty}}",
            "rm -rf {copy}/Data/",
            "rm -rf {t}/gamelink/",
            "rm -rf -- {t}/gamelink/Mods",
            "rm -rf {copy_b}/Data/Biotech",
            "rm -rf {copy_o}/Data/Biotech",
            "bash -c 'rm -rf {copy}/Data/Biotech'",
            "if true; then rm -rf {copy}/Data/Biotech; fi",
            "find {copy}/Data/Biotech -delete",
            "find {copy}/Data/ -name '*.xml' -delete",
            "find -H {copy}/Data -type f -delete",
            "find {copy}/Data/Biotech -type f -exec rm {{}} +",
            "cd {copy}/Data && find . -name '*.xml' -delete",
            "rsync -a --delete {t}/empty/ {copy}/Data",
            "rsync -a --delete-after {t}/empty/ {copy}/Data/Biotech/ --exclude keep",
            "rsync -rv --del {t}/empty/ {t}/gamelink",
            "rm -rf {copy}/Data/Biotech  # don't",
            "C={copy}; C=$C/Data; rm -rf $C/Biotech",
        ]
        green = [
            "rm {copy}/Data",
            "rm -f {copy}/Data",
            "rm -rf {copy}/Data",
            "rm -rf {copy}",
            "rm -rf {copy}/*",
            "unlink {copy}/Data",
            "rm -rf {copy}/Own/sub",
            "rm -rf {plain}/sub {t}/plainlink/sub",
            "rm -rf {steam}/Mods/OurMod",                     # a deploy tool's own delete: the install typed by its name
            "cd {steam}/Mods && rm -rf OurMod",
            "find {steam}/Mods/OurMod -delete",
            "rsync -a --delete {t}/empty/ {steam}/Mods/OurMod/",
            "rm -rf $UNSET_HERE/Data/Biotech",
            "rm -rf {copy}/Data/$UNSET_HERE",
            "C=$(mktemp -d); rm -rf $C/Data/Biotech",
            "find {copy}/Data -delete",                       # find does not follow its start link
            "find {copy} -name '*.xml' -delete",
            "find {copy}/Data/Biotech -name '*.xml'",
            "rsync -a {t}/empty/ {copy}/Data",
            "rsync -an --delete {t}/empty/ {copy}/Data",
            "rsync -a --delete --dry-run {t}/empty/ {copy}/Data",
            "rsync -a --delete {copy}/Data/ {plain}/sub/",    # the link is on the source side
            "ssh host 'rm -rf {copy}/Data/Biotech'",          # another machine's paths
            "echo 'rm -rf {copy}/Data/Biotech'",
            "ls {copy}/Data  # then rm -rf {copy}/Data/Biotech",
            "rm -rf {copy}/Data/Biotech  # trap-ok: planted",
            "cat > x.sh <<EOF\nrm -rf {copy}/Data/Biotech\nEOF\necho done",
            "C={copy}; C=$(mktemp -d); rm -rf $C/Data/Biotech",
        ]
        env = {"RM_STEAMAPPS": t + "/lib/steamapps", "RM_INSTANCES_ROOT": t + "/instances"}
        names = dict(t=t, copy=copy, copy_b=copy_b, copy_o=copy_o, plain=plain, steam=steam)
        bad = 0
        for want, cases in ((2, red), (0, green)):
            for case in cases:
                cmd = case.format(**names)
                rc, err = run(cmd, env_add=env)
                ok = refused(rc, err, "link-delete") if want else rc == 0
                bad += not ok
                print("%s %s link-delete %s%s" % ("PASS" if ok else "FAIL", "refuse" if want else "allow ",
                                                 case.replace("\n", " "), "" if ok else "  -> rc=%s %s" % (rc, err)))
        for cmd, want in (("rm -rf Data/Biotech", 2), ("rm -rf Own/sub", 0)):   # the folder is the call's own cwd
            payload = {"tool_name": "Bash", "cwd": copy, "tool_input": {"command": cmd}}
            r = subprocess.run([sys.executable, HOOK], input=json.dumps(payload), capture_output=True, text=True,
                               timeout=60, env=dict(os.environ, **env))
            ok = refused(r.returncode, r.stderr, "link-delete") if want else r.returncode == 0
            bad += not ok
            print("%s link-delete from the call's cwd: %s -> %d" % ("PASS" if ok else "FAIL", cmd, r.returncode))
        assert os.path.exists(steam + "/Data/Biotech/a.xml")
    return bad


def run(cmd, tool="Bash", env_add=None):
    env = dict(os.environ)
    env.pop("WSLENV", None)
    env["RM_POOL_ROOT"] = POOL
    env.update(env_add or {})
    r = subprocess.run([sys.executable, HOOK], input=json.dumps({"tool_name": tool, "tool_input": {"command": cmd}}),
                       capture_output=True, text=True, timeout=60, env=env)
    return r.returncode, r.stderr


def refused(rc, err, rule):
    return rc == 2 and rule in err and ROUTES[rule] in err and "trap-ok" in err


def main():
    bad = 0
    for rule, cmd in RED:
        rc, err = run(cmd)
        ok = refused(rc, err, rule)
        bad += not ok
        print("%s refuse %-15s %s%s" % ("PASS" if ok else "FAIL", rule, cmd, "" if ok else "  -> rc=%s %s" % (rc, err)))
    for cmd in GREEN:
        rc, err = run(cmd)
        ok = rc == 0
        bad += not ok
        print("%s allow  %s%s" % ("PASS" if ok else "FAIL", cmd, "" if ok else "  -> rc=%s %s" % (rc, err)))
    for cwd, want in ((POOL, 2), (POOL + "/RUN.det", 0)):          # the folder comes from the call's own cwd
        payload = {"tool_name": "Bash", "cwd": cwd, "tool_input": {"command": "git clone --sparse url mine"}}
        r = subprocess.run([sys.executable, HOOK], input=json.dumps(payload), capture_output=True, text=True, timeout=60,
                           env=dict(os.environ, RM_POOL_ROOT=POOL))
        ok = refused(r.returncode, r.stderr, "pool-hand-clone") if want == 2 else r.returncode == want
        bad += not ok
        print("%s cwd %s -> %d" % ("PASS" if ok else "FAIL", cwd, r.returncode))
    if os.path.expanduser("~") == "/home/mandrake":    # the hook's own default pool root, with no RM_POOL_ROOT
        env = {k: v for k, v in os.environ.items() if k != "RM_POOL_ROOT"}
        cmd = "git clone --sparse url /home/mandrake/rm/runs/clones/mine"
        r = subprocess.run([sys.executable, HOOK], input=json.dumps({"tool_name": "Bash", "tool_input": {"command": cmd}}),
                           capture_output=True, text=True, timeout=60, env=env)
        ok = refused(r.returncode, r.stderr, "pool-hand-clone")
        bad += not ok
        print("%s default pool root refused -> %d" % ("PASS" if ok else "FAIL", r.returncode))
    bad += link_delete_cases()
    rc, _ = run(RED[0][1], tool="Read")
    bad += rc != 0
    print("%s another tool is never read" % ("PASS" if rc == 0 else "FAIL"))
    r = subprocess.run([sys.executable, HOOK], input="not json", capture_output=True, text=True, timeout=60)
    bad += r.returncode != 0
    print("%s unreadable input fails open" % ("PASS" if r.returncode == 0 else "FAIL"))
    print("RESULT: %s (%d failed)" % ("PASS" if not bad else "FAIL", bad))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
