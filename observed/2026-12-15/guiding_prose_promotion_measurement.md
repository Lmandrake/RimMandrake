# Guiding-prose promotion entry gate, 2026-12-15

Item: `RIMMANDRAKE_PROPOSE_PROSE_CHECK_TO_USER_TOOLS_BELOW_TWELVE`.

## Outcome

The entry gate fails. The independent Codex review calls **21 of 25 model flags false alarms (84%)**, 4 real faults,
and none uncertain. It calls 42 of the 45 sampled unflagged sentences good and 3 missed faults (6.7% of that sample).
These are separate populations: neither 21/580 nor the unflagged result is the false-alarm rate.

The writer confirms five especially direct exemptions: F04 introduces Steve3 as a game in its own section; F07 says
that the fresh reader commits, so its git role is explicit; F12 publishes the repaired code batch; F15 uses ordinary
English “notes” without introducing a second process name; F16 uses git “Origin” in a clone/build context. Even if every
other flag were real, those five give **5/25 = 20%**, still above 12%. The promotion decision does not depend on adopting
every judgement about the scope of a broad pointer. The raw review's 84% is attributed to that independent reader;
the writer does not present the fraction as a universal error rate or a production rerun.

No eligible proposal or cross-repository move was made. The existing W51 report's exclusion note receives this dated
measurement. The item remains open: no measured rate below 12%, no eligible report entry and no user answer are recorded.
A production-reader improvement would need calibration and another real-commit measurement. Changing the reader brief
without a calibration run would leave the model reader uncalibrated; the job instruction forbids the needed Claude run.

## Procedure and sample

The procedure is `design/specs/2026-11-23-guiding-prose-check/measurement.md`: real changed prose, every model flag read,
and 45 randomly sampled unflagged sentences read. The threshold is strictly below 12% false alarms among model flags.
Program flags are a separate population. The eight good planted calibration cases are not a production false-alarm sample.

`guiding_prose_promotion_sample.json` beside this file preserves the input. The sample selects the newest 17 distinct
single-commit publish records with `reader.status=read` whose files and sentence counts reconstruct from their landed
commit and parent. Selection precedes judgement. Source: `/mnt/d/ClaudeWork/rimmandrake/dispatcher/guiding_prose/runs.jsonl`;
the JSON preserves the source hash, source line numbers, complete selected records and the excluded record. The hash
covers the first 936 records (646,612 bytes); later appends do not invalidate that captured prefix.

The commits span 2026-12-13 through 2026-12-15 UTC. The sample holds 580 new sentences, 25 model flags and 14 program
flags. The denominator for the promotion decision is 25 model flags. A random sample without replacement takes 45 of
517 unflagged sentences, using Python `random.Random(20261215).sample`. The JSON preserves each case's whole section,
opening lines and glossary from its landed commit. Two glossary revisions occur in the sample. One empty landed commit
(`5f9be94fe745727595b4ae3f7db29bbf4b2e7aab`) was excluded because its log described one changed sentence but its parent
diff reconstructed no changed file. The next older reconstructible record replaced it.

## Reader and standard

`src/RimMandrake/Utils/guiding_prose_reader.md` is the classification standard. A real fault meets all three criteria:
a project term or objectless verb; no definition in the sentence, section or glossary; and two readings that cause
different acts or prevent action. Ordinary English, developer vocabulary and explicit pointers are exempt. Reviewers
use the preserved section and glossary rather than adding presumed project knowledge.

A separate Codex call received the sample and that standard, with no writer verdict or promotion decision. Its raw
answer is `guiding_prose_promotion_review.json`. The call used `gpt_consult.py --lockdown`, with no tools. The writer
checked complete case coverage, each returned verdict, the arithmetic and the five direct exemptions before landing. This is a review of saved production model
outputs, not a simulation or rerun of the production reader. No Claude run was started.

## Limitations

The 17 commits form a recent convenience sample, dominated by live-testing documentation; the sample does not establish
a cross-repository error rate. Several flags share a section and are not statistically independent. The false-alarm
fraction is a descriptive sample fraction, not a confidence guarantee. The program's 14 flags were not classified.
The 45 unflagged sentences check for missed terms; those sentences do not enter the false-alarm denominator.

The log stores calibration status but not the exact model version or prompt bytes. Commit-pinned text and glossaries
reconstruct the inputs; the actual model requests were not recorded here. The live control store currently names
`guiding-prose-reader: model opus, effort high`; `guiding_prose.reader_status()` reads `CALIBRATED`. The last planted
calibration record is from 2026-11-23. The production brief has not changed since 2026-11-23.

The original W48 review file is not in the mounted conductor folder. The W50 and W51 reports and the ticket's ledger
notes preserve W48's 53/60 finding, but this run does not claim to have read that original file. The new sample is
independent of that historical number. Gemini's `agy` command is unavailable in this environment. No Opus review ran:
the job instruction forbids starting Claude. The independent audit therefore uses Codex and records that difference.

## Checks run

- Sample integrity: 17 distinct commits; all 580 logged sentences reconstructed; all 25 flags bound to their source
  sentences; 45 unique random unflagged sentences; every context points to a preserved, hash-checked glossary.
- Review integrity: exactly F01 through F25 and U01 through U45, no missing or repeated case; summary agrees with
  the individual verdict rows; 21 false alarms and 4 real faults; 42 good unflagged sentences and 3 missed faults.
- The threshold check below exits 1. This is the unmet ticket condition, not a broken test. No passing acceptance is claimed.

```sh
python3 -c 'import json; r=json.load(open("observed/2026-12-15/guiding_prose_promotion_review.json")); assert sum(x["verdict"]=="false_alarm" for x in r["flags"])*100 < len(r["flags"])*12'
```

No implementation changed, so no new behavior selftest or code fresh read is owed. The ticket explicitly has no
acceptance test: its final criteria remain an eligible report entry and the user's answer on the item. The independent
Codex review above is an evidence audit, not a sealed `fresh_reader.py` code review or an Opus calibration.
