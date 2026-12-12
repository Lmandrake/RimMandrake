#!/usr/bin/env python3
"""Read the shipped observation ABI, without loading a Unity player."""
from pathlib import Path
import subprocess
import sys
from compiled_static_api import check_static_api

HERE=Path(__file__).resolve().parent


def main():
    # A metadata check must read the output of these exact sources. Otherwise
    # a planted source fault would leave yesterday's callable DLL green.
    for project in ('LeaningScrub/Source/RM_LeaningScrub.csproj','RimProperty/Source/RM_Property.csproj'):
        subprocess.run([sys.executable,str(HERE.parent/'Utils/winbuild.py'),str(HERE.parent/project)],
                       cwd=HERE.parents[2],check=True)
    cases=0
    for dll,type_name,methods in (
        (HERE/'Assemblies/RimMandrake.LeaningScrub.dll',
         'RimMandrake.LeaningScrub.RM_VineFormsObservation',dict(Snapshot=0,Watch=1,get_HarvestCount=0,get_HaulCount=0,get_SowCount=0,get_BillCount=0,get_UseCount=0,get_CrownSendCount=0,get_SwornResearchProgress=0,get_SwornMarkCount=0)),
        (HERE/'Assemblies/RimMandrake.LeaningScrub.dll',
         'RimMandrake.LeaningScrub.RM_NativeProgressScope',dict(Begin=1,Read=0,Stop=0)),
        (HERE/'Assemblies/RimMandrake.LeaningScrub.dll',
         'RimMandrake.LeaningScrub.RM_DrippingStartupObservation',dict(Snapshot=0)),
        (HERE/'Assemblies/RimMandrake.LeaningScrub.dll',
         'RimMandrake.LeaningScrub.RM_RippleObservation',dict(Roster=0,Snapshot=1,BeginDraws=1,ReadDraws=0,StopDraws=0)),
        (HERE/'Assemblies/RimMandrake.LeaningScrub.dll',
         'RimMandrake.LeaningScrub.RM_ProductionRetentionObservation',dict(ReadRetention=0)),
        (HERE/'Assemblies/RimMandrake.LeaningScrub.dll',
         'RimMandrake.LeaningScrub.RM_SweetlineObservation',dict(Read=0)),
        (HERE/'Assemblies/RimMandrake.LeaningScrub.dll',
         'RimMandrake.LeaningScrub.RM_ProductionTimingObservation',dict(BeginTiming=1,ReadTiming=0,StopTiming=0)),
        (HERE/'Assemblies/RimMandrake.LeaningScrub.dll',
         'RimMandrake.LeaningScrub.RM_WeatherObservation',
         dict(Snapshot=1,Weight=1,BeginPrints=1,ReadPrints=0,StopPrints=0)),
        (HERE/'Assemblies/RimMandrake.LeaningScrub.dll',
         'RimMandrake.LeaningScrub.RM_StallFormsObservation',dict(Begin=1,Read=0,Stop=0)),
        (HERE/'Assemblies/RimMandrake.LeaningScrub.dll',
         'RimMandrake.LeaningScrub.RM_HomeRoutesObservation',dict(Begin=1,Read=0,Stop=0,Snapshot=0,Cells=1)),
        (HERE/'Assemblies/RimMandrake.LeaningScrub.dll',
         'RimMandrake.LeaningScrub.RM_LoadedMapFlights',dict(Read=0)),
        (HERE/'Assemblies/RimMandrake.LeaningScrub.dll',
         'RimMandrake.LeaningScrub.RM_VineRoomsObservation',dict(Begin=1,Events=0,Stop=0,Snapshot=0)),
        (HERE/'Assemblies/RimMandrake.LeaningScrub.dll',
         'RimMandrake.LeaningScrub.RM_EcologyObservation',dict(Snapshot=0,Cells=1)),
        (HERE/'Assemblies/RimMandrake.LeaningScrub.dll',
         'RimMandrake.LeaningScrub.RM_FireObservation',dict(Begin=1,Read=0,Stop=0,Snapshot=1)),
        (HERE.parent/'RimProperty/Assemblies/RimMandrakeProperty.dll',
         'RimMandrake.Property.RM_PropertyEvidenceObservation',
         dict(SeedOwner=1,Snapshot=1,Take=1)),
    ):
        cases+=check_static_api(dll,type_name,methods)
    from selftest_observer_readonly import main as readonly
    assert readonly(build=False)==0,'compiled observation callback has a direct native writer'
    print(f'shipped observation ABI worst=0 uncallable methods; limit=0; cases={cases}')
    return 0


if __name__=='__main__':raise SystemExit(main())
