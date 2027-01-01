#!/usr/bin/env python3
"""PreToolUse/Bash hook: refuse a command that repeats a trap the trap files and lessons recorded more than once.

Page: design/specs/2026-12-20-trap-checkers/boundary.md. Committed code is held to the first two rules by
src/RimMandrake/Utils/trap_lint.py, whose `command_hits` is the one decider of them (imported here).

Refuses (exit 2, reason on stderr):
  pgrep-f-self    `pgrep -f` / `pkill -f` without -A. The pattern sits in this command's own text, so the call matches
                  the agent's own shell (exit 144, or a wait loop that never ends). Five sightings; tool_traps.md.
  taskkill-im     `taskkill /IM <image>`: it kills every game, or every seat's python.exe, on the machine.
  wslenv-missing  `VAR=value something.exe` (or `export VAR=...` before it) where VAR is not named in WSLENV. A Windows
                  child never sees a WSL variable that WSLENV does not name, so the setting is silently ignored
                  (MODCHECK_SKIP_DEPLOY, RM_GAME_INSTANCE, RM_BRIDGE_CROSS_WHY: six sightings).
  tail-mnt        `tail -f/-F` or `inotifywait` on a /mnt/ path. A Windows process's appends never reach the watcher,
                  so it sits silent while the file grows (three sightings; tool_traps.md).
  hansolo-full-clone
                  `git clone` of the HanSolo repo with a full checkout. It tracks 10.6 GB under runs/, so each clone is
                  about 11 GB on the root disk (seven clones on 2026-12-22 took root free under its alarm line).
                  A --no-checkout clone filled later in the same command counts: 54 GB on 2026-12-31.
  filter-reference-clone
                  `git clone` with both --filter and --reference (any repo). The next fetch that brings new commits copies
                  the lender's objects into the clone (git 2.53): 14.8 GB of HanSolo on 2026-01-01, root under its alarm
                  line. A --reference clone without --filter borrows them and stays small.
  pool-hand-clone `git clone` whose new folder is a direct child of a clone pool root (~/rm/runs/clones). Only
                  scratch_clone.py may make one: a hand clone skips the pool's cap, so on 2026-12-24 four HanSolo clones
                  held four of the 16 places, three launches were refused and the pool read 17.
  find-disk-root  `find /` with no -xdev and no -maxdepth of 3 or less, here or as the command of an `ssh`: it walks every
                  drive, /mnt ones too. On 2026-12-23 five such searches ran 11 to 73 minutes on stevedesktop at load 44
                  to 90, and the account probe there starved. On 2026-12-24 `find / -maxdepth 9` sent over ssh and one
                  plain `find /` ran 113 minutes there with no reader left: the disk stall read 22% with them, 1% without.
                  A start at `/mnt`, a whole drive (`/mnt/d`) or a glob over the drives (`/mnt/*/`) is the same walk, and
                  only -maxdepth 3 or less bounds it: on 2026-12-29 `find /mnt/*/ -maxdepth 7` sent over ssh ran 52
                  minutes there after its ssh was killed, and Guardian read over its load line.
  store-grep      a recursive search of a whole transcript store (~/.claude, ~/.claude/projects, ~/.codex*[/sessions])
                  or of the whole home by a search that runs many threads: `grep` typed as the command word (the Claude
                  shell's ugrep, 14 threads), `ugrep`, `rg`. On 2026-12-27 two of them (one 19 minutes) held 26 threads
                  in disk wait on stevedesktop: load 45 of 18 CPUs, CPU pressure 1%, disk pressure 93%. On 2026-12-29 two
                  `rg --files` (one over the whole home, 150 s) stood with load 50 there; a list of files counts as a search.
  home-walk       `bfs`, or `find` typed as the command word (the Claude shell's `bfs`, one thread for each CPU), from a
                  whole home with no -maxdepth of 3 or less and no -j1. On 2026-12-31 a run's `find /home/mandrake
                  /home/mandrake/rmbig -maxdepth 6` held 8 threads in disk wait for more than 7 minutes on stevedesktop, which
                  read over its load line that half hour. GNU find (`command find`, or over ssh) has one thread.
  history-search  `git log -S` / `-G` (or `git grep` over `git rev-list`) in this repo or HanSolo over a folder, a design page
                  or the whole tree. On 2026-12-28 a run read the text of every past version so for 40 minutes to learn who
                  detonated a place, and found nothing: the answer stood on a page under another name. `./lore` finds by
                  other names and by meaning in a second. A search over named code (src/, a .py file) goes through: ./lore holds no code.
  journal-glob    `journalctl -u '<name with *>'`. It reads every unit name in the whole journal: 236 s of processor time on
                  Archmagi (2.9 GB of journal, 2026-12-31) against 0.05 s for a unit named whole. One such line stood in front
                  of a call to Nomad, the wait read "a command to Nomad hung", and a worker was sent to repair healthy games.
  link-delete     `rm -r`, `find ... -delete` (or -exec rm) or `rsync --delete` whose target, its parent links followed,
                  lies in a RimWorld game install that the typed path reached through a link. On 2027-01-01 a test ran
                  `rm -rf <copy>/Data/Biotech`, `<copy>/Data` being a link to the Steam install: 260 files of the user's game
                  were deleted. Installs: game_paths.A_GAME_DIR, game_instance.root()/<letter>/game, and any
                  steamapps/common/RimWorld. Removing the link itself passes; so does a path typed inside the install. A
                  path with a variable the text cannot resolve is not refused.

Only invocations are read: a mention (grep, echo, a path, a quoted note) passes. A command carrying a
`# trap-ok: <why>` comment passes whole. A crash or unreadable input lets the command through (fails open).

    python3 .claude/hooks/selftest_block_trap_commands.py
"""
import glob
import json
import os
import re
import shlex
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "..", "src", "RimMandrake", "Utils"))
import trap_lint  # noqa: E402

OK_MARK = "# trap-ok:"
ASSIGN = re.compile(r"^([A-Za-z_][A-Za-z0-9_]*)=")
ROUTE = {
    "pgrep-f-self": "add -A (pgrep -A -f <pat>, pkill -A -f <pat>), or wait on the PID you started",
    "taskkill-im": "kill one process: taskkill.exe /PID <pid> /F (a game: game_instance.py stop)",
    "wslenv-missing": "name each variable in WSLENV on the same command: WSLENV=$WSLENV:VAR VAR=value x.exe "
                      "(a path variable takes /p: VAR/p)",
    "tail-mnt": "poll the file's size and read its end (stat -c %s, tail -c), or watch a Linux-side path",
    "hansolo-full-clone": "clone without runs/: git clone --sparse <same arguments>, then git -C <dir> sparse-checkout "
                          "set .claude agents concepts console design field_guide harness recall (one run too: "
                          "sparse-checkout add runs/<name>)",
    "filter-reference-clone": "drop --filter and keep --reference: the clone already borrows every object from the "
                              "lender (git clone --reference <lender> --sparse <url> <dir>)",
    "pool-hand-clone": "clone into ~/rm/scratch/<seat>/<name> instead (a RimMandrake clone: python3 "
                       "src/RimMandrake/Utils/scratch_clone.py clone); only scratch_clone.py puts a clone in the pool",
    "find-disk-root": "name the folder the file can be in (find ~/rm /mnt/d/<folder> ...), or bound it: -xdev (stays "
                      "off /mnt drives; not for a /mnt start) or -maxdepth 3 or less",
    "store-grep": "name one project or date folder under the store, or search with one thread: grep -J1 -r ... "
                  "(rg -j1 ...)",
    "home-walk": "name the folders (find ~/rm ~/hansolo ...), or walk with one thread (command find ~ ..., or add -j1), "
                 "or add -maxdepth 3 or less",
    "history-search": "ask ./lore <question or name> (RimMandrake and HanSolo root): what is true now, his own words, other names, in "
                      "a second; ./lore --old searches the deleted design pages. For the history of code, name the file: "
                      "git log -S<text> -- src/ (or the file)",
    "journal-glob": "name the unit whole, or read a time span and filter it: journalctl --user --since <time> --no-pager | "
                    "grep <words> (the units: systemctl --user list-units --all '<glob>')",
    "link-delete": "the delete would remove files of a real game: remove the link itself (rm <link>, no slash at the "
                   "end), or build the test folder with a link to each part but the one it must lack, and delete nothing "
                   "below a link (readlink -f <path> shows where a path leads)",
}
# `git clone` options whose value is the next word, so that value is never read as the repo to clone.
CLONE_VALUE = {"--reference", "--reference-if-able", "-b", "--branch", "--depth", "-o", "--origin", "-c", "--config",
               "--filter", "-j", "--jobs", "-u", "--upload-pack", "--template", "--separate-git-dir",
               "--shallow-since", "--shallow-exclude", "--server-option"}
# ssh options whose value is the next word, so that value is never read as the host.
SSH_VALUE = set("-B -b -c -D -E -e -F -I -i -J -L -l -m -O -o -P -p -Q -R -S -W -w".split())
# A whole transcript store, or the whole home that holds them all; a folder under a store does not match.
STORE = re.compile(r"(?:~|\$HOME|\$\{HOME\}|/home/[^/]+)(?:/(?:\.claude(?:/projects)?|\.codex[^/]*(?:/sessions)?))?"
                   r"(?:/\*{0,2})?")
ONE_THREAD = re.compile(r"(?:^| )(?:-[Jj] ?1|--(?:jobs|threads)[= ]1)(?: |$)")
# Shell words that keep the command word the shell's own: after any other wrapper (timeout, xargs, command) the
# program on disk runs, and GNU grep has one thread.
SHELL_WORDS = {"if", "while", "until", "then", "do", "else", "elif", "!", "time", "{"}
ROOT_DEPTH_MAX = 3      # /mnt/<drive>/<folder>: a list of the drives' top folders, never a walk of a drive
# `/mnt`, a whole Windows drive (/mnt/d) or a glob over the drives (/mnt/*): the same walk without the `/`. -xdev does not
# bound it: it stays on the drive that is walked.
DRIVE_ROOT = re.compile(r"/+mnt(/+([a-z]|[^/]*[*?\[{][^/]*))?/*")
HOME = re.compile(r"/+home/*|(?:~|\$HOME|\$\{HOME\}|/+home/+[^/]+)/*")
SUBSTITUTION = re.compile(r"\$\(([^()]*)\)|`([^`]*)`")
NO_FULL_CHECKOUT = {"--sparse", "--no-checkout", "-n", "--bare", "--mirror"}
FILLS_TREE = {"checkout", "switch", "reset", "pull", "merge"}


def _crossing(value, inherited):
    names = set()
    for part in value.split(":"):
        name = part.split("/", 1)[0]
        if name == "$WSLENV":
            names.update(inherited)
        elif name:
            names.add(name)
    return names


WSL_SIDE = {"WSLENV", "WSL_INTEROP", "WSL_DISTRO_NAME", "PATH"}   # read by WSL's interop layer, not meant to cross


def wslenv_missing(command):
    """Variables set for a Windows .exe in this command that WSLENV does not carry across."""
    command = trap_lint.strip_heredocs(command)
    crossing = _crossing(os.environ.get("WSLENV", ""), set())
    exported = set()
    missing = []
    # Keep common WSLENV expansions together across shell segment boundaries.
    command = command.replace("${WSLENV:+$WSLENV:}", "$WSLENV:").replace("${WSLENV}", "$WSLENV")
    for seg in trap_lint.SEG_SPLIT.split(command):
        try:
            words = shlex.split(seg, comments=True)
        except ValueError:
            words = seg.split()
        if not words:
            continue
        exporting = words[0] == "export"
        rest = [] if exporting else trap_lint.head_words(words)
        prefix = words[1:] if exporting else words[:len(words) - len(rest)]
        effective = crossing
        set_here = set()
        for word in prefix:
            if not ASSIGN.match(word):
                continue
            name, value = word.split("=", 1)
            set_here.add(name)
            if name == "WSLENV":
                effective = _crossing(value, effective)
        if exporting:
            exported.update(set_here)
            crossing = effective
            continue
        if not rest:
            if "WSLENV" in os.environ or "WSLENV" in exported:
                crossing = effective
            continue
        head = os.path.basename(rest[0].strip("'\"").replace("\\", "/")).lower()
        if not head.endswith(".exe") or head in ("wsl.exe",):
            continue
        for n in sorted((set_here | exported) - effective - WSL_SIDE):
            if n not in missing:
                missing.append(n)
    return missing


def tail_on_mnt(command):
    for seg in trap_lint.SEG_SPLIT.split(trap_lint.strip_heredocs(command)):
        words = trap_lint.head_words(seg)
        if not words:
            continue
        head = os.path.basename(words[0]).lower()
        args = [w.strip("'\"") for w in words[1:]]
        on_mnt = any(a.startswith("/mnt/") for a in args)
        short = "".join(a[1:] for a in args if re.fullmatch(r"-[A-Za-z]+", a))
        follow = "f" in short or "F" in short or any(a.startswith("--follow") for a in args)
        if on_mnt and ((head == "tail" and follow) or head == "inotifywait"):
            return True
    return False


def git_words(words):
    """-> (the `git -C` folder or None, the words from the verb on) of one segment's words; (None, []) if not git."""
    if not words or os.path.basename(words[0]) != "git":
        return None, []
    rest, at = words[1:], None
    while rest and rest[0].startswith("-"):                     # git -C <dir> / -c <k=v> before the verb
        if rest[0] == "-C" and rest[1:]:
            at = rest[1]
        rest = rest[2:] if rest[0] in ("-C", "-c") else rest[1:]
    return at, rest


def clone_plain(args):
    """-> the plain words of `git clone <args>`: the source, then the new folder when named. Option values and shell
    redirections are not plain words."""
    out, args = [], iter(args)
    for word in args:
        if word in CLONE_VALUE or re.fullmatch(r"\d*(>>?|<)", word):
            next(args, None)
        elif not word.startswith("-") and ">" not in word and "<" not in word:
            out.append(word)
    return out


def segments(command):
    """The shell words of each command segment, from its command word on."""
    for seg in trap_lint.SEG_SPLIT.split(trap_lint.strip_heredocs(command)):
        try:
            yield trap_lint.head_words(shlex.split(seg, comments=True))
        except ValueError:
            continue


def hansolo_full_clone(command):
    """True when the command leaves a HanSolo clone with a full checkout: a plain clone, or a --no-checkout clone that a
    later checkout of the same command fills before any sparse-checkout (54 GB on the root disk on 2026-12-31)."""
    target, unfilled = None, False
    for words in segments(command):
        at, rest = git_words(words)
        if rest[:1] == ["clone"]:
            plain = clone_plain(rest[1:])
            if not plain or not re.search(r"(?i)(^|[/:])hansolo(\.git)?/?$", plain[0]):
                continue
            if not NO_FULL_CHECKOUT & set(rest):
                return True
            if {"--no-checkout", "-n"} & set(rest) and "--sparse" not in rest:
                target, unfilled = (plain[1] if plain[1:] else None), True
        elif unfilled and rest and (at is None or target is None or at == target):
            if rest[0] == "sparse-checkout":
                unfilled = False
            elif rest[0] in FILLS_TREE and not ("--" in rest and clone_plain(rest[rest.index("--") + 1:])):
                if rest[0] != "reset" or "--hard" in rest:
                    return True
    return False


def filter_reference_clone(command):
    """True when one `git clone` both borrows from a lender (--reference) and filters blobs (--filter): git then copies
    the borrowed objects into the clone at a later fetch."""
    for words in segments(command):
        _at, rest = git_words(words)
        if rest[:1] == ["clone"]:
            options = {word.split("=", 1)[0] for word in rest[1:]}
            if "--filter" in options and options & {"--reference", "--reference-if-able"}:
                return True
    return False


def folder(path, base):
    """-> `path` as an absolute folder seen from `base`, or None when the text alone cannot say (a variable in front, or
    a relative path with no known base)."""
    home = os.path.expanduser("~")
    path = re.sub(r"^(~|\$HOME|\$\{HOME\})(?=/|$)", lambda _m: home, path)
    if path.startswith("$") and ("/" in path or base is None):
        return None
    if not os.path.isabs(path):
        if base is None:
            return None
        path = os.path.join(base, path)
    return os.path.normpath(path)


def in_pool(path):
    """True when `path` is a direct child of a clone pool root: exactly what the pool's count counts."""
    import scratch_clone                                        # only a `git clone` pays for this import
    parent = os.path.dirname(path)
    for root in scratch_clone.pool_roots():
        if parent == str(root) or (os.path.isdir(parent) and os.path.isdir(root) and os.path.samefile(parent, root)):
            return True
    return False


def pool_hand_clone(command, cwd=None):
    if "clone" not in command:
        return False
    for words in segments(command):
        if words[:1] == ["cd"] and words[1:]:
            cwd = None if words[1].startswith("$") and not words[1].startswith("$HOME") else folder(words[1], cwd)
            continue
        at, rest = git_words(words)
        if rest[:1] != ["clone"]:
            continue
        plain = clone_plain(rest[1:])
        if not plain:
            continue
        name = plain[1] if plain[1:] else re.sub(r"\.git$", "", re.split(r"[/:]", plain[0].rstrip("/"))[-1])
        dest = folder(name, folder(at, cwd) if at else cwd)
        if dest and in_pool(dest):
            return True
    return False


def quoted_segments(command):
    """The words of each command segment, the whole text read as shell words first: a `;` or a `|` inside a quoted word
    (a remote command, a search pattern) does not split it. Text that does not parse gives no segment."""
    lex = shlex.shlex(trap_lint.strip_heredocs(command), posix=True, punctuation_chars=";|&()\n")
    lex.whitespace, lex.whitespace_split, lex.commenters = " \t\r", True, ""
    try:
        words = list(lex)
    except ValueError:
        return []
    out, seg = [], []
    for word in words + [";"]:
        if word.strip(";|&()\n"):
            seg.append(word)
            continue
        if seg:
            out.append(seg)
        seg = []
    return out


def ssh_commands(command):
    """The remote command of each `ssh host <command>` in the text."""
    out = []
    for seg in quoted_segments(command):
        args = trap_lint.head_words(seg)
        if not args or os.path.basename(args[0]) != "ssh":
            continue
        args = args[1:]
        while args and args[0].startswith("-"):
            args = args[2:] if args[0] in SSH_VALUE else args[1:]
        if args[1:]:
            out.append(" ".join(args[1:]))
    return out


def _bounded(words, xdev_bounds=True):
    if xdev_bounds and {"-xdev", "-mount"} & set(words):
        return True
    depth = words[words.index("-maxdepth") + 1:][:1] if "-maxdepth" in words else []
    return bool(depth) and depth[0].isdigit() and int(depth[0]) <= ROOT_DEPTH_MAX


def command_segments(command):
    """The words of each command of a shell text, those of a `$( )` or backticks inside a quoted word too. A `|` or a `;`
    inside a quoted word does not split. Text that does not parse as shell words is split at the plain separators."""
    out = quoted_segments(command)
    if not out:
        for seg in trap_lint.SEG_SPLIT.split(command):
            try:
                out.append(shlex.split(seg, comments=True))
            except ValueError:
                pass
        return out
    for pair in SUBSTITUTION.findall(trap_lint.strip_heredocs(command)):
        out += quoted_segments("".join(pair))
    return out


def walk_starts(words):
    """The folders that a `find` or `bfs` starts at."""
    starts = []
    for word in words[1:]:
        if word in ("-H", "-L", "-P") and not starts:
            continue
        if word.startswith(("-", "!")):
            break
        starts.append(word)
    return starts


def find_disk_root(command):
    if any(find_disk_root(remote) for remote in ssh_commands(command)):
        return True
    command = command.replace("\\\n", " ").replace("\\(", " ").replace("\\)", " ")
    for seg in command_segments(command):
        words = trap_lint.head_words(seg)
        if not words or os.path.basename(words[0]) not in ("find", "bfs"):
            continue
        starts = walk_starts(words)
        if any(s and not s.strip("/") for s in starts) and not _bounded(words):
            return True
        if any(DRIVE_ROOT.fullmatch(s) for s in starts) and not _bounded(words, xdev_bounds=False):
            return True
    return False


def home_walk(command, remote=False):
    """True for a many-threaded walk of a whole home: `bfs`, or `find` typed as the command word, which in the Claude shell
    is `bfs`. `remote`: the text runs under `ssh`, whose shell has no `find` function."""
    if any(home_walk(inner, True) for inner in ssh_commands(command)):
        return True
    command = command.replace("\\\n", " ").replace("\\(", " ").replace("\\)", " ")
    for seg in command_segments(command):
        i = 0
        while i < len(seg) and (ASSIGN.match(seg[i]) or seg[i] in SHELL_WORDS):
            i += 1
        shell_find = not remote and seg[i:i + 1] == ["find"]
        words = seg[i:] if shell_find else trap_lint.head_words(seg)
        if not shell_find and (not words or os.path.basename(words[0]) != "bfs"):
            continue
        if ONE_THREAD.search(" ".join(words)) or _bounded(words, xdev_bounds=False):
            continue
        if any(HOME.fullmatch(s) for s in walk_starts(words)):
            return True
    return False


def store_grep(command, remote=False):
    """True for a many-threaded recursive search of a whole transcript store. `remote`: the text runs under `ssh`, whose
    shell has no `grep` function."""
    if any(store_grep(inner, True) for inner in ssh_commands(command)):
        return True
    for seg in quoted_segments(command):
        i = 0
        while i < len(seg) and (ASSIGN.match(seg[i]) or seg[i] in SHELL_WORDS):
            i += 1
        shell_grep = not remote and seg[i:i + 1] == ["grep"]
        words = seg[i:] if shell_grep else trap_lint.head_words(seg)
        name = os.path.basename(words[0]) if words else ""
        if not shell_grep and name not in ("rg", "ugrep", "ug"):
            continue
        args = words[1:]
        short = "".join(a[1:] for a in args if re.fullmatch(r"-[A-Za-z][A-Za-z0-9]*", a))
        if name != "rg" and not ({"r", "R"} & set(short) or {"--recursive", "--dereference-recursive"} & set(args)):
            continue
        if ONE_THREAD.search(" ".join(args)):
            continue
        plain = [a for a in args if not a.startswith("-")]
        if not {"-e", "-f", "--files", "--regexp", "--file"} & set(args):
            plain = plain[1:]                                   # the first plain word is the pattern
        if any(STORE.fullmatch(a) for a in plain):
            return True
    return False


def lore_repo(path):
    """True when `path` lies in a clone of RimMandrake or of HanSolo. A folder that cannot be told counts as one: the hook runs
    in sessions of these repos."""
    while path and path != "/":
        if os.path.exists(os.path.join(path, ".git")):
            return any(os.path.exists(os.path.join(path, p)) for p in ("src/RimMandrake", "concepts"))
        path = os.path.dirname(path)
    return path is None or not path


CODE_PATH = re.compile(r"(?!.*\.md$)(?:(?:src|harness|runs|infrastructure|skills|\.claude)/.*|[^*?]+\.(?:py|sh|cs|csproj|xml|js|ps1|toml|ya?ml|html|css))")


def history_search(command, cwd=None):
    for words in segments(command):
        if words[:1] == ["cd"] and words[1:]:
            cwd = folder(words[1], cwd)
            continue
        at, rest = git_words(words)
        if rest[:1] not in (["log"], ["grep"]) or not lore_repo(folder(at, cwd) if at else cwd):
            continue
        args, _, paths = " ".join(rest).partition(" -- ")
        if rest[0] == "grep" and "rev-list" not in command:
            continue
        if rest[0] == "log" and not any(re.match(r"-[SG]", w) for w in args.split()):
            continue
        if not paths or not all(CODE_PATH.fullmatch(p) for p in paths.split()):
            return True
    return False


def journal_glob(command):
    if any(journal_glob(remote) for remote in ssh_commands(command)):
        return True
    for seg in quoted_segments(command):
        words = trap_lint.head_words(seg)
        if words and os.path.basename(words[0]) == "journalctl":
            for flag, value in zip(words[1:], words[2:] + [""]):
                m = re.match(r"(?:--(?:user-)?unit(?:=|$)|-[a-z]*u)(.*)", flag)
                if m and re.search(r"[*?\[]", m.group(1) or value):
                    return True
    return False


# Options of rsync whose value is the next word, so that value is never read as the destination.
RSYNC_VALUE = {"-e", "-f", "-B", "-T", "-M", "--rsh", "--filter", "--exclude", "--include", "--exclude-from",
               "--include-from", "--files-from", "--log-file", "--temp-dir", "--backup-dir", "--suffix", "--link-dest",
               "--compare-dest", "--copy-dest", "--partial-dir", "--timeout", "--chmod", "--chown", "--max-size",
               "--min-size", "--bwlimit", "--out-format", "--max-delete"}
VARIABLE = re.compile(r"\$(?:\{([A-Za-z_][A-Za-z0-9_]*)\}|([A-Za-z_][A-Za-z0-9_]*))")
BRACES = re.compile(r"\{([^{}]*,[^{}]*)\}")
STEAM_INSTALL = re.compile(r"/steamapps/common/RimWorld(?=/|$)", re.I)


def _substitute(word, known):
    """-> `word` with a leading ~ and each variable this text sets put in; any other variable stays as typed."""
    word = re.sub(r"^~(?=/|$)", lambda _m: known.get("HOME", "~"), word)
    return VARIABLE.sub(lambda m: known.get(m.group(1) or m.group(2), m.group(0)), word)


def _expand(word, known, cwd):
    """-> `word` as an absolute path (`..` kept: the kernel applies it after a link), or None when the text alone cannot
    say: a variable or substitution that nothing here sets, or a relative path with no known folder."""
    word = _substitute(word, known)
    if not word or "$" in word or "`" in word:
        return None
    if os.path.isabs(word):
        return word
    return os.path.join(cwd, word) if cwd else None


def _brace_words(word):
    """`a/{b,c}` -> a/b and a/c, as the shell does; `${NAME}` is not a brace list."""
    m = BRACES.search(word)
    if not m or word[:m.start()].endswith("$"):
        return [word]
    return [w for part in m.group(1).split(",") for w in _brace_words(word[:m.start()] + part + word[m.end():])]


def _plain_words(words):
    """The words of a command without its redirections and without a trailing comment."""
    out, skip = [], False
    for word in words:
        if word.startswith("#"):
            break
        if skip:
            skip = False
        elif re.fullmatch(r"\d*(>>?|<)", word):
            skip = True
        elif ">" not in word and "<" not in word:
            out.append(word)
    return out


def _rm_targets(args):
    cut = args.index("--") if "--" in args else len(args)
    options = [a for a in args[:cut] if a.startswith("-")]
    if not any(a == "--recursive" or re.fullmatch(r"-[A-Za-z]*[rR][A-Za-z]*", a) for a in options):
        return []
    return [(a, False) for a in args[:cut] if not a.startswith("-")] + [(a, False) for a in args[cut + 1:]]


def _find_targets(words):
    deletes = "-delete" in words or any(a in ("-exec", "-execdir") and os.path.basename(b) == "rm"
                                        for a, b in zip(words, words[1:]))
    if not deletes:
        return []
    follow = bool({"-H", "-L", "-follow"} & set(words))
    return [(s, follow) for s in walk_starts(words) or ["."]]


def _rsync_targets(args):
    plain, dry, deletes, args = [], False, False, iter(args)
    for word in args:
        if word in RSYNC_VALUE:
            next(args, None)
        elif word.startswith("--"):
            deletes = deletes or word.startswith("--del")
            dry = dry or word == "--dry-run"
        elif word.startswith("-") and len(word) > 1:
            dry = dry or "n" in word
        else:
            plain.append(word)
    if not deletes or dry or len(plain) < 2 or re.match(r"[^/]*:", plain[-1]):   # host:path is another machine's
        return []
    return [(plain[-1], True)]                                   # rsync follows a destination that is a link


def delete_targets(command, cwd=None, depth=0):
    """-> [(absolute typed path, follow its last part)] of every `rm -r`, `find -delete` and `rsync --delete` of the
    text. `cd` and plain variable assignments earlier in the text are followed; `ssh` is another machine and not read."""
    known = {"HOME": os.path.expanduser("~")}
    if cwd:
        known["PWD"] = cwd
    out = []
    for seg in command_segments(command.replace("\\\n", " ").replace("\\(", " ").replace("\\)", " ")):
        seg = _plain_words(seg)
        bare = seg[1:] if seg[:1] == ["export"] else seg
        if bare and all(ASSIGN.match(w) for w in bare):
            for word in bare:
                name, value = word.split("=", 1)
                value = _substitute(value, known)
                if "$" in value or "`" in value:
                    known.pop(name, None)
                else:
                    known[name] = value
            continue
        i = 0
        while i < len(seg) and (ASSIGN.match(seg[i]) or seg[i] in SHELL_WORDS):
            i += 1
        words = trap_lint.head_words(seg[i:])
        if not words:
            continue
        head = os.path.basename(words[0])
        if head in ("cd", "pushd"):
            args = [a for a in words[1:] if not a.startswith("-") or a == "-"]
            to = None if args[:1] == ["-"] else _expand(args[0] if args else "~", known, cwd)
            cwd = os.path.normpath(to) if to else None
            if cwd:
                known["PWD"] = cwd
            continue
        if head in ("bash", "sh", "zsh") and depth < 3:
            for flag, inner in zip(words[1:], words[2:]):
                if re.fullmatch(r"-[A-Za-z]*c", flag):
                    out += delete_targets(inner, cwd, depth + 1)
                    break
            continue
        targets = (_rm_targets(words[1:]) if head == "rm" else
                   _find_targets(words) if head == "find" else
                   _rsync_targets(words[1:]) if head == "rsync" else [])
        for word, follow in targets:
            for one in _brace_words(word):
                path = _expand(one, known, cwd)
                if path:
                    out.append((path, follow))
    return out


def _under(path, root):
    path, root = path.lower(), root.rstrip("/").lower()          # /mnt drives ignore case
    return path == root or path.startswith(root + "/")


def configured_installs():
    """[(folder as the repository names it, pattern of an install below it)] from game_paths and game_instance."""
    out = []
    try:
        import game_paths                                        # only a delete through a link pays for these imports
        out.append((game_paths.win_to_wsl(game_paths.A_GAME_DIR), ""))
    except Exception:  # noqa: BLE001 - the steamapps shape below still names every Steam install
        pass
    try:
        import game_instance
        out.append((game_instance.root(), r"/[a-z]/game"))
    except Exception:  # noqa: BLE001 - no data root on this machine: no named game here
        pass
    return out


def install_of(real, typed, installs):
    """-> the install folder that holds `real` when `typed` does not name that folder itself, else None."""
    forms = []                                                   # the names of the install that holds `real`
    for folder_, below in installs:
        target = os.path.realpath(folder_)
        m = re.match(re.escape(target.rstrip("/")) + below + r"(?=/|$)", real, re.I)
        if m:
            tail = m.group(0)[len(target.rstrip("/")):]
            forms += [target.rstrip("/") + tail, os.path.normpath(folder_).rstrip("/") + tail]
    if not forms:
        m = STEAM_INSTALL.search(real)
        if not m:
            return None
        forms = [real[:m.end()]]
    return None if any(_under(typed, f) for f in forms) else forms[0]


def link_delete(command, cwd=None):
    """-> 'typed is really real' for the first delete that reaches a game install through a link, else ''."""
    if not re.search(r"\b(rm|find|rsync)\b", command):
        return ""
    installs = None
    for path, follow in delete_targets(command, cwd):
        for one in (glob.glob(path) or [path]) if glob.has_magic(path) else [path]:
            if follow or one.endswith(("/", "/.")) or os.path.basename(one) in (".", ".."):
                real = os.path.realpath(one)
            else:                                                # the last part is removed itself, never followed
                real = os.path.join(os.path.realpath(os.path.dirname(one)), os.path.basename(one))
            typed = os.path.normpath(one)
            if real.lower() == typed.lower():
                continue                                         # no link on the way
            if installs is None:
                installs = configured_installs()
            if install_of(real, typed, installs):
                return "%s is really %s" % (typed, real)
    return ""


def problems(command, cwd=None):
    if not command or OK_MARK in command:
        return []
    out = list(dict.fromkeys(trap_lint.command_hits(command)))
    miss = wslenv_missing(command)
    if miss:
        out.append("wslenv-missing")
    if tail_on_mnt(command):
        out.append("tail-mnt")
    if hansolo_full_clone(command):
        out.append("hansolo-full-clone")
    if filter_reference_clone(command):
        out.append("filter-reference-clone")
    if pool_hand_clone(command, cwd):
        out.append("pool-hand-clone")
    if find_disk_root(command):
        out.append("find-disk-root")
    if store_grep(command):
        out.append("store-grep")
    if home_walk(command):
        out.append("home-walk")
    if history_search(command, cwd):
        out.append("history-search")
    if journal_glob(command):
        out.append("journal-glob")
    through = link_delete(command, cwd)
    if through:
        out.append("link-delete")
    detail = {"wslenv-missing": ", ".join(miss), "link-delete": through}
    return [(r, detail.get(r, "")) for r in out]


def main():
    try:
        data = json.load(sys.stdin)
    except (ValueError, OSError):
        return 0
    if (data.get("tool_name") or "") != "Bash":
        return 0
    bad = problems((data.get("tool_input") or {}).get("command") or "", data.get("cwd"))
    if not bad:
        return 0
    lines = ["Blocked: this command repeats a recorded trap (design/specs/2026-12-20-trap-checkers/boundary.md)."]
    for rule, detail in bad:
        lines.append("  %s%s: %s" % (rule, " (%s)" % detail if detail else "", ROUTE[rule]))
    lines.append("Meant on purpose? Add a `%s <why>` comment to the command." % OK_MARK)
    print("\n".join(lines), file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main())
