# A refused publication retains sparse deletion intent

Code: `src/RimMandrake/Utils/publish.py`, `src/RimMandrake/Utils/selftest_publish_sparse_rollback.py`.
Tests: `src/RimMandrake/Utils/selftest_publish_sparse_rollback.py`.
Command: `python3 src/RimMandrake/Utils/selftest_publish_sparse_rollback.py`.

## PROMISES

- **refusal-keeps-sparse-deletions**: Removing a refused commit from HEAD keeps
  its named deletions staged. An omitted sparse file has no working-tree bytes
  from which a later retry can recover this intent. Repeated retries commit the
  same deletion and replacement. Rollback resets only named changed leaves that
  are not deletions; unrelated staged blobs, omitted peers and working-tree
  edits retain their exact bytes.

The offline range uses real temporary Git repositories, binary artwork outside
the sparse cone, explicit file and directory pathspecs, and repeated actual
publish.commit/publish._undo transitions. No remote or live repository is
changed. The permitted lost deletions, changed peer blobs and false successful
retries are zero. Existing compare-and-swap protection still refuses to undo a
commit when another commit has reached HEAD.
