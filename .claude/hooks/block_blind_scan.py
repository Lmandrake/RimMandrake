#!/usr/bin/env python3
"""PreToolUse/Bash hook — refuse a byte scan of an artifact whose encoding it
cannot read. Option E of SCANNED_ARTIFACTS_CANNOT_LIE_1.

WHY
===
Seven instruments were caught returning confident wrong NUMBERS in one session
(2026-08-21). The register is `infrastructure/state/BUILDABLE.md`, "INSTRUMENTS
THAT RETURN A CONFIDENT WRONG ANSWER". Three of them were a byte scanner pointed
at a structured file:

  * `grep` on a `.rws` for biome defNames returned **2**, where the answer was
    3 / 233 / 31. World biomes are indices into a compressed grid; they are not
    present as text at all.
  * `strings -a -el` on the companion DLL found **16** of 115 tool names.
    Attribute strings live in .NET metadata blobs, not as UTF-16 literals.
  * a count off the def dump read **0** for a type holding 612 defs.

None of those printed an error. That is the whole problem: **a scanner that does
not understand the encoding returns a plausibly-shaped number and no warning**,
and the number then decides something expensive.

This hook is the only part of the fix that acts BEFORE the wrong number exists.

WHAT IS BLOCKED
===============
A blind scanner (`grep`, `rg`, `strings`, `wc`, `awk`, `sed`, ...) whose command
line names a path that `measure/artifacts.py` classifies as a structured
artifact — the def dump, a `.rws`, a `.dll`, a world CSV, `Player.log`.

WHAT IS NOT BLOCKED
===================
  * anything not naming one of those artifacts — the overwhelming majority
  * `measure/cli.py`, `savemap.py`, `harvest_log.py` and the other real
    instruments, including when their own arguments name the artifact
  * a scan run with MEASURE_ALLOW_SCAN=1 in the environment
  * `ls`, `stat`, `cp`, `du`, `head` and anything else that is not a scanner
  * a scanner reading from a pipe with no artifact path on the line

⚠️ **It fails OPEN.** Any parse problem, missing import or unreadable stdin
allows the command through. A hook that wedges the session is worse than the
failure it prevents — and this one gates a very common tool.

🔑 **Why a refusal here is safe, when the analysis warned that enforcement
without a cheap alternative is just an obstacle:** the alternative shipped
first. `measure/cli.py count <Type>` answers in one line, which is *less* effort
than composing a grep. E was deliberately built after C. If the instrument ever
stops being cheaper than the scan, remove this hook rather than keeping both.
"""
import json
import os
import re
import shlex
import sys

def _measure_scripts():
    """Find the measuring-large-artifacts skill, which lives OUTSIDE this repo.

    It is a generic skill that this project happens to use, so it is versioned
    on its own. Three places are tried, most explicit first; returns None if it
    is not installed, and every caller here degrades rather than failing.
    """
    import os
    cands = []
    env = os.environ.get("MEASURE_SKILL_HOME")
    if env:
        cands.append(os.path.join(env, "scripts"))
    cands.append(os.path.expanduser(
        "~/.claude/skills/measuring-large-artifacts/scripts"))
    d = os.path.abspath(__file__)
    while d != os.path.dirname(d):
        d = os.path.dirname(d)
        if os.path.isdir(os.path.join(d, ".git")):
            cands.append(os.path.join(os.path.dirname(d),
                                      "measuring-large-artifacts", "scripts"))
            break
    for c in cands:
        if os.path.isdir(os.path.join(c, "measure")):
            return c
    return None


#: Set by load_artifacts(), and only for a command that names a tool below.
artifacts = None

#: Every tool offence() can act on: `artifacts.BLIND_SCANNERS | artifacts.READERS`,
#: spelled out here because that import is what must not run for other commands.
#: It reads a skill folder on the D: mount, 116 ms against 23 ms without it, and
#: this hook sets the wall time of the Bash hook phase. Missing a name here would
#: silently stop the guard for that tool, so the selftest pins it to the skill.
SCAN_TOOLS = frozenset((
    "grep", "egrep", "fgrep", "zgrep", "bzgrep", "xzgrep",
    "rg", "ag", "ack", "strings", "wc", "awk", "sed",
    "cat", "zcat", "bzcat", "xzcat", "head", "tail", "type",
))


def load_artifacts():
    """Import the skill's classifier; None, never an exception, if it cannot."""
    global artifacts
    if artifacts is None:
        try:
            scripts = _measure_scripts()
            if scripts:
                sys.path.insert(0, scripts)
            from measure import artifacts as loaded
            artifacts = loaded
        except Exception:                           # fail open, always
            artifacts = None
    return artifacts


#: Real instruments. If one of these appears anywhere on the command line the
#: whole segment is allowed — they are ALLOWED to name the artifact, that is
#: their job, and several of them shell out to a scanner internally.
INSTRUMENTS = (
    "measure", "cli.py", "savemap.py", "harvest_log.py",
    "validate_save_artifact.py", "refresh.py", "worldview.py",
    "def_inventory.py", "animal_live_diff.py", "rimbridge_client.py",
)

#: Flags that consume the next token, so a pattern is never mistaken for a path.
TAKES_ARG = {"-e", "--regexp", "--expression", "-f", "--file", "-m", "--max-count",
             "--include", "--exclude", "--exclude-dir", "-A", "-B", "-C",
             "--after-context", "--before-context", "--context", "-d",
             "--devices", "--binary-files", "-t", "--type", "-g", "--glob"}

#: Flags that supply the search pattern/script themselves, so the first
#: positional argument is a target file, not a pattern to skip.
PATTERN_FLAGS = {"-e", "--regexp", "--expression", "-f", "--file"}
PATTERN_EQ_PREFIXES = ("--regexp=", "--expression=", "--file=")

#: Placed in the command list wherever a command ends in anything but a pipe (`;`, `&&`, `||`, `&`, a newline): what one
#: command read is not the input of the next. offence() clears its reader list there.
BARRIER = "\x00"

REDIR = re.compile(r"^(<<-?|<|>>|>|\d*>&?\d*)")

HEREDOC = re.compile(r"""<<(-?)\s*(?:'([^']*)'|"([^"]*)"|\\?([^\s;&|<>()'"]+))""")


def _commands(cmd, start=0, closing=None):
    """Read commands up to the matching closer, or to the end at top level.

    A separator inside quotes is text: splitting on it first left pieces shlex
    refuses, so `grep "a|b" save.rws` was skipped unseen. A comment runs nothing,
    and neither its apostrophes nor a heredoc body's may open a quote over the
    commands after them, so both are stepped over; each body line is still read
    as a command, because `bash <<EOF` runs them. Substitutions have their own
    quotes and leave a placeholder in the outer word. An unclosed group returns
    no commands. At top level an open quote still falls back to the plain split.
    """
    out, buf, heredocs = [], [], []
    quote = None
    i, n = start, len(cmd)

    def flush():
        seg = "".join(buf)
        del buf[:]
        if seg.strip():
            out.append(seg)

    while i < n:
        c = cmd[i]
        if not quote and c == closing:
            flush()
            return out, i + 1

        if quote != "'" and (c == "`" or cmd.startswith("$(", i)):
            inner_start = i + (2 if c == "$" else 1)
            inner, i = _commands(cmd, inner_start, "`" if c == "`" else ")")
            if i is None:
                return [], None
            out.extend(inner)
            buf.append("_")
            continue

        if quote:
            if c == "\\" and quote == '"':
                buf.append(cmd[i:i + 2])
                i += 2
                continue
            if c == quote:
                quote = None
            buf.append(c)
            i += 1
        elif c == "\\":
            if cmd[i + 1:i + 2] != "\n":        # a continuation joins its lines
                buf.append(cmd[i:i + 2])
            i += 2
        elif c in "'\"":
            quote = c
            buf.append(c)
            i += 1
        elif c == "#" and (not buf or buf[-1][-1:].isspace()):
            end = cmd.find("\n", i)
            i = n if end < 0 else end
        elif cmd.startswith("<<<", i):
            buf.append("<<<")
            i += 3
        elif cmd.startswith("<<", i) and HEREDOC.match(cmd, i):
            m = HEREDOC.match(cmd, i)
            heredocs.append((m.group(1), m.group(2) or m.group(3) or m.group(4) or ""))
            buf.append(m.group(0))
            i = m.end()
        elif c == "(" and not any(part.strip() for part in buf):
            inner, i = _commands(cmd, i + 1, ")")
            if i is None:
                return [], None
            out.extend(inner)
        elif cmd.startswith((">&", "<&", "&>"), i):
            buf.append(cmd[i:i + 2])
            i += 2
        elif cmd.startswith("|&", i):             # a pipe: the next command reads this one's output
            flush()
            i += 2
        elif cmd.startswith(("||", "&&"), i):
            flush()
            out.append(BARRIER)
            i += 2
        elif c in "|;&\n":
            flush()
            if c != "|":
                out.append(BARRIER)
            i += 1
            while c == "\n" and heredocs and i < n:
                end = cmd.find("\n", i)
                line = cmd[i:] if end < 0 else cmd[i:end]
                i = n if end < 0 else end + 1
                dash, word = heredocs[0]
                if (line.lstrip("\t") if dash else line) == word:
                    heredocs.pop(0)
                else:
                    body, _ = _commands(line)
                    out.extend(body)
                    out.append(BARRIER)
        else:
            buf.append(c)
            i += 1
    if closing:
        return [], None
    if quote:
        return [s for s in re.split(r"\|\||&&|\||;|\n", cmd) if s.strip()], n
    flush()
    return out, n


def segments(cmd):
    """Split a compound command into the individual commands it runs.

    Also unwraps shell command strings such as `bash -c "..."` and
    `bash -lc "..."`.
    """
    parts, _ = _commands(cmd)
    out = []
    for seg in parts:
        out.append(seg)
        if seg == BARRIER:
            continue
        try:
            tok = shlex.split(seg)
        except ValueError:
            continue
        for i, t in enumerate(tok[:-2]):
            if os.path.basename(t) in ("bash", "sh", "zsh") and tok[i + 1] in ("-c", "-lc"):
                out.extend(segments(tok[i + 2]))
    return out


#: Artifacts classified HERE, beside the skill's registry (which lives outside this repo). Each is an
#: `artifacts.Artifact` built once the skill has loaded. ModsConfig.xml: the rule that it is parsed with ET and never
#: grepped (standing_rulings.md §Facts you cannot guess; census rows sr4-37 and builder-147) had no check.
LOCAL_ARTIFACTS = (
    dict(kind="ModsConfig.xml mod list", patterns=("*ModsConfig*.xml",),
         encoding="the file holds two lists: <activeMods> (the next load, not the running game) and <knownExpansions>, "
                  "which repeats the DLC ids, so a grep hit or an <li> count mixes the two",
         instrument="parse it with xml.etree.ElementTree and read <activeMods> only (or `modcheck`/`modlist_swap.py`, "
                    "which do); ask the running game, not this file, what is loaded",
         literal_scan_ok=True, ours=False, notes="",
         incident="a bare <li> count read 580 against a true 575 (skills/rimworld-deploy/SKILL.md, the knownExpansions "
                  "overcount)"),
)
_local = None


def local_classify(path):
    """The LOCAL_ARTIFACTS entry `path` is, or None (matched like the skill's classify: forward slashes, any case)."""
    global _local
    if _local is None:
        try:
            _local = [artifacts.Artifact(**spec) for spec in LOCAL_ARTIFACTS]
        except Exception:                           # fail open, always
            _local = []
    p = (path or "").replace("\\", "/").lower()
    import fnmatch
    for art in _local:
        if any(fnmatch.fnmatch(p, pat.lower()) or fnmatch.fnmatch(os.path.basename(p), pat.lower())
               for pat in art.patterns):
            return art
    return None


def _tool_and_args(tok):
    """Strip env assignments and wrappers; return (tool, remaining args)."""
    i = 0
    while i < len(tok) and "=" in tok[i] and not tok[i].startswith("-"):
        i += 1
    while i < len(tok) and tok[i] in ("sudo", "time", "nice", "command", "xargs",
                                      "env"):
        i += 1
    if i >= len(tok):
        return None, []
    return os.path.basename(tok[i]), tok[i + 1:]


def _paths_in(args, tool, cwd):
    """Every token in `args` that names a classified artifact.

    Two rules keep this from firing on search patterns, which is what made an
    earlier cut refuse `grep -c "world/tiles.csv" notes.txt`:
      * for grep-family tools the FIRST non-flag token is the pattern, skipped
      * a token must actually look like a path
    """
    hits = []
    skip_pattern = tool in artifacts.PATTERN_FIRST
    j = 0
    while j < len(args):
        t = args[j]
        if t in TAKES_ARG:
            if t in PATTERN_FLAGS:
                skip_pattern = False
            j += 2
            continue
        if t.startswith(PATTERN_EQ_PREFIXES) or (t.startswith(("-e", "-f")) and len(t) > 2):
            skip_pattern = False
            j += 1
            continue
        # A pattern such as `<li>` (quotes gone after shlex) is not an input redirect: while the pattern is still owed,
        # a `<`-led token longer than `<` is the pattern. Before this, the next token, the file, was skipped as the
        # pattern, so `grep -c '<li>' x.rws` passed (found 2026-12-14 planting the ModsConfig.xml case).
        is_pattern = skip_pattern and t.startswith("<") and not t.startswith("<<") and len(t) > 1
        if t.startswith("-") or (REDIR.match(t) and not is_pattern):
            j += 1
            continue
        if skip_pattern:
            skip_pattern = False        # that was the pattern
            j += 1
            continue
        cand = t
        if cwd and not os.path.isabs(cand):
            # ⚠️ NOT gated on os.path.exists(joined): classify() is pure
            # pattern matching (fnmatch), so existence buys nothing and
            # actively defeats resolution whenever the artifact's layout has
            # moved since a fixture/pattern was written, or the mount is
            # slow/absent - the exact case that let a relative-path scan
            # through (BLIND_SCAN_RELATIVE_PATHS_1).
            cand = os.path.join(cwd, cand)
        if artifacts.looks_like_path(cand) or artifacts.looks_like_path(t):
            art = artifacts.classify(cand) or artifacts.classify(t) or local_classify(cand) or local_classify(t)
            if art is not None:
                hits.append((art, cand))
        elif local_classify(t) is not None:         # a bare `ModsConfig.xml`: its name alone says what it is
            hits.append((local_classify(t), cand))
        j += 1
    return hits


def names_scan_tool(cmd):
    """Does any segment run a tool offence() could act on? Reads no skill file.

    Walks the same segments and tokens as offence(), so it cannot say no to a
    command offence() would have refused.
    """
    for segment in segments(cmd):
        if segment == BARRIER:
            continue
        try:
            tok = shlex.split(segment)
        except ValueError:
            continue
        if _tool_and_args(tok)[0] in SCAN_TOOLS:
            return True
    return False


def offence(cmd, cwd=None):
    """(artifact, tool, path) if this command blind-scans a structured file."""
    if not names_scan_tool(cmd) or load_artifacts() is None:
        return None

    reader_hits = []          # artifacts opened by cat/head/... earlier in a pipe
    for segment in segments(cmd):
        if segment == BARRIER:
            reader_hits = []      # `tail Player.log; grep x README.md`: two commands, no shared data
            continue
        try:
            tok = shlex.split(segment)
        except ValueError:
            continue
        if not tok:
            continue

        # An instrument is recognised by its own token, not by appearing
        # anywhere in the line — a trailing `# per rimbench` comment used to
        # wave a scan straight through.
        if any(os.path.basename(t).split("=")[0] in INSTRUMENTS
               or t in INSTRUMENTS for t in tok):
            continue

        tool, args = _tool_and_args(tok)
        if tool is None:
            continue

        if tool in artifacts.READERS:
            reader_hits.extend(_paths_in(args, tool, cwd))
            continue

        if tool not in artifacts.BLIND_SCANNERS:
            continue

        hits = _paths_in(args, tool, cwd)
        if hits:
            return hits[0][0], tool, hits[0][1]
        if reader_hits:
            # `cat save.rws | grep -c biome` — the path and the scanner are on
            # different segments, and neither alone looks wrong.
            art, path = reader_hits[0]
            return art, tool, path
    return None
def main():
    try:
        payload = json.load(sys.stdin)
    except Exception:
        return 0
    if payload.get("tool_name") != "Bash":
        return 0
    cmd = (payload.get("tool_input") or {}).get("command") or ""
    if not cmd:
        return 0
    if os.environ.get("MEASURE_ALLOW_SCAN") or "MEASURE_ALLOW_SCAN=1" in cmd:
        return 0

    try:
        hit = offence(cmd, payload.get("cwd"))
    except RecursionError:                          # shell nesting beyond the parser's limit
        return 0
    if hit:
        art, tool, path = hit
        print(json.dumps({
            "hookSpecificOutput": {
                "hookEventName": "PreToolUse",
                "permissionDecision": "deny",
                "permissionDecisionReason": (
                    artifacts.refusal_text(art, tool, path)
                    + "\n\n⚠️  NOTHING IN THAT COMMAND RAN — a PreToolUse "
                      "hook fires before the shell, so a compound command "
                      "is refused whole."
                ),
            }
        }))
        return 0
    return 0


if __name__ == "__main__":
    sys.exit(main())
