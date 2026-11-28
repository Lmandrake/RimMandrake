import sys, json
sys.path.insert(0, sys.argv[1])
import proof_hose as PH
B = PH.PB()
RIV = "RimMandrake.FlowWorks.Rivers.RM_RiversSettings"; Q = "RimMandrake.FlowWorks.Quarry.RM_QuarrySettings"
def get(t, f): return (B.call("jawa/mod_settings_field", typeName=t, action="get", field=f) or {}).get("value")
def sset(t, f, v): return B.call("jawa/mod_settings_field", typeName=t, action="set", field=f, value=str(v))
def sc(t, m, a): return str((B.call("jawa/static_call", type=t, method=m, args=a) or {}).get("result"))
out = {}
was = get(RIV, "weirCapturesFloating")
try:
    sset(RIV, "weirCapturesFloating", False)
    out["weir_capture_setting_off"] = sc("RimMandrake.FlowWorks.Rivers.RM_RiverWorksProofWorks", "ProofWeirCapture", "-")
finally:
    sset(RIV, "weirCapturesFloating", was)
out["weir_capture_restored_to"] = get(RIV, "weirCapturesFloating")
out["weir_capture_real"] = sc("RimMandrake.FlowWorks.Rivers.RM_RiverWorksProofWorks", "ProofWeirCapture", "-")
was = get(Q, "panningEnabled")
try:
    sset(Q, "panningEnabled", False)
    out["pan_jobstart_setting_off"] = sc("RimMandrake.FlowWorks.Quarry.RM_PlacerProof", "ProofReport", "jobstart")
finally:
    out["pan_jobclean"] = sc("RimMandrake.FlowWorks.Quarry.RM_PlacerProof", "ProofReport", "jobclean")
    sset(Q, "panningEnabled", was)
out["pan_restored_to"] = get(Q, "panningEnabled")
print(json.dumps(out, indent=1))
json.dump(out, open(sys.argv[2], "w"), indent=1)
