#!/usr/bin/env python3
"""PostToolUse hook (Write|Edit|MultiEdit): a test declaration that names a whole unit goes back to the same run.

When an edit lands on a file that declares what tests read (a mod's version/test_table.json or version/exercises.json,
a pipeline test row, src/RimMandrake/Utils/publish_tree_checks.json), the guard tests_name_their_part.py reads that
file. A new entry that names a whole folder, a whole tree, "*", a full-list check or a whole suite, with no `whole_why`
and not on the list, is returned to the agent on stderr with its narrow form (exit 2: Claude Code shows stderr to the
model). The edit stays; the run narrows the entry and goes on. A fault of form never stops the work (CLAUDE.md §A fault
of form is repaired where it is found). Page: design/specs/2026-12-04-tests-name-their-part/boundary.md.

Any other file: exit 0, silent. An input that does not read, or a guard that cannot look: exit 0 with a COULD NOT LOOK
line on stderr (a hook that wedges correct work gets disabled). ./publish runs the same guard over the whole tree.
"""
import json
import os
import sys

PASS_ON = 0      # Claude Code's exit code that lets the edit stand with nothing said to the model
RETURN_TO_RUN = 2  # exit 2 of a PostToolUse hook: stderr goes to the model


def main(stdin=None, root=None):
    try:
        data = json.load(stdin or sys.stdin)
        path = ((data.get("tool_input") or {}).get("file_path") or "").strip()
        if not path:
            return PASS_ON
        root = root or os.environ.get("CLAUDE_PROJECT_DIR") or os.getcwd()
        rel = os.path.relpath(os.path.abspath(path), os.path.abspath(root)).replace(os.sep, "/")
        sys.path.insert(0, os.path.join(root, "src", "RimMandrake", "rimflow"))
        import tests_name_their_part as TNP
        if not TNP.is_declaration_file(rel):
            return PASS_ON
        lines, rc = TNP.check(root, None, [rel])
    except Exception as e:  # noqa: BLE001 - the hook never wedges an edit; ./publish reads the same rule
        sys.stderr.write("declaration_names_part: COULD NOT LOOK (%s: %s); ./publish reads the same rule\n"
                         % (type(e).__name__, e))
        return PASS_ON
    if rc == 1:
        sys.stderr.write("\n".join(ln for ln in lines if ln.startswith("REFUSED")) +
                         "\nThe edit stands. Narrow each entry above (or write its whole_why) and go on.\n")
        return RETURN_TO_RUN
    return PASS_ON


if __name__ == "__main__":
    sys.exit(main())
