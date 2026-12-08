"""Liberty depth-9 ordering bench (4 workers next to Ampersand's 8)."""
import os, subprocess, sys
W = ("liberty_order=1 liberty_w_hs=425 liberty_w_block=117 liberty_w_dn=295 liberty_w_fh=-33 liberty_w_th=478 "
     "liberty_w_nb_h=377 liberty_w_bh=-149 liberty_w_dome=-978 liberty_w_extra=200 liberty_w_give_climb=-283 "
     "liberty_w_give_win=-416 liberty_w_dome_block=1000 liberty_w_b_near_ally=227 liberty_w_b_near_enemy=-16 "
     "liberty_w_up_steps=202 liberty_w_enemy_dist=-228")
os.environ["LIBERTY_WORKERS"] = "4"
args = ["cheap", W,
        "cheap_ev4", W + " liberty_eval_depth=4 liberty_eval_w=430",
        "cheap_ev3", W + " liberty_eval_depth=3 liberty_eval_w=430",
        "fiesta_ev4", "liberty_order=1 liberty_w_hs=800 liberty_w_block=981 liberty_w_dn=2200 liberty_eval_depth=4 liberty_eval_w=4914"]
sys.exit(subprocess.call([sys.executable, "sweep.py", "9"] + args))
