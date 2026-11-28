In maturation_dispatch, every put("live", ...) whose live run is not in the mod's live_units must also set row["waits_on"] to that run. If it does not, maturation_autonomy._klass reads 'waiting on nothing running' and maturation.stalled fires after 10 min while the run works. This happened twice: the certificate rerun (RIMMANDRAKE_NAME_CERT_RERUN_AS_THE_WAIT_NOT_A_STALL) and the in-game visit writers (OPS_MATURATION_MOD_STALLED_KHOT_RRON, e06fd4e661).
item: OPS_MATURATION_MOD_STALLED_KHOT_RRON
home: src/RimMandrake/rimflow/maturation_dispatch.py
