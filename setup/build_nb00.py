from nbbuild import build, md, code

cells = [
md(r'''
# CPTE 343 – Software Evaluation · Midterm Notebook 00
## Setting up the tools and the application under evaluation

The midterm exam is a set of four milestones in which you evaluate **one conventional open-source application**:

| Notebook | Milestone | Due | What you produce |
|---|---|---|---|
| **00** (this one) | Setup | Week 1–2 | All tools installed, the application running locally, its source code downloaded |
| **01** | Milestone 1 – Evaluation plan | Jan 26 | ISO/IEC 25010 criteria, metrics, weights, weighted scoring matrix |
| **02** | Milestone 2 – Usability and HCI | Feb 9 | Heuristic evaluation and SUS (human vs. LLM, Cohen's κ), Lighthouse and axe |
| **03** | Milestone 3 – Reliability, performance, maintainability | Feb 23 | Playwright tests, AI-generated tests, k6 load tests, SonarQube, LLM code review |
| **04** | Milestone 4 – Security and licensing | Mar 9 | OWASP ZAP, Trivy, Semgrep, ScanCode, final weighted score, midterm presentation |

### How to use these notebooks
* The notebooks walk through the **complete procedure on a demo application, [Memos](https://github.com/usememos/memos)**, a self-hosted note-taking app (Go back end and React front end).
* For your midterm you **repeat every step on the open-source application you selected**. Cells you must adapt are marked **🔧 ADAPT**. Most of the adaptation happens in one file: `course_config.py`.
* Run the cells **from top to bottom**. Every result (screenshots, reports, JSON, Excel) is saved under `evaluation/`, which is your *evidence folder* for the written reports.
* Every call to a local AI model is logged in `evaluation/logs/llm_calls.jsonl`. The course AI policy requires you to say **which AI tools you used and for what**, and this log is your record.
* **AI is an evaluation tool, not an oracle.** In every milestone you compare what the AI reports with what you (and the deterministic tools) find.

> ⚠️ **Ethics and law.** Run the security scanners (ZAP, and to a lesser degree k6 load tests) **only against your own local copy** of the application. Scanning or load-testing a server you do not own is illegal in many jurisdictions and violates the course rules.
'''),
md(r'''
---
# Part A – Install the tools

## A.1 Hardware and operating system

| | Minimum | Recommended |
|---|---|---|
| RAM | 8 GB (use the small models, see A.6) | 16 GB or more |
| Free disk | 25 GB | 40 GB |
| OS | macOS 13+ (Intel or Apple Silicon), Windows 10/11 **with WSL2**, Ubuntu 22.04+ | |

**Windows users:** do *everything* inside **WSL2 (Ubuntu)**. Open PowerShell as Administrator and run `wsl --install -d Ubuntu`, reboot, and open the *Ubuntu* app. All commands below are Linux commands; run them in the Ubuntu terminal, and run Jupyter from there. (The notebooks use `bash`, which is not available in plain Windows.)

## A.2 Tool overview

| Tool | Used in | Purpose | How we run it |
|---|---|---|---|
| Docker (Desktop or Engine) | all | runs the application, SonarQube, ZAP, Trivy, k6, Semgrep | native install |
| Python 3.12 + JupyterLab | all | notebooks, analysis | Miniforge (conda) |
| Git | 00, 03, 04 | download the source code | native install |
| Node.js 22.12+ (24 LTS recommended) | 02, 03 | Lighthouse, SonarQube scanner | nvm or installer |
| Ollama + local models | all | LLM-based evaluation | native install |
| Playwright + Chromium | 02, 03 | browser automation, UI tests, screenshots | pip |
| axe-core (`axe-playwright-python`) | 02 | accessibility testing | pip |
| Google Lighthouse | 02 | performance/accessibility audit | npm |
| k6 | 03 | load testing | Docker image `grafana/k6` |
| SonarQube Community Build | 03 | code quality | Docker image `sonarqube:community` |
| SonarScanner for npm (`@sonar/scan`) | 03 | sends the code to SonarQube | npx (no install) |
| OWASP ZAP | 04 | dynamic security scanning (DAST) | Docker image `ghcr.io/zaproxy/zaproxy:stable` |
| Trivy | 04 | vulnerabilities, SBOM, secrets, misconfigurations | Docker image `aquasec/trivy` |
| Semgrep | 04 | static security analysis (SAST) | Docker image `semgrep/semgrep` |
| ScanCode Toolkit | 04 | license and copyright detection | pip (`scancode-toolkit-mini`) |

Running most tools as Docker images means the **same commands work on macOS, Windows/WSL2, and Linux**, on Intel and on ARM (Apple Silicon) machines.

## A.3 Docker
* **macOS / Windows:** install **Docker Desktop** from <https://www.docker.com/products/docker-desktop/>. On Windows, enable *Settings → Resources → WSL integration → Ubuntu*. In *Settings → Resources*, give Docker **at least 6 GB of memory** (SonarQube needs ~2–3 GB).
* **Linux (Ubuntu):**
  ```bash
  curl -fsSL https://get.docker.com | sudo sh
  sudo usermod -aG docker $USER      # then log out and log in again
  ```
* Verify in a terminal: `docker run --rm hello-world`

## A.4 Git, Miniforge (Python) and JupyterLab
* Git: macOS `xcode-select --install`; Ubuntu/WSL `sudo apt install -y git`.
* Miniforge (a free conda distribution): download from <https://conda-forge.org/download/> and run the installer, e.g. on Linux/WSL:
  ```bash
  curl -L -O "https://github.com/conda-forge/miniforge/releases/latest/download/Miniforge3-$(uname)-$(uname -m).sh"
  bash Miniforge3-$(uname)-$(uname -m).sh -b && ~/miniforge3/bin/conda init && exec $SHELL
  ```
* Create the course environment and install the Python packages:
  ```bash
  conda create -y -n softeval python=3.12
  conda activate softeval
  pip install jupyterlab ipykernel pandas numpy matplotlib openpyxl scikit-learn scipy requests ollama \
              playwright pytest pytest-playwright axe-playwright-python scancode-toolkit-mini
  python -m ipykernel install --user --name softeval --display-name "Python (softeval)"
  python -m playwright install --with-deps chromium     # on macOS omit --with-deps
  ```
  ScanCode note: on Apple Silicon or ARM Linux, `scancode-toolkit-mini` is the right package (the full package ships x86-only binaries).

## A.5 Node.js and Lighthouse
Install Node.js **24 LTS** with nvm (macOS, Linux, WSL):
```bash
curl -o- https://raw.githubusercontent.com/nvm-sh/nvm/v0.40.3/install.sh | bash
exec $SHELL
nvm install 24
npm install -g lighthouse
```
The SonarQube scanner is run on demand with `npx @sonar/scan`, so it needs no installation.
**Important:** start JupyterLab **from a terminal in which `node --version` works**; otherwise the notebooks cannot find Node.

## A.6 Ollama and the local models
* macOS / Windows: download from <https://ollama.com/download>. Linux / WSL2: `curl -fsSL https://ollama.com/install.sh | sh`
* Pull the models used by the notebooks (≈11 GB in total):
  ```bash
  ollama pull qwen2.5-coder:7b    # text and code tasks (code review, test generation, triage)
  ollama pull qwen2.5vl:7b        # vision tasks (heuristic evaluation from screenshots)
  ```
* **8 GB RAM laptops:** use `qwen2.5-coder:3b` and `gemma3:4b` instead and set them in `course_config.py` (`TEXT_MODEL`, `VISION_MODEL`). Smaller models agree less with humans; that is itself a finding worth reporting.

## A.7 Docker images
Pull them once (≈5 GB) so that class sessions do not depend on the Wi-Fi:
```bash
docker pull sonarqube:community
docker pull ghcr.io/zaproxy/zaproxy:stable
docker pull aquasec/trivy:latest
docker pull grafana/k6:latest
docker pull semgrep/semgrep:latest
docker pull golang:1.27 && docker pull node:24     # used in Milestone 4 to download dependencies
```

## A.8 Start JupyterLab
```bash
conda activate softeval
cd ~/Projects/softwareevaluation/notebooks        # wherever you unzipped the course folder
jupyter lab
```
Choose the kernel **Python (softeval)** in every notebook.

### Long runs over SSH: use tmux
If you run the notebooks on a remote machine (a lab server, or your own computer over SSH), start them inside **tmux** so they keep running when your laptop sleeps or the connection drops:
```bash
tmux new -s myjob                      # opens a session called "myjob"
conda activate softeval
jupyter nbconvert --to notebook --execute --inplace 03_Milestone3_Reliability_Performance_Maintainability.ipynb
# detach with  Ctrl-b  then  d     ·     re-attach later with:  tmux attach -t myjob
```
'''),
md(r'''
## A.9 Verify the installation
The next cells load the course configuration and check every tool. Run them; every line should show ✅.
If a line shows ❌, go back to the matching section above.
'''),
code(r'''
# Load the shared configuration and helpers (course_config.py is next to this notebook).
from course_config import *
import platform, importlib
print("Python", sys.version.split()[0], "on", platform.system(), platform.machine())
'''),
code(r'''
def check(label, cmd=None, module=None):
    """Run a version command (or import a Python module) and print ✅/❌."""
    try:
        if module:
            m = importlib.import_module(module)
            ver = getattr(m, "__version__", "installed")
        else:
            ver = subprocess.run(cmd, shell=True, executable="/bin/bash", capture_output=True,
                                 text=True, timeout=120).stdout.strip().splitlines()[0]
        print(f"✅ {label:28s} {ver}")
        return True
    except Exception as e:
        print(f"❌ {label:28s} NOT FOUND ({type(e).__name__}) -> see Part A")
        return False

results = [
    check("Docker", "docker --version"),
    check("Docker daemon running", "docker info --format 'server {{.ServerVersion}}'"),
    check("Git", "git --version"),
    check("Node.js (>= 22.12)", "node --version"),
    check("npm", "npm --version"),
    check("Lighthouse", "lighthouse --version"),
    check("Ollama", "ollama --version"),
    check("ScanCode Toolkit", "scancode --version"),
    check("Playwright (Python)", "python -m playwright --version"),
    check("pandas", module="pandas"),
    check("scikit-learn", module="sklearn"),
    check("scipy", module="scipy"),
    check("openpyxl", module="openpyxl"),
    check("ollama (Python client)", module="ollama"),
    check("axe-playwright-python", module="axe_playwright_python"),
]
print(f"\n{sum(results)}/{len(results)} checks passed")
'''),
md(r'''
### A.10 Pull the Docker images and the local models
These commands are **idempotent**: if an image or model is already present they finish in seconds.
The first time, they download ≈16 GB, so run them at home, not in class.
'''),
code(r'''
IMAGES = [APP_IMAGE, "sonarqube:community", "ghcr.io/zaproxy/zaproxy:stable",
          "aquasec/trivy:latest", "grafana/k6:latest", "semgrep/semgrep:latest",
          "golang:1.27", "node:24"]
for img in IMAGES:
    present = subprocess.run(["docker", "image", "inspect", img], capture_output=True).returncode == 0
    if present:
        print(f"✅ {img} already present")
    else:
        sh(f"docker pull {img}", tail=2)
'''),
code(r'''
for model in (TEXT_MODEL, VISION_MODEL):
    sh(f"ollama pull {model}", tail=1)
sh("ollama list")
'''),
code(r'''
# Smoke test of the local LLM. The answer should be one short sentence.
t0 = time.time()
answer = ask_llm("In one sentence, what is the ISO/IEC 25010 standard about?", purpose="smoke test")
print(answer, f"\n[{TEXT_MODEL} answered in {time.time()-t0:.1f}s]")
'''),
md(r'''
---
# Part B – The application under evaluation

## B.1 Choosing your open-source application (for your midterm)
Choose an application that:
1. is **open source** (OSI-approved license) with its **source code on GitHub/GitLab**;
2. is a **web application** you can **run locally with Docker** (an official image or a `docker-compose.yml`);
3. has a **login** and at least **5 meaningful user tasks** (create/edit/search/delete…);
4. has an **HTTP API** (ideally documented with OpenAPI) for load and security testing;
5. is **actively maintained** (a release in the last 12 months) and of **moderate size** (scans must finish on a laptop);
6. is **not** Memos (the class demo) and has not been taken by a classmate (first come, first served on eClass).

Examples that satisfy these criteria: *Vikunja* (to-do lists), *Linkding* (bookmarks), *Mealie* (recipes), *Wallabag* (read-it-later), *BookStack* (wiki), *Kanboard* (Kanban), *Gitea* (Git hosting, larger), *Actual Budget* (finance), *Grocy* (household ERP), *Planka* (Kanban), *Shiori* (bookmarks).

## B.2 The demo application: Memos
Memos (<https://github.com/usememos/memos>, MIT license) is a lightweight note-taking service: users write short Markdown notes, add `#tags`, search, pin, archive and share them. It has a React web UI and a REST API, and it runs as a single Docker container with an embedded SQLite database.

**🔧 ADAPT:** edit *SECTION 1* of `course_config.py` for your application (image, ports, volumes, test account, API sign-in function).
'''),
code(r'''
# Show the configuration that the notebooks will use.
for k in ["APP_NAME", "APP_VERSION", "APP_IMAGE", "APP_URL", "APP_URL_INTERNAL", "APP_REPO",
          "DOCKER_NETWORK", "TEST_USER", "TEXT_MODEL", "VISION_MODEL", "EVAL_DIR", "SRC_DIR"]:
    print(f"{k:18s} = {globals()[k]}")
'''),
md(r'''
## B.3 Start the application in Docker
We create a dedicated Docker network (`softeval-net`) and start the application container on it. Other containers (ZAP, k6) then reach the app at `http://memos:5230` (`APP_URL_INTERNAL`), and your browser and Playwright reach it at `http://localhost:5230` (`APP_URL`).

The equivalent terminal commands are:
```bash
docker network create softeval-net
docker run -d --name memos --network softeval-net -p 5230:5230 -v memos-data:/var/opt/memos neosmemo/memos:26.11.3
```
We also **measure the start-up time** (from `docker run` to the first HTTP answer). It is evidence for the *installability* criterion in Milestone 1.
'''),
code(r'''
sh(f"docker network inspect {DOCKER_NETWORK} >/dev/null 2>&1 || docker network create {DOCKER_NETWORK}")

state = subprocess.run(["docker", "inspect", "-f", "{{.State.Status}}", APP_CONTAINER],
                       capture_output=True, text=True).stdout.strip()
t0 = time.time()
if state == "running":
    print(f"{APP_CONTAINER} is already running")
elif state:                                   # exists but stopped
    sh(f"docker start {APP_CONTAINER}")
else:
    sh(f"docker run -d --name {APP_CONTAINER} --network {DOCKER_NETWORK} "
       f"-p {APP_HOST_PORT}:{APP_PORT} {APP_DOCKER_ARGS} {APP_IMAGE}")
wait_for_http(APP_URL)
startup_seconds = round(time.time() - t0, 1)
print(f"{APP_NAME} answers at {APP_URL} after {startup_seconds}s")
sh(f"docker ps --filter name={APP_CONTAINER} --format 'table {{{{.Names}}}}\t{{{{.Image}}}}\t{{{{.Status}}}}\t{{{{.Ports}}}}'")
'''),
md(r'''
## B.4 First-run setup and test data
On a fresh Memos instance, the **first account that signs up becomes the administrator**. We create it through the REST API so that the setup is reproducible, then add realistic **seed data** (memos with tags, a checklist, a code block, a link). Usability screenshots and tests need realistic content: an empty application hides most usability problems.

**🔧 ADAPT:** every application has its own first-run procedure (a setup wizard, an environment variable with the admin password, a CLI command…). Read its documentation and write the equivalent cell. Keep the test credentials in `course_config.py`.
'''),
code(r'''
import requests
profile = requests.get(f"{APP_URL}/api/instance/profile", timeout=10).json()
print("Instance profile:", profile)

if profile.get("needsSetup"):
    r = requests.post(f"{APP_URL}/api/users", json={"username": TEST_USER, "password": TEST_PASSWORD}, timeout=10)
    r.raise_for_status()
    print("Created administrator account:", r.json()["name"], r.json()["role"])
else:
    print("Instance already set up; using the existing test account")

token = memos_signin()
H = {"Authorization": f"Bearer {token}"}
me = requests.get(f"{APP_URL}/api/auth/me", headers=H, timeout=10).json()
print("Signed in as:", me["user"]["username"], "| role:", me["user"]["role"])
'''),
code(r'''
SEED_MEMOS = [
    "Welcome to my notes! #personal",
    "Buy milk, eggs and coffee #groceries",
    "## Sprint planning\n- [x] Review backlog\n- [ ] Estimate stories\n- [ ] Assign owners #work",
    "Read *Don't Make Me Think* by Steve Krug #reading #ux",
    "Meeting with the advisor on Thursday at 10:00 #school",
    "Useful link: https://www.nngroup.com/articles/ten-usability-heuristics/ #ux",
    "```python\nprint('hello, memos')\n```\nA code snippet #dev",
    "Ideas for the midterm presentation: start with the scoring matrix #school",
    "Remember to back up the database every Friday #work #ops",
    "Quote: \"Quality is never an accident.\" - John Ruskin #quotes",
]
existing = requests.get(f"{APP_URL}/api/memos?pageSize=100", headers=H, timeout=10).json().get("memos", [])
if len(existing) >= len(SEED_MEMOS):
    print(f"{len(existing)} memos already exist; not seeding again")
else:
    for content in SEED_MEMOS:
        r = requests.post(f"{APP_URL}/api/memos", headers=H, json={"content": content, "visibility": "PRIVATE"}, timeout=10)
        r.raise_for_status()
    print(f"Created {len(SEED_MEMOS)} seed memos")
memos = requests.get(f"{APP_URL}/api/memos?pageSize=100", headers=H, timeout=10).json()["memos"]
print(len(memos), "memos; tags:", sorted({t for m in memos for t in m.get("tags", [])}))
'''),
md(r'''
## B.5 Check the UI with a browser (Playwright)
Playwright drives a real Chromium browser. This first script signs in and takes a screenshot. If you see the timeline with the seed memos, the application is ready.
'''),
code(r'''
from playwright.sync_api import sync_playwright
from IPython.display import Image, display

shot = milestone_dir(0) / "home.png"

def sign_in_and_screenshot():
    with sync_playwright() as p:
        browser = p.chromium.launch()           # headless; use launch(headless=False) to watch it
        page = browser.new_page(viewport={"width": 1280, "height": 800})
        page.goto(f"{APP_URL}/auth")
        page.get_by_role("textbox", name="Username").fill(TEST_USER)      # 🔧 ADAPT: your login form
        page.get_by_role("textbox", name="Password").fill(TEST_PASSWORD)
        page.get_by_role("button", name="Sign in").click()
        page.wait_for_url(f"{APP_URL}/")
        page.wait_for_timeout(2000)
        page.screenshot(path=shot)
        browser.close()

# Playwright's sync API cannot run directly in Jupyter's event loop, so we run it in a thread.
run_in_thread(sign_in_and_screenshot)
display(Image(filename=shot, width=800))
'''),
md(r'''
## B.6 Download the source code (pinned to the evaluated version)
Static analysis (SonarQube, Semgrep), test generation and license scanning need the **source code of exactly the version you run**. Always record the tag and the commit hash in your report.
'''),
code(r'''
if not SRC_DIR.exists():
    SRC_DIR.parent.mkdir(parents=True, exist_ok=True)
    sh(f"git -c advice.detachedHead=false clone --depth 1 --branch {APP_GIT_TAG} {APP_REPO}.git {SRC_DIR}")
commit = sh(f"git -C {SRC_DIR} rev-parse HEAD", quiet=True).strip()
print("Source code in:", SRC_DIR)
print("Tag:", APP_GIT_TAG, "| commit:", commit)
sh(f"ls {SRC_DIR}")
'''),
md(r'''
## B.7 Record the evaluation environment
Evaluations must be **reproducible**: record the versions of the application and of every tool. The file `evaluation/results/environment.json` goes into the appendix of your reports.
'''),
code(r'''
import datetime
def first_line(cmd):
    try:
        return subprocess.run(cmd, shell=True, executable="/bin/bash", capture_output=True, text=True, timeout=60).stdout.strip().splitlines()[0]
    except Exception:
        return "n/a"

env_info = {
    "date": datetime.datetime.now().isoformat(timespec="seconds"),
    "application": {"name": APP_NAME, "version": APP_VERSION, "image": APP_IMAGE,
                    "git_tag": APP_GIT_TAG, "commit": commit, "startup_seconds": startup_seconds},
    "machine": {"os": platform.platform(), "arch": platform.machine(), "cpus": os.cpu_count()},
    "tools": {
        "docker": first_line("docker --version"), "python": sys.version.split()[0],
        "node": first_line("node --version"), "lighthouse": first_line("lighthouse --version"),
        "playwright": first_line("python -m playwright --version"), "ollama": first_line("ollama --version"),
        "scancode": first_line("scancode --version"),
        "k6": first_line("docker run --rm grafana/k6:latest version"),
        "trivy": first_line("docker run --rm aquasec/trivy:latest --version"),
        "semgrep": first_line("docker run --rm semgrep/semgrep:latest semgrep --version"),
        "zap": first_line("docker image inspect ghcr.io/zaproxy/zaproxy:stable --format '{{index .Config.Labels \"org.opencontainers.image.version\"}}'"),
        "sonarqube": first_line("docker image inspect sonarqube:community --format '{{range .Config.Env}}{{println .}}{{end}}' | grep SONAR_VERSION"),
    },
    "models": {"text": TEXT_MODEL, "vision": VISION_MODEL},
}
(RESULTS_DIR / "environment.json").write_text(json.dumps(env_info, indent=2))
print(json.dumps(env_info, indent=2))
'''),
md(r'''
---
# Part C – Housekeeping

| Task | Command |
|---|---|
| Stop the app (keeps data) | `docker stop memos` |
| Start it again | `docker start memos` |
| **Reset** the app to a clean state | `docker rm -f memos && docker volume rm memos-data`, then re-run Part B |
| See running containers | `docker ps` |
| Free disk space at the end of the semester | `docker system prune -a --volumes` (removes **all** unused images!) |

The next cell resets the application. It is disabled by default (`RESET = False`). Reset before the final run of each milestone so that results do not depend on leftovers of earlier experiments, such as thousands of memos created by a load test.
'''),
code(r'''
RESET = False      # set to True and run this cell to wipe the application and its data
if RESET:
    sh(f"docker rm -f {APP_CONTAINER}", check=False)
    for v in APP_DATA_VOLUMES:
        sh(f"docker volume rm {v}", check=False)
    print("Application removed. Re-run Part B to start from a clean state.")
else:
    print("RESET is False: nothing was removed.")
'''),
md(r'''
## ✅ Checklist before Milestone 1
- [ ] All checks in A.9 show ✅
- [ ] Your application is selected and approved on eClass
- [ ] `course_config.py` SECTION 1 describes **your** application
- [ ] The application runs locally, you can sign in, and it contains realistic seed data
- [ ] The source code of the evaluated version is in `evaluation/target/`
- [ ] `evaluation/results/environment.json` exists

Continue with **01_Milestone1_Evaluation_Plan.ipynb**.
'''),
]

build("00_Setup_Tools_and_Target_Application.ipynb", cells)
