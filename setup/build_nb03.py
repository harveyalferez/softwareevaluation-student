from pathlib import Path
from nbbuild import build, md, code

SRC = Path(__file__).resolve().parent / "m3_src"


def writefile(target, name):
    """A %%writefile cell with the content of setup/m3_src/<name>."""
    return ("code", f"%%writefile {target}/{name}\n" + (SRC / name).read_text())


cells = [
md(r'''
# CPTE 343 – Midterm · Notebook 03
# Milestone 3 – Reliability, performance, and maintainability (due Feb 23)

**Goal:** measure *functional suitability*, *reliability*, *performance efficiency*, and *maintainability* (ISO/IEC 25010:2023) with tools, and check how far **AI-generated tests** and **LLM-based code review** can be trusted.

| Part | Method | Tool | Criteria in the plan |
|---|---|---|---|
| A | Functional and UI tests of the key tasks (end-to-end) and of the REST API | Playwright + pytest | FS-1, FS-2 |
| B | **AI-generated tests**: generate, run, repair, verify | Ollama (`qwen2.5-coder:7b`) + Playwright | (AI as tester) |
| C | Load testing: smoke, load, stress | k6 + `docker stats` | PE-1, PE-2, PE-3, RE-2 |
| D | Static code quality analysis | SonarQube Community Build | RE-1, MA-1, MA-2, MA-3 |
| E | **LLM-based code review**, cross-checked with SonarQube | Ollama + SonarQube | (AI as reviewer) |

**What you hand in:** a short report (test design and results, defects found with evidence, load-test results against the service-level objectives, SonarQube findings, the evaluation of the AI-generated tests and of the LLM code review, recommendations) and a 10-minute presentation.
'''),
md(r'''
## Tools for this milestone: install and verify
All of them were installed in notebook 00. Details and alternatives:

| Tool | Install | Verify |
|---|---|---|
| **pytest + pytest-playwright** | `pip install pytest pytest-playwright` then `python -m playwright install chromium` | `python -m pytest --version` |
| **Playwright codegen** (records selectors for you) | included | `python -m playwright codegen http://localhost:5230` |
| **k6** (Docker, recommended) | `docker pull grafana/k6:latest` | `docker run --rm grafana/k6 version` |
| k6 (native, optional) | macOS `brew install k6` · Windows `winget install k6 --source winget` · Linux: see <https://grafana.com/docs/k6/latest/set-up/install-k6/> | `k6 version` |
| **SonarQube Community Build** | `docker pull sonarqube:community` (needs ~3 GB RAM for Docker) | <http://localhost:9000> |
| **SonarScanner for npm** | nothing: `npx @sonar/scan` downloads it on first use (needs Node.js ≥ 22.12) | `npx --yes @sonar/scan --version` |
| **Ollama code model** | `ollama pull qwen2.5-coder:7b` (8 GB laptops: `qwen2.5-coder:3b`) | `ollama list` |

**Linux only:** SonarQube's embedded Elasticsearch needs `vm.max_map_count ≥ 262144`. Check it with `sysctl vm.max_map_count`; if it is lower, run `sudo sysctl -w vm.max_map_count=262144` (Docker Desktop on macOS and Windows already sets it).

Make sure the application is running (`docker start memos`) before you continue.
'''),
code(r'''
from course_config import *
import pandas as pd, numpy as np, requests, re, ast, threading, xml.etree.ElementTree as ET
import matplotlib.pyplot as plt
from IPython.display import display, Markdown
from scoring_matrix import status
pd.set_option("display.max_colwidth", 100); pd.set_option("display.width", 220)

M3 = milestone_dir(3)
TESTS = M3 / "tests"; TESTS.mkdir(exist_ok=True)
K6_DIR = M3 / "k6"; K6_DIR.mkdir(exist_ok=True)
plan = json.loads(PLAN_FILE.read_text())
wait_for_http(APP_URL)

def ok(label, cond): print(("✅ " if cond else "❌ ") + label)
ok("pytest-playwright installed", subprocess.run([sys.executable, "-m", "pytest", "--version"], capture_output=True).returncode == 0)
for img in ["grafana/k6:latest", "sonarqube:community"]:
    ok(f"Docker image {img}", subprocess.run(["docker", "image", "inspect", img], capture_output=True).returncode == 0)
ok(f"Node.js for the SonarQube scanner: {sh('node --version', quiet=True).strip()}", which("node") is not None)
ok(f"Ollama model {TEXT_MODEL}", TEXT_MODEL.split(":")[0] in sh("ollama list", quiet=True))
'''),
md(r'''
---
# Part A – Functional and UI testing with Playwright

### Test design
* **One end-to-end (E2E) test per key task** T1–T8 from Milestone 1, plus a few **negative tests** (wrong password, empty memo). Test names start with the task (`test_t5_...`), so we can compute **FS-1 = % of key tasks whose tests all pass**.
* **API tests** check the same functions through the REST API, including **access control** (can another user read my private memo?).
* **FS-2 = % of all functional test cases that pass.**
* Every test creates **its own data** (with a random `unique` string) and cleans it up, so tests are independent and can run in any order.
* Locators use **roles and accessible names** (`get_by_role("button", name="Save")`), as a screen reader would. These locators are robust, and they fail when the accessibility of the UI is broken, which is useful in itself.

**🔧 ADAPT:** to discover the locators of your application, run `python -m playwright codegen http://localhost:<port>` in a terminal: a browser opens and Playwright writes the code for everything you click.

The next cells write the test suite into `evaluation/m3/tests/` (`%%writefile` saves a cell as a file).
'''),
writefile("../evaluation/m3/tests", "pytest.ini"),
md(r'''
`conftest.py` holds the **fixtures**: reusable setup code that pytest passes to the tests that ask for it by name.
'''),
writefile("../evaluation/m3/tests", "conftest.py"),
md(r'''
`helpers.py` holds small **page helpers** (find a memo card, open its menu). Keeping them in one module makes the tests shorter and easier to maintain (the *page object* idea), and the AI-generated tests in Part B can import them too.
'''),
writefile("../evaluation/m3/tests", "helpers.py"),
writefile("../evaluation/m3/tests", "test_core_tasks.py"),
writefile("../evaluation/m3/tests", "test_api.py"),
md(r'''
### Run the tests
Equivalent terminal command: `cd evaluation/m3/tests && pytest -v`. Useful options:
* `--headed --slowmo 500`: watch the browser while the tests run;
* `--tracing retain-on-failure`: records a *trace* of every failing test. Open it with `python -m playwright show-trace <file>.zip` to replay the test step by step, with DOM snapshots and network calls;
* `--screenshot only-on-failure`: a screenshot of the page when a test fails.
'''),
code(r'''
env = {"APP_URL": APP_URL, "TEST_USER": TEST_USER, "TEST_PASSWORD": TEST_PASSWORD}
junit_manual = M3 / "junit_manual_tests.xml"
sh(f"cd '{TESTS}' && '{sys.executable}' -m pytest test_core_tasks.py test_api.py -v --tb=short "
   f"--junitxml='{junit_manual}' --screenshot only-on-failure --tracing retain-on-failure "
   f"--output '{M3 / 'test-artifacts'}'", env=env, check=False, tail=45)
'''),
code(r'''
def parse_junit(path):
    """One row per test case: outcome (passed/failed/error/skipped), time, and the failure message."""
    rows = []
    for tc in ET.parse(path).getroot().iter("testcase"):
        outcome, message = "passed", ""
        for tag in ("failure", "error", "skipped"):
            el = tc.find(tag)
            if el is not None:
                outcome = {"failure": "failed"}.get(tag, tag)
                message = (el.get("message") or el.text or "").strip().splitlines()[0][:300] if (el.get("message") or el.text) else ""
        rows.append({"file": tc.get("classname", "").split(".")[0], "test": re.sub(r"\[.*\]$", "", tc.get("name")),
                     "outcome": outcome, "seconds": float(tc.get("time", 0)), "message": message})
    return pd.DataFrame(rows)

res = parse_junit(junit_manual)
res["task"] = res.test.str.extract(r"test_(t\d)_", expand=False).str.upper()
display(res[["file", "test", "task", "outcome", "seconds", "message"]])

# FS-1: a key task is "completed" when all its E2E tests pass
per_task = res.dropna(subset=["task"]).groupby("task").outcome.apply(lambda s: (s == "passed").all())
tasks_ok = per_task.reindex([t["id"] for t in plan["tasks"]], fill_value=False)
fs1 = 100 * tasks_ok.mean()
fs2 = 100 * (res.outcome == "passed").mean()
print(f"Key tasks completed: {tasks_ok.sum()}/{len(tasks_ok)} -> FS-1 = {fs1:.1f} %")
print(f"Test cases passed  : {(res.outcome == 'passed').sum()}/{len(res)} -> FS-2 = {fs2:.1f} %")
save_measurement("FS-1", round(fs1, 1), f"Playwright E2E tests, {tasks_ok.sum()}/{len(tasks_ok)} key tasks")
save_measurement("FS-2", round(fs2, 1), f"pytest UI+API, {(res.outcome == 'passed').sum()}/{len(res)} test cases passed")
'''),
md(r'''
### A failing test is a hypothesis, not yet a defect
Before you report a failure as a defect, **reproduce it by hand** and rule out a bug in the test. Here `test_api_rejects_empty_memo` fails: the UI refuses to save an empty memo (*"Content, attachment, or file required"*), but the API accepts it. Reproduce it with `curl`:
'''),
code(r'''
token = memos_signin()
r = requests.post(f"{APP_URL}/api/memos", headers={"Authorization": f"Bearer {token}"}, json={"content": ""}, timeout=10)
print("HTTP", r.status_code, "->", r.text[:160])
if r.ok:
    requests.delete(f"{APP_URL}/api/{r.json()['name']}", headers={"Authorization": f"Bearer {token}"}, timeout=10)
print("\nEquivalent command:\ncurl -X POST http://localhost:5230/api/memos -H 'Authorization: Bearer <token>' "
      "-H 'Content-Type: application/json' -d '{\"content\":\"\"}'")
'''),
md(r'''
**Write it up like a bug report** in your evaluation report: title, version, steps to reproduce, expected vs. actual result, severity, and the ISO/IEC 25010 sub-characteristic (here *functional correctness*: validation is inconsistent between UI and API, so API clients can create empty memos). Search the project's issue tracker to see whether it is already known. Do not open issues on the real project without checking with the instructor.
'''),
md(r'''
---
# Part B – AI-generated tests
LLMs can write test code quickly, but the code may **not run**, use **locators that do not exist**, contain **assertions that test nothing**, or encode a **wrong expectation**. Here we measure that:

1. give the model the fixtures, one example test, the accessibility trees of two screens (from Milestone 2), and six new scenarios;
2. **run** the generated tests and classify every result automatically;
3. give the errors back to the model **once** (*self-repair*) and run again;
4. **you** verify each test by reading it (does it really test the scenario? would it fail if the feature were broken?).
'''),
code(r'''
SHOTS = milestone_dir(2) / "screens"
assert (SHOTS / "S2.aria.txt").exists(), "Run notebook 02 first: it captures the accessibility trees of the screens"
AI_SCENARIOS = [
    "AI1: The Save button is disabled while the memo editor is empty and becomes enabled after typing some text.",
    "AI2: A memo whose content is a Markdown task list ('- [ ] buy bread') is shown with a checkbox.",
    "AI3: The 'Open' item of a memo's '...' (More) menu navigates to a URL that contains /memos/.",
    "AI4: After archiving a memo with the 'Archive' menu item, the memo is listed on the /archived page.",
    "AI5: Clicking a #tag button inside a memo filters the timeline so that the URL contains 'tagSearch'.",
    "AI6: On the sign-in page, clicking the theme button 'Dark' changes the <html> element (a 'dark' class or attribute).",
]
core_src = (TESTS / "test_core_tasks.py").read_text()
helpers = (TESTS / "helpers.py").read_text()
example_test = re.search(r"(# T5 - Edit.*?)\n# T6", core_src, re.S).group(1)
context = f"""You write end-to-end tests in Python with pytest and the Playwright *sync* API for the web app {APP_NAME}.

The file conftest.py (already present, do NOT repeat it) provides these fixtures and names:
{(TESTS / 'conftest.py').read_text()}

The module helpers.py (already present) contains page helpers; import them with
"from helpers import memo_card, open_memo_menu, wait_until":
{helpers}

An existing test that works (style to follow):
import re
from playwright.sync_api import expect
from conftest import BASE_URL
from helpers import memo_card, open_memo_menu, wait_until
{example_test}

Remember: expect() takes a Locator or a Page, never a string (use expect(page).to_have_url(re.compile(...))).

Accessibility tree of the timeline page after signing in:
{(SHOTS / 'S2.aria.txt').read_text()[:2500]}

Accessibility tree with the '...' (More) menu of a memo open:
{(SHOTS / 'S3.aria.txt').read_text()[-1500:]}
"""
gen_prompt = context + "\nWrite ONE complete Python test file with one test function per scenario, named test_ai1_..., test_ai2_..., etc.:\n" + \
             "\n".join(AI_SCENARIOS) + "\nReturn only the Python code."
code_schema = {"type": "object", "properties": {"code": {"type": "string"}}, "required": ["code"]}

def clean_code(text):
    m = re.search(r"```(?:python)?\n(.*?)```", text, re.S)
    return (m.group(1) if m else text).strip() + "\n"

t0 = time.time()
gen = ask_llm(gen_prompt, schema=code_schema, num_ctx=16384, purpose="M3 generate Playwright tests")
ai_code = clean_code(gen["code"])
(TESTS / "test_ai_generated.py").write_text(ai_code)
print(f"Generated {len(ai_code.splitlines())} lines in {time.time()-t0:.0f}s -> {TESTS / 'test_ai_generated.py'}\n")
print(ai_code)
'''),
md(r'''
### Static checks before running
Does the file parse? How many test functions did the model write, and how many **assertions** does each contain? A test without assertions always passes and proves nothing.
'''),
code(r'''
def static_check(source):
    try:
        tree = ast.parse(source)
    except SyntaxError as e:
        print("❌ SyntaxError:", e)
        return pd.DataFrame()
    rows = []
    for fn in [n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name.startswith("test_")]:
        asserts = sum(isinstance(n, ast.Assert) for n in ast.walk(fn))
        expects = sum(isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute) and n.func.attr.startswith(("to_", "not_to_"))
                      for n in ast.walk(fn))
        rows.append({"test": fn.name, "lines": fn.end_lineno - fn.lineno + 1, "assert statements": asserts,
                     "expect(...) assertions": expects, "fixtures": ", ".join(a.arg for a in fn.args.args)})
    return pd.DataFrame(rows)

static_v1 = static_check(ai_code)
static_v1
'''),
code(r'''
def run_tests(filename, junit_name):
    junit = M3 / junit_name
    junit.unlink(missing_ok=True)
    sh(f"cd '{TESTS}' && '{sys.executable}' -m pytest {filename} -v --tb=short --junitxml='{junit}'",
       env=env, check=False, tail=25)
    return parse_junit(junit) if junit.exists() else pd.DataFrame(columns=["test", "outcome", "message"])

def categorize(row):
    msg = row["message"]
    if row["outcome"] == "passed":
        return "passed - verify it really tests the scenario"
    if row["outcome"] == "error" or re.search(r"SyntaxError|ImportError|NameError|fixture .* not found", msg):
        return "invalid test (does not run)"
    if re.search(r"ValueError|TypeError|AttributeError|Unsupported type", msg):
        return "invalid test (misuses the Playwright API)"
    if re.search(r"Timeout|waiting for|strict mode violation|not found|resolved to 0 elements", msg, re.I):
        return "wrong locator or timing (probably a test bug)"
    if re.search(r"AssertionError|expect|assert", msg, re.I):
        return "assertion failed - test bug or real defect? verify by hand"
    return "other failure"

ai_v1 = run_tests("test_ai_generated.py", "junit_ai_v1.xml")
if len(ai_v1):
    ai_v1["category"] = ai_v1.apply(categorize, axis=1)
ai_v1[["test", "outcome", "category", "message"]] if len(ai_v1) else print("No test results (the file did not even load)")
'''),
md(r'''
### Self-repair: give the errors back to the model (one round)
This is how developers use AI assistants in practice. Does the pass rate improve, and does it improve **for the right reason**? A model can "fix" a test by deleting its assertions; compare the assertion counts.
'''),
code(r'''
failures = "\n".join(f"- {r.test}: {r.outcome}: {r.message}" for r in ai_v1.itertuples() if r.outcome != "passed") if len(ai_v1) \
           else "The test file could not be collected by pytest (syntax or import error)."
repair_prompt = context + f"""
This test file was generated for the scenarios below:
{chr(10).join(AI_SCENARIOS)}

```python
{ai_code}
```
Running it with pytest gave these failures:
{failures}

Fix the tests so that they test the scenarios correctly. Do not remove assertions; a test must still fail if the
feature is broken. Return the complete corrected Python file."""
rep = ask_llm(repair_prompt, schema=code_schema, num_ctx=16384, purpose="M3 self-repair Playwright tests")
ai_code_v2 = clean_code(rep["code"])
(TESTS / "test_ai_generated_v2.py").write_text(ai_code_v2)
static_v2 = static_check(ai_code_v2)
ai_v2 = run_tests("test_ai_generated_v2.py", "junit_ai_v2.xml")
if len(ai_v2):
    ai_v2["category"] = ai_v2.apply(categorize, axis=1)
ai_v2[["test", "outcome", "category", "message"]] if len(ai_v2) else print("No test results")
'''),
code(r'''
def rate(df): return (df.outcome == "passed").mean() * 100 if len(df) else 0.0
summary_ai = pd.DataFrame({
    "round 1 (generated)": {"tests": len(ai_v1), "passed %": rate(ai_v1),
                            "assertions": int(static_v1.filter(like="assert").sum().sum()) if len(static_v1) else 0},
    "round 2 (self-repaired)": {"tests": len(ai_v2), "passed %": rate(ai_v2),
                                "assertions": int(static_v2.filter(like="assert").sum().sum()) if len(static_v2) else 0},
}).T
display(summary_ai.round(1))

# Verification template: YOU fill in human_verdict for every generated test
verif = ai_v2[["test", "outcome", "category"]].copy() if len(ai_v2) else pd.DataFrame(columns=["test", "outcome", "category"])
verif = verif.merge(static_v2[["test", "assert statements", "expect(...) assertions"]], on="test", how="left") if len(static_v2) else verif
verif["human_verdict"] = ""      # valid | valid-but-weak | invalid | found-real-defect
verif["notes"] = ""
vfile = M3 / "ai_tests_verification.csv"
if not vfile.exists():
    verif.to_csv(vfile, index=False)
    print("Verification template written to", vfile)
verif
'''),
md(r'''
**Verify each generated test by hand** (`ai_tests_verification.csv`, column `human_verdict`):
* **valid**: tests the scenario, with a meaningful assertion;
* **valid-but-weak**: passes, but would also pass if the feature were broken (e.g., it only checks that the page loaded);
* **invalid**: tests something else, or cannot work;
* **found-real-defect**: fails because the application is wrong (reproduce it by hand first!).

Report: compile rate, pass rate before and after repair, and the share of **valid** tests after *your* verification. The last number is the one that matters. A quick way to check a passing test is a **mutation**: break the expectation (e.g., change the expected URL) and check that the test fails.
'''),
md(r'''
---
# Part C – Performance and load testing with k6
[k6](https://grafana.com/docs/k6/) simulates many **virtual users (VUs)** that run a JavaScript scenario against the server. We run three **load profiles**:

| Profile | VUs | Purpose |
|---|---|---|
| smoke | 1 for 30 s | does the script work? baseline latency |
| load | ramp to 20, hold 1 min | the expected (nominal) load → **PE-1** (p95 latency), **RE-2** (% checks passed) |
| stress | ramp to 100, hold 1 min | 5× the nominal load → **PE-2** (% failed requests) |

**Service-level objectives (SLOs)** are written as k6 *thresholds*: p95 latency < 500 ms, < 1 % failed requests, > 99 % successful checks. While k6 runs, we sample the CPU and memory of the application container with `docker stats` → **PE-3**.

> Percentiles, not averages: **p95 = 300 ms** means 95 % of the requests took at most 300 ms. Averages hide the slow requests that users actually notice.

## C.1 Know what you are measuring: the application's rate limiter
The first time we ran the *load* profile against our Memos instance, **71 % of the requests "failed"**, yet the failures came back in under a millisecond. A server that is overloaded gets *slower*; this one refused requests *instantly*. Before writing "Memos cannot handle 20 users" in a report, we investigated:
* the failed responses have status **429 Too Many Requests**;
* the repository documents it: `docs/design/api-abuse-controls.md` describes an **in-process rate limiter, on by default since v0.31**: 600 requests/min per authenticated user, 120 writes/min per user, 10 failed sign-ins per account per 15 min, …, with a switch to turn it off (`--rate-limit=false`, or the environment variable `MEMOS_RATE_LIMIT=false`).

All our virtual users share **one account**, so 20 VUs × ~4 requests/s exceed the per-user budget. The limiter works **as designed**: it is a **security strength** (OWASP API4:2023 *Unrestricted Resource Consumption*; brute-force protection, see Milestone 4), not a performance defect.

The next cell demonstrates it directly: 700 quick requests in a row exceed the 600/min budget.

**Lesson for your own application:** read the documentation and configuration before load testing, check the **status codes** of failures, and separate *protection* (the limiter) from *capacity* (the server). 🔧 ADAPT: look for rate limiting in your app (`grep -ri "rate.limit\|throttl" <source>`), and in the reverse proxy if it ships one.
'''),
code(r'''
def burst(base_url, token, n=700):
    """n sequential GET requests as fast as possible; count the status codes."""
    s = requests.Session(); s.headers["Authorization"] = f"Bearer {token}"
    codes, first_429 = collections.Counter(), None
    t0 = time.time()
    for _ in range(n):
        r = s.get(f"{base_url}/api/memos?pageSize=5", timeout=10)
        codes[r.status_code] += 1
        if r.status_code == 429 and first_429 is None:
            first_429 = r
    return codes, time.time() - t0, first_429

import collections
codes, secs, r429 = burst(APP_URL, memos_signin())
print(f"Production configuration: {dict(codes)} in {secs:.1f}s")
if r429 is not None:
    print("\nFirst refused response:")
    print("  status :", r429.status_code, r429.text[:160])
    for h in ["Retry-After", "RateLimit", "RateLimit-Policy"]:
        print(f"  {h:17s}:", r429.headers.get(h))
(M3 / "rate_limit_evidence.json").write_text(json.dumps({"requests": sum(codes.values()), "status_codes": dict(codes),
    "seconds": round(secs, 2), "retry_after": r429.headers.get("Retry-After") if r429 is not None else None}, indent=2))
'''),
md(r'''
## C.2 A separate performance-test instance
To measure **capacity**, we start a **second, throw-away instance** of the same image with the limiter switched off (`-e MEMOS_RATE_LIMIT=false`), on another port and with its own data volume, so the evaluated instance and its data are not touched. Equivalent command:
```bash
docker run -d --name memos-perf --network softeval-net -p 15231:5230 -e MEMOS_RATE_LIMIT=false -v memos-perf-data:/var/opt/memos neosmemo/memos:26.11.3
```
State this configuration change in the report: the numbers describe the server *without* its abuse protection. In production, each individual user is limited to 600 requests per minute.
'''),
code(r'''
PERF, PERF_PORT = f"{APP_CONTAINER}-perf", 15231
PERF_URL, PERF_URL_INTERNAL = f"http://localhost:{PERF_PORT}", f"http://{PERF}:{APP_PORT}"
sh(f"docker rm -f {PERF}; docker volume rm {PERF}-data", check=False, quiet=True)
sh(f"docker run -d --name {PERF} --network {DOCKER_NETWORK} -p {PERF_PORT}:{APP_PORT} "
   f"-e MEMOS_RATE_LIMIT=false -v {PERF}-data:/var/opt/memos {APP_IMAGE}")
wait_for_http(PERF_URL)
requests.post(f"{PERF_URL}/api/users", json={"username": TEST_USER, "password": TEST_PASSWORD}, timeout=10).raise_for_status()
perf_h = {"Authorization": f"Bearer {memos_signin(base_url=PERF_URL)}"}
for i in range(50):        # some realistic data, so that "list" returns a full page
    requests.post(f"{PERF_URL}/api/memos", headers=perf_h, json={"content": f"Seed memo {i} for the performance test #seed"}, timeout=10)
r = requests.post(f"{PERF_URL}/api/users/{TEST_USER}/personalAccessTokens", headers=perf_h,
                  json={"description": "k6 load test (Milestone 3)", "expiresInDays": 1}, timeout=10)
r.raise_for_status()
K6_TOKEN = r.json()["token"]
codes, secs, _ = burst(PERF_URL, K6_TOKEN)
print(f"Performance-test instance (limiter off): {dict(codes)} in {secs:.1f}s")
assert 429 not in codes, "the rate limiter is still on: check the MEMOS_RATE_LIMIT variable"
'''),
writefile("../evaluation/m3/k6", "memos_load.js"),
code(r'''
def parse_mem(s):
    """'23.5MiB / 7.6GiB' -> 23.5 (MiB)"""
    v = s.split("/")[0].strip()
    num = re.match(r"[\d.]+", v).group()
    return float(num) * {"B": 1 / 2**20, "KiB": 1 / 1024, "kB": 1 / 1024, "MiB": 1, "MB": 1, "GiB": 1024, "GB": 1024}.get(v[len(num):], 1)

def run_k6(profile, base_url_internal, token, container):
    samples, stop = [], threading.Event()
    def sampler():                                     # docker stats every ~1-2 s while k6 runs
        t0 = time.time()
        while not stop.is_set():
            out = subprocess.run(["docker", "stats", "--no-stream", "--format", "{{.CPUPerc}};{{.MemUsage}}", container],
                                 capture_output=True, text=True).stdout.strip()
            if out:
                cpu, mem = out.split(";")
                samples.append({"t": time.time() - t0, "cpu %": float(cpu.rstrip("%")), "mem MiB": parse_mem(mem)})
    th = threading.Thread(target=sampler); th.start()
    try:
        sh(f"docker run --rm -u $(id -u):$(id -g) --network {DOCKER_NETWORK} -v '{K6_DIR}':/scripts "
           f"-e PROFILE={profile} -e BASE_URL={base_url_internal} -e TOKEN={token} grafana/k6:latest "
           f"run --quiet --summary-export /scripts/summary_{profile}.json /scripts/memos_load.js",
           check=False, tail=32)
    finally:
        stop.set(); th.join()
    res = pd.DataFrame(samples); res["profile"] = profile
    return json.loads((K6_DIR / f"summary_{profile}.json").read_text())["metrics"], res

k6_results, k6_stats = {}, []
for profile in ["smoke", "load", "stress"]:
    banner(f"k6 profile: {profile}  (performance-test instance)")
    k6_results[profile], st = run_k6(profile, PERF_URL_INTERNAL, K6_TOKEN, PERF)
    k6_stats.append(st)
k6_stats = pd.concat(k6_stats, ignore_index=True)
k6_stats.to_csv(K6_DIR / "docker_stats.csv", index=False)
'''),
code(r'''
def k6_row(m):
    d = m["http_req_duration"]
    return {"requests": m["http_reqs"]["count"], "req/s": m["http_reqs"]["rate"], "avg ms": d["avg"], "med ms": d["med"],
            "p90 ms": d["p(90)"], "p95 ms": d["p(95)"], "p99 ms": d["p(99)"], "max ms": d["max"],
            "failed %": 100 * m["http_req_failed"]["value"], "rate-limited (429)": m.get("rate_limited", {}).get("count", 0),
            "checks passed %": 100 * m["checks"]["value"],
            "SLOs met": all(not v for name, met in m.items() for v in met.get("thresholds", {}).values())}
k6_table = pd.DataFrame({p: k6_row(m) for p, m in k6_results.items()}).T
peak = k6_stats.groupby("profile")[["cpu %", "mem MiB"]].max().add_prefix("peak ")
k6_table = k6_table.join(peak)
k6_table.to_csv(K6_DIR / "k6_summary.csv")
display(k6_table.round(1))

endpoints = pd.DataFrame({p: {ep: m[f"http_req_duration{{name:{ep}}}"]["p(95)"] for ep in ["list", "create", "get", "delete"]}
                          for p, m in k6_results.items()})
fig, ax = plt.subplots(1, 3, figsize=(16, 4))
endpoints.plot.bar(ax=ax[0], rot=0, title="p95 latency per endpoint (ms)"); ax[0].axhline(500, ls="--", c="red")
for p, g in k6_stats.groupby("profile", sort=False):
    ax[1].plot(g["t"], g["cpu %"], label=p); ax[2].plot(g["t"], g["mem MiB"], label=p)
ax[1].set_title("CPU of the app container (%)"); ax[2].set_title("Memory of the app container (MiB)")
for a in ax[1:]: a.set_xlabel("seconds"); a.legend()
plt.tight_layout(); plt.savefig(K6_DIR / "k6_results.png", dpi=150); plt.show()
'''),
code(r'''
save_measurement("PE-1", round(k6_table.loc["load", "p95 ms"], 1), "k6 load profile (20 VUs), p95 of all requests, rate limiter off")
save_measurement("PE-2", round(k6_table.loc["stress", "failed %"], 3), "k6 stress profile (100 VUs), % failed requests, rate limiter off")
save_measurement("PE-3", round(k6_stats["mem MiB"].max(), 1), "docker stats, peak memory during smoke/load/stress")
save_measurement("RE-2", round(k6_table.loc["load", "checks passed %"], 2), "k6 load profile, % of checks passed, rate limiter off")

# Remove the throw-away performance-test instance and its data
sh(f"docker rm -f {PERF} && docker volume rm {PERF}-data", check=False)
'''),
md(r'''
**Interpreting the results.** Is there a *knee*, a load level at which latency grows much faster than the load? Which endpoint is the slowest (writes usually are; here the SQLite `create`/`delete`)? Did memory return to its baseline after the test (no leak)? Remember the **limits of the experiment**: k6 and the app share one computer, the database is small, the network is local, and the limiter was off. Results on a real server will differ; state this as a threat to validity.

To find the breaking point, increase the stress profile (200, 400 VUs…) until the SLOs fail. **Only against your local instance.**
'''),
md(r'''
---
# Part D – Code quality with SonarQube
[SonarQube Community Build](https://www.sonarsource.com/open-source-editions/) analyses the source code with thousands of rules and reports:
* **Issues** classified by the software quality they impact (*reliability*, *security*, *maintainability*) and by severity;
* **Ratings A–E** (1–5) for reliability, security, and maintainability. The maintainability rating comes from the **technical debt ratio**: estimated time to fix all code smells ÷ estimated time to write the code (A ≤ 5 %, B ≤ 10 %, C ≤ 20 %, D ≤ 50 %);
* **Duplications**, **complexity** (cyclomatic and cognitive), and a **quality gate** (pass/fail).

Equivalent terminal commands:
```bash
docker run -d --name sonarqube --network softeval-net -p 9000:9000 \
  -v sonarqube_data:/opt/sonarqube/data -v sonarqube_extensions:/opt/sonarqube/extensions sonarqube:community
# open http://localhost:9000, sign in with admin/admin, change the password, create a token, then:
cd evaluation/target/memos
npx @sonar/scan -Dsonar.host.url=http://localhost:9000 -Dsonar.token=<token> -Dsonar.projectKey=memos
```
'''),
code(r'''
state = subprocess.run(["docker", "inspect", "-f", "{{.State.Status}}", "sonarqube"], capture_output=True, text=True).stdout.strip()
if state == "running":
    print("SonarQube container already running")
elif state:
    sh("docker start sonarqube")
else:
    sh(f"docker run -d --name sonarqube --network {DOCKER_NETWORK} -p 9000:9000 "
       "-v sonarqube_data:/opt/sonarqube/data -v sonarqube_extensions:/opt/sonarqube/extensions "
       "-v sonarqube_logs:/opt/sonarqube/logs sonarqube:community")
t0 = time.time()
while True:                      # first start takes 1-3 minutes
    try:
        s = requests.get(f"{SONAR_URL}/api/system/status", timeout=5).json()
        if s["status"] == "UP":
            break
    except Exception:
        pass
    if time.time() - t0 > 600:
        raise TimeoutError("SonarQube did not start: check `docker logs sonarqube`")
    time.sleep(5)
print(f"SonarQube {s['version']} is UP ({time.time()-t0:.0f}s)")
'''),
code(r'''
# Change the default password the first time (SonarQube forces it), then create a fresh analysis token.
AUTH = ("admin", SONAR_ADMIN_PASSWORD)
if requests.get(f"{SONAR_URL}/api/authentication/validate", auth=("admin", "admin"), timeout=10).json().get("valid"):
    requests.post(f"{SONAR_URL}/api/users/change_password", auth=("admin", "admin"),
                  params={"login": "admin", "previousPassword": "admin", "password": SONAR_ADMIN_PASSWORD}, timeout=10).raise_for_status()
    print("Default admin password changed")
assert requests.get(f"{SONAR_URL}/api/authentication/validate", auth=AUTH, timeout=10).json()["valid"], "wrong SonarQube password"

requests.post(f"{SONAR_URL}/api/user_tokens/revoke", auth=AUTH, params={"name": "softeval-notebook"}, timeout=10)
SONAR_TOKEN = requests.post(f"{SONAR_URL}/api/user_tokens/generate", auth=AUTH,
                            params={"name": "softeval-notebook"}, timeout=10).json()["token"]
r = requests.post(f"{SONAR_URL}/api/projects/create", auth=AUTH,
                  params={"project": SONAR_PROJECT_KEY, "name": f"{APP_NAME} {APP_VERSION}"}, timeout=10)
print("Project:", SONAR_PROJECT_KEY, "(created)" if r.ok else "(already exists)")
'''),
md(r'''
### Run the analysis
We tell the scanner what is **production code** and what is **test code**, and we exclude **generated code** (protocol-buffer stubs) and third-party code: measuring code nobody wrote by hand distorts every metric. **🔧 ADAPT** the exclusions to your project's layout.
'''),
code(r'''
SCANNER_WORK = M3 / "sonar-scannerwork"
EXCLUSIONS = "**/node_modules/**,proto/gen/**,web/src/types/proto/**,**/*_test.go,docs/**,**/*.test.ts,**/*.test.tsx"
t0 = time.time()
sh(f"cd '{SRC_DIR}' && npx --yes @sonar/scan "
   f"-Dsonar.host.url={SONAR_URL} -Dsonar.token={SONAR_TOKEN} -Dsonar.projectKey={SONAR_PROJECT_KEY} "
   f"-Dsonar.projectVersion={APP_VERSION} -Dsonar.sources=. -Dsonar.exclusions='{EXCLUSIONS}' "
   f"-Dsonar.tests=. -Dsonar.test.inclusions='**/*_test.go,**/*.test.ts,**/*.test.tsx' "
   f"-Dsonar.working.directory='{SCANNER_WORK}'", tail=6)
task_id = re.search(r"ceTaskId=(\S+)", (SCANNER_WORK / "report-task.txt").read_text()).group(1)
while (task := requests.get(f"{SONAR_URL}/api/ce/task", auth=AUTH, params={"id": task_id}, timeout=10).json()["task"])["status"] in ("PENDING", "IN_PROGRESS"):
    time.sleep(3)
print(f"Analysis {task['status']} in {time.time()-t0:.0f}s -> {SONAR_URL}/dashboard?id={SONAR_PROJECT_KEY}")
'''),
code(r'''
METRICS = ["ncloc", "ncloc_language_distribution", "bugs", "vulnerabilities", "code_smells", "security_hotspots",
           "reliability_rating", "security_rating", "sqale_rating", "sqale_index", "sqale_debt_ratio",
           "duplicated_lines_density", "complexity", "cognitive_complexity",
           "software_quality_reliability_issues", "software_quality_security_issues", "software_quality_maintainability_issues"]
meas = requests.get(f"{SONAR_URL}/api/measures/component", auth=AUTH,
                    params={"component": SONAR_PROJECT_KEY, "metricKeys": ",".join(METRICS)}, timeout=10).json()
sonar = {m["metric"]: m.get("value") for m in meas["component"]["measures"]}
LETTER = {"1.0": "A", "2.0": "B", "3.0": "C", "4.0": "D", "5.0": "E"}
for k in ["reliability_rating", "security_rating", "sqale_rating"]:
    sonar[k + " (letter)"] = LETTER.get(sonar.get(k), "?")
gate = requests.get(f"{SONAR_URL}/api/qualitygates/project_status", auth=AUTH, params={"projectKey": SONAR_PROJECT_KEY}, timeout=10).json()
sonar["quality gate"] = gate["projectStatus"]["status"]
(M3 / "sonar_measures.json").write_text(json.dumps(sonar, indent=2))
pd.Series(sonar, name="value").to_frame()
'''),
code(r'''
def sonar_issues(**params):
    out, page = [], 1
    while True:
        d = requests.get(f"{SONAR_URL}/api/issues/search", auth=AUTH, timeout=30,
                         params={"componentKeys": SONAR_PROJECT_KEY, "resolved": "false", "ps": 500, "p": page, **params}).json()
        out += d["issues"]
        if page * 500 >= d["total"] or page >= 20:
            return out
        page += 1

issues = sonar_issues()
iss = pd.DataFrame([{"rule": i["rule"], "file": i["component"].split(":", 1)[1], "line": i.get("line"),
                     "message": i["message"],
                     "quality": ", ".join(x["softwareQuality"] for x in i.get("impacts", [])),
                     "impact severity": ", ".join(x["severity"] for x in i.get("impacts", [])),
                     "effort": i.get("effort")} for i in issues])
iss.to_csv(M3 / "sonar_issues.csv", index=False)
print(f"{len(iss)} open issues")
display(pd.crosstab(iss.quality, iss["impact severity"], margins=True))
print("Most frequent rules:")
iss.groupby(["rule", "quality"]).agg(count=("message", "size"), example=("message", "first")).sort_values("count", ascending=False).head(10)
'''),
code(r'''
# The most complex files: where maintenance effort (and bugs) concentrate
tree = requests.get(f"{SONAR_URL}/api/measures/component_tree", auth=AUTH, timeout=30, params={
    "component": SONAR_PROJECT_KEY, "qualifiers": "FIL", "metricKeys": "cognitive_complexity,complexity,ncloc",
    "s": "metric", "metricSort": "cognitive_complexity", "metricSortFilter": "withMeasuresOnly", "asc": "false", "ps": 100}).json()
files = pd.DataFrame([{"file": c["path"], **{m["metric"]: float(m["value"]) for m in c["measures"]}} for c in tree["components"]])
files = files.sort_values("cognitive_complexity", ascending=False)
files.head(10)
'''),
code(r'''
rating = float(sonar["reliability_rating"])
save_measurement("RE-1", rating, f"SonarQube reliability rating {LETTER.get(sonar['reliability_rating'])}")
save_measurement("MA-1", float(sonar["sqale_debt_ratio"]), "SonarQube technical debt ratio (%)")
save_measurement("MA-2", float(sonar["duplicated_lines_density"]), "SonarQube duplicated lines density (%)")
loc = pd.read_csv(milestone_dir(1) / "lines_of_code.csv", index_col=0)   # counted in Milestone 1
ratio = 100 * loc.loc["Go", "test LOC"] / loc.loc["Go", "production LOC"]
save_measurement("MA-3", round(ratio, 1), "Go test LOC / Go production LOC (Milestone 1 line count)")
'''),
md(r'''
---
# Part E – LLM-based code review, cross-checked with SonarQube
We ask the code model to review four 120-line windows of code:
* in the **three files where SonarQube found the most issues**, the window that contains most of them, so that we can measure whether the LLM finds what SonarQube finds;
* in the **most complex Go file** (by cognitive complexity), its most branch-heavy window. SonarQube found no issues in the Go code: can the LLM find something there?

Then we:
1. **cross-check** each LLM finding with the SonarQube issues on the same lines (± 3 lines). *Corroborated* findings are more likely real, but SonarQube is not ground truth either;
2. compute the **share of SonarQube issues in those windows that the LLM also found** (a rough recall against SonarQube);
3. **you** verify every LLM finding by reading the code (true positive, false positive, or unsure) → **precision**.
'''),
code(r'''
review_schema = {"type": "object", "properties": {"findings": {"type": "array", "items": {"type": "object", "properties": {
    "line": {"type": "integer"},
    "category": {"type": "string", "enum": ["bug", "security", "error-handling", "performance", "maintainability"]},
    "severity": {"type": "string", "enum": ["low", "medium", "high"]},
    "description": {"type": "string"}, "suggestion": {"type": "string"}},
    "required": ["line", "category", "severity", "description", "suggestion"]}}}, "required": ["findings"]}

def windows(lines, size=120, step=60, k=2):
    """The k most branch-heavy, non-overlapping windows of a file."""
    score = lambda a: sum(len(re.findall(r"\b(if|for|switch|case|select|go)\b|&&|\|\|", l)) for l in lines[a:a + size])
    starts = sorted(range(0, max(1, len(lines) - size + 1), step), key=score, reverse=True)
    chosen = []
    for s0 in starts:
        if all(abs(s0 - c) >= size for c in chosen):
            chosen.append(s0)
        if len(chosen) == k:
            break
    return sorted(chosen)

LANG = {".go": "Go", ".ts": "TypeScript", ".tsx": "TypeScript (React)", ".js": "JavaScript", ".py": "Python", ".java": "Java"}
code_iss = iss[iss.file.map(lambda f: Path(f).suffix in LANG)].dropna(subset=["line"])
targets = []
for path in code_iss.groupby("file").size().sort_values(ascending=False).index[:3]:
    n = len((SRC_DIR / path).read_text().splitlines())
    lns = code_iss[code_iss.file == path].line.astype(int)
    start = max(range(0, max(1, n - 119), 20), key=lambda s0: ((lns > s0) & (lns <= s0 + 120)).sum())
    targets.append((path, start))
go_file = next(f for f in files.file if f.endswith(".go") and not f.endswith("_test.go"))
targets.append((go_file, windows((SRC_DIR / go_file).read_text().splitlines(), k=1)[0]))
review_files = [p for p, _ in targets]

findings, reviewed = [], []
for path, start in targets:
    lines = (SRC_DIR / path).read_text().splitlines()
    end = min(len(lines), start + 120)
    numbered = "\n".join(f"{i + 1:5d}| {lines[i]}" for i in range(start, end))
    prompt = f"""You are a senior {LANG[Path(path).suffix]} reviewer. Review this excerpt of {path} (lines {start + 1}-{end}) from the open-source
project {APP_NAME}. List the most important problems (at most 5) that you can point to on a specific line: bugs,
security weaknesses, missing error handling, performance problems (e.g. slow regular expressions), or
maintainability issues. Use the line numbers shown on the left. Return an empty list only if you are confident
that the excerpt has no problems.

{numbered}"""
    out = ask_llm(prompt, schema=review_schema, num_ctx=16384, purpose=f"M3 code review {path}:{start + 1}")
    reviewed.append((path, start + 1, end))
    for f in out["findings"]:
        findings.append({"file": path, "window": f"{start + 1}-{end}", **f})
    print(f"reviewed {path}:{start + 1}-{end}")
llm_rev = pd.DataFrame(findings)
print(f"{len(llm_rev)} findings in {len(reviewed)} windows")
llm_rev.head(20)
'''),
code(r'''
# Cross-check with SonarQube issues in the same windows
sq = iss[iss.file.isin(review_files)].dropna(subset=["line"]).copy()
sq_in = pd.concat([sq[(sq.file == p) & sq.line.between(a, b)] for p, a, b in reviewed]) if len(sq) else sq
def sonar_match(row):
    near = sq_in[(sq_in.file == row.file) & ((sq_in.line - row.line).abs() <= 3)]
    return "; ".join(near.rule) if len(near) else ""
if len(llm_rev):
    llm_rev["sonar match (±3 lines)"] = llm_rev.apply(sonar_match, axis=1)
    llm_rev["inside window"] = llm_rev.apply(lambda r: any(p == r.file and a <= r.line <= b for p, a, b in reviewed), axis=1)
found_by_llm = sum(any((r.file == f.file) and abs(r.line - f.line) <= 3 for f in llm_rev.itertuples()) for r in sq_in.itertuples()) if len(llm_rev) else 0
cross = {
    "LLM findings": len(llm_rev),
    "LLM findings with a line outside the reviewed window (hallucinated location)": int((~llm_rev["inside window"]).sum()) if len(llm_rev) else 0,
    "LLM findings corroborated by SonarQube": int((llm_rev["sonar match (±3 lines)"] != "").sum()) if len(llm_rev) else 0,
    "SonarQube issues in the reviewed windows": len(sq_in),
    "of which also reported by the LLM": int(found_by_llm),
}
display(pd.Series(cross, name="count").to_frame())
if len(llm_rev):
    display(pd.crosstab(llm_rev.category, llm_rev.severity, margins=True))
'''),
code(r'''
# Show each LLM finding with its code, so that you can verify it
def show_finding(r, context=3):
    lines = (SRC_DIR / r["file"]).read_text().splitlines()
    a, b = max(0, r["line"] - 1 - context), min(len(lines), r["line"] + context)
    snippet = "\n".join(f"{'>>' if i + 1 == r['line'] else '  '}{i + 1:5d}| {lines[i]}" for i in range(a, b))
    display(Markdown(f"**{r['file']}:{r['line']}** · {r['category']} · {r['severity']} · "
                     f"SonarQube: {r['sonar match (±3 lines)'] or '—'}\n\n"
                     f"*LLM:* {r['description']}\n\n```go\n{snippet}\n```"))

for r in llm_rev.head(5).to_dict("records"):
    show_finding(r)

rfile = M3 / "llm_review_verification.csv"
if len(llm_rev) and not rfile.exists():
    llm_rev.assign(human_verdict="", notes="").to_csv(rfile, index=False)     # TP | FP | unsure
    print("Verification template:", rfile)
ver = pd.read_csv(rfile) if rfile.exists() else pd.DataFrame()
if len(ver) and ver.human_verdict.notna().any():
    v = ver.human_verdict.dropna()
    print(f"Precision of the LLM review (your verdicts): {(v == 'TP').mean():.0%} of {len(v)} verified findings")
else:
    print("Fill in human_verdict (TP / FP / unsure) in", rfile, "to compute the precision of the LLM review.")
'''),
md(r'''
**For your report:** the precision (your verdicts), what kind of findings were false positives (generic advice? misread Go semantics? wrong line numbers?), real problems found by the LLM but **not** by SonarQube, and SonarQube issues the LLM missed. Would you let this model review pull requests unsupervised?
'''),
md(r'''
---
# Summary of Milestone 3
'''),
code(r'''
st = status(plan, load_measurements())
display(st[st.milestone.isin(["M1", "M2", "M3"])])
print(f"AI-generated tests: {rate(ai_v1):.0f}% passed after generation, {rate(ai_v2):.0f}% after one self-repair round "
      f"(verify them!).  LLM review: {cross['LLM findings']} findings, {cross['LLM findings corroborated by SonarQube']} corroborated by SonarQube.")
'''),
md(r'''
## ✅ Milestone 3 deliverables checklist
- [ ] Test plan: one E2E test per key task + negative + API tests; results table (pass/fail) → FS-1, FS-2
- [ ] Every failing test analysed: test bug or defect? Defects written up as bug reports with steps to reproduce
- [ ] AI-generated tests: the prompt, the generated code, compile and pass rates before and after self-repair, **your** verification (`ai_tests_verification.csv`)
- [ ] k6: script, profiles, the results table and charts, SLOs met or not, resource usage, threats to validity → PE-1, PE-2, PE-3, RE-2
- [ ] SonarQube: ratings, quality gate, issues by quality and severity, most frequent rules, most complex files → RE-1, MA-1, MA-2, MA-3
- [ ] LLM code review: findings, cross-check with SonarQube, **your** verdicts and the precision (`llm_review_verification.csv`)
- [ ] 10-minute presentation

### 🔧 Applying this notebook to your application
1. Rewrite `conftest.py` (sign-in, API helpers) and one test per key task in `test_core_tasks.py`; record locators with `playwright codegen`.
2. Rewrite `test_api.py` for your API (look for an OpenAPI/Swagger document in the repository).
3. Adapt the k6 scenario: a realistic user session on your API, with authentication.
4. Adapt the SonarQube exclusions (generated code, vendored libraries, tests).
5. Adapt the AI scenarios and the code-review file selection (and the language in the prompt).
'''),
]

build("03_Milestone3_Reliability_Performance_Maintainability.ipynb", cells)
