"""Raw value head of a Davi network (no search) on lab position files, side to move's view, -1..1.
Mirrors Davi's engine encode_board (engine/src/evaluation.h, 40 planes): heights 0-3, my/opp
workers 4-5, Gray-to-move 6, Athena ban 7, my god 8+g / opp god 18+g (old ten gods), new Apollo /
Hermes on 36-39, phase plane 28 (move) or 35 (Prometheus pre-move at turn start), empty context.
Usage: python nn_values.py MODEL.pt POSITIONS.txt OUT.txt"""
import sys

import numpy as np
import torch

GOD = {**{str(d): d for d in range(10)}, "A": 10, "H": 11}


def encode(positions):
    x = np.zeros((len(positions), 40, 25), dtype=np.float32)
    for i, p in enumerate(positions):
        gray_tm = p[50] == "0"
        me, opp = ("G", "B") if gray_tm else ("B", "G")
        for s in range(25):
            h = int(p[2 * s])
            if h >= 1:
                x[i, h - 1, s] = 1
            o = p[2 * s + 1]
            if o == me:
                x[i, 4, s] = 1
            elif o == opp:
                x[i, 5, s] = 1
        if gray_tm:
            x[i, 6] = 1
        if p[53] == "1":
            x[i, 7] = 1
        g_gray, g_blue = GOD[p[51]], GOD[p[52]]
        my, op = (g_gray, g_blue) if gray_tm else (g_blue, g_gray)
        x[i, 8 + my if my < 10 else 36 + (my - 10)] = 1
        x[i, 18 + op if op < 10 else 38 + (op - 10)] = 1
        x[i, 35 if my == 9 else 28] = 1
    return x.reshape(-1, 40, 5, 5)


def main():
    model = torch.jit.load(sys.argv[1], map_location="cuda").eval()
    pos = [l.split()[0] for l in open(sys.argv[2]) if l.strip()]
    out = []
    with torch.no_grad():
        for a in range(0, len(pos), 4096):
            xb = torch.from_numpy(encode(pos[a:a + 4096])).cuda()
            v = model(xb)[1].float().reshape(-1)
            out.append((torch.sigmoid(v) * 2 - 1).cpu().numpy())
    np.savetxt(sys.argv[3], np.concatenate(out), fmt="%.6f")


if __name__ == "__main__":
    main()
