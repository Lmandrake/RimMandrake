#!/usr/bin/env python3
"""Gimme Some Slack: set the mod's master switch (GimmeSomeSlackSettings.enabled) on the running game through the probe call
that the wall-lamp scene makes (scene_rows.wall_lamp_looks: set:enabled=False, two ticks to redraw), and read the answer.
It stages the earlier state `master_off` of the live look sc_wall_lamp_looks (version/judge_look_scenes.json `states`):

    python.exe src/RimMandrake/GimmeSomeSlack/validation.py --scene scene_wall_lamp_looks --phase stage --out <json>
    python3 src/RimMandrake/rimflow/judge_beside.py capture GimmeSomeSlack --sha <commit> --scene sc_wall_lamp_looks --state line_industrial
    python.exe src/RimMandrake/GimmeSomeSlack/validation.py --scene scene_wall_lamp_looks --phase finish --out <json>
    python.exe src/RimMandrake/GimmeSomeSlack/live_probes/master_switch_live.py off
    python3 src/RimMandrake/rimflow/judge_beside.py capture GimmeSomeSlack --sha <commit> --scene sc_wall_lamp_looks --state master_off
    python.exe src/RimMandrake/GimmeSomeSlack/live_probes/master_switch_live.py on
    python3 src/RimMandrake/rimflow/judge_beside.py look GimmeSomeSlack live_game --sha <commit> --scene sc_wall_lamp_looks --restage "<the command that staged this scene>"

(game up on the gimmesomeslack tier, bridge held). Exit 0 when the probe answers success with the value asked for; 2 when
it does not (the switch is then in an unknown state: read the printed answer).
"""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
import validation as V  # noqa: E402

VALUES = {"off": "False", "on": "True"}


def main(argv=None):
    args = list(sys.argv[1:] if argv is None else argv)
    if len(args) != 1 or args[0] not in VALUES:
        print("usage: master_switch_live.py off|on", file=sys.stderr)
        return 2
    want = VALUES[args[0]]
    B = V.Bridge()
    answer = B.probe("set:enabled=%s" % want)
    B.ticks(2)
    done = bool(answer.get("success")) and str(answer.get("value")) == want
    print(json.dumps({"set": answer, "asked": want, "done": done}, sort_keys=True))
    return 0 if done else 2


if __name__ == "__main__":
    sys.exit(main())
