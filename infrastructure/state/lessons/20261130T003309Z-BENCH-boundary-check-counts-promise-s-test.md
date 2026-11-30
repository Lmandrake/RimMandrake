boundary_check counts a promise's test only when the selftest's main() names t_<promise> itself: a module-level TESTS list that main() loops over reads as 'main() never runs test' for every promise, and selftest_boundary_check goes red at ./publish. Put the list of tests inside main().
item: RIMMANDRAKE_SHOW_DISABLED_NOW_ON_PIPELINE_PAGE_HE_LEARNS_LATE
home: design/specs boundary page convention (skills/using-rimflow or the boundary_check docstring)
