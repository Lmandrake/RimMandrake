#!/usr/bin/env python3
"""No line that the campaign's Narrator speaks says "you" or "I", and he has no stock name for the Jawas.

Why: the user's card of 2026-12-23, "Rewrite all without "you"": the Narrator tells everything in the third person
(design/Jawa/narrator_corpus/narrator_frame.md section 1). One "you" in a letter turns him from a voice that watches the
crew into a game that addresses the player. A god may say "you" in his own voice, so a god's quoted speech, the
council barks and the dilemma lines are taken out before the check.

Why the names: the user's words of 2026-12-23, "please vary what it calls the Jawa. strange little creatures was an example
of how he talks about them, not a locked in phrasae he uses every time." Three limits, all counted over the letters:
  - one name (NAME) stands in at most NAME_SHARE of the letters; the plain words (PLAIN: clan, crew, Jawa) have PLAIN_SHARE;
  - the size words (the little X, the small X, the short X, the strange X) together stand in at most SIZE_SHARE;
  - no name but a plain word stands twice in one letter.
The shares come from the count of that day over 371 letters. Before: "little ones" in 53, "little creatures" in 40,
"strange little creatures" in 27, "short ones" in 20, "small ones" in 17, a size word in 150, "clan" in 24. After: "strange
little creatures" in 6 (three lines, one of them held in four files), every other such name in 4 or fewer, a size word in
10, "clan" in 24.
A name with a noun that NAME does not list is not seen: add the noun when a line uses a new one. "The family" and "the
household" are Oomo's words for what he loves, so they are not counted. `--names` prints the count.

Each source must give at least the number of passages named in SOURCES, or the reader is blind and the test fails.
`--list` prints every passage that was read.
"""
import os
import re
import sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))
YOU = re.compile(r"\b(you|your|yours|yourself|yourselves)\b", re.I)
SELF = re.compile(r"\bI\b|\bI'm\b|\b[Mm]y\b")
QUOTE = re.compile(r'\*"(.+?)"\*', re.S)


def flat(s):
    return re.sub(r"\s+", " ", re.sub(r"(?m)^\s*>\s?", "", s)).strip()


def paragraphs(text):
    return [p for p in re.split(r"\n\s*\n", re.sub(r"<!--.*?-->", "", text, flags=re.S)) if p.strip()]


def triad(text):
    """Letters of one triad file, one passage for each bullet: all prose but voice bibles, notes, gods' own sections and gods' quoted speech."""
    out, god_section = [], False
    for p in paragraphs(text):
        first = p.strip().split("\n")[0]
        if first.startswith("## Extension"):
            break
        if first.startswith(("#", "**", "---")):
            god_section = bool(re.match(r"(### |\*\*)(Dilemma voice|Council barks)", first))
        if god_section or first.startswith(("**Voice bible", "_")):
            continue
        out += [flat(b) for b in re.split(r"(?m)^(?=- |\d+\. )", QUOTE.sub("[god]", p)) if re.search(r"(?m)^(?!#|---)\S", b)]
    return out


def judgement(text):
    part1, rest = text.split("# PART 2", 1)
    tissue = rest.split("## 2a.", 1)[1].split("## 2b.", 1)[0]
    exchange = rest.split("## 2c.", 1)[1]
    said = re.findall(r"> \*\*Narrator:\*\* (.+?)(?=\n> \*\*|\n\n|\Z)", exchange, re.S)
    return [flat(q) for q in QUOTE.findall(part1.split("# PART 1", 1)[1]) + QUOTE.findall(tissue) + said]


def quotes(text):
    return [flat(q) for q in QUOTE.findall(re.sub(r"(?m)^\s*>\s?", "", text))]


def frame(text):
    return quotes(text.split("### Worked lines", 1)[1].split("## 2.", 1)[0]
                  + text.split("## 3.", 1)[1].split("## 4.", 1)[0])


def chains(text):
    return [flat(q) for b in re.findall(r"\*\*CURIOSITY\.\*\* (.+?)(?=\n- \*\*)", text, re.S) for q in QUOTE.findall(b)]


def scenes(text):
    return [flat(s) for s in re.findall(r"\*\*Scene:\*\* (.+?)(?=\n- \*\*)", text, re.S)]


def landings(text):
    return [flat(p) for p in paragraphs(text.split("## 5.", 1)[1].split("## 6.", 1)[0]) if p.startswith("> **")]


def dungeon(text):
    """The drafted dungeon lines: `- <where>, Narrator: "..."` and the asides for each vault."""
    said = re.findall(r'(?m)^- (?:[^":\n]*, )?Narrator(?:, [^":\n]*)?: "([^"]+)"', text)
    asides = text.split("**Per-vault Narrator asides:**", 1)[1]
    return [flat(s) for s in said + re.findall(r'(?m)^- V\d: "([^"]+)"', asides)]


def droid(text):
    """The prescribed fallback lines of the droid letters."""
    return [flat(q) for q in re.findall(r'(?ms)^\d+\. \*"(.+?)"\*$', text)]


def readouts(text):
    return re.findall(r'(?m)^- \*\*[^*]+\*\* (?:dis)?pleased: "(.+)"$', text)


def csharp(text):
    """The scene and the Narrator's quote of each letter, as one passage; the last paragraph is the player's own thought."""
    out = []
    for block in re.findall(r"text =\s*((?:\"(?:[^\"\\]|\\.)*\"[\s+]*)+);", text):
        s = "".join(re.findall(r'"((?:[^"\\]|\\.)*)"', block))
        out.append("\\n\\n".join(s.split("\\n\\n")[:-1]))
    return out


def tags(*names):
    rx = re.compile(r"<(%s)>(.*?)</\1>" % "|".join(names), re.S)
    return lambda text: [m[1] for m in rx.findall(re.sub(r"<!--.*?-->", "", text, flags=re.S))]


def vaults(text):
    """Quest descriptions and letters; what a woken Rakata or a Helix says in quotation marks is taken out."""
    said = tags("text", "customLetterText", "expiryInfoPart")(text) + re.findall(r"<li>questDescription->(.*?)</li>", text, re.S)
    return [flat(re.sub(r'"[^"]+"', "[speech]", s)) for s in said]


CORPUS = "design/Jawa/narrator_corpus/"
SOURCES = [
    (CORPUS + "triad_body.md", triad, 30), (CORPUS + "triad_path.md", triad, 40), (CORPUS + "triad_fall.md", triad, 25),
    (CORPUS + "judgement_and_council.md", judgement, 40), (CORPUS + "narrator_frame.md", frame, 20),
    (CORPUS + "the_knowing.md", quotes, 3),
    ("design/Jawa/first_contact_chains.md", chains, 9), ("design/Jawa/divine_dilemma_events.md", scenes, 12),
    ("design/Jawa/worldbuilding/sacred_sites_pass_1.md", landings, 6),
    ("design/RimMandrake/nine_voices_v1_lines.md", readouts, 18),
    ("design/Jawa/worldbuilding/dungeons_arc_spec.md", dungeon, 17),
    ("design/RimMandrake/droid_oracle_voice_design.md", droid, 9),
    ("src/RimUtinni/Rites/Source/FirstContactCorpus.cs", csharp, 9),
    ("src/RimUtinni/StructureInjectionsRUT/Defs/VaultDungeons/QuestScriptDefs/RUT_VaultThaw.xml", vaults, 25),
    ("src/RimUtinni/ShipMemory/Languages/English/Keyed/RUT_ShipMemory.xml", tags(r"RUT_ShipMemory_\w+"), 3),
    ("src/RimUtinni/UtinniPatches/Patches/BiomeArrivalLetters_TheSump.xml", tags("letterLabel", "letterText"), 2),
    ("src/RimUtinni/UtinniPatches/Defs/ScenarioDefs/Scenario_Utinni.xml", tags("text"), 1),
]


def faults(passages):
    out = []
    for p in passages:
        q = re.sub(r"\\[nrt]", " ", p)
        m = YOU.search(q) or SELF.search(q)
        if m:
            out.append((m.group(0), p))
    return out


SIZE = r"(?:strange|little|small|smallest|short|tiny|odd)"
NAME = re.compile(
    r"\b(?:the|these|those|this|their|its|his|a|an|of|some|any|no|new)\s+"
    r"((?:(?:surprisingly|hairy|hooded|robed|young|new|patched|beloved|whole|%s),?\s+)*"
    r"(?:creatures?|people|folk|aliens|scavengers?|salvagers|hagglers|menders|diggers|thieves|tenants|visitors|guests|lodgers|"
    r"passengers|newcomers|occupants|arrivals|defenders|jawas?|clan|crew|colony|camp)|%s\s+(?:ones|things|hands|family))\b"
    % (SIZE, SIZE), re.I)
PLAIN = {"clan", "crew", "colony", "camp", "jawa", "jawas"}
NAME_SHARE, PLAIN_SHARE, SIZE_SHARE = 0.02, 0.08, 0.04


def names(passage):
    """What he calls the Jawas in one letter: each name in lower case, without the article."""
    q = re.sub(r"\\[nrt]", " ", passage)
    found = [re.sub(r"\s+", " ", m.group(1).lower()) for m in NAME.finditer(q)]
    return [re.sub(r"^(whole|new) (?=(clan|crew|colony|camp)$)", "", n) for n in found]


def name_count(passages):
    """{name: the number of letters it stands in}, and the number of letters with a size word in the name."""
    count, size = {}, 0
    for p in passages:
        got = set(names(p))
        size += any(re.search(r"\b%s\b" % SIZE, n) for n in got)
        for n in got:
            count[n] = count.get(n, 0) + 1
    return count, size


def name_faults(passages):
    count, size = name_count(passages)
    total, out = len(passages), []
    for n, k in sorted(count.items(), key=lambda x: -x[1]):
        cap = PLAIN_SHARE if n in PLAIN else NAME_SHARE
        if k > cap * total:
            out.append("%r stands in %d of %d letters; the most is %d. Name them by what the line is about, or say 'they'"
                       % (n, k, total, int(cap * total)))
    if size > SIZE_SHARE * total:
        out.append("a little / small / short / strange name stands in %d of %d letters; the most is %d"
                   % (size, total, int(SIZE_SHARE * total)))
    for p in passages:
        got = names(p)
        out += ["%r stands twice in one letter: %s" % (n, p[:160]) for n in sorted(set(got)) if n not in PLAIN and got.count(n) > 1]
    return out


def fixtures():
    """The reader goes red on a Narrator "you" and stays green on a god's; the name check sees a stock name."""
    bad = '### First\n> The dark watched you.\n\n**Curse-lift**\n> It knows\n> your name.\n'
    good = ('**Voice bible.** You may write.\n\n> *"I bill you,"* says the god, and they pay.\n\n'
            '### Council barks\n> *"No."* — you\n\n> "I will feed you"\n\n### Silences\n> They slept.\n')
    cs = 'text =\n "You sat.\\n\\n" +\n "\\"It saw them.\\"\\n\\n" +\n "What I throw away.";'
    xml = '<letterText>The hull cracked.\\n\\nYou hear the sump.</letterText>'
    cs_nl = 'text = "Line one.\\nYour crew froze.\\n\\n" + "What I think.";'
    vault = '<li>questDescription->The ice broke.\\n\\nMy crew wakes.</li>'
    eof_j = '# PART 1\n# PART 2\n## 2a.\n## 2b.\n## 2c.\n> **Narrator:** You wait.\n'
    out = []
    if len(faults(triad(bad))) != 2:
        out.append("fixture: a Narrator 'you' was not caught: %r" % triad(bad))
    if faults(triad(good)) or "They slept." not in " ".join(triad(good)):
        out.append("fixture: a god's own 'you' went red, or the letter after it was lost: %r" % triad(good))
    if [f[1] for f in faults(csharp(cs))] != ['You sat.\\n\\n\\"It saw them.\\"']:
        out.append("fixture: C# letter read wrong: %r" % csharp(cs))
    if [f[0] for f in faults(tags("letterText")(xml))] != ["You"]:
        out.append("fixture: XML \\n\\nYou was not caught: %r" % tags("letterText")(xml))
    if [f[0] for f in faults(csharp(cs_nl))] != ["Your"]:
        out.append("fixture: C# \\nYour was not caught: %r" % csharp(cs_nl))
    if [f[0] for f in faults(vaults(vault))] != ["My"]:
        out.append("fixture: vault \\n\\nMy was not caught: %r" % vaults(vault))
    if [f[0] for f in faults(judgement(eof_j))] != ["You"]:
        out.append("fixture: EOF Narrator line in judgement was not caught: %r" % judgement(eof_j))
    plain = ["Dust settles."] * 97
    if name_faults(plain + ["The little ones slept.", "These scavengers slept.", "The clan slept, and the clan woke."]):
        out.append("fixture: three names in a hundred letters went red: %r" % name_faults(
            plain + ["The little ones slept.", "These scavengers slept.", "The clan slept, and the clan woke."]))
    stock = [f for f in name_faults(plain + ["The strange little\ncreatures slept."] * 3) if "'strange little creatures' stands in 3" in f]
    spread = name_faults(plain[:95] + ["The %s ones slept." % w for w in ("little", "small", "short", "tiny", "odd")])
    twice = name_faults(plain + ["The menders slept, and the menders woke."])
    if not stock or len(spread) != 1 or len(twice) != 1:
        out.append("fixture: a stock name, a string of size names, or a name twice in one letter was not caught: %r %r %r"
                   % (stock, spread, twice))
    split = triad("### Boons\n- **S.** The menders slept.\n- **M.** The menders woke.\n")
    if len(split) != 2:
        out.append("fixture: two bullets of a triad file were read as one letter: %r" % split)
    return out


def main(argv):
    bad, total, letters = fixtures(), 0, []
    for rel, read, least in SOURCES:
        try:
            with open(os.path.join(ROOT, rel), encoding="utf-8-sig") as fh:
                got = [p for p in read(fh.read()) if p]
        except (OSError, IndexError, ValueError) as e:
            bad.append("%s: could not read its Narrator lines (%s: %s)" % (rel, type(e).__name__, e))
            continue
        total += len(got)
        letters += got
        if "--list" in argv:
            print("\n".join("%s: %s" % (rel, p) for p in got))
        if len(got) < least:
            bad.append("%s: only %d Narrator passages seen, expected at least %d; the reader is blind" % (rel, len(got), least))
        bad += ["%s: the Narrator says %r: %s" % (rel, w, p[:160]) for w, p in faults(got)]
    bad += name_faults(letters)
    if "--names" in argv:
        count, size = name_count(letters)
        print("\n".join("%4d  %s" % (k, n) for n, k in sorted(count.items(), key=lambda x: (-x[1], x[0]))))
        print("%4d  letters with a little / small / short / strange name, of %d" % (size, total))
    for b in bad:
        print("FAIL " + b)
    print("narrator voice: %d passages in %d sources, %d failures -> %s" % (total, len(SOURCES), len(bad), "FAILED" if bad else "OK"))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
