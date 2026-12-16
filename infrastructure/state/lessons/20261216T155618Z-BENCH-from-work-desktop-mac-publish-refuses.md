From the Work Desktop Mac, ./publish refuses any change that triggers selftest_game_version_guard.py: its case t_a_list_that_lost_the_version_is_not_written cuts the red child's report to its last 600 chars, the cut starts inside a random temp path (0000gq/T/publish_check_<rnd>/...) that publish.red_signature's TMP_RX cannot blank, so the pre-existing macOS red reads 'new in this change' every time. Land such changes from a Linux clone (waste read 62, 2026-12-16).
item: RIMMANDRAKE_READ_OWED_PIPELINE_FILES_FOR_WASTE_AND_ROT
home: NONE
