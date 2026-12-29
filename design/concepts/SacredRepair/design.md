# Sacred Repair

Sacred Repair is a proposed RimUtinni specialization of Wrecked Machines: the Jawa clan treats repairing wrecked machinery as holy work aboard the god-ship. It is unbuilt; its intended code home is `src/RimUtinni/SacredRepair/`.

## Sacred scrap

Repairable ship machinery is preserved for restoration rather than cleared for a material windfall. The restriction belongs to the clan's faith; generic Wrecked Machines remains independent of the gods and of the ship. Outsiders do not share that faith.

A proposed Mourning rite permits the clan to clear one wreck when it must reclaim the space. It yields no salvage windfall. Repair and study remain the work of Wrecked Machines; Sacred Repair adds the religious response.

## Restoration and study

Waking a wreck and restoring a machine are sacraments for Rekko and Ohm. The proposed integration listens for the generic machine's repair-level change and gives a colonist thought and an in-world response. It must avoid counting the same repair or deconstruction twice through Rites. Whether restoration also pleases Ozzik remains a proposed choice.

Reverent study adds a religious response to the existing study job. It adds no duplicate research project or study job.

Ancient Components are scarce, found in ruins or through the plot. Manual refurbishment precedes the ship's automatic repair. Its smart metal heals only within the field of ancient emitters reclaimed from wrecks and powered by Power Cubes (`design/truestore/the_ship.md`). Machines install as buildings aboard the gravship; there are no hull sockets.

## Proposed implementation

Use event-driven repair and study hooks, with saved per-machine permission for Mourning. Keep generic Wrecked Machines independent of this specialization. The clan's restriction must coexist with in-place repair, lifting and installation.

Provide switches for sacred-scrap restrictions, a hard restriction versus sacrilege response, Mourning, restoration response and study response. With all features off, machinery behaves as generic Wrecked Machines.

Offline simulation: yes. Exercise the policy across machine grades, player and outsider actors, mourning permission, repair, study, removal and feature switches. Verify actual repair-event delivery and ritual behavior in the game.

Extension to gravship components, automatic ship repair, heavy-hauler restrictions and plot sources of Ancient Components remain separate proposed work.
