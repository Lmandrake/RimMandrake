#!/usr/bin/env python3
"""llm_transport_lint.py - mod C# reaches an LLM only through the Claude Code CLI, never over HTTP.

Rule: design/RimMandrake/standing_rulings.md §In-game LLM access is the Claude Code CLI, never a hosted API key ("Never
make HTTP calls to an OpenAI-compatible endpoint; ship no base URL, model string, API key field, or local Ollama
fallback"). Page: design/specs/2026-12-14-rule-repairs/boundary.md. Runs at ./publish on a change to any C# under src/.

    python3 src/RimMandrake/Utils/llm_transport_lint.py [--root DIR]

Reads every .cs file under src/. A code line (comments skipped) that names an HTTP client, a network namespace, a
hosted or local LLM endpoint, or an API-key field is a FAIL line. A line that carries `llm-transport: ok <why>` is
a reviewed exception. Exit 0 none; 1 one or more (each named with file:line); 3 could not look.
"""
import argparse
import os
import re
import sys

TOP = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", ".."))
BAD = re.compile(
    r"\bHttpClient\b|\bHttpWebRequest\b|\bUnityWebRequest\b|\bWebClient\b|\bSystem\.Net\b"
    r"|api\.anthropic\.com|api\.openai\.com|/v1/(?:messages|chat|completions)\b|:11434\b|\bollama\b"
    r"|x-api-key|\b(?:ANTHROPIC|OPENAI)_API_KEY\b|\bapi_?key\b|\bbase_?url\b",
    re.IGNORECASE)
OK = "llm-transport: ok"
# Every match of BAD contains one of these (lower case); a file with none of them cannot match.
KEYS = ("httpclient", "httpwebrequest", "unitywebrequest", "webclient", "system.net", "api.anthropic.com",
        "api.openai.com", "/v1/", ":11434", "ollama", "x-api-key", "_api_key", "apikey", "api_key", "baseurl", "base_url")


def code_lines(text):
    """-> [(line number, code text)] with // and /* */ comments removed (string and char literals are kept whole).

    Each line is read left to right, so the first of `//`, `/*` or a quote decides what follows: a `/*` inside a line
    comment or a string opens no block, and a `//` inside a string (a URL) starts no comment. A verbatim string
    (@"...") ends at its first single quote; a string never runs past its line.
    """
    out, block = [], False
    for n, line in enumerate(text.splitlines(), 1):
        kept, i, end = [], 0, len(line)
        while i < end:
            if block:
                j = line.find("*/", i)
                if j < 0:
                    break
                block, i = False, j + 2
                kept.append(" ")
                continue
            c = line[i]
            if c in "\"'":
                verbatim = c == '"' and line[i - 1:i] == "@"
                j = i + 1
                while j < end:
                    if verbatim and line[j] == '"':
                        if line[j + 1:j + 2] != '"':
                            break
                        j += 2
                    elif not verbatim and line[j] == "\\":
                        j += 2
                    elif line[j] == c and not verbatim:
                        break
                    else:
                        j += 1
                kept.append(line[i:j + 1])
                i = j + 1
            elif line.startswith("//", i):
                break
            elif line.startswith("/*", i):
                block, i = True, i + 2
            else:
                kept.append(c)
                i += 1
        out.append((n, "".join(kept)))
    return out


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default=TOP)
    a = ap.parse_args(argv)
    src = os.path.join(a.root, "src")
    if not os.path.isdir(src):
        print("COULD NOT LOOK: %s is not a folder" % src)
        return 3
    bad, files = [], 0
    for dirpath, dirs, names in os.walk(src):
        dirs[:] = [d for d in dirs if d not in ("obj", "bin", ".git")]
        for name in names:
            if not name.endswith(".cs"):
                continue
            path = os.path.join(dirpath, name)
            files += 1
            try:
                with open(path, encoding="utf-8", errors="replace") as fh:
                    text = fh.read()
            except OSError as e:
                print("COULD NOT LOOK: %s (%s)" % (path, e.strerror or e))
                return 3
            low = text.lower()
            if not any(k in low for k in KEYS):    # most files: plain substring scans, no regex, no line split
                continue
            raw = text.splitlines()
            for n, code in code_lines(text):
                m = BAD.search(code)
                if m and OK not in raw[n - 1]:
                    bad.append("%s:%d names `%s`" % (os.path.relpath(path, a.root), n, m.group(0)))
    for b in bad:
        print("FAIL: %s: mod code reaches an LLM only through `claude -p` (no HTTP client, endpoint, key or base URL); "
              "a reviewed non-LLM use carries `%s <why>` on the line" % (b, OK))
    print("FAIL llm_transport_lint: %d line(s) in %d .cs files" % (len(bad), files) if bad
          else "PASS llm_transport_lint: %d .cs files, no HTTP or LLM endpoint in code" % files)
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
