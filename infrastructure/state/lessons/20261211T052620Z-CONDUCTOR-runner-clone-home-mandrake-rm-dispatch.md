The runner clone /home/mandrake/rm/dispatch has HEAD at main but its files at the tip check's verified pointer, so dozens of 'modified' files there are normal and a landed fix runs only after the pointer passes it: check the file in that clone before calling a unit fix live. fresh_reader.py read needs the published sha (./publish first), else it says only 'git merge-base exited 1'.

A new systemd unit installed with --enable before the verified pointer holds its program fails 'can't open file' in that runner clone and rings TIMER_FAILED; it clears at the unit's next start once the pointer passes the commit.
home: skills/clone-landing-commits/SKILL.md
