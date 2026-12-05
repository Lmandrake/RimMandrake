#!/usr/bin/env python3
"""Render the replay (replay_out.json) and the simulation (sim_out.json) as the tables of simulation.md, between the
markers `<!-- BEGIN GENERATED -->` and `<!-- END GENERATED -->`. Standard library only.

  python3 design/specs/2026-12-05-in-game-acceptance-grill/sim/render.py
"""
import json
import os
import re

HERE = os.path.dirname(os.path.abspath(__file__))
DOC = os.path.join(os.path.dirname(HERE), "simulation.md")
BEGIN, END = "<!-- BEGIN GENERATED -->", "<!-- END GENERATED -->"
KEYS = ("present", "exit_gate", "a_members", "b_kernel", "c_batch")


def names(k, n_tests):
    if k["n"] is None:
        return "COULD NOT LOOK (%s)" % k.get("could_not_look", "")[:80]
    if k["n"] == 0:
        return "0"
    if k["n"] >= n_tests:
        return "%d (all)" % k["n"]
    return "%d (%s)" % (k["n"], ", ".join(c.replace("sc_", "") for c in k["checks"]))


def reason(k):
    if not k["why"]:
        return ""
    w = next(iter(k["why"].values()))
    w = re.sub(r"src/RimMandrake/Ignition/", "", w)
    w = re.sub(r"\(no member or case section names \w+\)", "(no member names the check)", w)
    return w[:170].replace("|", "/") + ("..." if len(w) > 170 else "")


def replay_tables(rows):
    out = ["### Part 1, the replay: the present keying [MEASURED: the real rerun_relation on git history]", "",
           "Each row: one commit that touched `src/RimMandrake/Ignition`, related against its parent with the test table "
           "and exercises.json of that commit. Count of the stage-6 checks sent back (18 before aa666b93 removed "
           "sc_air_and_escape, 17 after), their names when not all, and the reason the relation states for the first "
           "one. Exit gate: the same through `build_match.compare`, where a row whose deployed mod hash did not change "
           "counts whatever the relation says.", "",
           "| commit | time (PST) | what changed | present: sent back | stated reason | exit gate |", "|---|---|---|---|---|---|"]
    for r in rows:
        out.append("| %s | %s | %s | %s | %s | %s |" % (r["sha"][:8], r["time"][5:16].replace("T", " "), r["what"] or "(only "
                   "outside the mod)", names(r["present"], r["n_tests"]), reason(r["present"]), r["exit_gate"]["n"]))
    tot = {k: sum(r[k]["n"] or 0 for r in rows) for k in KEYS}
    hit = {k: sum(1 for r in rows if r[k]["n"]) for k in KEYS}
    out += ["", "### Part 1, the same commits under three other keyings [MEASURED: real relation code; (b) is a record "
            "proxy]", "",
            "(a) each check declares the C# members that its scene names (`declaration_check.Evidence.wanted` at that "
            "commit), and nothing else of the C#. (b) present, but a check sent back by kernel C# alone goes back only "
            "when the same commit changed a kernel test that names a changed member (a proxy: no kernel test was run). "
            "(c) no check goes back before the last fix of a batch; a batch is the commits between two recorded live "
            "runs (scene_runs.jsonl), sent back once at its last commit, from its first parent.", "",
            "| commit | time (PST) | present | (a) members from scene | (b) kernel result changed | (c) batch end |",
            "|---|---|---|---|---|---|"]
    for r in rows:
        out.append("| %s | %s | %s | %s | %s | %s |" % (r["sha"][:8], r["time"][5:16].replace("T", " "), r["present"]["n"],
                   names(r["a_members"], r["n_tests"]), r["b_kernel"]["n"], r["c_batch"]["n"]))
    out.append("| **total sent back** | %d commits | **%d** on %d commits | **%d** on %d | **%d** on %d | **%d** on %d |" % (
        len(rows), tot["present"], hit["present"], tot["a_members"], hit["a_members"], tot["b_kernel"], hit["b_kernel"],
        tot["c_batch"], hit["c_batch"]))
    out.append("")
    out.append("Exit gate total: %d sent back on %d commits [MEASURED]." % (tot["exit_gate"], hit["exit_gate"]))
    return out


def sim_tables(d):
    b = d["base"]
    f = lambda s, k, scale=1, fmt="%.0f": "%s [%s to %s]" % (fmt % (s[k]["median"] / scale), fmt % (s[k]["p10"] / scale),  # noqa: E731
                                                              fmt % (s[k]["p90"] / scale))
    out = ["### Part 2, the policy simulator [SIMULATED: %d seeded trials each, seed %d; median [p10 to p90]]" % (
        d["trials"], d["seed"]), "",
        "End: every found fault fixed and every scenario decided once since the last fix that voided it. Rates: the "
        "table below this one.", "",
        "| policy | game minutes | wall minutes | weighted tokens (M) | scenario runs | agent runs | fix runs | faults "
        "escaped (mean) |", "|---|---|---|---|---|---|---|---|"]
    for p, s in b.items():
        out.append("| %s | %s | %s | %s | %s | %s | %s | %.2f |" % (
            p, f(s, "game_minutes"), f(s, "wall_minutes"), f(s, "tokens", 1e6, "%.1f"), f(s, "scenario_runs"),
            f(s, "agent_runs"), f(s, "fix_runs"), s["escaped"]["mean"]))
    out += ["", "Rates and their sources:", "", "| rate | value | source |", "|---|---|---|"]
    r = d["rates"]
    for k, src in d["sources"].items():
        if "." in k:
            a, w = k.split(".")
            v = json.dumps(r[a][w])
        else:
            v = json.dumps(r[k])
        out.append("| %s | %s | %s |" % (k, v, src.replace("|", "/")))
    out += ["", "Sweeps of the rates that no record gives, or gives thinly (medians; rank by game minutes, then by "
            "tokens) [SIMULATED, %d trials each]:" % d["trials"], "",
            "| rate | value | rank by game minutes | rank by tokens | present min / M tokens | batch | batch3 | "
            "kernel_first | batch escaped |", "|---|---|---|---|---|---|---|---|---|"]
    for s in d["sweeps"]:
        m = s["median"]
        cell = lambda p: "%.0f / %.1f" % (m[p]["game_minutes"], m[p]["tokens"] / 1e6)  # noqa: E731
        out.append("| %s | %s | %s | %s | %s | %s | %s | %s | %s |" % (
            s["param"], s["value"], " < ".join(s["rank_game_minutes"]), " < ".join(s["rank_tokens"]), cell("present"),
            cell("batch"), cell("batch3"), cell("kernel_first"), m["batch"]["escaped"]))
    return out


def main():
    rows = json.load(open(os.path.join(HERE, "replay_out.json")))
    d = json.load(open(os.path.join(HERE, "sim_out.json")))
    body = "\n".join(replay_tables(rows) + [""] + sim_tables(d))
    doc = open(DOC, encoding="utf-8").read()
    a, b = doc.index(BEGIN) + len(BEGIN), doc.index(END)
    with open(DOC, "w", encoding="utf-8") as fh:
        fh.write(doc[:a] + "\n" + body + "\n" + doc[b:])
    print("rendered %s (%d replay rows, %d sweeps)" % (DOC, len(rows), len(d["sweeps"])))


if __name__ == "__main__":
    main()
