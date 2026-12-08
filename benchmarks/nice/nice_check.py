"""Static eval of nice.exe with athena_climb_stm 1 / athena_climb_wait 1000 minus Fiesta's equals the
Python climb-square count (athena_climb_fit.feats, Gray's view) on every fresh-set position."""
import subprocess, sys
from pathlib import Path
import numpy as np
sys.path.insert(0, str(Path(__file__).parent))
from athena_climb_fit import feats, LAB
F = LAB / "fresh"
pos = [l.split()[0] for l in (F / "positions.txt").read_text().splitlines() if l.strip()]
def static(opts):
    inp = "".join(f"setoption name {k} value {v}\n" for k, v in opts) + "".join(f"position {p}\nevalq\n" for p in pos) + "quit\n"
    out = subprocess.run([sys.argv[1]], input=inp, capture_output=True, text=True).stdout
    return np.array([int(l.split()[2]) for l in out.splitlines() if l.startswith("info static")])
d = static([("athena_climb_stm", 1), ("athena_climb_wait", 1000)]) - static([])
f = feats(F)

sgn = 1
expect = sgn * (f["nsq_stm"] + 1000 * f["nsq_wait"])
bad = np.flatnonzero(d != expect)
print(f"{len(pos)} positions, changed {np.count_nonzero(d)}, mismatches {len(bad)}")
for i in bad[:5]: print(pos[i], d[i], expect[i])
