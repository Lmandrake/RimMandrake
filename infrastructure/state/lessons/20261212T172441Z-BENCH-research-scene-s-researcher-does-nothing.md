A research scene's researcher does nothing unless the scene chooses the project (WorkGiver_Researcher skips with no current project: jawa/research_progress action=set_current) and the bench has power (CanBeResearchedAt reads a hi-tech bench's power). A powered bench needs a source on a conduit within 6 cells; read the net back with jawa/power_net (connected, net.hasPowerSource, net.currentEnergyGainRate >= 0) - its reply has no 'powerOn' key (powerOnBefore/powerOnAfter only).
item: RIMMANDRAKE_PORT_WRECKEDMACHINES_SCENES_ONTO_QUIET_RANGE
home: skills/rimbridge
