# Polish beside boundary.md (a record; nobody takes lines from it)

- The root `CLAUDE.md` §A fault of form could name the check; the pointer was left out (the file holds rules only, and
  `./publish` prints its own instruction).
- The check does not read `§Heading` pointers; some selftests do, per file.
- Elevating the check to the user-level tools (other repos) is a question for the owner.
- src/RimMandrake/Utils/guiding_prose.py: 710: the `list_id` docstring says `..._MEANING_NOT_FOUND`; the code makes `RIMMANDRAKE_DEFINE_<T>_IN_<F>_NOT_FOUND`.
- src/RimMandrake/Utils/guiding_prose.py: 310: `Tree.item` counts any ledger mention of an id as an existing item (lenient; a typo that some note names reads as found).
