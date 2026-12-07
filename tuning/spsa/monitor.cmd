@echo off
rem Regenerate the Fiesta up/level heatmap and open it.
set PY=C:\Users\rafae\PycharmProjects\santoriniMediator\.venv\Scripts\python.exe
set DIR=C:\santorini\worktrees\crimson\tuning\spsa
set OUT=%DIR%\runs\fiesta_split.png
"%PY%" "%DIR%\plot_fiesta_split.py" --out "%OUT%" && start "" "%OUT%"
"%PY%" "%DIR%\plot_fiesta_gods.py" --out "%DIR%\runs\fiesta_gods.png" && start "" "%DIR%\runs\fiesta_gods.png"
