# WB-item-RIMMANDRAKE-BUILD-PLANET-WIND-MODEL-BY-HIS-OWN-HAND-20261222-193550

- Member `RIMMANDRAKE_BUILD_PLANET_WIND_MODEL_BY_HIS_OWN_HAND`: REFUSED for an agent. The user does the wind model
  himself (his words of 2026-12-22 on the ticket). No part of the model was started. The ticket is routed to the owner.
- Fault found: the ticket lane launched this bundle on a job of the user's own. Fixed in 88e140ad8d
  (`list_shape.his_own_job`), fresh read and test repair in 798067a092.
- Live reading: the list_dispatch tick of 2026-12-22 11:55 AM PST reads `owed` on
  `DDRIVE_NVME_REPAIR_RESEAT_NEXT_SITTING`, the other ticket for OWNER that needs owner, and launched nothing.
