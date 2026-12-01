"""Compare Highstorm and Blitz offline on frozen replay positions."""
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
import csv
import json
import os
from pathlib import Path
import random
import subprocess
import sys

import numpy as np
from scipy.optimize import minimize
from scipy.special import expit

ROOT = Path(r'C:\Personal assistant\projects\santorini-game-engine')
REPLAY = Path(r'C:\Users\rafae\AppData\Local\Temp\santorini-eval-disagreements-20261127\scored.json')
DEPTHS = Path(r'C:\workspace\santorini-paladini-flush\benchmarks\flush-critical-depths\input-critical-depths.csv')
RESULTS = Path('build-highstorm/results')
BLITZ = Path('build-highstorm/blitz-probe.exe').resolve()
HIGHSTORM = Path('build-highstorm/highstorm-probe.exe').resolve()
COMPILER_RUNTIME = r'C:\Program Files\JetBrains\CLion 2024.3.1.1\bin\mingw\bin'
GODS = ('Apollo', 'Artemis', 'Athena', 'Atlas', 'Demeter', 'Hephaestus',
        'Hermes', 'Minotaur', 'Pan', 'Prometheus')

sys.path.insert(0, str(ROOT / 'experiments/starting-position-probe'))
from board_symmetry import canonical_key

NEIGHBORS = [[j for j in range(25) if j != i and
              max(abs(i // 5-j // 5), abs(i % 5-j % 5)) == 1] for i in range(25)]


def save(name, value):
    (RESULTS / name).write_text(json.dumps(value, indent=2), encoding='utf-8')


def load_data():
    data = json.loads(REPLAY.read_text(encoding='utf-8'))
    rows = data['rows']
    keys = [canonical_key(r['position']) for r in rows]
    assert len(set(keys)) == len(keys)
    assert all(key == row['key'] for key, row in zip(keys, rows))
    return rows, data['games']


def probe(executable, mode, rows, *options):
    env = os.environ.copy()
    env['PATH'] = COMPILER_RUNTIME + os.pathsep + env.get('PATH', '')
    out = subprocess.run([executable, mode, *options], input='\n'.join(rows) + '\n',
                         capture_output=True, text=True, check=True, env=env).stdout.splitlines()
    if mode != 'micro':
        assert len(out) == len(rows), (len(out), len(rows))
    return out


def expected_delta(position):
    heights = [int(c) for c in position[:50:2]]
    change = 0
    traps = 0
    for i, side in enumerate(position[1:50:2]):
        if side != 'N' and all(heights[j] == 4 for j in NEIGHBORS[i]):
            center = 50 * (4-abs(i//5-2)-abs(i%5-2))
            change += (-1 if side == 'G' else 1) * (center + [0,100,475,425][heights[i]])
            traps += 1
    return (change if position[50] == '0' else -change), traps


def fit(points, y):
    x = np.clip(np.asarray(points) / 1000, -4, 4)
    y = np.asarray(y)
    def obj(theta):
        z = theta[0] + theta[1]*x
        return np.mean(np.logaddexp(0, z) - y*z), np.array([np.mean(expit(z)-y), np.mean(x*(expit(z)-y))])
    fit = minimize(obj, [0, 2], jac=True, bounds=[(None, None), (0, None)])
    if not fit.success:
        raise RuntimeError(fit.message)
    return fit.x


def loss(score, y, fit_params):
    intercept, slope = fit_params
    z = intercept + slope*np.clip(np.asarray(score)/1000, -4, 4)
    return np.logaddexp(0, z)-y*z


def boot_delta(delta, groups):
    _, group = np.unique(groups, return_inverse=True)
    counts = np.bincount(group)
    if len(counts) < 2:
        return [None, None]
    sums = np.bincount(group, weights=delta)
    rng = np.random.default_rng(261127)
    samples = rng.integers(len(counts), size=(1500, len(counts)))
    boots = sums[samples].sum(axis=1) / counts[samples].sum(axis=1)
    return np.quantile(boots, [.025, .975]).tolist()


def values(rows, games):
    reservations = [dict(position=r['position'], key=r['key']) for r in rows]
    save('values-reservation.json', dict(build=str(HIGHSTORM), depth=0, positions=reservations))
    positions = [r['position'] for r in rows]
    result = [tuple(map(int, line.split())) for line in probe(HIGHSTORM, 'values', positions)]
    for row, (static, q, nodes) in zip(rows, result):
        delta, traps = expected_delta(row['position'])
        assert static == row['static'] + delta, (row['position'], row['static'], static, delta)
        row.update(new_static=static, new_q=q, new_q_nodes=nodes, traps=traps)
    original = np.array([[r['static'], r['q']] for r in rows])
    updated = np.array([[r['new_static'], r['new_q']] for r in rows])
    y = np.array([r['won'] for r in rows], dtype=float)
    train = np.array([r['calibrate'] for r in rows])
    game_ids = np.array([r['game_id'] for r in rows])
    game_to_opening = {key:canonical_key(game['frames'][0]) for key, game in games.items()}
    openings = np.array([game_to_opening[key] for key in game_ids])
    assert not (set(openings[train]) & set(openings[~train]))
    labels = np.array([r['position'][51:53] for r in rows])
    trap = np.array([bool(r['traps']) for r in rows])
    flags = [original[:,0] != updated[:,0], original[:,1] != updated[:,1]]
    fits = [[fit(values[train,i],y[train]) for values in (original,updated)] for i in range(2)]
    losses = [[loss(values[:,i],y,theta) for values,theta in zip((original,updated), modes)]
              for i,modes in enumerate(fits)]
    shared = [loss(updated[:,i],y,fits[i][0])-losses[i][0] for i in range(2)]

    def summarize(mask):
        mask = np.asarray(mask) & ~train
        n = int(mask.sum())
        output = dict(positions=n, games=len(set(game_ids[mask])), opening_classes=len(set(openings[mask])),
                      trapped_positions=int(trap[mask].sum()))
        for i, name in enumerate(('static','q')):
            a,b=[scores[mask] for scores in losses[i]]
            output[name]=dict(blitz=float(a.mean()), highstorm=float(b.mean()), delta=float((b-a).mean()),
                              changed=int(flags[i][mask].sum()), shared_fit_delta=float(shared[i][mask].mean()),
                              interval=boot_delta(b-a,openings[mask]))
        return output

    groups = dict(all=summarize(np.ones(len(rows),dtype=bool)),
                  atlas=summarize(np.array(['3' in pair for pair in labels])),
                  no_atlas=summarize(np.array(['3' not in pair for pair in labels])),
                  atlas_gray=summarize(np.array([pair[0]=='3' for pair in labels])),
                  atlas_blue=summarize(np.array([pair[1]=='3' for pair in labels])),
                  trapped=summarize(trap), q_changed=summarize(flags[1]))
    per = []
    for a,gray in enumerate(GODS):
        for b,blue in enumerate(GODS):
            per.append(dict(gray=gray,blue=blue,**summarize(labels == f'{a}{b}')))
    payload=dict(groups=groups, matchups=per, positions=len(rows), training=int(train.sum()),
                 fits=np.asarray(fits).tolist(),
                 sample_position=next({k:r[k] for k in ['position','static','new_static','q','new_q']}
                     for r in rows if r['position']=='2N4N1B4N2G1N0N4N4N4N4N4N4N2N3N1N2N4N1B3N0N1G0N0N0N0130'))
    save('logloss.json',payload)
    with (RESULTS / 'value-pairs.csv').open('w',encoding='utf-8',newline='') as out:
        keys=['position','key','game_id','ply','calibrate','won','static','new_static','q','new_q','q_nodes','new_q_nodes','traps']
        writer=csv.DictWriter(out,fieldnames=keys,extrasaction='ignore')
        writer.writeheader()
        writer.writerows(rows)
    print(json.dumps(groups),flush=True)


def prior_classes():
    paths = list((ROOT / 'experiments/spires-aspiration-2026-11-27').rglob('*searches*.jsonl'))
    paths += [Path(r'C:\workspace\santorini-paladini-flush\benchmarks\flush-critical-depths\reservation.json')]
    import re
    boards=set()
    for p in paths:
        for match in re.finditer(r'(?<![0-9A-Z])(?:[0-4][NGB]){25}[01][0-9]{2}[01](?![0-9A-Z])',
                                 p.read_text(encoding='utf-8-sig')):
            boards.add(canonical_key(match[0]))
    return boards


def search(rows, games):
    from re import findall
    targets={}
    with DEPTHS.open(encoding='utf-8-sig',newline='') as handle:
        for r in csv.DictReader(handle):
            median=float(r['clock_limited_median_depth'])
            modal=[int(i) for i in findall(r'\d+',r['clock_limited_modal_depth'])]
            targets[r['gray_god'],r['blue_god']]=min(modal, key=lambda d:(abs(d-median),d))
    prior=prior_classes()
    rng=random.Random(12261127)
    pool=defaultdict(list)
    for r in rows:
        pos=r['position']
        if r['key'] not in prior and not r['calibrate'] and 8 <= r['ply'] <= len(games[r['game_id']]['moves'])-6:
            pool[pos[51:53]].append(r)
    selected=[]
    for i,gray in enumerate(GODS):
        for j,blue in enumerate(GODS):
            key=f'{i}{j}'
            options=pool[key]
            rng.shuffle(options)
            if i==3 or j==3:
                choice=[next(r for r in options if r['position'][50]==side) for side in '01']
            else:
                choice=options[:1]
            for r in choice:
                selected.append(dict(position=r['position'],key=r['key'],game=r['game_id'],
                                     gray=gray,blue=blue,depth=targets[gray,blue],side=r['position'][50]))
    assert len({r['key'] for r in selected}) == len(selected) == 119
    rng.shuffle(selected)
    save('search-reservation.json',dict(excluded_prior_classes=len(prior), builds=[str(BLITZ),str(HIGHSTORM)], positions=selected))
    print('Reserved',len(selected),'fresh fixed-depth positions',flush=True)

    def run_batch(job):
        index, batch = job
        requests=[f"{r['depth']} {r['position']}" for r in batch]
        runs = [BLITZ,HIGHSTORM] if index%2==0 else [HIGHSTORM,BLITZ]
        pair = {exe:probe(exe,'search',requests) for exe in runs}
        for r,a,b in zip(batch,pair[BLITZ],pair[HIGHSTORM]):
            for label,line in [('blitz',a),('highstorm',b)]:
                depth,score,nodes,micros,timeout,move=line.split()
                r[label]=dict(depth=int(depth),score=int(score),nodes=int(nodes),microseconds=int(micros),
                              timeout=bool(int(timeout)),move=move)
        return batch

    batches=[selected[i:i+5] for i in range(0,len(selected),5)]
    finished=[]
    with ThreadPoolExecutor(max_workers=6) as executor:
        for number,batch in enumerate(executor.map(run_batch,enumerate(batches)),1):
            finished.extend(batch)
            save('search-pairs.json',finished)
            if number%4==0:
                print('Search pairs completed',len(finished),flush=True)
    print('All search pairs completed',len(finished),flush=True)


def micro(rows, games):
    rng=random.Random(1200)
    import psutil

    proc = psutil.Process()
    core = proc.cpu_affinity()[-1]
    proc.cpu_affinity([core])
    bench = []
    seen = {r['key'] for r in rows}
    archive = ROOT / 'experiments/blitz-vanilla-300s-2026-11-18/games.jsonl'
    source = [json.loads(line) for line in archive.read_text(encoding='utf-8-sig').splitlines()]
    rng.shuffle(source)
    for game in source:
        if abs(game['result']) != 1:
            continue
        for frame in game['searches'][3::3]:
            pos = frame['position']
            key = canonical_key(pos)
            if key not in seen:
                seen.add(key)
                bench.append(pos)
        if len(bench) >= 1024:
            break
    bench = bench[:1024]
    assert len(bench) == 1024
    rng.shuffle(bench)
    save('micro-reservation.json',dict(positions=bench,builds=[str(BLITZ),str(HIGHSTORM)],core=core))
    observations = []
    for repeat in range(11):
        order=[BLITZ,HIGHSTORM] if repeat%2==0 else [HIGHSTORM,BLITZ]
        pair={exe.name:list(map(int,probe(exe,'micro',bench,'4500')[0].split())) for exe in order}
        if repeat:
            observations.append(pair)
    save('micro.json',observations)
    print('Microbenchmark complete',len(bench),'replay boards',flush=True)


if __name__=='__main__':
    RESULTS.mkdir(exist_ok=True)
    rows,games=load_data()
    {'values':values,'search':search,'micro':micro}[sys.argv[1]](rows,games)
