#!/usr/bin/env python3
"""Committed snapshot of the bridge's declared tool schemas (LINT_CALLS_1).

    tool_schemas.json   {"_source": ..., "tools": {name: {"parameters": [...], "required": [...]}}}

The lint (lint_calls.py) checks every literal bridge call against it, offline.

REFRESH (only the bridge holder may run --live; --from-census is offline):
    python3 tool_schemas.py --from-census <file> [--supplement-csharp <dir>]
    python.exe tool_schemas.py --live [--supplement-csharp <dir>]
    python3 tool_schemas.py --supplement-only <dir>     offline: last snapshot with current companion schemas
`--list-tools` prints {"count": N, "tools": [{name, parameters:[{name,required}], inputSchema}]}.
Required = parameters flagged required, plus inputSchema.required.
--supplement-csharp replaces the companion's owned entries with declarations from the C# source.
The last live census supplies schemas for the other providers.
"""
import json
import os
import re
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
SNAPSHOT = os.path.join(HERE, "tool_schemas.json")
CLIENT = os.path.join(os.path.dirname(HERE), "rimbridge_client.py")
_SKIP_TYPES = ("IRimBridgeContext", "CancellationToken")


def build(census, source):
    tools = {}
    for t in census["tools"]:
        schema = t.get("inputSchema") or {}
        params = set((schema.get("properties") or {}).keys())
        req = set(schema.get("required") or [])
        plist = t.get("parameters")
        if isinstance(plist, list):
            for p in plist:
                params.add(p["name"])
                if p.get("required"):
                    req.add(p["name"])
        tools[t["name"]] = {"parameters": sorted(params), "required": sorted(req)}
    return {"_source": source, "tools": dict(sorted(tools.items()))}


def _skip_literal(src, i):
    """Index just past a string or character literal."""
    n = len(src)
    quote = src[i]
    if quote == '"' and i > 0 and src[i - 1] == "@":
        i += 1
        while i < n:
            if src[i] == '"':
                if src[i + 1:i + 2] == '"':
                    i += 2
                    continue
                return i + 1
            i += 1
        return n
    i += 1
    while i < n and src[i] != quote:
        i += 2 if src[i] == "\\" else 1
    return i + 1


def _balanced(src, i, open_c="(", close_c=")"):
    """Index just past the group opened at src[i]."""
    depth = 0
    n = len(src)
    while i < n:
        c = src[i]
        if c in ('"', "'"):
            i = _skip_literal(src, i)
            continue
        if c == open_c:
            depth += 1
        elif c == close_c:
            depth -= 1
            if depth == 0:
                return i + 1
        i += 1
    return n


def _split_top(text):
    parts, depth, cur, i, n = [], 0, [], 0, len(text)
    while i < n:
        c = text[i]
        if c in ('"', "'"):
            j = _skip_literal(text, i)
            cur.append(text[i:j])
            i = j
            continue
        if c in "([{<":
            depth += 1
        elif c in ")]}>":
            depth -= 1
        if c == "," and depth == 0:
            parts.append("".join(cur))
            cur = []
        else:
            cur.append(c)
        i += 1
    parts.append("".join(cur))
    return [p.strip() for p in parts if p.strip()]


_SIG = re.compile(r"\b(?:public|internal)\s+(?:static\s+)?(?:async\s+)?[\w<>\[\],.? ]+?\s+\w+\s*\(")


# Keep strings and characters intact while removing comments, including commented-out tool attributes.
_LEX = re.compile(r"""//[^\n]*|/\*.*?\*/|@"(?:""|[^"])*"|"(?:\\.|[^"\\])*"|'(?:\\.|[^'\\])*'""", re.S)
_DEFAULT = re.compile(r"\bDefaultValue\s*=")
COMPANION_NAMESPACES = ("jawa/", "deepfire/")


def parse_csharp(src):
    """[Tool("ns/name")] methods -> {name: {parameters, required}}."""
    src = _LEX.sub(lambda m: " " if m[0].startswith("/") else m[0], src)
    tools = {}
    for m in re.finditer(r'\[Tool\(\s*"([A-Za-z_]+/[A-Za-z0-9_]+)"', src):
        sig = _SIG.search(src, _balanced(src, src.index("(", m.start())))
        if not sig:
            continue
        end = _balanced(src, sig.end() - 1)
        plist = src[sig.end():end - 1]
        params, required = [], []
        for part in _split_top(plist):
            optional = False
            while part.startswith("["):
                attr_end = _balanced(part, 0, "[", "]")
                attr = part[:attr_end]
                if attr.startswith("[ToolParameter"):
                    optional |= bool(_DEFAULT.search(_LEX.sub(" ", attr)))
                part = part[attr_end:].strip()
            decl = part.split("=", 1)[0].strip()
            if not decl or any(t in decl for t in _SKIP_TYPES):
                continue
            name = decl.split()[-1]
            params.append(name)
            if "=" not in part and not optional:
                required.append(name)
        tools[m.group(1)] = {"parameters": sorted(params), "required": sorted(required), "source": "csharp"}
    return tools


def companion_entry(name, spec):
    return name.startswith(COMPANION_NAMESPACES) or spec.get("source") == "csharp"


def supplement_csharp(snap, directory):
    declared = {}
    for fn in sorted(os.listdir(directory)):
        if fn.endswith(".cs"):
            with open(os.path.join(directory, fn), encoding="utf-8") as f:
                declared.update(parse_csharp(f.read()))
    if not declared:
        raise ValueError("no companion [Tool] declarations found in %s" % directory)
    before = snap["tools"]
    other = {name: spec for name, spec in before.items() if not companion_entry(name, spec)}
    for name, spec in declared.items():
        if name in before and before[name].get("source") != "csharp" and name.startswith(COMPANION_NAMESPACES):
            # The live census has seen this tool. The snapshot header describes the source of its shape.
            spec.pop("source")
    snap["tools"] = dict(sorted((other | declared).items()))
    return sorted(declared.keys() - before.keys())


def save(snap):
    with open(SNAPSHOT, "w", encoding="utf-8", newline="\n") as f:
        json.dump(snap, f, indent=1)
        f.write("\n")


def load(path=None):
    with open(path or SNAPSHOT, encoding="utf-8") as f:
        return json.load(f)


def main(argv):
    import datetime
    today = datetime.date.today().isoformat()
    if len(argv) >= 3 and argv[1] == "--from-census":
        with open(argv[2], encoding="utf-8") as f:
            census = json.load(f)
        snap = build(census, "census file %s (a live --list-tools capture), snapshot written %s"
                     % (argv[2].replace("\\", "/"), today))
    elif len(argv) >= 2 and argv[1] == "--live":
        out = subprocess.run([sys.executable, CLIENT, "--list-tools"], capture_output=True, text=True, check=True).stdout
        snap = build(json.loads(out), "live bridge --list-tools, %s" % today)
    elif len(argv) >= 3 and argv[1] == "--supplement-only":
        # offline refresh: keep the last live census for other providers
        snap = load()
        argv = argv[:1] + ["--supplement-csharp", argv[2]]
    else:
        print(__doc__)
        return 2
    if "--supplement-csharp" in argv:
        d = argv[argv.index("--supplement-csharp") + 1]
        supplement_csharp(snap, d)
        snap["_source"] = snap["_source"].split("; +", 1)[0].split("; companion schemas", 1)[0]
        snap["_source"] += "; companion schemas from C# [Tool] declarations in " + d.replace("\\", "/")
    save(snap)
    print("wrote %s: %d tools (%s)" % (SNAPSHOT, len(snap["tools"]), snap["_source"]))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
