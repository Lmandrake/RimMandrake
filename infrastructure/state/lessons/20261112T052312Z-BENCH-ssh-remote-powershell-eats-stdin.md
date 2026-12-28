When you pipe a script into 'ssh host bash -s', any command in it that reads stdin (a Windows child such as powershell.exe via interop, or an inner ssh) swallows the rest of the script with no error: copy the script to the host (scp) and run it with </dev/null.
2026-11-11: 'ssh host bash -s < script.sh' silently stops partway when a command in the script starts a Windows child (powershell.exe via interop, e.g. wc.py diskfree): the child reads the ssh stdin and swallows the rest of the script, with no error. Copy the script over (scp) and run 'ssh host "bash ~/script.sh </dev/null"' instead. Also: PowerShell over ssh needs -EncodedCommand (UTF-16LE base64 from iconv); a quoted -Command string fails with 'ScriptBlock should only be specified as a value of the Command parameter'.
- Filed 2026-11-27 (RIMMANDRAKE_PROFILE_METRONOME_UNIT_WHOLE_FOUR_CPU_SECONDS): a pipe of a script into 'ssh host bash -s' loses the rest of the script when a command in it reads stdin (an ssh inside ops_watch's steve family did): the run ends early with no error. Copy the script to the host and run it with </dev/null instead.

In ssh host 'bash -s' <<E, any command that reads its input (a nested ssh, scp, dotnet.exe) swallows the rest of the script, which then ends early with no error. Give each such command </dev/null, or ssh -n.
item: RIMMANDRAKE_FIRST_REAL_SITTINGS_WITHOUT_A_PICTURE_HEAT_GEAR
item: NONE
item: RIMMANDRAKE_PROFILE_METRONOME_UNIT_WHOLE_FOUR_CPU_SECONDS
home: skills/using-stevedesktop
home: infrastructure/state/facts/tool_traps.md
home: wsl-windows-plumbing
