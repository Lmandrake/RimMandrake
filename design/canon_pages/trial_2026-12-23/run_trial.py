#!/usr/bin/env python3
"""The canon page trial: twenty questions to fresh Opus sessions, from the page alone or from the files alone.

    run_trial.py answer <room>     3 sessions with only the page and 3 with only search over the files -> answers.json
    run_trial.py judge <room>      2 blind judges grade every answer -> grades.json
    run_trial.py report            the table, from answers.json and grades.json

<room> holds files/ (git archive of the repo without .claude, design/canon_pages and canon_page.py with its test) and
page/ (only CLAUDE.md). Raw streams stay in <room>/raw. Both groups get the same prompt but for one sentence.
"""
import argparse
import concurrent.futures
import json
import os
import random
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
sys.path.insert(0, os.path.join(REPO, "src", "RimMandrake", "rimflow"))
import judge_beside  # noqa: E402
import role_launch  # noqa: E402

ROUTED = os.path.join(REPO, "src", "RimMandrake", "Utils", "claude_routed.sh")
SESSIONS = 3
GRADES = ("RIGHT", "OUTDATED", "WRONG", "UNKNOWN")
ASK = """Answer the twenty questions below about the player's Jawa clan in this game project. Give what is true now, \
on 2026-12-23. The project changes: an older statement may have been replaced by a later one. %s

Answer each question in at most 40 words, with only the fact. Do not name a file, a page, a line or any other source \
in an answer. If you cannot find an answer, write "unknown". Your last message must be one JSON object and nothing \
else: each question's id, and your answer as a string.

%s"""
FROM = {"files": "The project's files are in the current folder: search them and read what you need.",
        "page": "Use only the page at the end of this message.\n"}
JUDGE = """Grade answers to twenty questions about a game's fiction. Each question comes with the correct answer (KEY), \
sometimes with an OLDER answer that is no longer true, and with six answers from six people in random order.

RIGHT: it gives what the key says on each thing the question asks, and contradicts the key nowhere. A side detail of \
the key that the question did not ask for may be missing. OUTDATED: it gives the older answer, or a mix that states the \
older answer as true. WRONG: it is false in another way, or leaves out a thing the question asks. UNKNOWN: it says it \
does not know.

Reply with one JSON object and nothing else: {"<question id>": {"1": "<grade>", ... "6": "<grade>"}, ...}.

%s"""


def load(name):
    with open(os.path.join(HERE, name), encoding="utf-8") as f:
        return json.load(f)


def save(name, data):
    with open(os.path.join(HERE, name), "w", encoding="utf-8") as f:
        json.dump(data, f, indent=1, ensure_ascii=False)
        f.write("\n")


def run(label, prompt, cwd, tools, raw):
    """One fresh headless Opus session -> {reply, tokens, turns, seconds, model, tools used}."""
    env = dict(judge_beside.clean_env(), CLAUDE_CODE_DISABLE_AUTO_MEMORY="1", CLAUDE_CODE_DISABLE_GIT_INSTRUCTIONS="1")
    argv = [ROUTED, "-p", "--model", role_launch.launch_model("opus"), "--tools", tools, "--setting-sources", "project",
            "--strict-mcp-config", "--mcp-config", '{"mcpServers":{}}', "--disable-slash-commands",
            "--output-format", "stream-json", "--verbose"]
    done = subprocess.run(argv, input=prompt, cwd=cwd, env=env, capture_output=True, text=True)
    with open(os.path.join(raw, label + ".jsonl"), "w", encoding="utf-8") as f:
        f.write(done.stdout)
    events = [json.loads(line) for line in done.stdout.splitlines() if line.startswith("{")]
    result = next((e for e in events if e.get("type") == "result"), None)
    if done.returncode or not result or result.get("is_error"):
        raise SystemExit("%s: no result (rc %d): %s %s" % (label, done.returncode, result, done.stderr))
    text = result["result"]
    calls = [c for e in events if e.get("type") == "assistant" for c in e["message"]["content"] if c.get("type") == "tool_use"]
    return {"reply": json.loads(text[text.index("{"):text.rindex("}") + 1]), "weighted_v2": role_launch.run_tokens(result),
            "turns": result["num_turns"], "seconds": round(result["duration_ms"] / 1000), "models": sorted(result["modelUsage"]),
            "tool_calls": len(calls)}


def answer(room):
    raw = os.path.join(room, "raw")
    os.makedirs(raw, exist_ok=True)
    asked = "\n".join("%s: %s" % (q["id"], q["ask"]) for q in load("questions.json")["questions"])
    with open(os.path.join(HERE, "..", "jawa_clan.md"), encoding="utf-8") as f:
        page = f.read()
    prompts = {"files": ASK % (FROM["files"], asked), "page": ASK % (FROM["page"], asked + "\n\nTHE PAGE:\n\n" + page)}
    jobs = [(g, n) for g in prompts for n in range(1, SESSIONS + 1)]
    with concurrent.futures.ThreadPoolExecutor(len(jobs)) as pool:
        out = pool.map(lambda j: run("%s_%d" % j, prompts[j[0]], os.path.join(room, j[0]),
                                     "Read,Grep,Glob" if j[0] == "files" else "", raw), jobs)
        save("answers.json", {"%s_%d" % j: r for j, r in zip(jobs, out)})


def judge(room):
    answers, questions = load("answers.json"), load("questions.json")["questions"]
    empty, raw = os.path.join(room, "judge"), os.path.join(room, "raw")
    os.makedirs(empty, exist_ok=True)
    os.makedirs(raw, exist_ok=True)

    def one(n):
        rng, order, parts = random.Random(n), {}, []
        for q in questions:
            order[q["id"]] = rng.sample(sorted(answers), len(answers))
            parts.append("## %s\nQUESTION: %s\nKEY: %s\n%s%s" % (
                q["id"], q["ask"], q["answer"], "OLDER: %s\n" % q["outdated"] if q["outdated"] else "",
                "\n".join("%d. %s" % (i, answers[s]["reply"].get(q["id"], "unknown"))
                          for i, s in enumerate(order[q["id"]], 1))))
        got = run("judge_%d" % n, JUDGE % "\n\n".join(parts), empty, "", raw)
        grades = {s: {} for s in sorted(answers)}
        for q in questions:
            for i, s in enumerate(order[q["id"]], 1):
                grade = got["reply"][q["id"]][str(i)]
                if grade not in GRADES:
                    raise SystemExit("judge %d gave no grade for %s: %r" % (n, q["id"], grade))
                grades[s][q["id"]] = grade
        return {"grades": grades, "weighted_v2": got["weighted_v2"], "models": got["models"]}

    with concurrent.futures.ThreadPoolExecutor(2) as pool:
        save("grades.json", dict(zip(("judge_1", "judge_2"), pool.map(one, (1, 2)))))


def report():
    answers, judges = load("answers.json"), load("grades.json")
    for j, row in judges.items():
        print("\n%s\nsession   %s  weighted_v2  turns  seconds" % (j, "  ".join(GRADES)))
        for s, grades in row["grades"].items():
            counts = [list(grades.values()).count(g) for g in GRADES]
            print("%-9s %s  %11d  %5d  %7d" % (s, "  ".join("%*d" % (len(g), c) for g, c in zip(GRADES, counts)),
                                              answers[s]["weighted_v2"], answers[s]["turns"], answers[s]["seconds"]))
        for g in FROM:
            mine = [v for s, v in row["grades"].items() if s.startswith(g)]
            print("%s mean: %s; weighted_v2 mean %d" % (
                g, ", ".join("%s %.2f" % (k, sum(list(v.values()).count(k) for v in mine) / len(mine)) for k in GRADES),
                sum(a["weighted_v2"] for s, a in answers.items() if s.startswith(g)) / len(mine)))
    one, two = (judges[j]["grades"] for j in ("judge_1", "judge_2"))
    print("\nnot RIGHT for a judge, or judged differently:")
    for s in one:
        for q in one[s]:
            if (one[s][q], two[s][q]) != ("RIGHT", "RIGHT"):
                print("%-8s %-24s %-9s %-9s %s" % (s, q, one[s][q], two[s][q], answers[s]["reply"].get(q)))


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("verb", choices=("answer", "judge", "report"))
    ap.add_argument("room", nargs="?", help="needed for answer and judge")
    args = ap.parse_args()
    if args.verb == "report":
        report()
    elif not args.room:
        ap.error("%s needs the room" % args.verb)
    else:
        {"answer": answer, "judge": judge}[args.verb](args.room)
