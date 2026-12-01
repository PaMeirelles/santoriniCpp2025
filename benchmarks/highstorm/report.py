import csv
from hashlib import file_digest
from html import escape
from io import StringIO
import json
from pathlib import Path
import statistics

root = Path('build-highstorm')
result = root / 'results'
data = json.loads((result / 'logloss.json').read_text(encoding='utf-8'))
timing = json.loads((result / 'search-pairs.json').read_text(encoding='utf-8'))
micro = json.loads((result / 'micro.json').read_text(encoding='utf-8'))
micro_suite = json.loads((result / 'micro-reservation.json').read_text(encoding='utf-8'))
manifest = json.loads((root / 'Paladini_12.0.0_Highstorm.build.json').read_text(encoding='utf-8-sig'))
assert len(timing) == 119 and len(micro) == 10
names = ('Blitz 11.1.1', 'Highstorm 12.0.0')


def table(headers, content):
    return '<div class="scroll"><table><thead><tr>' + ''.join(f'<th>{escape(str(h))}</th>' for h in headers) + \
        '</tr></thead><tbody>' + ''.join('<tr>' + ''.join(f'<td>{escape(str(c))}</td>' for c in row) + '</tr>'
                                        for row in content) + '</tbody></table></div>'


def format_range(interval):
    return f'{interval[0]:+.6f} to {interval[1]:+.6f}'


def group_row(label, group):
    return (label, group['positions'], group['games'], group['trapped_positions'],
            f"{group['static']['blitz']:.6f}", f"{group['static']['highstorm']:.6f}",
            f"{group['static']['delta']:+.6f}", format_range(group['static']['interval']),
            f"{group['q']['blitz']:.6f}", f"{group['q']['highstorm']:.6f}",
            f"{group['q']['delta']:+.6f}", format_range(group['q']['interval']))


groups = (('All held-out positions','all'),('Atlas on either side','atlas'),('Neither side has Atlas','no_atlas'),
          ('Atlas as Gray','atlas_gray'),('Atlas as Blue','atlas_blue'),('Trapped worker at root','trapped'))
summary_table = table(
    ('Group','Positions','Games','Trapped roots','Blitz static','Highstorm static','Static change',
     'Static 95% interval','Blitz q','Highstorm q','Q change','Q 95% interval'),
    [group_row(label,data['groups'][key]) for label,key in groups])


def fixed(values):
    valid = [r for r in values if r['blitz']['depth'] == r['highstorm']['depth'] and
             not r['blitz']['timeout'] and not r['highstorm']['timeout']]
    seconds = [sum(r[name]['microseconds'] for r in valid)/1e6 for name in ('blitz','highstorm')]
    nodes = [sum(r[name]['nodes'] for r in valid) for name in ('blitz','highstorm')]
    ratios = [r['highstorm']['microseconds']/r['blitz']['microseconds'] for r in valid]
    return dict(requested=len(values), equal_depth=len(valid), both_at_target=sum(
        r['blitz']['depth']==r['depth'] for r in valid), seconds=seconds,nodes=nodes,
        median_ratio=statistics.median(ratios), timeout=[sum(r[name]['timeout'] for r in values)
        for name in ('blitz','highstorm')], move_changes=sum(r['blitz']['move']!=r['highstorm']['move'] for r in valid))


timings = {'all':fixed(timing),
           'atlas':fixed([r for r in timing if 'Atlas' in (r['gray'],r['blue'])]),
           'no_atlas':fixed([r for r in timing if 'Atlas' not in (r['gray'],r['blue'])])}
timing_table=table(('Group','Same-depth pairs','Blitz seconds','Highstorm seconds','Total time change',
                    'Median pair time change','Reported node change','Blitz / Highstorm timeouts'),
    [(label, f"{m['equal_depth']}/{m['requested']}", *(f'{s:.2f}' for s in m['seconds']),
      f"{m['seconds'][1]/m['seconds'][0]-1:+.2%}", f"{m['median_ratio']-1:+.2%}",
      f"{m['nodes'][1]/m['nodes'][0]-1:+.2%}",f"{m['timeout'][0]} / {m['timeout'][1]}")
     for label,key in [('All','all'),('Atlas','atlas'),('No Atlas','no_atlas')] for m in [timings[key]]])
rates = [[m[key][1]/m[key][0] for m in micro] for key in ('blitz-probe.exe','highstorm-probe.exe')]
ratios = [b/a for a,b in zip(*rates)]
micro_result=dict(blitz_ns=statistics.median(rates[0]), highstorm_ns=statistics.median(rates[1]),
                  paired_median=statistics.median(ratios),
                  paired_range=[min(ratios),max(ratios)], evaluations=micro[0]['blitz-probe.exe'][0])

matchup_headers = ('Gray','Blue','Positions','Games','Trapped roots','Blitz static','Highstorm static',
                   'Static change','Blitz q','Highstorm q','Q change','Q change with same calibration')
def matchup_row(r):
    return (r['gray'],r['blue'],r['positions'],r['games'],r['trapped_positions'],f"{r['static']['blitz']:.6f}",
            f"{r['static']['highstorm']:.6f}",f"{r['static']['delta']:+.6f}",f"{r['q']['blitz']:.6f}",
            f"{r['q']['highstorm']:.6f}",f"{r['q']['delta']:+.6f}",f"{r['q']['shared_fit_delta']:+.6f}")

matchups=sorted(data['matchups'],key=lambda r:(r['q']['delta'],r['gray'],r['blue']))
atlas_table = table(matchup_headers,[matchup_row(r) for r in matchups if 'Atlas' in (r['gray'],r['blue'])])
all_table = table(matchup_headers,[matchup_row(r) for r in matchups])
raw=StringIO()
writer=csv.writer(raw)
writer.writerow(matchup_headers)
writer.writerows(matchup_row(r) for r in matchups)
csv_json=json.dumps(raw.getvalue()).replace('<',r'\u003c')

with open(root / 'highstorm-probe.exe','rb') as handle:
    high_probe=file_digest(handle,'sha256').hexdigest()
with open(root / 'blitz-probe.exe','rb') as handle:
    base_probe=file_digest(handle,'sha256').hexdigest()
exe_sha=manifest['sha256'][manifest['name']+'.exe']
atlas_delta=data['groups']['atlas']['q']['delta']
all_delta=data['groups']['all']['q']['delta']
slow=timings['atlas']['seconds'][1]/timings['atlas']['seconds'][0]-1
atlas_pairs = [r for r in timing if 'Atlas' in (r['gray'],r['blue']) and
               r['blitz']['depth'] == r['highstorm']['depth'] and
               not (r['blitz']['timeout'] or r['highstorm']['timeout'])]
largest = max(atlas_pairs,key=lambda r:r['highstorm']['microseconds']-r['blitz']['microseconds'])
without = [(s-largest[e]['microseconds']/1e6) for s,e in zip(timings['atlas']['seconds'],('blitz','highstorm'))]
report=f"""<!doctype html>
<html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Paladini Highstorm 12.0.0 · Offline results</title>
<style>
:root{{color-scheme:light;--ink:#18313c;--muted:#46616b;--stroke:#cde0e4;--paper:#fff;--bg:#f1f6f7;--teal:#0b6760}}
*{{box-sizing:border-box}}body{{max-width:1250px;margin:auto;padding:30px clamp(15px,4vw,55px);background:var(--bg);color:var(--ink);font:16px/1.55 system-ui,sans-serif}}
h1{{font-size:clamp(31px,5vw,51px);line-height:1.08;letter-spacing:-.04em;margin:0 0 10px}}
h2{{font-size:24px;letter-spacing:-.02em;margin:0 0 8px}}p{{margin:0 0 12px}}.muted{{color:var(--muted)}}
section,details{{background:var(--paper);padding:clamp(13px,2vw,23px);border:1px solid var(--stroke);border-radius:14px;margin:17px 0}}
.scroll{{overflow-x:auto}}table{{width:100%;border-collapse:collapse;white-space:nowrap;font-variant-numeric:tabular-nums;font-size:14px}}
th,td{{border-bottom:1px solid var(--stroke);text-align:right;padding:6px 9px}}th{{color:var(--muted)}}
th:first-child,td:first-child,th:nth-child(2),td:nth-child(2){{text-align:left}}
tr:nth-child(even){{background:#f7faf9}}summary{{cursor:pointer;font-weight:700;margin-bottom:8px}}
button{{cursor:pointer;font:inherit;border:1px solid #9ebfbc;background:#e8f4f0;color:var(--teal);border-radius:7px;padding:5px 10px}}
code{{white-space:normal;overflow-wrap:anywhere}}
</style>
<main>
<h1>Paladini 12.0.0 Highstorm</h1>
<p class="muted">Offline comparison with Blitz 11.1.1</p>
<section>
<h2>Held-out log loss</h2>
<p>Lower is better. Root q-search log loss changed by {all_delta:+.6f} nats overall and {atlas_delta:+.6f} with Atlas on either side. Both 95% intervals include zero.</p>
{summary_table}
<p>On position 16, static and q-search both move from +194 to −281. The entire static change is the dome-trapped worker on e1.</p>
</section>
<section>
<h2>Atlas matchups</h2>
<p>Gray and Blue retain their ordered roles. The table is ordered by the change in q-search log loss, most improved first. Few games contribute trapped positions, so individual matchup results are descriptive.</p>
{atlas_table}
</section>
<details><summary>All 100 ordered matchups</summary><p><button id="csv">Download matchup CSV</button></p>{all_table}</details>
<section>
<h2>Timing</h2>
<p>Median static evaluation cost was {micro_result['blitz_ns']:.2f} ns for Blitz and {micro_result['highstorm_ns']:.2f} ns for Highstorm. The median paired change was {micro_result['paired_median']-1:+.2%}.</p>
{timing_table}
<p>Atlas search time rose {slow:+.2%} in total across same-depth positions. Reported nodes are from the last completed iteration and timing includes all iterations. Shared early mate stops count when the completed depths match. The largest timing change was {largest['gray']} vs {largest['blue']}, {largest['blitz']['microseconds']/1e6:.2f} s to {largest['highstorm']['microseconds']/1e6:.2f} s. Across the other Atlas pairs, total time changed {without[1]/without[0]-1:+.2%}.</p>
</section>
<details>
<summary>Method and build provenance</summary>
<p>The only engine behavior change is to score a worker zero if all adjacent squares are domes. The check runs inside the existing support-neighbor loop. The engine passed all 76 unit tests.</p>
<p>Value data come from 1,050 normal-result replay games. The 28,259 full-state D4 classes retain original orientations, ordered gods, side to move and Athena’s restriction. There were {data['training']:,} calibration positions and {data['groups']['all']['positions']:,} held-out positions. Starting-position D4 classes are disjoint across calibration and test. The labels are the recorded game winners.</p>
<p>The static score and full-window root q-search score are mapped to probabilities by separate logistic fits for each engine and scoring method. Scores are divided by 1,000 and clipped to [−4, +4] before calibration. The same-calibration column uses the Blitz fit for both engines. Overall, that gives static and q-search changes of {data['groups']['all']['static']['shared_fit_delta']:+.6f} and {data['groups']['all']['q']['shared_fit_delta']:+.6f} nats. The 95% intervals resample canonical starting-position groups with replacement while holding calibration fixed.</p>
<p>Search timing used 119 fresh D4-distinct positions and the 60-second replay study’s clock-limited modal depths for each ordered matchup. Six parallel workers used the same six-second thinking limit per search. Matched pairs required both searches to finish without a timeout at the same depth. The search sample concentrates on Atlas by taking two positions for every Atlas matchup and one for every other matchup.</p>
<p>Evaluation timing used {len(micro_suite['positions']):,} separate D4-distinct replay boards, with boards parsed before timing, one warm-up pair, and ten alternating-order pairs pinned to logical CPU {micro_suite['core']}. Each timed build/round performed {micro_result['evaluations']:,} evaluations. The paired range was {micro_result['paired_range'][0]-1:+.2%} to {micro_result['paired_range'][1]-1:+.2%}.</p>
<p>Highstorm source <code>{manifest['source_commit']}</code><br>Executable SHA-256 <code>{exe_sha}</code><br>Diagnostic executable SHA-256 <code>{high_probe}</code></p>
<p>Blitz source <code>{manifest['baseline_commit']}</code><br>Released executable SHA-256 <code>{manifest['baseline_executable_sha256']}</code><br>Timing executable SHA-256 <code>{base_probe}</code></p>
</details>
</main>
<script>
const csv = {csv_json};
document.getElementById('csv').onclick = () => {{
  const url=URL.createObjectURL(new Blob([csv],{{type:'text/csv;charset=utf-8'}}));
  const a=document.createElement('a');
  a.href=url;
  a.download='highstorm-12.0.0-matchups.csv';
  a.click();
  setTimeout(()=>URL.revokeObjectURL(url),1000);
}};
</script></html>"""
output = Path(r'C:\Personal assistant\projects\santorini-game-engine\output\highstorm-12.0.0-offline.html')
output.write_text(report,encoding='utf-8')
(result/'timing-summary.json').write_text(json.dumps(dict(micro=micro_result,search=timings),indent=2),encoding='utf-8')
print(output)
print(json.dumps(dict(micro=micro_result,search=timings),indent=2))
