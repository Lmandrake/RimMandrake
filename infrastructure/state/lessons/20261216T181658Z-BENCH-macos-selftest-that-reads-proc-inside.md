On macOS a selftest that reads /proc inside a Gate holder raises after take() set RM_TREECHECK_SLOT_HELD; the flag stays in the selftest process and later cases' planted holders pass their gates without a slot, giving false reds after long fixture waits. Name a held fd's file by inode (os.fstat vs os.stat), drop in finally, and clear held flags between cases.
home: NONE
