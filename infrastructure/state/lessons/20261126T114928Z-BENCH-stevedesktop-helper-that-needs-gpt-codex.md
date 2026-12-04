A SteveDesktop helper that needs GPT (Codex door) or Archmagi-only pictures runs the step on Archmagi itself: ssh mandrake@archmagi-wsl (Tailscale SSH, no password), a scratch clone made there with scratch_clone.py clone --checkout --fetch, results copied back with scp. waitalive reads a quiet ssh as HUNG at 10 minutes, because the work is on the other machine: have the remote step print its progress lines (they reach the job's output), and read the HUNG line before you wait again.
item: RIMMASTER_TEACH_FLYER_JUDGE_PARTS_SHEET_STILLS_MISSED_IT
home: infrastructure/stevedesktop/RUNBOOK.md
