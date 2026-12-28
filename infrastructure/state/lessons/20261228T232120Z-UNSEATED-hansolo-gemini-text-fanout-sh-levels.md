HanSolo gemini_text_fanout.sh levels a run with 'git archive origin/main <run> | tar -x', which rewrites the work tree but never moves HEAD: the checkout then shows every levelled file as dirty though it is origin's bytes (Monolith Dec 28: 15560 dirty paths, 15552 of them origin's own), git pull --rebase refuses on the dirty tree, and the checkout can never level again. Level a lane in its own fresh sparse clone or worktree, or fast-forward HEAD.
item: NONE
home: NONE
