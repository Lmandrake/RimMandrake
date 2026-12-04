A waiting ./publish whose commit another machine already landed needs no kill: at its turn it replays onto origin/main, finds the commit upstream, moves its clone to origin and exits in about 2-3 minutes (SteveDesktop 2026-12-03: 5 of 5 cleared between 18:33 and 18:45 PST, no duplicate commit on main). A fresh ./publish in that same clone cannot test this early: it blocks on the clone's .git/publish.lock that the waiting publish holds.
item: RIMMANDRAKE_LAND_WAITING_STEVEDESKTOP_PUBLISHES_THROUGH_ARCHMAGI_NOW
home: skills/clone-landing-commits/SKILL.md
