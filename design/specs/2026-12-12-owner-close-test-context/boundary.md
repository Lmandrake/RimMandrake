# Owner-close tests use their own Git context

Code: `src/RimMandrake/rimflow/selftest_owner_words_not_refused.py`.
Tests: `src/RimMandrake/rimflow/selftest_owner_words_not_refused.py`.

## PROMISES

- **close-uses-its-own-git-context**: The real CLI subprocess reads the same
  repository as the test's published-commit selector. An inherited foreign
  clone with an older origin ref cannot create a false unpublished-commit
  refusal. The helper/owner authority controls still execute unchanged.

The offline regression gives a temporary foreign repository access to the real
commit objects while its origin ref points to the selected commit's parent.
It then executes the actual close fixture with that foreign context inherited.
Before the repair, five expected closes falsely refused. No real ledger,
remote, branch, source file or game is changed by the regression.
