The dispatch deploy (/home/mandrake/rm/dispatch) lost two tracked files from its worktree at about 03:57 PST 2026-11-28 (design/specs/2026-11-27-check-tree-owner/boundary.md, src/RimMandrake/Utils/selftest_check_tree_owner.py; both on origin/main). ops_clocks.py check then read 'local edit in the deploy' for 11 hours. Cause not found; restored with git checkout -- <paths> at 15:16 PST. If it returns, look for a check-tree or tree-cleanup step that removes paths whose names hold 'check_tree' or 'check-tree'.
item: OPS_WORKER_CLONE_POOL_RESTORE_HMOQ_PBAL
home: NONE
