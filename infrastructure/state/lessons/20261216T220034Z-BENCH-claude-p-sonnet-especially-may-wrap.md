claude -p (Sonnet especially) may wrap its required last line in backticks or bold, so grep '^RESULT ' reads NO-RESULT for a finished run; parse with grep -o 'RESULT [0-9]* [A-Z-]*.*' and strip the backticks (2026-12-16 waste fleet: 25 false NO-RESULTs).
home: NONE
