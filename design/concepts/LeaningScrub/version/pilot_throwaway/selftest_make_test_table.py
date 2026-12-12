"""Offline scene entries must actually execute and have distinct evidence logs."""
import ast
import gzip
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import types

path = Path(__file__).with_name('make_test_table.py')
tree = ast.parse(path.read_text())
functions = [n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name in ('offline_argv','offline_log_name','run_offline','certified_run','previous_run','input_build','bind_saved_live')]
ns = {'sys':sys,'Path':Path,'json':json,'gzip':gzip,'JC':types.SimpleNamespace(RUN_TIMEOUT_S=1973)}
exec(compile(ast.Module(body=functions,type_ignores=[]),str(path),'exec'),ns)
assert 'offline_argv' in ns, 'offline scene entries are never executed by table maker'
def t_saved_live_commands_use_original_range_readers():
    import copy
    tests={'native':dict(kind='live_minimal',file='legacy.py',entry='scene_restages',command='bridge: legacy.py scene_restages',reads=['legacy.py'],entry_exists=True),'offline':dict(kind='offline',command='python3 pure.py'),'optional':dict(kind='live_minimal',command='original optional exploration')}
    spec=dict(mod='LeaningScrub',scenes=[dict(name='original',module='saved.py',bars=['a'])])
    plan=dict(scenarios=[dict(name='original',runs=['native'],bars=['a'])])
    before=copy.deepcopy(tests);ns['bind_saved_live'](tests,spec,plan,lambda file,entry:(file,entry)==('saved.py','read'))
    row=tests['native'];assert (row['file'],row['entry'])==('saved.py','read'),row
    assert row['command']=='python3 src/RimMandrake/Utils/range_live.py visit LeaningScrub --game <free-game> --scene original',row
    assert row['range_scene']=='original' and row['entry_exists'] is True,row
    assert row['initial_pass_command']=='python3 src/RimMandrake/Utils/range_live.py rehearse LeaningScrub --game <free-game>',row
    assert row['original_entry']==dict(file='legacy.py',entry='scene_restages',command='bridge: legacy.py scene_restages'),row
    assert tests['offline']==before['offline'] and tests['optional']==before['optional']
    for mutate in ('unknown','duplicate','offline','bar_mismatch','missing_adapter'):
        bad=copy.deepcopy(plan);exists=lambda *args:True
        if mutate=='unknown':bad['scenarios'][0]['runs']=['unknown']
        if mutate=='duplicate':bad['scenarios'][0]['runs']=['native','native']
        if mutate=='offline':bad['scenarios'][0]['runs']=['offline']
        if mutate=='bar_mismatch':bad['scenarios'][0]['bars']=['wrong']
        if mutate=='missing_adapter':exists=lambda *args:False
        try:ns['bind_saved_live'](copy.deepcopy(before),spec,bad,exists)
        except ValueError:pass
        else:raise AssertionError('accepted invalid saved-live binding: '+mutate)
    print('saved live commands worst=0 legacy replays or malformed bindings; limit=0; cases=6')

def t_offline_scene_entries_run():
    plain = {'file':'check.py','entry':None}
    a = dict(plain,entry='scene_a')
    b = dict(plain,entry='scene_b')
    assert ns['offline_argv'](plain) == [sys.executable,'check.py']
    assert ns['offline_argv'](a) == [sys.executable,'check.py','scene_a']
    assert ns['offline_log_name'](a) != ns['offline_log_name'](b)
    import time
    with tempfile.TemporaryDirectory() as tmp:
        root=Path(tmp)
        (root/'check.py').write_text('import sys\nfrom pathlib import Path\nPath("ran.mark").write_text(sys.argv[1])\nprint(sys.argv[1:])\nsys.exit(int(sys.argv[1]))\n')
        ns.update(ROOT=root,VER=root,RUNS=root/'logs',subprocess=subprocess,time=time,
                  input_build=lambda t: 'after-command' if (root/'ran.mark').exists() else 'before-command')
        good=ns['run_offline'](dict(file='check.py',entry='0',command='python3 check.py 0'))
        (root/'ran.mark').unlink()
        red=ns['run_offline'](dict(file='check.py',entry='1',command='python3 check.py 1'))
        assert good.get('build')=='before-command' and good.get('command')=='python3 check.py 0', good
        assert red.get('build')=='before-command' and red.get('command')=='python3 check.py 1', red
        assert good['rc']==0 and good['result']=='PASS'
        assert red['rc']==1 and red['result']=='FAIL'
        assert good['log']!=red['log']
    print('table maker worst=0 omitted entries or log collisions; limit=0; cases=6')


def t_table_build_records_offline_scene_runs():
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        concept = root / "design/concepts/LeaningScrub"
        version = concept / "version"
        maker = version / "pilot_throwaway" / path.name
        maker.parent.mkdir(parents=True)
        maker.write_bytes(path.read_bytes())

        rimflow=root/'src/RimMandrake/rimflow'
        rimflow.mkdir(parents=True)
        (rimflow/'judge_certificate.py').write_text(
            'RUN_TIMEOUT_S=1973\ndef test_build(*args,**kw): return "fixture-build"\n'
            'def _csproj_compiles(root,project): return [project,project.removesuffix(".csproj")+".fixture.cs","src/RimMandrake/_Shared/SettingsKit/SettingsKitCore.cs"]\n')
        mod = root / "src/RimMandrake/LeaningScrub"
        mod.mkdir(parents=True)
        definitions=mod/'Defs/Fixture.xml';definitions.parent.mkdir();definitions.write_text('<Defs/>')
        for name in (
            'selftest_vine_crown_owner.py',
            'selftest_vine_draft_compile.py',
            'selftest_native_progress_scope.py',
            'selftest_saved_range.py',
            'selftest_saved_family_look.py',
            'selftest_saved_family_hooks.py',
            'selftest_ripple_range.py',
            'selftest_ripple_targeting.py',
            'selftest_ripple_native_compile.py',
            'selftest_vine_startup.py',
            'selftest_forms_timing.py',
            'selftest_crown_kernel.py',
            'selftest_sweetline_range.py',
            'selftest_loaded_payload_range.py',
            'selftest_native_hatcher_progress.py',
            'selftest_persistence_cycles.py',
            'selftest_vine_rooms_range.py',
            "selftest_weather_plain_range.py",
"selftest_home_routes_range.py",
"selftest_home_workload_range.py",
"selftest_home_growth_range.py",
"selftest_home_growth_observation.py",
"selftest_home_islands_range.py",
"selftest_home_wind_range.py",
"selftest_home_scene_range.py",
"selftest_loaded_map_flights.py",
"selftest_stall_forms_producer.py",
"selftest_ecology_range.py",
"selftest_fire_accountability_range.py",
"selftest_fire_family_range.py",
"selftest_home_walk_tap.py",
            'selftest_observer_scope.py',
            'selftest_sealed_runtime_repairs.py',
            'selftest_production_timing.py',
            'selftest_production_timing_compile.py',
            'selftest_terminal_damage_native.py',
            'selftest_observation_json.py',
            "selftest_observer_packaging.py",
            "selftest_home_walk_tap_native.py",
            "selftest_fire_observation.py",
            "selftest_fire_observation_compile.py",
            "selftest_colony_walk.py",
            "selftest_smother_proof_clock.py",
            "selftest_economy_capture.py",
            "selftest_economy_chronology.py",
            "selftest_runtime_observer_collection.py",
            "selftest_scene_log_guard.py",
            "selftest_scene_recovery.py",
            "selftest_thunderstep_base.py",
            "selftest_route_permission_runtime.py",
            "selftest_witness_runtime.py",
            "selftest_scrub_ecology_kernel.py",
            "selftest_stage3_removals.py",
            "selftest_healing_kernel.py",
            "selftest_economics.py",
            "selftest_leaningscrub.py",
            "selftest_leaningscrub_fauna_behaviours.py",
            "selftest_leaningscrub_gpt_fixes.py",
            "selftest_leaningscrub_shirrel_glide.py",
            "selftest_leaningscrub_site.py",
            "selftest_scrub_soundscape.py",
            "selftest_scrub_wildlife_zero_paths.py",
            "selftest_scrub_wind.py",
            "selftest_sweetline_shed_probe.py",
            "selftest_leaningscrub_fuzz.py",
            "lint_leaningscrub_defs.py",
            "selftest_stage3_batch.py",
            "selftest_edge_checks.py",
            "selftest_stall_forms_checks.py",
            "selftest_ecology_checks.py",
            "selftest_six_checks.py",
            "selftest_thorns_checks.py",
            "selftest_vines_checks.py",
            "selftest_wind_witness_checks.py",
        ):
            (mod / name).touch()

        texture_paths=[]
        for pool in ('RM_SweetlineTree','RM_SweetlineTrunk','RM_SweetlineCanopy'):
            texture=mod/'Textures/Things/Plant'/pool/(pool+'A.png')
            texture.parent.mkdir(parents=True)
            texture.touch()
            texture_paths.append(str(texture.relative_to(root)))
        subprocess.run(['git','init','-q'],cwd=root,check=True,capture_output=True)
        subprocess.run(['git','add','--',*texture_paths],cwd=root,check=True,capture_output=True)
        # An untracked image cannot alter a tracked build's declared reading surface.
        (mod/'Textures/Things/Plant/RM_SweetlineTree/untracked.png').touch()

        script = mod / "check.py"
        script.write_text(
            "import sys\n"
            "from pathlib import Path\n"
            "def scene_good():\n"
            "    print('scene_good ran')\n"
            "    return 0\n"
            "def scene_bad():\n"
            "    print('scene_bad ran')\n"
            "    return 1\n"
            "def scene_live():\n"
            "    Path('live-ran.mark').touch()\n"
            "sys.exit(globals()[sys.argv[1]]())\n"
        )
        scenes = [
            {"id": entry, "entry_point": f"{script.relative_to(root)}::{entry}",
             "requirement": ["observer"]}
            for entry in ("scene_good", "scene_bad")
        ]
        scenes.append({
            "id": "scene_live",
            "entry_point": f"{script.relative_to(root)}::scene_live",
            "requirement": ["live_observer"],
        })
        edge = mod / 'validation_edges.py'
        edge.write_text('def scene_shedding(t=None): pass\n')
        scenes.append({'id':'sc_shedding','entry_point':f'{edge.relative_to(root)}::scene_shedding',
                       'requirement':['live_observer']})
        ecology = mod / 'validation_ecology.py'
        ecology_kinds=('strangler','tree_landmark','tree_bank','surrik')
        ecology.write_text(''.join(f'def scene_{kind}(t=None): raise RuntimeError("live reader executed")\n'
                                   for kind in ecology_kinds))
        for kind in ecology_kinds:
            scenes.append({'id':'sc_'+kind,'entry_point':f'{ecology.relative_to(root)}::scene_{kind}',
                           'requirement':['live_observer']})
        six = mod / 'validation_six.py'
        six_kinds=('sworn','tree_shed','tree_scratch','tree_healing','tree_traces','tanglefuzz')
        six.write_text(''.join(f'def scene_{kind}(t=None): raise RuntimeError("live reader executed")\n'
                              for kind in six_kinds))
        for kind in six_kinds:
            scenes.append({'id':'sc_'+kind,'entry_point':f'{six.relative_to(root)}::scene_{kind}',
                           'requirement':['live_observer']})
        thorns = mod / 'validation_thorns.py'
        thorns_kinds=('twitcher','thornhold_quill','thornhold_den')
        thorns.write_text(''.join(f'def scene_{kind}(t=None): raise RuntimeError("live reader executed")\n'
                                  for kind in thorns_kinds))
        for kind in thorns_kinds:
            scenes.append({'id':'sc_'+kind,'entry_point':f'{thorns.relative_to(root)}::scene_{kind}',
                           'requirement':['live_observer']})
        vines = mod / 'validation_vines.py'
        vines_kinds=('vine_contact','walking','weeper')
        vines.write_text(''.join(f'def scene_{kind}(t=None): raise RuntimeError("live reader executed")\n'
                                  for kind in vines_kinds))
        for kind in vines_kinds:
            scenes.append({'id':'sc_'+kind,'entry_point':f'{vines.relative_to(root)}::scene_{kind}',
                           'requirement':['live_observer']})
        wind = mod / 'validation_wind_witness.py'
        wind.write_text('def scene_witness_observer(t=None): print("witness fixture ran")\n'
                        'def scene_wind_audio(t=None): raise RuntimeError("live reader executed")\n'
                        'def scene_vaporator(t=None): raise RuntimeError("live reader executed")\n'
                        'if __name__ == "__main__":\n import sys\n globals()[sys.argv[1]]()\n')
        for kind in ('wind_audio','vaporator','witness_observer'):
            scenes.append({'id':'sc_'+kind,'entry_point':f'{wind.relative_to(root)}::scene_{kind}',
                           'requirement':['observer' if kind=='witness_observer' else 'live_observer']})
        (mod / 'validation_economy_capture.py').write_text(
            "SUPPORTS = ('observer',)\ndef scene_economy_production_observer(t=None): raise RuntimeError('live reader executed')\n")
        for file, data in (
            (concept / "tree.json", {"leaves": [
                {"id": "observer", "tier_proposed": "offline"},
                {"id": "live_observer", "tier_proposed": "live_minimal"},
            ]}),
            (concept / "record.json", {"inventory": []}),
            (concept / "scenes.json", {"scenes": scenes}),
            (concept / "coverage_verdict.json", {"checklist": []}),
            (version / "locked_bars.json", {"ids": ["observer", "live_observer"]}),
        ):
            file.write_text(json.dumps(data))
        held = root / "design/RimMandrake/validation_holding/owner_look_defects_2026-11-12.md"
        held.parent.mkdir(parents=True)
        held.touch()

        completed = subprocess.run([sys.executable, str(maker)], cwd=root, capture_output=True, text=True)
        assert completed.returncode == 0, completed.stdout + completed.stderr
        table = json.loads((version / "test_table.json").read_text())
        native_tests={
            'T_OBSERVER_ABI': ('selftest_observer_packaging.py','Source/RM_StallFormsObservation.cs'),
            'T_HOME_WALK_NATIVE': ('selftest_home_walk_tap_native.py','Source/RM_HomeWalkTap.cs'),
            'T_FIRE_OBSERVATION': ('selftest_fire_observation.py','Source/RM_FireObservation.cs'),
            'T_FIRE_API': ('selftest_fire_observation_compile.py','Source/RM_FireObservation.cs'),
        }
        for tid,(filename,production) in native_tests.items():
            native=table['tests'][tid]
            assert native['command']=='python3 src/RimMandrake/LeaningScrub/'+filename,native
            assert 'src/RimMandrake/LeaningScrub/'+production in native['reads'],native
            assert native['runs_today']['ran'] is True and native['runs_today']['rc']==0,native
        expected_saved={'T_WEATHER_RANGE': 'selftest_weather_plain_range.py', 'T_HOME_ROUTES_RANGE': 'selftest_home_routes_range.py', 'T_HOME_WORKLOAD_RANGE': 'selftest_home_workload_range.py', 'T_HOME_GROWTH_RANGE': 'selftest_home_growth_range.py', 'T_HOME_GROWTH_OBSERVATION': 'selftest_home_growth_observation.py', 'T_HOME_ISLANDS_RANGE': 'selftest_home_islands_range.py', 'T_HOME_WIND_RANGE': 'selftest_home_wind_range.py', 'T_HOME_SCENE_RANGE': 'selftest_home_scene_range.py', 'T_LOADED_MAP_FLIGHTS': 'selftest_loaded_map_flights.py', 'T_STALL_FORMS_PRODUCER': 'selftest_stall_forms_producer.py', 'T_ECOLOGY_RANGE': 'selftest_ecology_range.py', 'T_FIRE_ACCOUNTABILITY': 'selftest_fire_accountability_range.py', 'T_FIRE_FAMILY': 'selftest_fire_family_range.py', 'T_HOME_WALK_TAP': 'selftest_home_walk_tap.py'}
        for tid,filename in expected_saved.items():
            saved=table['tests'][tid]
            assert saved['command']=='python3 src/RimMandrake/LeaningScrub/'+filename,saved
            assert len(saved['reads'])>1 and saved['runs_today']['rc']==0,saved
        abi=table['tests']['T_OBSERVER_ABI']
        assert 'src/RimMandrake/LeaningScrub/selftest_observer_readonly.py' in abi['reads'],abi
        assert 'src/RimMandrake/RimProperty/Source/RM_PropertyEvidenceObservation.cs' in abi['reads'],abi
        new_offline={
            'T_VINE_CROWN_OWNER': ('selftest_vine_crown_owner.py', {'vine_crown_owner.py','vine_rooms_range.py','vine_startup.py','Source/Kernel/RM_CrownMobKernel.cs'}),
            'T_VINE_NATIVE_API': ('selftest_vine_draft_compile.py', {'Source/RM_VineFormsObservation.cs','Source/RM_NativeProgressScope.cs','Source/Kernel/RM_ProgressScopeKernel.cs'}),
            'T_NATIVE_PROGRESS_SCOPE': ('selftest_native_progress_scope.py', {'Source/Kernel/RM_ProgressScopeKernel.cs','Source/SelfTest/ProgressCheck/Program.cs','Source/SelfTest/ProgressCheck/ProgressCheck.csproj'}),
            'T_SAVED_FAMILY_LOOK': ('selftest_saved_family_look.py', {'saved_family_look.py','saved_family_look_ranges.md'}),
            'T_SAVED_FAMILY_HOOKS': ('selftest_saved_family_hooks.py', {'saved_family_hooks.py','saved_family_frames.py','saved_family_hooks_ranges.md','saved_family_look.py','loaded_map_flights.py'}),
            'T_SAVED_RANGE': ('selftest_saved_range.py', {'saved_range.py','saved_range_ranges.md','fire_family_protocol.py','fire_family_range.py','loaded_payload_range.py','colony_walk_range.py','loaded_map_flights.py','ripple_range.py'}),
            'T_RIPPLE_RANGE': ('selftest_ripple_range.py', {'ripple_range.py','ripple_protocol.py','ripple_ranges.md','Source/RM_RippleObservation.cs','loaded_payload_range.py','stall_forms_producer.py','Source/Kernel/RM_RippleKernel.cs'}),
            'T_RIPPLE_TARGETING': ('selftest_ripple_targeting.py', {'Source/Kernel/RM_RippleTargetingKernel.cs','Source/RM_RippleTargeting.cs','Source/Kernel/RM_RippleKernel.cs'}),
            'T_RIPPLE_NATIVE_API': ('selftest_ripple_native_compile.py', {'Source/Kernel/RM_RippleTargetingKernel.cs','Source/RM_RippleTargeting.cs','Source/RM_RippleObservation.cs','Assemblies/RimMandrake.LeaningScrub.dll'}),
            'T_VINE_STARTUP': ('selftest_vine_startup.py', {'vine_startup.py','loaded_payload_range.py','collect_runtime_observers.py'}),
            'T_FORMS_TIMING': ('selftest_forms_timing.py', {'Source/Kernel/RM_FormsKernel.cs','Source/RM_VenomvineForms.cs','Source/RM_TwitcherLash.cs','Source/SelfTest/FormsTimingCheck/Program.cs','Source/SelfTest/FormsTimingCheck/Edge.cs','forms_timing_ranges.md'}),
            'T_CROWN_KERNEL': ('selftest_crown_kernel.py', {'Source/Kernel/RM_CrownMobKernel.cs','Source/RM_VenomvineRooms.cs','Source/SelfTest/CrownCheck/Program.cs','Source/SelfTest/CrownCheck/CrownCaller.cs'}),
            'T_SWEETLINE_RANGE': ('selftest_sweetline_range.py', {'sweetline_range.py','sweetline_ranges.md','ecology_range.py','check_six.py','check_ecology.py','stall_forms_producer.py','economy_capture.py','Source/RM_SweetlineObservation.cs','Source/Kernel/RM_ObservationJsonKernel.cs'}),
            'T_LOADED_PAYLOAD_RANGE': ('selftest_loaded_payload_range.py', {'loaded_payload_range.py','loaded_payload_protocol.py','loaded_payload_ranges.md','validation.py','fire_accountability_range.py','colony_walk_range.py','collect_runtime_observers.py','Source/RM_ProductionTimingObservation.cs'}),
            'T_NATIVE_HATCHER_PROGRESS': ('selftest_native_hatcher_progress.py', {'Defs/ThingDefs_Items/RM_Absorbed_Eggs.xml'}),
            'T_PERSISTENCE_CYCLES': ('selftest_persistence_cycles.py', {'persistence_cycles.py','persistence_protocol.py','prior_save_acquisition.py','persistence_ranges.md','loaded_payload_range.py','loaded_payload_protocol.py','sweetline_range.py','Source/RM_ProductionRetentionObservation.cs'}),
            'T_VINE_ROOMS_RANGE': ('selftest_vine_rooms_range.py', {'vine_rooms_range.py','vine_rooms_ranges.md','check_vines.py','home_workload_range.py','home_routes_range.py','Source/RM_VineFormsObservation.cs','Source/RM_NativeProgressScope.cs','Source/Kernel/RM_ProgressScopeKernel.cs'}),
        }
        for tid,(filename,reads) in new_offline.items():
            row=table['tests'][tid]
            assert row['command']=='python3 src/RimMandrake/LeaningScrub/'+filename,row
            assert {'src/RimMandrake/LeaningScrub/'+name for name in reads}.issubset(row['reads']), 'missing native/transitive input: '+tid
            assert row['runs_today']['ran'] is True and row['runs_today']['rc']==0,row
            assert all('*' not in p and '?' not in p for p in row['reads']), 'unexpanded read: '+tid
            if tid in ('T_SWEETLINE_RANGE','T_LOADED_PAYLOAD_RANGE','T_PERSISTENCE_CYCLES','T_VINE_ROOMS_RANGE'):
                assert str(definitions.relative_to(root)) in row['reads'],'native loaded-definition surface omitted: '+tid
        for tid in ('T_SAVED_RANGE','T_SAVED_FAMILY_LOOK','T_SAVED_FAMILY_HOOKS'):
            required={'design/concepts/LeaningScrub/version/range.json','design/concepts/LeaningScrub/record.json','design/concepts/LeaningScrub/version/test_table.json','design/concepts/LeaningScrub/version/judge_look_scenes.json','src/RimMandrake/rimflow/judge_beside.py','src/RimMandrake/rimflow/look_input_identity.py','src/RimMandrake/rimflow/report_cards.py'}
            assert required.issubset(table['tests'][tid]['reads']), 'saved-family actual contract inputs omitted: '+tid
        assert {'src/Directory.Build.props','src/Directory.Build.targets'}.issubset(table['tests']['T_NATIVE_PROGRESS_SCOPE']['reads']), 'native scope build properties omitted'
        assert 'src/RimMandrake/Utils/proof_restore_check.py' in table['tests']['T_VINE_ROOMS_RANGE']['reads'], 'actual settings-restore checker omitted'
        rebuilt=('T_OBSERVER_ABI','T_TERMINAL_OBSERVATION','T_HOME_WALK_NATIVE','T_CROWN_KERNEL','T_GPT_FIXES')
        native_fixture='src/RimMandrake/LeaningScrub/Source/RM_LeaningScrub.fixture.cs'
        for tid in rebuilt:
            reads=table['tests'][tid]['reads']
            assert native_fixture in reads and 'src/RimMandrake/_Shared/SettingsKit/SettingsKitCore.cs' in reads, 'entire compiled input selection missing: '+tid
        for source in ('Source/RM_ProductionTimingObservation.cs','Source/RM_ProductionRetentionObservation.cs','Source/RM_SweetlineObservation.cs','Source/Kernel/RM_ObservationJsonKernel.cs','Source/Kernel/RM_DamageObservationKernel.cs','Source/RM_VineFormsObservation.cs','Source/RM_NativeProgressScope.cs','Source/Kernel/RM_ProgressScopeKernel.cs'):
            assert 'src/RimMandrake/LeaningScrub/'+source in abi['reads'], 'ABI read missing: '+source
        for version in ('1.6.4871','1.7.5028'):
            assert f'/mnt/d/ClaudeWork/build/rimworld-source/{version}/Assembly-CSharp/RimWorld/CompHatcher.cs' in table['tests']['T_NATIVE_HATCHER_PROGRESS']['reads'], 'actual native incubation source not stamped'
        assert 'src/RimMandrake/LeaningScrub/selftest_crown_kernel.py' in table['tests']['T_GPT_FIXES']['reads'],'GPT check imports Crown without declaring it'
        print('offline registration worst=0 absent or incomplete native input sets; limit=0; cases='+str(len(new_offline)+len(rebuilt)+3))
        compiler_reads={'src/RimMandrake/Utils/winbuild.py','src/Directory.Build.targets','src/Directory.Build.props'}
        for tid in ('T_HEALING_KERNEL','T_ECONOMICS','T_FUZZ'):
            assert compiler_reads.issubset(table['tests'][tid]['reads']), 'compiled evidence omits build tool inputs: '+tid
        assert table['tests']['T_REMOVALS'].get('whole_why'), 'cross-mod resurrection scan has no whole-unit reason'
        production=table['tests']['sc_economy_production_observer']
        assert production['entry_exists'] and production['runs_today']['ran'] is False, production
        observer=next(b for b in table['bars'] if b['id']=='observer')
        assert 'sc_economy_production_observer' in observer['supports'], observer
        edge_test=table['tests']['sc_shedding']
        assert edge_test['command']=='python3 src/RimMandrake/LeaningScrub/validation_edges.py scene_shedding',edge_test
        assert edge_test['entry_exists'] is True and edge_test['runs_today']['ran'] is False,edge_test
        ecology_reads={
            'src/RimMandrake/LeaningScrub/check_ecology.py',
            'src/RimMandrake/LeaningScrub/validation_ecology.py',
            'design/concepts/LeaningScrub/scenes.json',
            'design/concepts/LeaningScrub/version/judge_look_scenes.json',
            'src/RimMandrake/LeaningScrub/Defs/ThingDefs_Plants/RM_SweetlineTree.xml',
            'src/RimMandrake/LeaningScrub/Defs/ThingDefs_Races/RM_LeaningScrubFauna.xml',
            'src/RimMandrake/rimflow/judge_beside.py',
            'src/RimMandrake/LeaningScrub/Source/RM_VenomvineFourForms.cs',
            'src/RimMandrake/LeaningScrub/Source/RM_GenStep_SweetlineTrees.cs',
            'src/RimMandrake/LeaningScrub/Source/RM_SweetlineStation.cs',
            'src/RimMandrake/LeaningScrub/Source/RM_SweetlineScratching.cs',
            'src/RimMandrake/LeaningScrub/Source/RM_Ripple.cs',
            'src/RimMandrake/LeaningScrub/Source/RM_RunwayBloom.cs',
            'src/RimMandrake/LeaningScrub/Defs/JobDefs/RM_SweetlineScratching.xml',
            'src/RimMandrake/BiomesShell/Source/RM_Canopy.cs',
            'src/RimMandrake/CreatureBehaviors/Source/RM_CompSandSwim.cs',
            'src/RimMandrake/CreatureBehaviors/Source/RM_SandSwimKernel.cs',
        } | set(texture_paths)
        for kind in ecology_kinds:
            ecology_test=table['tests']['sc_'+kind]
            assert ecology_test['command']==f'python3 src/RimMandrake/LeaningScrub/validation_ecology.py scene_{kind}',ecology_test
            assert ecology_test['entry_exists'] is True and ecology_test['runs_today']['ran'] is False,ecology_test
            assert ecology_reads.issubset(ecology_test['reads']), ecology_test
            assert not any('untracked' in p or '*' in p for p in ecology_test['reads']), ecology_test
        ecology_offline=table['tests']['T_ECOLOGY_CHECKS']
        assert ecology_reads.issubset(ecology_offline['reads']), ecology_offline
        assert ecology_offline['runs_today']['ran'] is True and ecology_offline['runs_today']['rc']==0, ecology_offline
        six_reads={
            'src/RimMandrake/LeaningScrub/check_six.py',
            'src/RimMandrake/LeaningScrub/validation_six.py',
            'src/RimMandrake/LeaningScrub/Source/RM_SweetlineStation.cs',
            'src/RimMandrake/LeaningScrub/Source/RM_SweetlineScratching.cs',
            'src/RimMandrake/LeaningScrub/Source/RM_VenomvineForms.cs',
            'src/RimMandrake/LeaningScrub/Defs/ThingDefs_Plants/RM_SweetlineTree.xml',
            'design/concepts/LeaningScrub/scenes.json',
            'design/concepts/LeaningScrub/version/judge_look_scenes.json',
            'src/RimMandrake/rimflow/judge_beside.py',
        }
        for kind in six_kinds:
            test=table['tests']['sc_'+kind]
            assert test['command']==f'python3 src/RimMandrake/LeaningScrub/validation_six.py scene_{kind}',test
            assert test['entry_exists'] is True and test['runs_today']['ran'] is False,test
            assert six_reads.issubset(test['reads']),test
        six_offline=table['tests']['T_SIX_CHECKS']
        assert six_reads.issubset(six_offline['reads']),six_offline
        assert six_offline['runs_today']['ran'] is True and six_offline['runs_today']['rc']==0,six_offline
        thorns_reads={
            'src/RimMandrake/LeaningScrub/check_thorns.py',
            'src/RimMandrake/LeaningScrub/validation_thorns.py',
            'src/RimMandrake/LeaningScrub/Source/RM_TwitcherLash.cs',
            'src/RimMandrake/LeaningScrub/Source/RM_ScrubDens.cs',
            'src/RimMandrake/LeaningScrub/Source/Kernel/RM_FormsKernel.cs',
            'src/RimMandrake/LeaningScrub/Defs/DamageDefs/RM_LeaningScrub_FaunaDamage.xml',
            'design/concepts/LeaningScrub/scenes.json',
            'design/concepts/LeaningScrub/version/judge_look_scenes.json',
            'src/RimMandrake/rimflow/judge_beside.py',
        }
        for kind in thorns_kinds:
            test=table['tests']['sc_'+kind]
            assert test['command']==f'python3 src/RimMandrake/LeaningScrub/validation_thorns.py scene_{kind}',test
            assert test['kind']=='live_minimal' and test['entry_exists'] is True,test
            assert test['runs_today']['ran'] is False,test
            assert thorns_reads.issubset(test['reads']),test
            assert not any('*' in p for p in test['reads']),test
        thorns_offline=table['tests']['T_THORNS_CHECKS']
        assert thorns_reads.issubset(thorns_offline['reads']),thorns_offline
        assert thorns_offline['runs_today']['ran'] is True and thorns_offline['runs_today']['rc']==0,thorns_offline
        vines_reads={
            'src/RimMandrake/LeaningScrub/check_vines.py',
            'src/RimMandrake/LeaningScrub/validation_vines.py',
            'src/RimMandrake/EnvironmentalHazards/Source/MapComponent_ContactVenom.cs',
            'src/RimMandrake/EnvironmentalHazards/Source/RM_MapComponent_BodySizeBarrier.cs',
            'src/RimMandrake/LeaningScrub/Source/RM_VenomvineForms.cs',
            'src/RimMandrake/LeaningScrub/Source/RM_VenomvineFourForms.cs',
            'design/concepts/LeaningScrub/scenes.json',
            'design/concepts/LeaningScrub/version/judge_look_scenes.json',
            'src/RimMandrake/rimflow/judge_beside.py',
        }
        for kind in vines_kinds:
            test=table['tests']['sc_'+kind]
            assert test['command']==f'python3 src/RimMandrake/LeaningScrub/validation_vines.py scene_{kind}',test
            assert test['kind']=='live_minimal' and test['entry_exists'] is True,test
            assert test['runs_today']['ran'] is False,test
            assert vines_reads.issubset(test['reads']),test
        vines_offline=table['tests']['T_VINES_CHECKS']
        assert vines_reads.issubset(vines_offline['reads']),vines_offline
        assert vines_offline['runs_today']['ran'] is True and vines_offline['runs_today']['rc']==0,vines_offline
        wind_offline=table['tests']['T_WIND_WITNESS_CHECKS']
        assert wind_offline['runs_today']['rc']==0,wind_offline
        for kind in ('wind_audio','vaporator','witness_observer'):
            test=table['tests']['sc_'+kind]
            assert test['entry_exists'] is True,test
            assert test['kind']==('offline' if kind=='witness_observer' else 'live_minimal'),test
            assert test['runs_today']['ran'] is (kind=='witness_observer'),test
            assert 'src/RimMandrake/LeaningScrub/witness_observer.py' in wind_offline['reads']
            assert 'src/RimMandrake/LeaningScrub/check_wind_audio.py' in wind_offline['reads']
            if kind!='vaporator':assert test['command']==f'python3 src/RimMandrake/LeaningScrub/validation_wind_witness.py scene_{kind}',test
            else:assert test['command'].startswith('bridge: '),test
        assert 'src/RimMandrake/LeaningScrub/witness_observer.py' in table['tests']['sc_witness_observer']['reads']
        assert 'src/RimMandrake/LeaningScrub/check_wind_audio.py' in table['tests']['sc_wind_audio']['reads']
        assert 'src/RimMandrake/LeaningScrub/check_injections.py' in table['tests']['sc_vaporator']['reads']
        live = table["tests"]["scene_live"]
        assert live["kind"] == "live_minimal", live
        assert not (root / "live-ran.mark").exists(), "live scene executed during table construction"
        assert live["runs_today"]["ran"] is False, live
        logs = []
        for entry, rc, result in (("scene_good", 0, "PASS"), ("scene_bad", 1, "FAIL")):
            run = table["tests"][entry]["runs_today"]
            assert run["ran"] is True, f"{entry} was not executed during table construction"
            assert (run["rc"], run["result"]) == (rc, result), run
            log = Path(run["log"])
            assert gzip.decompress(log.read_bytes()).decode().strip() == f"{entry} ran", run
            logs.append(log)
        assert logs[0] != logs[1], logs
        print(f"table build worst=0 missing, incorrect, or unexpected scene runs; limit=0; cases={len(scenes)}")


def t_offline_output_is_lossless_compressed():
    import time
    with tempfile.TemporaryDirectory() as tmp:
        root=Path(tmp)
        expected_out='observation Ω\n'*10000
        expected_err='stderr detail line\n'
        (root/'check.py').write_text(
            'import sys\n'
            'print('+repr(expected_out)+',end="")\n'
            'print('+repr(expected_err)+',end="",file=sys.stderr)\n'
        )
        ns.update(ROOT=root,VER=root,RUNS=root/'logs',subprocess=subprocess,time=time,input_build=lambda t:'build')
        reading=ns['run_offline'](dict(file='check.py',entry=None,command='python3 check.py'))
        path=Path(reading['log'])
        assert path.suffix=='.gz', 'full offline output is stored as uncompressed tracked text'
        with gzip.open(path,'rt',encoding='utf-8') as stream:
            assert stream.read()==expected_out+expected_err, 'compressed evidence lost stdout/stderr output'
        assert reading['rc']==0 and reading['result']=='PASS'
        # A current certified uncompressed text log is copied losslessly to gzip when reused, keeping the original text.
        old_log=root/'logs'/'legacy_certified.txt'
        old_text='certified prior output Ω\nfinal line\n'
        old_log.write_text(old_text,encoding='utf-8')
        stamp=dict(ran=True,rc=0,result='PASS',command='python3 check.py',build='build',log=str(old_log))
        (root/'test_table.json').write_text(json.dumps({'tests':{'legacy':{'runs_today':stamp}}}),encoding='utf-8')
        reused=ns['run_offline'](dict(id='legacy',file='check.py',entry=None,command='python3 check.py'))
        assert reused.get('reused') is True, reused
        packed=Path(reused['log'])
        assert packed==Path(str(old_log)+'.gz') and packed.suffix=='.gz', reused
        assert gzip.decompress(packed.read_bytes()).decode('utf-8')==old_text, 'reused gzip copy lost bytes'
        assert old_log.is_file() and old_log.read_text(encoding='utf-8')==old_text, 'original text log must remain in place'
    timeout_cases=(
        (b'partial observation \xce\xa9\n',b'stderr failure detail\n','partial observation Ω\nstderr failure detail\n'),
        ('partial text\n','stderr text\n','partial text\nstderr text\n'),
        (None,None,''),
        (b'invalid \xff\n',b'err \xfe\n','invalid �\nerr �\n'),
    )
    with tempfile.TemporaryDirectory() as tmp:
        root=Path(tmp)
        (root/'check.py').touch()
        deadlines=[]
        for stdout,stderr,wanted in timeout_cases:
            def timed_out(argv, **kw):
                deadlines.append(kw['timeout'])
                raise subprocess.TimeoutExpired(argv,kw['timeout'],output=stdout,stderr=stderr)
            fake=types.SimpleNamespace(run=timed_out,TimeoutExpired=subprocess.TimeoutExpired)
            ns.update(ROOT=root,VER=root,RUNS=root/'logs',subprocess=fake,time=time,
                      input_build=lambda t:'timeout-build')
            reading=ns['run_offline'](dict(file='check.py',entry=None,command='python3 check.py'))
            assert reading['rc']=='timeout' and reading['result']=='FAIL',reading
            assert gzip.decompress(Path(reading['log']).read_bytes()).decode('utf-8')==wanted,reading
        assert deadlines==[1973]*len(timeout_cases),deadlines
    ns['subprocess']=subprocess
    print('table evidence worst=0 lost output channels or shorter deadlines; limit=0; cases=6')


def t_certified_runs_are_reused():
    assert 'certified_run' in ns, 'table rebuild discards current certified runs'
    test=dict(id='scene',file='check.py',entry='0',command='python3 check.py 0',reads=['check.py'])
    stamp=dict(ran=True,rc=0,result='PASS',command=test['command'],build='current')
    table={'tests':{'scene':{'runs_today':stamp}}}
    assert ns['certified_run'](test,table,lambda t:'current')==stamp
    assert ns['certified_run'](test,table,lambda t:'changed') is None
    assert ns['certified_run'](dict(test,command='another command'),table,lambda t:'current') is None
    red_stamp=dict(stamp,rc=1)
    assert ns['certified_run'](test,{'tests':{'scene':{'runs_today':red_stamp}}},lambda t:'current') is None
    import time
    with tempfile.TemporaryDirectory() as tmp:
        root=Path(tmp)
        (root/'check.py').write_text('from pathlib import Path\nPath("executed.mark").write_text("ran")\n')
        (root/'test_table.json').write_text(json.dumps(table))
        ns.update(ROOT=root,VER=root,RUNS=root/'logs',subprocess=subprocess,time=time,input_build=lambda t:'current')
        reused=ns['run_offline'](test)
        assert {k:reused.get(k) for k in stamp}==stamp and reused.get('reused') is True, reused
        assert not (root/'executed.mark').exists(), 'a certified unchanged command executed again'
        ns['input_build']=lambda t:'changed'
        rerun=ns['run_offline'](test)
        assert (root/'executed.mark').exists() and rerun.get('build')=='changed' and rerun['result']=='PASS', rerun
    print('certified run reuse worst=0 stale or repeated runs; limit=0; cases=6')


def main():
    t_offline_output_is_lossless_compressed()
    t_certified_runs_are_reused()
    t_offline_scene_entries_run()
    t_saved_live_commands_use_original_range_readers()
    t_table_build_records_offline_scene_runs()
    return 0


if __name__ == "__main__":
    sys.exit(main())
