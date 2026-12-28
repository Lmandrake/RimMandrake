import json, rows2 as Q
R = Q.R
keep = [r for r in R.rows + R.nodef if 'SunStill' in r['id'] or r['id'] in ('fwpic_IceMelter_Scrapper_east', 'fwpic_IceMelter_Industrial_east', 'fwpic_IceMelter_Futuristic_east')]
for r in keep:
    r['id'] += '_r2'
    if 'IceMelter' in r['id']: r['prompt'] = r['prompt'].replace('Draw only one bench.', 'There is no perspective: the two long sides are upright and parallel, and the bench is exactly as wide at the top of the picture as at the bottom. Draw only one bench.')
json.dump([r for r in keep if 'target_def' in r], open(f'{R.W}/rows5_def.json', 'w'), indent=1); json.dump([r for r in keep if 'target_def' not in r], open(f'{R.W}/rows5_nodef.json', 'w'), indent=1); print(len(keep))
