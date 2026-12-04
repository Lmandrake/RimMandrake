# RIMMANDRAKE_TEST_ARCHMAGI_9P_MSIZE_AND_COMPACTION

## What the card said

<!-- answered 2026-12-04T13:33:31Z; recorded by `note` (OWNER); written by rimflow, never by hand -->

**Question:** The line you pasted is a test that waits for your sudo password on Archmagi. Background: reads of the Windows drives (D: and C:, which WSL reaches through a file protocol called 9p) sometimes fail when WSL's memory is fragmented, meaning no free run of 16 pages in a row is left. The test tries two remedies and counts failures: (a) mount D: a second time, read-only, with smaller read packets, and (b) ask the kernel to defragment memory once ("compaction"). Both commands need root. The test only measures something while the fault is happening. WSL restarted one hour ago, memory has 2005 free 16-page runs, and the kernel log shows 0 such failures this boot, so a trial now would measure nothing. A retry fix for these read failures already landed. (Hard to read? Type STE, Binding or Both for a rewrite.) How do you want this test handled?
**Picked:** Let agents run it later (Recommended)
**Its description:** Why: the fault comes back at unplanned hours, often when you are away. You type your password once now; I install a rule that lets agents run only these three commands without a password. Cost: a standing root permission for a probe mount, its unmount and memory compaction. Recommended: it is the only way the trial runs while the fault is live.
**Other options:** I type it when it recurs · Drop the test
