# RIMMANDRAKE_PAUSE_REVIEWS_BY_KIND_HAND_NAMED_READER_RAN

## spec
The code review pause (`code_review_pause` in `src/RimMandrake/rimflow/list_dispatch.json`) held a ticket only when
its id matched one of three name patterns. The fresh-read ticket RIMMANDRAKE_READ_RERUN_IN_CHECKS_TREE_FIX_FRESH_ONCE
has a hand-written name, matched no pattern, and ran on SteveDesktop at about 3:32 PM PST 2026-11-27 while the pause
was on. The pause must hold a code review ticket by what the ticket is, not by how it is named.

A ticket is a code review ticket when one of these holds:
- its id matches an `id_patterns` entry (as before);
- its title starts with the filing prefix of `fresh_reader.py` or `new_machinery_review.py`;
- its check runs `fresh_reader.py holds` or `new_machinery_review.py`;
- its title or its check names `roles/code_review.md`, the brief that a code review runs by;
- its kind is `review` and its title says fresh read, fresh reader, full-file read or review, or code review.

A ticket of another kind whose name holds READ or REVIEW (for example
RIMMANDRAKE_REVIEW_RULE_FILE_LENGTH_CEILING_HE_LEFT_OFF) is not held. A ticket whose kind and title cannot be read
reads could not look while the pause is on, and is not launched. With the pause off, nothing changes.

## criteria
- C1 L0: `selftest_list_dispatch.py` case `t_the_code_review_pause_holds_a_review_by_what_it_is` passes: a hand-named
  reader is held, a non-review with REVIEW in its name is not, pause off launches both, an unreadable kind is could not look.

## verify
`python3 src/RimMandrake/Utils/run_selftests.py --only selftest_list_dispatch`

## refs
file: src/RimMandrake/rimflow/list_dispatch.py
file: src/RimMandrake/rimflow/list_dispatch.json
file: src/RimMandrake/rimflow/selftest_list_dispatch.py
