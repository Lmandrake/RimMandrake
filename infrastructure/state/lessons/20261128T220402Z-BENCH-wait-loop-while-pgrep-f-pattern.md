A wait loop 'while pgrep -f "<pattern>"; do sleep; done' run through ssh or zsh -c matches its own command line, which holds the pattern, so it never ends. Wait on a pid (kill -0 <pid>), or anchor the pattern (pgrep -f '^/usr/bin/python3 <script>').

The same self-match kills: pkill -f <pattern> inside a Bash tool call kills that call's own shell when <pattern> appears later in the command line (exit 144, nothing after it runs). Kill by pid from pgrep -af with the shell filtered out.

Seen again 2026-12-05 in a plain local Bash background call (no ssh, no zsh): 'until ! pgrep -f "cli.py close <ID>"' waited out its 20-minute limit after the close had finished. The trap is any shell, not only remote ones.

The same self-match makes ssh host 'pkill -f "<pattern>"' kill the ssh session itself (exit 143, 2026-12-19); select pids with ps -eo pid,args | grep '[x]pattern' instead.
item: LIVE_RESTORE_RM_SCRATCH_REAP
home: infrastructure/state/facts/tool_traps.md
