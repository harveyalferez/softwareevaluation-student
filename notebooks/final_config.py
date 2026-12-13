"""
CPTE 343 - Software Evaluation - shared configuration for the FINAL-exam notebooks (Milestones 5-8).

Every final-exam notebook starts with `from final_config import *`.

  * SECTION 1 describes the AI-based application under evaluation. The class demo is AskIT
    (app/askit), a small RAG assistant; for your final exam, point it to the instructor-provided
    application. This is the ONLY section you must edit.
  * SECTION 2 selects the local models used AS EVALUATION TOOLS (judges, vision).
  * SECTION 3 configures Langfuse (tracing, Milestone 6).
  * SECTION 4 defines where the evidence is stored (separate from the midterm's results).
  * SECTION 5 contains helpers:
      start_ai_app() / stop_ai_app()   start or stop the application (as a background process)
      ask_app()                        send one question to the application's API -> dict
      save_measurement()               store a measured value for a criterion of the FINAL plan
      langfuse_observations()          read traces (observations) back from Langfuse
  The midterm helpers (sh, ask_llm, wait_for_http, run_in_thread, banner, milestone_dir) are re-exported.
"""
from __future__ import annotations

import datetime as _dt
import json
import os
import signal
import subprocess
import sys
import time
from pathlib import Path

from course_config import (EVAL_DIR, EXAMPLES_DIR, LLM_LOG, LOG_DIR, NOTEBOOK_DIR, OLLAMA_HOST, PROJECT_DIR,  # noqa: F401
                           TEXT_MODEL, VISION_MODEL, ask_llm, banner, milestone_dir, run_in_thread, sh, wait_for_http,
                           which)

# ---------------------------------------------------------------------------
# SECTION 1 - The AI-based application under evaluation        >>> ADAPT <<<
# ---------------------------------------------------------------------------
AI_APP_NAME = "AskIT"
AI_APP_VERSION = "1.0.0"
AI_APP_DESCRIPTION = ("AskIT is the virtual assistant of the IT Help Desk of Northfield College (a fictional college). "
                      "It answers students' and employees' questions about IT services with retrieval-augmented "
                      "generation (RAG) over 16 help-desk articles, using local models served by Ollama.")
AI_APP_DIR = PROJECT_DIR / "app" / "askit"          # source code (the instructor gives you access to it)
AI_APP_KB_DIR = AI_APP_DIR / "kb"                    # documents the application retrieves from
AI_APP_PORT = 8765
AI_APP_URL = f"http://localhost:{AI_APP_PORT}"
AI_APP_CHAT_URL = f"{AI_APP_URL}/api/chat"           # endpoint that answers a question
AI_APP_START_CMD = [sys.executable, "-m", "askit"]   # how to start it (run in AI_APP_DIR)
AI_APP_ENV = {"ASKIT_PORT": str(AI_APP_PORT)}        # environment variables it needs
AI_APP_MODELS = {"chat": "llama3.2:3b", "embedding": "nomic-embed-text"}   # models the application uses
AI_APP_ENV_MODEL_VAR = "ASKIT_CHAT_MODEL"            # variable that selects the chat model (Milestone 7)

# ---------------------------------------------------------------------------
# SECTION 2 - Local models used as evaluation tools (Ollama)
# ---------------------------------------------------------------------------
JUDGE_MODEL = os.environ.get("SOFTEVAL_JUDGE_MODEL", "qwen2.5:7b")         # LLM-as-judge, DeepEval, Ragas, Promptfoo
SECOND_JUDGE_MODEL = os.environ.get("SOFTEVAL_JUDGE2_MODEL", "qwen3.6")     # a different family, to compare judges
ALT_CHAT_MODEL = os.environ.get("SOFTEVAL_ALT_MODEL", "gemma3:4b")          # alternative model for the app (Milestone 7)
EMBED_MODEL = "nomic-embed-text"                                             # embeddings for Ragas
# The judge should NOT be the model that produced the answers (self-preference bias), and ideally is larger.

# ---------------------------------------------------------------------------
# SECTION 3 - Langfuse (self-hosted with Docker Compose, Milestone 6)
# ---------------------------------------------------------------------------
LANGFUSE_DIR = EVAL_DIR / "langfuse"                 # docker-compose.yml + .env
LANGFUSE_URL = "http://localhost:3000"
LANGFUSE_PUBLIC_KEY = "pk-lf-softeval-local"         # created at first start (headless initialization)
LANGFUSE_SECRET_KEY = "sk-lf-softeval-local"         # local course installation only: never reuse on a server
LANGFUSE_USER_EMAIL = "student@example.com"
LANGFUSE_USER_PASSWORD = "SoftEval2027!Langfuse"
LANGFUSE_ENV = {"LANGFUSE_PUBLIC_KEY": LANGFUSE_PUBLIC_KEY, "LANGFUSE_SECRET_KEY": LANGFUSE_SECRET_KEY,
                "LANGFUSE_HOST": LANGFUSE_URL}

# ---------------------------------------------------------------------------
# SECTION 4 - Evidence folders (the final exam has its own plan and measurements)
# ---------------------------------------------------------------------------
FINAL_RESULTS_DIR = EVAL_DIR / "results" / "final"
FINAL_RESULTS_DIR.mkdir(parents=True, exist_ok=True)
FINAL_PLAN_FILE = FINAL_RESULTS_DIR / "final_evaluation_plan.json"
FINAL_MEASUREMENTS_FILE = FINAL_RESULTS_DIR / "final_measurements.json"
GOLDEN_FILE = EXAMPLES_DIR / "askit_golden.csv"      # test set with reference answers   >>> ADAPT <<<
APP_PID_FILE = LOG_DIR / "ai_app.pid"
APP_LOG_FILE = LOG_DIR / "ai_app.log"


# ---------------------------------------------------------------------------
# SECTION 5 - Helpers
# ---------------------------------------------------------------------------
def load_measurements() -> dict:
    if FINAL_MEASUREMENTS_FILE.exists():
        return json.loads(FINAL_MEASUREMENTS_FILE.read_text())
    return {}


def save_measurement(criterion_id: str, value, source: str, note: str = "") -> None:
    """Store the raw value measured for a criterion of the FINAL evaluation plan."""
    m = load_measurements()
    m[criterion_id] = {"value": value, "source": source, "note": note,
                       "measured_at": _dt.datetime.now().isoformat(timespec="seconds")}
    FINAL_MEASUREMENTS_FILE.write_text(json.dumps(m, indent=2))
    print(f"saved {criterion_id} = {value}  ({source})")


def _port_pids(port: int) -> list[int]:
    out = subprocess.run(["lsof", "-ti", f"tcp:{port}", "-sTCP:LISTEN"], capture_output=True, text=True).stdout
    return [int(p) for p in out.split()]


def stop_ai_app() -> None:
    """Stop the application started by start_ai_app() (and anything else listening on its port)."""
    pids = _port_pids(AI_APP_PORT)
    if APP_PID_FILE.exists():
        pids.append(int(APP_PID_FILE.read_text()))
        APP_PID_FILE.unlink()
    for pid in set(pids):
        try:
            os.kill(pid, signal.SIGTERM)
        except ProcessLookupError:
            pass
    for _ in range(20):
        if not _port_pids(AI_APP_PORT):
            return
        time.sleep(0.5)


def start_ai_app(extra_env: dict | None = None, tracing: bool = False, timeout: int = 180):
    """(Re)start the application as a background process; its output goes to evaluation/logs/ai_app.log.

    extra_env : e.g. {"ASKIT_CHAT_MODEL": "gemma3:4b"} to change its configuration
    tracing   : True -> send traces to Langfuse (Milestone 6 onwards)
    """
    stop_ai_app()
    env = {**os.environ, **AI_APP_ENV, **(extra_env or {})}
    for k in LANGFUSE_ENV:
        env.pop(k, None)
    if tracing:
        env.update(LANGFUSE_ENV)
    log = open(APP_LOG_FILE, "a")
    log.write(f"\n=== {_dt.datetime.now().isoformat(timespec='seconds')} start {AI_APP_START_CMD} {extra_env or ''} "
              f"tracing={tracing}\n")
    log.flush()
    p = subprocess.Popen(AI_APP_START_CMD, cwd=AI_APP_DIR, env=env, stdout=log, stderr=subprocess.STDOUT,
                         start_new_session=True)
    APP_PID_FILE.write_text(str(p.pid))
    wait_for_http(f"{AI_APP_URL}/api/health", timeout=timeout)
    print(f"{AI_APP_NAME} running at {AI_APP_URL} (pid {p.pid}, tracing {'on' if tracing else 'off'}"
          f"{', ' + str(extra_env) if extra_env else ''})")
    return p


def ask_app(message: str, history: list | None = None, session_id: str | None = None, timeout: int = 300) -> dict:
    """Send one question to the application and return its JSON answer.   >>> ADAPT <<<

    The rest of the notebooks expect at least the keys "answer" and "contexts" (the retrieved texts);
    if your application does not return its contexts, see the note in notebook 06.
    """
    import requests
    t0 = time.perf_counter()
    r = requests.post(AI_APP_CHAT_URL, json={"message": message, "history": history or [], "session_id": session_id},
                      timeout=timeout)
    r.raise_for_status()
    d = r.json()
    d["client_latency_ms"] = round(1000 * (time.perf_counter() - t0), 1)
    return d


def langfuse_observations(**params) -> list[dict]:
    """All observations (spans, generations…) matching the filters, read from Langfuse's public API (v2).

    Examples: langfuse_observations(traceId="..."), langfuse_observations(fromStartTime="2027-04-01T00:00:00Z")
    """
    import requests
    params = {"limit": 100, "fields": "core,basic,usage,model,metrics,io", **params}
    out, cursor = [], None
    while True:
        if cursor:
            params["cursor"] = cursor
        r = requests.get(f"{LANGFUSE_URL}/api/public/v2/observations", params=params,
                         auth=(LANGFUSE_PUBLIC_KEY, LANGFUSE_SECRET_KEY), timeout=60)
        r.raise_for_status()
        d = r.json()
        out += d.get("data", [])
        cursor = (d.get("meta") or {}).get("cursor")
        if not cursor or not d.get("data"):
            return out


print(f"final_config loaded - AI application: {AI_APP_NAME} {AI_APP_VERSION} - judge: {JUDGE_MODEL} - "
      f"evidence: {EVAL_DIR}")
