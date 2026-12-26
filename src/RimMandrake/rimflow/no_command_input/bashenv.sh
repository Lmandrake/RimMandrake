# Every non-interactive bash of a Gemini run sources this file (BASH_ENV, set by agy_transport.command_env).
# agy gives each command a terminal as its input, so a program that reads its input waits for good. A terminal is
# replaced by an empty input. A pipe, a here-document or a file is no terminal and stays.
if [ -t 0 ]; then exec </dev/null; fi
