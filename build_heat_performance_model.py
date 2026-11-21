#!/usr/bin/env python3
"""Build a first-order heat MPI model from existing project CSVs and logs.

No MPI execution. The network model uses historical Part 0 ping-pong data;
observed multi-node timings may come from a different network.
"""
import csv
import math
import re
import statistics
from collections import defaultdict
from pathlib import Path

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

ROOT = Path('results')
OUT = ROOT / 'part4'
LOGS = OUT / 'strong_scaling'
STEPS = 500


def csv_rows(path):
    with path.open(newline='') as f:
        return list(csv.DictReader(f))


def timings(path, method, p, n):
    found = []
    if not path.exists():
        return found
    for line in path.read_text(errors='replace').splitlines():
        if not line.startswith(f'decomp={method} '):
            continue
        d = dict(re.findall(r'([A-Za-z_][A-Za-z_0-9]*)=([^\s]+)', line))
        if (d.get('P'), d.get('N'), d.get('steps')) != (str(p), str(n), str(STEPS)):
            continue
        try:
            t = float(d['t_total'])
            if t > 0 and math.isfinite(t):
                found.append((t, d))
        except (KeyError, ValueError):
            pass
    return found


serial = {int(r['N']): float(r['median_seconds'])
          for r in csv_rows(OUT / 'serial_node1_summary.csv')}
network = {r['pair']: r for r in csv_rows(ROOT / 'network_summary.csv')}


def transport(pair):
    r = network[pair]
    ts = float(r['estimated_latency_ms']) / 1000.0
    bw = float(r['estimated_bandwidth_MBps'])
    if not (math.isfinite(ts) and ts >= 0 and math.isfinite(bw) and bw > 0):
        raise ValueError(f'Unusable latency/bandwidth for {pair}: {r}')
    return ts, 1 / (bw * 1_000_000)  # seconds per byte


local = transport('node1-node1')
remote = [transport(pair) for pair in ('node1-node2', 'node1-node3', 'node2-node3')]
remote_ts = statistics.median(x[0] for x in remote)
remote_tw = statistics.median(x[1] for x in remote)

# Actual measurements from finished summary CSVs.
observed = {}
for n in (512, 2048):
    f = OUT / f'strong_n{n}_summary.csv'
    if not f.exists():
        raise FileNotFoundError(f'Missing {f}; run your earlier strong-scaling analysis')
    for row in csv_rows(f):
        method, p = row['method'], int(row['P'])
        placement = row['placement'].lower()
        placement = 'local' if p == 1 else ('slot' if placement == 'slot' else 'node')
        observed[(n, p, method, placement)] = (float(row['median_s']), 3)

# N=8192 is deliberately incomplete: include only verified 3-trial groups.
for p in range(1, 7):
    for method in ('strips', 'blocks'):
        for place in (('local',) if p == 1 else ('node', 'slot')):
            all_trials = []
            for trial in (1, 2, 3):
                f = LOGS / f'n8192_p{p}_{method}_{place}_trial{trial}.log'
                status = Path(str(f) + '.exit')
                if not status.exists() or status.read_text().strip() != '0':
                    continue
                matches = timings(f, method, p, 8192)
                if len(matches) == 1:
                    all_trials.append(matches[0][0])
            if len(all_trials) == 3:
                observed[(8192, p, method, place)] = (statistics.median(all_trials), 3)


def block_dims(n, p, placement):
    # Use topology actually printed by solver, not a guessed square grid.
    if n == 512:
        candidates = [LOGS / f'p{p}_blocks_LAN_trial1.log']
    else:
        candidates = [LOGS / f'n{n}_p{p}_blocks_{placement}_trial{i}.log'
                      for i in (1, 2, 3)]
    for f in candidates:
        for _, d in timings(f, 'blocks', p, n):
            if 'Px' in d and 'Py' in d:
                return int(d['Px']), int(d['Py'])
    if p == 1:
        return 1, 1
    raise ValueError(f'Cannot determine Px, Py for N={n}, P={p}, {placement}')


def prediction(n, p, method, placement, fast_cluster=False):
    comp = serial[n] / p
    if p == 1:
        return comp
    # Node placement crosses machines; slot P=2 stays on Node1.
    same_vm = placement == 'slot' and p == 2
    ts, tw = local if same_vm else (remote_ts, remote_tw)
    if fast_cluster and not same_vm:
        ts = 1e-6  # Hypothetical cluster: 1 microsecond, unchanged measured bandwidth.
    if method == 'strips':
        rounds = 1 if p == 2 else 2
        comm_per_step = rounds * (ts + 8 * (n + 1) * tw)
    else:
        px, py = block_dims(n, p, placement)
        # Busiest rank: up to 2 neighbours along each active direction.
        x_neighbors = min(2, px - 1)
        y_neighbors = min(2, py - 1)
        row_bytes = 8 * (math.ceil((n - 1) / px) + 2)
        col_bytes = 8 * (math.ceil((n - 1) / py) + 2)
        comm_per_step = (y_neighbors * (ts + row_bytes * tw) +
                         x_neighbors * (ts + col_bytes * tw))
    return comp + STEPS * comm_per_step


OUT.mkdir(parents=True, exist_ok=True)
results = []
for (n, p, method, place), (measured, num_trials) in sorted(observed.items()):
    pred = prediction(n, p, method, place)
    ideal = prediction(n, p, method, place, fast_cluster=True)
    results.append({
        'N': n, 'P': p, 'method': method, 'placement': place,
        'trials': num_trials, 'measured_median_s': measured,
        'predicted_historical_network_s': round(pred, 8),
        'predicted_1us_latency_s': round(ideal, 8),
        'model_to_measurement_ratio': round(pred / measured, 5),
    })

csv_path = OUT / 'model_vs_measured.csv'
with csv_path.open('w', newline='') as f:
    w = csv.DictWriter(f, fieldnames=results[0].keys())
    w.writeheader()
    w.writerows(results)

for n in (512, 2048, 8192):
    plt.figure(figsize=(10, 6))
    for method in ('strips', 'blocks'):
        for place in ('node', 'slot'):
            sub = [r for r in results if r['N'] == n and r['method'] == method
                   and (r['placement'] == place or r['P'] == 1)]
            sub.sort(key=lambda r: r['P'])
            if not sub:
                continue
            label = f'{method} {place}'
            plt.plot([r['P'] for r in sub], [r['measured_median_s'] for r in sub],
                     marker='o', label=label + ' measured')
            plt.plot([r['P'] for r in sub],
                     [r['predicted_historical_network_s'] for r in sub],
                     linestyle='--', label=label + ' model')
    plt.yscale('log')
    plt.xticks(range(1, 7))
    plt.xlabel('MPI processes')
    plt.ylabel('Full-run runtime, seconds (log scale)')
    plt.title(f'N={n}: measured vs historical-network model')
    plt.grid(alpha=0.2)
    plt.legend(fontsize=7, ncol=2)
    plt.tight_layout()
    plt.savefig(OUT / f'model_vs_measured_n{n}.png', dpi=180)
    plt.close()

print('Historical network parameters (estimated):')
print(f'  Same-VM ts={local[0]*1000:.6f} ms, tw={local[1]:.3e} s/byte')
print(f'  Cross-VM median ts={remote_ts*1000:.3f} ms, tw={remote_tw:.3e} s/byte')
print(f'Saved {len(results)} complete configurations to {csv_path}')
print('Saved plots for N=512, 2048 and 8192.')
print('CAUTION: Historical ping-pong network != later bridged-LAN measurements.')
print('Incomplete N=8192 P=5 blocks and P=6 are omitted, not invented.')

