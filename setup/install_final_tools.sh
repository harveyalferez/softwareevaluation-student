#!/usr/bin/env bash
# Tools for the final exam (Milestones 5-8). Run after install_tools.sh, inside tmux.
set -x
ROOT="$HOME/Projects/softwareevaluation"
source "$HOME/miniforge3/etc/profile.d/conda.sh"; conda activate softeval
export NVM_DIR="$HOME/.nvm"; source "$NVM_DIR/nvm.sh"
# 1. Python: the stand-in application, tracing, and the evaluation frameworks
pip install -q "fastapi" "uvicorn[standard]" "langfuse>=3" "deepeval" "ragas" "langchain-ollama" "langchain-community" "datasets" "rapidfuzz" "ipywidgets"
# 2. Promptfoo (red-teaming), telemetry off
npm install -g promptfoo
# 3. Models: the application's chat model, an alternative chat model, the judge, the embedding model
for m in llama3.2:3b gemma3:4b qwen2.5:7b nomic-embed-text; do ollama pull $m; done
# 4. Langfuse (self-hosted, Docker Compose)
mkdir -p "$ROOT/evaluation/langfuse"
curl -fsSL https://raw.githubusercontent.com/langfuse/langfuse/main/docker-compose.yml -o "$ROOT/evaluation/langfuse/docker-compose.yml"
cd "$ROOT/evaluation/langfuse" && docker compose pull
echo "INSTALL-FINAL DONE"
