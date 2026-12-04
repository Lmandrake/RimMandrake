A landing by plain git skips ./publish's boundary check: before one that adds a promise to a boundary page, run src/RimMandrake/Utils/boundary_check.py. Each promise needs a t_<name> in the page's own tests file; checks named after the promise in another file do not count (9ece2d47bc, red on main 2026-12-04).
distinct: that lesson is about where main() lists tests; this one is about a plain-git landing skipping the check
home: skills/clone-landing-commits
