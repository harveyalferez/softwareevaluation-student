#!/usr/bin/env bash
# Installs every tool used in the CPTE 343 midterm notebooks (Milestones 1-4).
# User-level only: no sudo needed. Safe to re-run.
set -uo pipefail
ROOT="$HOME/Projects/softwareevaluation"
LOG="$ROOT/evaluation/logs/install.log"
exec > >(tee -a "$LOG") 2>&1
echo "=== install started $(date) ==="

source "$HOME/miniforge3/etc/profile.d/conda.sh"
if ! conda env list | grep -q '^softeval '; then
  conda create -y -n softeval python=3.12
fi
conda activate softeval
pip install --upgrade pip
pip install jupyterlab ipykernel nbconvert nbclient papermill \
  pandas numpy matplotlib openpyxl scikit-learn requests ollama \
  playwright pytest pytest-playwright axe-playwright-python \
  scancode-toolkit-mini
python -m ipykernel install --user --name softeval --display-name "Python (softeval)"
python -m playwright install chromium
echo "--- scancode check"; scancode --version || echo "SCANCODE FAILED"

echo "--- npm tools"
source "$HOME/.nvm/nvm.sh"
npm install -g lighthouse @sonar/scan
lighthouse --version

echo "--- docker images"
for img in neosmemo/memos:26.11.3 sonarqube:community ghcr.io/zaproxy/zaproxy:stable \
           aquasec/trivy:latest grafana/k6:latest semgrep/semgrep:latest; do
  docker pull "$img"
done

echo "--- ollama models"
ollama pull qwen2.5-coder:7b
ollama pull qwen2.5vl:7b

echo "--- source code of the target application"
if [ ! -d "$ROOT/evaluation/target/memos" ]; then
  git clone --depth 1 --branch v26.11.3 https://github.com/usememos/memos.git "$ROOT/evaluation/target/memos" \
  || git clone --depth 1 --branch 26.11.3 https://github.com/usememos/memos.git "$ROOT/evaluation/target/memos"
fi
echo "=== install finished $(date) ==="
