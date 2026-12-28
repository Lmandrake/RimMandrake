export PYTHONPATH=/mnt/d/ClaudeWork/scratch/stopmach/py
python3 -m pyflakes "$@" | grep -v "imported but unused\|f-string is missing\|redefinition of unused\|assigned to but never\|unable to detect\|may be undefined"
python3 -m vulture --min-confidence 60 "$@" | grep "unused function\|unused class\|unused variable\|unused import" | cut -c1-140
