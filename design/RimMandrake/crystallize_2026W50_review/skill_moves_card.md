# One card: eight user-level lesson moves

The Crystallize 2026W50 report proposes these moves to skills or rules loaded outside RimMandrake.
The moves would change instructions in other repositories. None is applied or approved by this review.
The report's lesson evidence is preserved in [source_sections.md](source_sections.md), section 5.
Destination keyword checks ran on Archmagi on 2026-12-15. The report's incidents are historical, not rerun tests.
The checks found an existing push-verification rule in git-efficiency. The searches returned unrelated matches for proposals 1 and 3, and no matches for proposals 4–6 and 8. Those searches do not prove no equivalent lesson exists.
The proposed systemd skill path does not exist. The existing done-means-running rule was also read for proposal 7.

| Proposal | Lesson to preserve | Proposed home | Scope and destination choice |
|---|---|---|---|
| 1. Plant safely | Restore the pre-plant copy, never git checkout -- a planted file: checkout can drop uncommitted repairs. Subprocesses bypass in-process fakes; the tool needs its own recorder, verified before the test. | `MandrakeWorkflows/skills/mutate-your-checker` | Preserve the working copy and exercise the recorder before planting; no blanket git checkout cleanup. |
| 2. Run git safely | Stop timed-out git process groups. A grep for main -> main also matches a rejected push. Read the unpiped push status and remote ref, not output grep or a pipeline's final status. | `MandrakeWorkflows/skills/git-efficiency` | The existing rule says never decide a push by exit code: its example pipes to tail, hiding git's status. Retain remote-ref verification and clarify the unpiped status; add the missing process-group lesson. |
| 3. Cross WSL safely | Use wsl.exe --exec to avoid shell rewriting; Windows Python may need an extended UNC path for a deep WSL clone. | `Hestia/.claude/skills/wsl-windows-plumbing` | Keep the MAX_PATH remedy conditional on the Windows reader; do not claim every reader needs it. |
| 4. Size consult inputs | Measure prompt plus every -f file and wrapper overhead against the current door limit; split oversized consults on whole-file boundaries. | `Dispatch/skills/chatgpt-consult` | Preserve the measured rejection in history; check the current door limit before making a numeric cap into a rule. No new limit is assumed from the old incident. |
| 5. Measure transcript usage | Measure context burn in tokens, not characters: transcript usage can include input, cache_read, cache_creation and thinking_tokens even without thinking text. | `MandrakeWorkflows/skills/efficient-subagents` | Inspect available usage fields; report missing fields as unmeasured, never infer thinking counts that the record lacks. Keep context_ledger.py in RimMandrake. |
| 6. Count positive results | Zero non-matching lines does not prove a producer emitted any correct lines. | `Lodestar/claude/rules/distinguish-nothing-from-zero.md` | Count expected positive rows and plant an empty producer. |
| 7. Explain systemd user units | Service cgroup kill ends children even with start_new_session. ExecStartPre needs TimeoutStartSec for long startup work. Non-Persistent timers lose prior firing after boot; firing time alone is not oneshot liveness; manager environment reaches later units. | `MandrakeWorkflows/skills/using-systemd-user-units`, a new skill path proposed by this review | Choose one focused new skill, a reference in a machine skill selected during curation, or put the two liveness traps in `Lodestar/claude/rules/done-means-running.md` and the other three in the new skill/reference. A focused home is easier to find; a split avoids duplicating liveness policy. No move has been made. |
| 8. Read corrected judge JSON | Slicing first brace to last brace fails when a judge emits an initial JSON object and then a corrected one; decode complete candidate objects instead. | `EvidenceBoundPapers/skills/grader-validation` | The source questions this home: the lesson originally names RimMandrake's art skill. Recommend the general grader skill because the trap is model parsing. Validate the verdict schema and take the last valid verdict; later diagnostic JSON must not replace it. |

Recommendation: approve all eight with these qualifications, using one focused systemd skill.
The lessons apply outside RimMandrake; a shared home lets future sessions find them before repeating the incidents.

- **Approve all eight:** share the lessons across projects; pay fresh-context curation, validation and maintenance in the destination repositories.
- **Choose by number or change a home:** keep only the lessons or destinations wanted; the remaining lessons stay in RimMandrake's lesson files.
- **Keep all in this repo:** avoid changes to user-level instructions; future sessions elsewhere may repeat the same failures.

(Hard to read? Type STE, Binding or Both for a rewrite.)

Which moves and destinations do you approve?
