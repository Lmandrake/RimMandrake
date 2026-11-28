A wait loop 'while pgrep -f "<pattern>"; do sleep; done' run through ssh or zsh -c matches its own command line, which holds the pattern, so it never ends. Wait on a pid (kill -0 <pid>), or anchor the pattern (pgrep -f '^/usr/bin/python3 <script>').
item: LIVE_RESTORE_RM_SCRATCH_REAP
home: infrastructure/state/facts/tool_traps.md
