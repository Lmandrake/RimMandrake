A non-cone sparse checkout with hundreds of patterns is no cure for a big git tree: one read-tree with 349 patterns took 7 minutes on HanSolo's index of 1.26 million files. Delete the folders in an ordinary commit and name that commit in a small file beside them; git restore --source=<sha> --worktree brings them back.
home: git-efficiency
