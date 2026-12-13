#!/usr/bin/env bash
# Rebuild and execute the final-exam notebooks 05-08 from a clean evidence folder.
# Run inside tmux:  bash ~/Projects/softwareevaluation/setup/run_final_clean.sh
set -e
ROOT="$HOME/Projects/softwareevaluation"
source "$HOME/miniforge3/etc/profile.d/conda.sh"; conda activate softeval
cd "$ROOT/setup"
for b in build_nb05.py build_nb06.py build_nb07.py build_nb08.py; do python "$b"; done
echo "--- resetting the final-exam evidence (Langfuse data and the midterm results are kept)"
rm -rf "$ROOT/evaluation/m5" "$ROOT/evaluation/m6" "$ROOT/evaluation/m7" "$ROOT/evaluation/m8" "$ROOT/evaluation/results/final"
rm -rf "$ROOT/app/askit/data"
bash "$ROOT/setup/run_notebooks.sh" 05 06 07 08
echo "=== final notebooks executed $(date)" | tee -a "$ROOT/evaluation/logs/run_notebooks.log"
