The Claude Code setting bashOutputMaxChars (2.1.352, measured at 8000) cuts the END of a failed command and names no file, so the error line is lost. To shorten Bash results without a loss, use a PostToolUse hook that returns updatedToolOutput with the start, the end and the path of the whole output (src/RimMandrake/rimflow/conductor_window.py cap).
item: RIMMANDRAKE_MAKE_THE_CONDUCTOR_WINDOW_SMALLER_FEWER_TOOLS_AND
home: design/specs/2026-12-22-conductor-window-small/boundary.md
