"""Liberty follow-up: merged climber+quiet ordering with fitted killer bonus (probe2.exe), depth 9."""
import os, subprocess, sys
M = ("liberty_order=1 liberty_merge=1 liberty_w_hs=389 liberty_w_block=110 liberty_w_dn=158 liberty_w_fh=7 "
     "liberty_w_th=183 liberty_w_nb_h=230 liberty_w_bh=-90 liberty_w_dome=-508 liberty_w_extra=111 "
     "liberty_w_give_climb=-196 liberty_w_give_win=-311 liberty_w_dome_block=591 liberty_w_b_near_ally=141 "
     "liberty_w_b_near_enemy=8 liberty_w_up_steps=121 liberty_w_enemy_dist=-142 liberty_w_killer=1000")
ME = ("liberty_order=1 liberty_merge=1 liberty_w_hs=37 liberty_w_block=42 liberty_w_dn=28 liberty_w_fh=-126 "
      "liberty_w_th=234 liberty_w_nb_h=145 liberty_w_bh=-48 liberty_w_dome=-334 liberty_w_extra=112 "
      "liberty_w_give_climb=-219 liberty_w_give_win=-541 liberty_w_dome_block=1000 liberty_w_b_near_ally=91 "
      "liberty_w_b_near_enemy=40 liberty_w_up_steps=47 liberty_w_enemy_dist=-137 liberty_w_killer=896")
os.environ.setdefault("LIBERTY_WORKERS", "4")
os.environ["LIBERTY_EXE"] = "probe2.exe"
args = ["merged", M,
        "merged_ev4", ME + " liberty_eval_depth=4 liberty_eval_w=173",
        "merged_ev3", ME + " liberty_eval_depth=3 liberty_eval_w=173"]
sys.exit(subprocess.call([sys.executable, "sweep.py", "9"] + args))
