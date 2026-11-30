rimflow shape runs a cmd: check in the working tree and refuses a check that names a file which differs from origin/main. When you already edited the selftest, write the outcome check as a python3 -c fold that imports the module (it names no changed path), and run the shape write with the published copy of the fixed file put back, so the check is seen failing on the current build.
item: RIMMANDRAKE_CLOSE_CONDITION_ALARM_BY_ITS_READING_GUARD_ASKED_A_TEST
home: skills/using-rimflow
