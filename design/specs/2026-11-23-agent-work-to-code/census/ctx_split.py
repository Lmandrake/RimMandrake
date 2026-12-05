#!/usr/bin/env python3
"""ctx_split.py: split the mean context of a window's turns by block, from ctx_turns.py rows. No model, no tokens.
Item RIMMANDRAKE_FIND_CONDUCTOR_CONTEXT_GREW_EIGHTY_ONE_K.

    python3 census/ctx_split.py BASE.jsonl AFTER.jsonl [--json OUT]

The identity. A segment (a session, or the part after a compaction) of n turns has the context ctx_1 .. ctx_n (input +
cache write + cache read, exact from usage). ctx_t = S + sum of D_j for j <= t, where S = ctx_1 is the start of the
segment and D_j = ctx_j - ctx_(j-1). So sum(ctx) = n*S + sum over j of D_j * (n - j + 1): a block that enters at turn j
stands in every later turn of its segment. Each D_j is shared among the block kinds that entered between the two turns
(ctx_turns.py `enter`), in proportion to their characters; a negative D_j is a context edit (the harness cleared old
tool results or thinking). S is shared among the system prompt, the tool list (the session's api-request shape) and the
blocks before the first turn, in proportion to their characters. Tokens are exact per turn; only the split of one
interval among the kinds that entered together uses characters.
"""
import argparse
import collections
import json
import sys


def load(path):
    rows, heads = [], {}
    for line in open(path):
        r = json.loads(line)
        if "session" in r:
            heads[r["session"]] = r
        elif "u" in r:
            rows.append(r)
    return rows, heads


def ctx(r):
    u = r["u"]
    return u["input_tokens"] + u["cache_creation_input_tokens"] + u["cache_read_input_tokens"]


def group(kind):
    """-> the block a kind belongs to, for the table."""
    kind = kind.split("|", 1)[0]
    if kind.startswith("tool:"):
        return kind if kind in ("tool:Bash", "tool:Read", "tool:Agent", "tool:Skill", "tool:ToolSearch", "tool:TaskOutput",
                                "tool:Monitor", "tool:Grep", "tool:Edit", "tool:Write", "tool:mcp") else "tool:other"
    if kind.startswith("assistant:"):
        return kind
    if kind.startswith("wake_") or kind == "task_notification":
        return kind
    if kind.startswith("hook:") or kind.startswith("att:"):
        return kind if kind in ("hook:SessionStart", "hook:UserPromptSubmit", "att:instructions", "att:skill_listing",
                                "att:deferred_tools_delta", "att:agent_listing_delta", "att:nested_memory",
                                "att:mcp_instructions_delta") else "attachment:other"
    return kind


def split(rows, heads):
    seg = collections.defaultdict(list)
    for r in rows:
        seg[(r["sess"], r["seg"])].append(r)
    start = collections.Counter()      # sum over turns of the segment start, by block
    grow = collections.Counter()       # sum over turns of what entered later, by block
    rate = collections.Counter()       # tokens that entered, by block (each counted once)
    detail = collections.Counter()     # grow, by the program and verb of a Bash call and the file of a Read
    nseg, carried = 0, 0
    for (sess, sg), rs in seg.items():
        rs.sort(key=lambda r: (r["idx"], r["ts"]))
        n = len(rs)
        nseg += 1
        S = ctx(rs[0])
        parts = collections.Counter()
        if rs[0]["idx"] != 0:
            carried += 1
            parts["segment begun before the window"] = 1
        else:
            h = heads.get(sess) or {}
            sh = h.get("shape") or {}
            if sg == 0 and sh:
                parts["start:system_prompt"] += sh.get("system", 0)
                parts["start:tool_list"] += sh.get("tools", 0)
            for k, c in rs[0]["enter"].items():
                parts["start:" + group(k)] += c
        tot = sum(parts.values()) or 1
        for k, c in parts.items():
            start[k] += S * n * c / tot
        for j in range(1, n):
            d = ctx(rs[j]) - ctx(rs[j - 1])
            stay = n - j
            if d < 0:
                grow["context_edit (removed)"] += d * stay
                continue
            # the turn before's output (text, tool calls and thinking: clear_thinking keeps all, and the transcript holds
            # no thinking text) is exact in tokens: it takes its share first; the rest goes by characters
            a = min(d, rs[j - 1]["u"]["output_tokens"])
            grow["assistant output (text, tool calls, thinking)"] += a * stay
            rate["assistant output (text, tool calls, thinking)"] += a
            d -= a
            e = collections.Counter()
            for k, c in rs[j]["enter"].items():
                if not k.startswith("assistant:"):
                    e[group(k)] += c
            et = sum(e.values())
            if not et:
                grow["unattributed"] += d * stay
                rate["unattributed"] += d
                continue
            for k, c in e.items():
                grow[k] += d * stay * c / et
                rate[k] += d * c / et
            for k, c in rs[j]["enter"].items():
                if "|" in k:
                    detail[k] += d * stay * c / et
    N = len(rows)
    return {"turns": N, "segments": nseg, "carried_in": carried, "mean_turns_per_segment": N / max(nseg, 1),
            "mean_ctx": sum(ctx(r) for r in rows) / N,
            "start": {k: v / N for k, v in start.items()}, "grow": {k: v / N for k, v in grow.items()},
            "entered_a_turn": {k: v / N for k, v in rate.items()}, "detail": {k: v / N for k, v in detail.items()},
            "mean_stay": sum(v for k, v in grow.items() if k != "context_edit (removed)") / max(sum(rate.values()), 1)}


def by_kind(detail):
    """{"tool:Bash|<kind>|<what>": tokens} -> {"Bash: <kind>": tokens}."""
    out = collections.Counter()
    for k, v in detail.items():
        parts = k.split("|")
        out["%s: %s" % (parts[0][5:], parts[1] if len(parts) > 2 else "?")] += v
    return out


def model_mix(rows):
    by = collections.defaultdict(list)
    for r in rows:
        if r.get("cost") is not None:
            by[r["model"]].append(r)
    return {m: {"turns": len(v), "mean_cost": sum(r["cost"] for r in v) / len(v), "mean_ctx": sum(ctx(r) for r in v) / len(v),
                "mean_out": sum(r["u"]["output_tokens"] for r in v) / len(v)} for m, v in by.items()}


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("base")
    ap.add_argument("after")
    ap.add_argument("--json")
    ap.add_argument("--model", help="split only the turns of this model (the mean turn at fixed model)")
    a = ap.parse_args(argv)
    res = {}
    for name, p in (("base", a.base), ("after", a.after)):
        rows, heads = load(p)
        if a.model:
            rows = [r for r in rows if r["model"] == a.model]
        if not rows:
            print("COULD NOT LOOK: no turns in %s" % p)
            return 2
        res[name] = split(rows, heads)
        res[name]["models"] = model_mix(rows)
    b, f = res["base"], res["after"]
    print("turns %d -> %d; segments %d -> %d (begun before the window: %d, %d); turns per segment %.1f -> %.1f"
          % (b["turns"], f["turns"], b["segments"], f["segments"], b["carried_in"], f["carried_in"],
             b["mean_turns_per_segment"], f["mean_turns_per_segment"]))
    dm = f["mean_ctx"] - b["mean_ctx"]
    print("mean context a turn %.1fk -> %.1fk (%+.1fk)" % (b["mean_ctx"] / 1e3, f["mean_ctx"] / 1e3, dm / 1e3))
    for part in ("start", "grow"):
        sb, sf = sum(b[part].values()), sum(f[part].values())
        print("\n%s of segment: %.1fk -> %.1fk (%+.1fk, %.0f%% of the growth)"
              % ("START" if part == "start" else "ENTERED LATER", sb / 1e3, sf / 1e3, (sf - sb) / 1e3, 100 * (sf - sb) / dm))
        keys = sorted(set(b[part]) | set(f[part]), key=lambda k: -abs(f[part].get(k, 0) - b[part].get(k, 0)))
        for k in keys:
            x, y = b[part].get(k, 0), f[part].get(k, 0)
            if abs(x) < 300 and abs(y) < 300:
                continue
            print("  %-36s %7.1fk -> %7.1fk  %+7.1fk  %5.1f%%" % (k, x / 1e3, y / 1e3, (y - x) / 1e3, 100 * (y - x) / dm))
    print("\nentered a turn (tokens): %.1fk -> %.1fk; turns a token stays: %.1f -> %.1f"
          % (sum(b["entered_a_turn"].values()) / 1e3, sum(f["entered_a_turn"].values()) / 1e3, b["mean_stay"], f["mean_stay"]))
    for k in sorted(f["entered_a_turn"], key=lambda k: -f["entered_a_turn"][k])[:6]:
        print("  %-36s %5.2fk -> %5.2fk" % (k, b["entered_a_turn"].get(k, 0) / 1e3, f["entered_a_turn"][k] / 1e3))
    print("\nBash and Read results by kind (context_ledger.py's kinds), standing tokens a turn:")
    kb, kf = by_kind(b["detail"]), by_kind(f["detail"])
    for k in sorted(set(kb) | set(kf), key=lambda k: -abs(kf.get(k, 0) - kb.get(k, 0))):
        x, y = kb.get(k, 0), kf.get(k, 0)
        print("  %-48s %6.1fk -> %6.1fk  %+6.1fk  %5.1f%%" % (k, x / 1e3, y / 1e3, (y - x) / 1e3, 100 * (y - x) / dm))
    print("\nBash programs and Read files whose standing tokens a turn changed most:")
    keys = sorted(set(b["detail"]) | set(f["detail"]), key=lambda k: -abs(f["detail"].get(k, 0) - b["detail"].get(k, 0)))
    for k in keys[:25]:
        x, y = b["detail"].get(k, 0), f["detail"].get(k, 0)
        print("  %-62s %6.1fk -> %6.1fk  %+6.1fk" % (k[:62], x / 1e3, y / 1e3, (y - x) / 1e3))
    print("\nmodel mix (mean weighted a turn, mean context):")
    for m in sorted(set(b["models"]) | set(f["models"])):
        x, y = b["models"].get(m), f["models"].get(m)
        fmt = lambda z: ("%5d turns %5.1fk weighted ctx %5.0fk out %4.0f" % (z["turns"], z["mean_cost"] / 1e3, z["mean_ctx"] / 1e3,
                                                                            z["mean_out"])) if z else "-"
        print("  %-20s %s  ->  %s" % (m, fmt(x), fmt(y)))
    tb = sum(z["turns"] for z in b["models"].values())
    tf = sum(z["turns"] for z in f["models"].values())
    cb = sum(z["turns"] * z["mean_cost"] for z in b["models"].values()) / tb
    cf = sum(z["turns"] * z["mean_cost"] for z in f["models"].values()) / tf
    mix = sum(z["turns"] / tf * b["models"][m]["mean_cost"] for m, z in f["models"].items() if m in b["models"]) - cb
    print("mean weighted a turn %.1fk -> %.1fk (%+.1fk): the model mix at the old cost of each model %+.1fk; the rest "
          "(the cost of each model's turn, mostly its context) %+.1fk" % (cb / 1e3, cf / 1e3, (cf - cb) / 1e3, mix / 1e3,
                                                                          (cf - cb - mix) / 1e3))
    if a.json:
        json.dump(res, open(a.json, "w"), indent=1)
    return 0


if __name__ == "__main__":
    sys.exit(main())
