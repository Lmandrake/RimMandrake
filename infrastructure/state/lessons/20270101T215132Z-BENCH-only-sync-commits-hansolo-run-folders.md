A program that changes run folders in ~/hansolo must not commit them: hansolo-sync commits every ten minutes, and a second committer fails with 'HEAD moved' or index.lock. Change the files and let harness/sync_runs.py commit them on the machine that metrics/loop.json names.
home: NONE
