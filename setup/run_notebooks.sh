#!/usr/bin/env bash
# Execute the course notebooks in place (outputs are saved inside the .ipynb files).
# Usage: run_notebooks.sh 00 01 ...   (prefixes of the notebook file names)
# Meant to be run inside tmux:  tmux new -s myjob  ->  bash setup/run_notebooks.sh 00 01 02 03 04
ROOT="$HOME/Projects/softwareevaluation"
source "$HOME/miniforge3/etc/profile.d/conda.sh"; conda activate softeval
source "$HOME/.nvm/nvm.sh" >/dev/null
cd "$ROOT/notebooks"
mkdir -p "$ROOT/evaluation/logs"
for prefix in "$@"; do
  nb=$(ls ${prefix}_*.ipynb | head -1)
  echo "=== $(date '+%F %T') executing $nb" | tee -a "$ROOT/evaluation/logs/run_notebooks.log"
  start=$(date +%s)
  if jupyter nbconvert --to notebook --execute --inplace --ExecutePreprocessor.timeout=3600 \
       --ExecutePreprocessor.kernel_name=softeval "$nb" >> "$ROOT/evaluation/logs/run_${prefix}.log" 2>&1; then
    echo "=== OK   $nb ($(( $(date +%s) - start ))s)" | tee -a "$ROOT/evaluation/logs/run_notebooks.log"
  else
    echo "=== FAIL $nb ($(( $(date +%s) - start ))s) - see evaluation/logs/run_${prefix}.log" | tee -a "$ROOT/evaluation/logs/run_notebooks.log"
    exit 1
  fi
done
