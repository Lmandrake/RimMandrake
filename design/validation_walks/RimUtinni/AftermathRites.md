> HISTORY: retired era, see design/RimMandrake/retired_eras_index_2026-11-18.md. This file's mentions of Relentless, Artisan, Whittle, FOUNDRY, RimPulse or rimflow v3 are history (that machinery no longer runs); the rest is as current as its own status says.

# AftermathRites — validation walk
subject: src/RimUtinni/AftermathRites  (packageId `mandrake.rut.aftermath`)
deps: mandrake.rm.aftermath (hard modDependency — the RM_AftermathRuleDef/RM_AlliancePairDef defTypes and the AftermathRuleRunner engine live there); loadAfter also names mandrake.rut.rites, home of Ninefold (soft, godTie is a plain string field, no hard dep)
list: minimal+mandrake.rm.aftermath
status-hint: defs-only companion supplying 8 RM_AftermathRuleDefs (campaign-specific aftermath-raid rules, each naming a real Ash'karr faction, a vanilla IncidentDef payload and a Ninefold god tie) and 5 RM_AlliancePairDefs, as DATA for mandrake.rm.aftermath's engine — carries no C#.

## must be true
- Both def files load without XML/type errors — RM_AftermathRuleDef and RM_AlliancePairDef are types defined in mandrake.rm.aftermath's C#, so a missing/inactive engine mod makes every def in this mod fail to resolve, not just warn.
- Exactly 8 RM_AftermathRuleDef defs exist: RUT_AftermathRule_RegroupAndReturn, RUT_AftermathRule_AlliesArrive, RUT_AftermathRule_ScavengersOnTheField, RUT_AftermathRule_TheyComeForTheirOwn, RUT_AftermathRule_ShkaarsEscalation, RUT_AftermathRule_ZizziksAftermath, RUT_AftermathRule_TheRootedReceipt, RUT_AftermathRule_TheReckoning.
- Only rules 1-3 (`triggerKind=BattleOutcome`) are evaluated live this build (per the file's own header, citing AftermathTriggerKind.cs); rules 4-8 carry real telegraph/letter/godTie data but their triggerKind isn't wired yet — this is documented status, not a bug to "fix" in this walk.
- Every `payloadIncidentDefName` is a real vanilla IncidentDef (RaidEnemy or ShortCircuit) — the header explicitly records that no third-party IncidentDef defName is used because none was verified to exact-defName precision.
- Exactly 5 RM_AlliancePairDef defs exist, 2 reachable by the current engine (the Geonosian Hive / Free Droid Enclaves pair, both directions) via rule 2's BattleRecord-close path; 3 "Blackstar-hire" pairs (HuttCartel/Pirate, Empire/Pirate, Helix/Pirate) are shipped as data ahead of rule 8's real trigger, not reachable by anything in this build yet.
- Every FactionDef named in the alliance pairs is real: Jawa_GeonosianFoundryHive, Jawa_FreeDroidEnclaves, Jawa_Junkers, Jawa_HuttCartel, Jawa_AscendantHelix (this tier's own FactionDefs), plus vanilla Core `Pirate` and `Empire` (the campaign's Blackstar Company / Galactic Empire are reskins of these, not new defNames).

## the walk
1. [L] Player.log after load (minimal+mandrake.rm.aftermath list) contains no "Config error in mandrake.rut.aftermath" and no XML error naming RUT_AftermathRuleDefs.xml or RUT_AlliancePairDefs.xml
2. [D] def read-back: RM_AftermathRuleDef RUT_AftermathRule_RegroupAndReturn exists; triggerKind=BattleOutcome, triggerOutcomes=[Routed], minSurvivors=3, payloadIncidentDefName=RaidEnemy, payloadFactionMode=SameAsTrigger, godTie=Shkaar, godDelta=8
3. [D] def read-back: RM_AftermathRuleDef RUT_AftermathRule_TheReckoning exists; triggerKind=TakingEventWitnessed, payloadFactionMode=HuttClaimant, godTie=MobUnloo, godDelta=-5
4. [B] jawa/get_def {defType: "RM_AftermathRuleDef", defName: "RUT_AftermathRule_ScavengersOnTheField"} → expect resolved triggerOutcomes contains "Repelled", payloadFactionMode=SameAsTrigger, godTie=Rekko, godDelta=-6
5. [B] jawa/get_def {defType: "RM_AlliancePairDef", defName: "RUT_AlliancePair_GeonosianHive_FreeDroidEnclaves"} → expect resolved a=Jawa_GeonosianFoundryHive, b=Jawa_FreeDroidEnclaves, weight=1
6. [D] def read-back: RM_AlliancePairDef RUT_AlliancePair_HuttCartel_Blackstar exists; a=Jawa_HuttCartel, b=Pirate
7. [B] jawa/get_defs {defs: "RM_AftermathRuleDef/RUT_AftermathRule_RegroupAndReturn;RM_AftermathRuleDef/RUT_AftermathRule_AlliesArrive;RM_AftermathRuleDef/RUT_AftermathRule_ScavengersOnTheField;RM_AftermathRuleDef/RUT_AftermathRule_TheyComeForTheirOwn;RM_AftermathRuleDef/RUT_AftermathRule_ShkaarsEscalation;RM_AftermathRuleDef/RUT_AftermathRule_ZizziksAftermath;RM_AftermathRuleDef/RUT_AftermathRule_TheRootedReceipt;RM_AftermathRuleDef/RUT_AftermathRule_TheReckoning"} → all 8 resolve, none missing
X. [S] none — pure data defs, nothing to look at visually; behavioural proof of rules 1-3 actually firing a raid belongs to mandrake.rm.aftermath's own walk (this mod only supplies the data they read).
