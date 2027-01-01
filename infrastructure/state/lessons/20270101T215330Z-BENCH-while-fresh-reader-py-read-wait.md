While fresh_reader.py read --wait runs, its reader repairs its own findings in the author's clone: the author who reads the sealed decisions and repairs them too ends with two writers in one clone, and the read retries for ever because the repair carries the author's stamp. Start the read, edit nothing in the files it names, and let it end.
home: src/RimMandrake/rimflow/roles/code_review.md
