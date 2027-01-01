jawa/world_state_put with path= fails on a headless Nomad game, because that game cannot read D: of Archmagi: send the state lines inline in lines= (about 460 tiles in one call worked).

The same holds for answers: jawa/world_neighbors writes its answer to a file on the machine of the game, so a proof on Archmagi that drives a game on Nomad cannot read that file. prove_arrival_letter.near_tiles then finds near tiles by asking jawa/gravship_launch_check about sampled tiles.
