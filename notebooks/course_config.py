"""
CPTE 343 - Software Evaluation - shared configuration for the midterm notebooks.

Every notebook starts with `from course_config import *`.

  * SECTION 1 describes the application under evaluation. This is the ONLY
    place you must edit when you move from the class demo (Memos) to the
    open-source application you evaluate for your midterm.
  * SECTION 2 selects the local AI models (Ollama).
  * SECTION 3 defines the folders where evidence is stored.
  * SECTION 4 contains small helpers used by all notebooks:
      sh()               run a shell command and show its output
      ask_llm()          ask a local model (optionally with images / JSON schema)
      save_measurement() store a measured value for a criterion of the plan
      wait_for_http()    wait until a URL answers
"""
from __future__ import annotations

import datetime as _dt
import hashlib
import json
import os
import shutil
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

# ---------------------------------------------------------------------------
# SECTION 1 - The application under evaluation            >>> ADAPT <<<
# ---------------------------------------------------------------------------
APP_NAME = "Memos"
APP_DESCRIPTION = ("Memos is a self-hosted, open-source note-taking service for short notes "
                   "('memos') with Markdown, tags, search, and a web UI.")
APP_GITHUB = "usememos/memos"                    # owner/repo on GitHub
APP_REPO = f"https://github.com/{APP_GITHUB}"
APP_VERSION = "26.11.3"                          # ALWAYS pin the exact version you evaluate
APP_GIT_TAG = "26.11.3"                          # git tag of that version
APP_IMAGE = f"neosmemo/memos:{APP_VERSION}"      # official Docker image
APP_CONTAINER = "memos"                          # name we give to the container
APP_PORT = 5230                                  # port the app listens on INSIDE the container
APP_HOST_PORT = 5230                             # port published on your computer
APP_DOCKER_ARGS = "-v memos-data:/var/opt/memos"  # volumes / env vars the app needs
APP_DATA_VOLUMES = ["memos-data"]                # removed when you reset the app
APP_URL = f"http://localhost:{APP_HOST_PORT}"            # URL from your computer (browser, Playwright)
APP_URL_INTERNAL = f"http://{APP_CONTAINER}:{APP_PORT}"  # URL from other containers (ZAP, k6)
APP_LICENSE_DECLARED = "MIT"                     # license the project declares

# Test account used by every notebook (created in notebook 00).
TEST_USER = "admin"
TEST_PASSWORD = "Admin12345!"

# All containers of the course join this Docker network so they can reach each other by name.
DOCKER_NETWORK = "softeval-net"

# SonarQube (Milestone 3). The notebook changes the default admin/admin password to this one.
SONAR_URL = "http://localhost:9000"
SONAR_ADMIN_PASSWORD = "SoftEval2027!Sonar"
SONAR_PROJECT_KEY = f"{APP_CONTAINER}-{APP_VERSION}".replace(".", "_")

# ---------------------------------------------------------------------------
# SECTION 2 - Local AI models (Ollama)                     >>> ADAPT to your RAM <<<
# ---------------------------------------------------------------------------
# 16 GB RAM or more : qwen2.5-coder:7b + qwen2.5vl:7b  (default)
#  8 GB RAM         : qwen2.5-coder:3b + gemma3:4b     (set the environment variables below)
TEXT_MODEL = os.environ.get("SOFTEVAL_TEXT_MODEL", "qwen2.5-coder:7b")   # code & text tasks
VISION_MODEL = os.environ.get("SOFTEVAL_VISION_MODEL", "qwen2.5vl:7b")   # tasks that look at screenshots
OLLAMA_HOST = os.environ.get("OLLAMA_HOST", "http://localhost:11434")

# ---------------------------------------------------------------------------
# SECTION 3 - Folders
# ---------------------------------------------------------------------------
NOTEBOOK_DIR = Path(__file__).resolve().parent
PROJECT_DIR = NOTEBOOK_DIR.parent
EVAL_DIR = PROJECT_DIR / "evaluation"            # all evidence lives here
SRC_DIR = EVAL_DIR / "target" / APP_CONTAINER    # source code of the application
RESULTS_DIR = EVAL_DIR / "results"               # plan, measurements, final matrix
LOG_DIR = EVAL_DIR / "logs"
EXAMPLES_DIR = NOTEBOOK_DIR / "examples"         # example data shipped with the notebooks
MEASUREMENTS_FILE = RESULTS_DIR / "measurements.json"
PLAN_FILE = RESULTS_DIR / "evaluation_plan.json"
LLM_LOG = LOG_DIR / "llm_calls.jsonl"

for _d in (EVAL_DIR, RESULTS_DIR, LOG_DIR):
    _d.mkdir(parents=True, exist_ok=True)


def milestone_dir(n: int) -> Path:
    """Folder for the evidence of milestone n (created if needed)."""
    d = EVAL_DIR / f"m{n}"
    d.mkdir(parents=True, exist_ok=True)
    return d


# ---------------------------------------------------------------------------
# SECTION 4 - Helpers
# ---------------------------------------------------------------------------
def sh(cmd: str, check: bool = True, cwd: str | Path | None = None, env: dict | None = None,
       quiet: bool = False, timeout: int | None = None, tail: int | None = None) -> str:
    """Run a shell command with bash, print it ($ ...) and its output, return the output.

    check=True raises an error when the command fails; tail=N prints only the last N lines.
    """
    print(f"$ {cmd}", flush=True)
    full_env = {**os.environ, **(env or {})}
    proc = subprocess.Popen(cmd, shell=True, executable="/bin/bash", cwd=cwd, env=full_env,
                            stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
                            errors="replace")
    lines = []
    start = time.time()
    for line in proc.stdout:
        lines.append(line)
        if not quiet and tail is None:
            print(line, end="", flush=True)
        if timeout and time.time() - start > timeout:
            proc.kill()
            raise TimeoutError(f"command exceeded {timeout}s")
    proc.wait()
    if tail and not quiet:
        print("".join(lines[-tail:]), end="")
    out = "".join(lines)
    if check and proc.returncode != 0:
        raise RuntimeError(f"command failed with exit code {proc.returncode}: {cmd}")
    return out


def which(tool: str) -> str | None:
    return shutil.which(tool)


def wait_for_http(url: str, timeout: int = 180, ok=(200, 301, 302, 401)) -> bool:
    """Poll a URL until it answers with one of the `ok` status codes."""
    deadline = time.time() + timeout
    while time.time() < deadline:
        try:
            with urllib.request.urlopen(url, timeout=5) as r:
                if r.status in ok:
                    return True
        except urllib.error.HTTPError as e:
            if e.code in ok:
                return True
        except Exception:
            pass
        time.sleep(2)
    raise TimeoutError(f"{url} did not answer within {timeout}s")


def ask_llm(prompt: str, model: str | None = None, images: list | None = None,
            system: str | None = None, schema: dict | None = None, temperature: float = 0.0,
            seed: int = 42, num_ctx: int = 8192, purpose: str = "", think: bool | None = None) -> dict | str:
    """Ask a local Ollama model.

    images  : list of image file paths (only for vision models)
    schema  : JSON schema -> the answer is forced to valid JSON and returned as a dict
    purpose : short label stored in the AI-usage log (evaluation/logs/llm_calls.jsonl)

    think   : for "thinking" models (e.g. qwen3): False turns the reasoning trace off (faster)

    temperature=0 and a fixed seed make answers (mostly) reproducible.
    """
    import ollama
    model = model or TEXT_MODEL
    messages = []
    if system:
        messages.append({"role": "system", "content": system})
    msg = {"role": "user", "content": prompt}
    if images:
        msg["images"] = [str(p) for p in images]
    messages.append(msg)
    client = ollama.Client(host=OLLAMA_HOST)
    t0 = time.time()
    extra = {} if think is None else {"think": think}
    r = client.chat(model=model, messages=messages, format=schema,
                    options={"temperature": temperature, "seed": seed, "num_ctx": num_ctx}, **extra)
    elapsed = time.time() - t0
    text = r.message.content
    with open(LLM_LOG, "a") as f:
        f.write(json.dumps({
            "time": _dt.datetime.now().isoformat(timespec="seconds"), "model": model,
            "purpose": purpose, "seconds": round(elapsed, 2),
            "prompt_tokens": r.prompt_eval_count, "output_tokens": r.eval_count,
            "prompt_sha1": hashlib.sha1(prompt.encode()).hexdigest()[:12],
            "images": len(images or []),
        }) + "\n")
    if schema:
        return json.loads(text)
    return text


def load_measurements() -> dict:
    if MEASUREMENTS_FILE.exists():
        return json.loads(MEASUREMENTS_FILE.read_text())
    return {}


def save_measurement(criterion_id: str, value, source: str, note: str = "") -> None:
    """Store the raw value measured for a criterion of the evaluation plan."""
    m = load_measurements()
    m[criterion_id] = {"value": value, "source": source, "note": note,
                       "measured_at": _dt.datetime.now().isoformat(timespec="seconds")}
    MEASUREMENTS_FILE.write_text(json.dumps(m, indent=2))
    print(f"saved {criterion_id} = {value}  ({source})")


def memos_signin(base_url: str = APP_URL, user: str = TEST_USER, password: str = TEST_PASSWORD) -> str:
    """Sign in to Memos through its REST API and return a short-lived access token.  >>> ADAPT <<<"""
    import requests
    r = requests.post(f"{base_url}/api/auth/signin",
                      json={"passwordCredentials": {"username": user, "password": password}},
                      timeout=10)
    r.raise_for_status()
    return r.json()["accessToken"]


def run_in_thread(fn, *args, **kwargs):
    """Run a function in a worker thread and return its result.

    Jupyter runs an asyncio event loop, and Playwright's *sync* API refuses to run inside
    it ("It looks like you are using Playwright Sync API inside the asyncio loop").
    Wrapping the browser code in a function and calling run_in_thread(function) avoids that.
    """
    from concurrent.futures import ThreadPoolExecutor
    with ThreadPoolExecutor(max_workers=1) as ex:
        return ex.submit(fn, *args, **kwargs).result()


def banner(text: str) -> None:
    print("=" * 78)
    print(text)
    print("=" * 78)


print(f"course_config loaded - application: {APP_NAME} {APP_VERSION} - evidence folder: {EVAL_DIR}")
