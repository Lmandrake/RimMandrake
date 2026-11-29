A rimflow --publish write (shape, note, close) in a helper clone moves HEAD to origin/main under uncommitted edits. A file that another commit changed meanwhile then holds the old base, and the next ./publish reverts that commit. ./publish pipeline checks caught it (selftest_list_dispatch red: the pause tests of aa0495b59b). After any --publish ledger write mid-work, 3-way merge each edited file (git merge-file mine base HEAD) before you publish code.
item: RIMMANDRAKE_TAKE_CHAIN_STOP_TICKETS_BY_RUN_FOUR_WAITED_DAYS
home: skills/clone-landing-commits
