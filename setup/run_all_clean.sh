#!/usr/bin/env bash
# Rebuild the notebooks, reset the demo application and the evidence folder, and execute notebooks 00-04.
# Run inside tmux:  tmux new -s myjob  ->  bash ~/Projects/softwareevaluation/setup/run_all_clean.sh
set -e
ROOT="$HOME/Projects/softwareevaluation"
source "$HOME/miniforge3/etc/profile.d/conda.sh"; conda activate softeval
cd "$ROOT/setup"
for b in build_nb0*.py; do python "$b"; done
echo "--- resetting the application and the evidence (source code, install log and SonarQube are kept)"
docker rm -f -v memos memos-perf memos-scan >/dev/null 2>&1 || true
docker volume rm memos-data memos-perf-data >/dev/null 2>&1 || true
rm -rf "$ROOT/evaluation/m0" "$ROOT/evaluation/m1" "$ROOT/evaluation/m2" "$ROOT/evaluation/m3" "$ROOT/evaluation/m4" \
       "$ROOT/evaluation/results" "$ROOT/evaluation/logs/llm_calls.jsonl" "$ROOT/evaluation/logs/run_0"*.log
: > "$ROOT/evaluation/logs/run_notebooks.log"
bash "$ROOT/setup/run_notebooks.sh" 00 01 02 03 04
echo "=== all notebooks executed $(date)" | tee -a "$ROOT/evaluation/logs/run_notebooks.log"
