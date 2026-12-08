"""Sweeps-only report for a round robin: a start pair counts only when one setting won it with both
colours; split pairs are dropped. Per pairing: sweeps won-lost,
sweep share with a 90% Wilson interval, and a one-sided sign-test p-value for the later setting.
Usage: python sweeps_report.py RUN [RUN ...] [--only s1,s2]  (--only: pairings between these settings only)"""
import json
import math
import sys
from collections import defaultdict
from pathlib import Path


def wilson(w, n, z=1.645):
    if n == 0:
        return 0.0, 1.0
    p = w / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return c - h, c + h


def sign_p(w, n):
    """P(X >= w) for X ~ Binomial(n, 1/2)."""
    return sum(math.comb(n, k) for k in range(w, n + 1)) / 2 ** n if n else 1.0


def main():
    args = sys.argv[1:]
    only = None
    if "--only" in args:
        i = args.index("--only"); only = set(args[i + 1].split(",")); del args[i:i + 2]

    sw = defaultdict(lambda: [0, 0])     # (a, b) -> [a sweeps, b sweeps]
    splits = defaultdict(int)
    order, total = [], 0
    seen = set()
    for run in args:
        for line in (Path(run) / "pairs.jsonl").read_text(encoding="utf-8").splitlines():
            if not line.strip():
                continue
            r = json.loads(line)
            key = (r["start"], r["a"], r["b"])
            if key in seen or (only and not {r["a"], r["b"]} <= only):
                continue
            seen.add(key)
            total += 1
            for s in (r["a"], r["b"]):
                if s not in order:
                    order.append(s)
            g1, g2 = r["scores"]
            if g1 == g2 == 1:
                sw[(r["a"], r["b"])][0] += 1
            elif g1 == g2 == 0:
                sw[(r["a"], r["b"])][1] += 1
            else:
                splits[(r["a"], r["b"])] += 1
    n_sw = sum(a + b for a, b in sw.values())
    print(f"{total} pairs, {n_sw} sweeps ({n_sw / max(total, 1):.0%}), splits dropped")
    # Each pairing from the later setting's side (vs the base first), sweeps won-lost.
    keys = sorted(set(sw) | set(splits), key=lambda k: (order.index(k[0]), order.index(k[1])))
    for a, b in keys:
        wa, wb = sw[(a, b)]
        n = wa + wb
        lo, hi = wilson(wb, n)
        print(f"  {b} vs {a}: sweeps {wb}-{wa} ({wb / max(n, 1):.1%}, 90% [{lo:.0%}, {hi:.0%}]), "
              f"splits {splits[(a, b)]} dropped, one-sided p {sign_p(wb, n):.3f}")


if __name__ == "__main__":
    main()
