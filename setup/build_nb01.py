from nbbuild import build, md, code

cells = [
md(r'''
# CPTE 343 – Midterm · Notebook 01
# Milestone 1 – Evaluation plan (due Jan 26)

**Goal:** define *what* you will evaluate in your open-source application, *how* you will measure it, and *how much each aspect matters*, using the **ISO/IEC 25010:2023** product quality model and a **weighted scoring matrix**.

**What you hand in (Milestone 1):**
1. A short written report (3–5 pages): the application and its context of use, the selected quality characteristics and criteria, metrics and measurement methods, weights (with the AHP consistency check), the scoring rubric, and how you used AI (and what you rejected).
2. The scoring matrix `evaluation/results/scoring_matrix.xlsx` (raw values still empty; they are filled in Milestones 2–4).
3. A 10-minute presentation.

**The evaluation process** (simplified from ISO/IEC 25040):

| Step | Question | Where |
|---|---|---|
| 1. Establish the evaluation requirements | Why evaluate? For whom? Which tasks matter? | Steps 1–2 |
| 2. Specify the evaluation | Which characteristics, criteria, metrics, thresholds, weights? | Steps 3–5 |
| 3. Design the evaluation | Which tool measures each metric, and when? | Step 3 (columns *tool* and *milestone*) |
| 4. Execute the evaluation | Measure | Milestones 2–4 |
| 5. Conclude | Score, interpret, recommend | Milestone 4 |

### Tools for this milestone
Only Python, the GitHub REST API, and Ollama. Everything was installed in notebook 00. **Optional:** a GitHub token avoids the anonymous limit of 60 API requests per hour. Create one at *GitHub → Settings → Developer settings → Personal access tokens (fine-grained, public repositories read-only)* and set it in the terminal before starting Jupyter: `export GITHUB_TOKEN=ghp_...`.
'''),
code(r'''
from course_config import *
import pandas as pd, numpy as np, requests, re, statistics
import matplotlib.pyplot as plt
pd.set_option("display.max_colwidth", 80); pd.set_option("display.width", 200)
M1 = milestone_dir(1)
print("Evidence for Milestone 1 ->", M1)
'''),
md(r'''
---
## Step 1 – Know the application: facts about the project
Before choosing criteria, collect **objective facts** about the project: size, activity, community, license. They inform the context of the evaluation (a project with 3 contributors and no releases in two years is a risk for *maintainability* and *security*, whatever its code looks like).

The GitHub REST API provides them. **🔧 ADAPT:** if your project is on GitLab, use its API (`https://gitlab.com/api/v4/projects/<id>`).
'''),
code(r'''
GH = "https://api.github.com"
gh_headers = {"Accept": "application/vnd.github+json"}
if os.environ.get("GITHUB_TOKEN"):
    gh_headers["Authorization"] = f"Bearer {os.environ['GITHUB_TOKEN']}"

def gh(path, **params):
    r = requests.get(f"{GH}{path}", headers=gh_headers, params=params, timeout=30)
    r.raise_for_status()
    return r

repo = gh(f"/repos/{APP_GITHUB}").json()
releases = gh(f"/repos/{APP_GITHUB}/releases", per_page=100).json()
contrib = gh(f"/repos/{APP_GITHUB}/contributors", per_page=1, anon="true")
# The number of contributors is the number of the last page when per_page=1
m = re.search(r'page=(\d+)>; rel="last"', contrib.headers.get("Link", ""))
n_contributors = int(m.group(1)) if m else len(contrib.json())
languages = gh(f"/repos/{APP_GITHUB}/languages").json()

rel_dates = sorted(pd.to_datetime([r["published_at"] for r in releases if r.get("published_at") and not r.get("prerelease")]))
gaps = [(b - a).days for a, b in zip(rel_dates, rel_dates[1:])]

profile = {
    "name": repo["full_name"], "description": repo["description"], "homepage": repo["homepage"],
    "license_spdx": (repo.get("license") or {}).get("spdx_id"),
    "created": repo["created_at"][:10], "last_push": repo["pushed_at"][:10],
    "stars": repo["stargazers_count"], "forks": repo["forks_count"],
    "open_issues_and_prs": repo["open_issues_count"], "contributors": n_contributors,
    "releases_last_100": len(rel_dates),
    "median_days_between_releases": statistics.median(gaps) if gaps else None,
    "latest_release": releases[0]["tag_name"] if releases else None,
    "languages_bytes": languages,
}
(M1 / "app_profile.json").write_text(json.dumps(profile, indent=2))
pd.Series({k: v for k, v in profile.items() if k != "languages_bytes"}, name=APP_NAME).to_frame()
'''),
code(r'''
# Size of the evaluated version, counted from the source code (lines of code per language).
EXT = {".go": "Go", ".ts": "TypeScript", ".tsx": "TypeScript (TSX)", ".js": "JavaScript",
       ".py": "Python", ".java": "Java", ".php": "PHP", ".rb": "Ruby", ".css": "CSS",
       ".proto": "Protocol Buffers", ".sql": "SQL"}
SKIP = ("node_modules", "/proto/gen/", "/dist/", "/vendor/", "/.git/")   # generated or third-party code
rows = []
for p in SRC_DIR.rglob("*"):
    if p.is_file() and p.suffix in EXT and not any(s in str(p) for s in SKIP):
        n = sum(1 for line in p.read_text(errors="ignore").splitlines() if line.strip())
        is_test = p.name.endswith(("_test.go", ".test.ts", ".test.tsx", ".spec.ts")) or "/tests/" in str(p)
        rows.append({"language": EXT[p.suffix], "test": is_test, "lines": n})
loc = pd.DataFrame(rows).pivot_table(index="language", columns="test", values="lines", aggfunc="sum", fill_value=0)
loc.columns = ["production LOC" if not c else "test LOC" for c in loc.columns]
loc["files"] = pd.DataFrame(rows).groupby("language").size()
loc.loc["TOTAL"] = loc.sum()
loc.to_csv(M1 / "lines_of_code.csv")
loc
'''),
md(r'''
### Installability: a metric you can measure today
*Flexibility → installability* (ISO/IEC 25010:2023) is the degree to which a product can be installed or uninstalled in a specified environment. A simple, repeatable metric is **the time from `docker run` to the first HTTP answer of a fresh instance** (the image is already downloaded). We start a throw-away container on another port and time it three times.
'''),
code(r'''
times = []
for i in range(3):
    sh("docker rm -f install-test >/dev/null 2>&1", check=False, quiet=True)
    t0 = time.time()
    sh(f"docker run -d --name install-test -p 15230:{APP_PORT} {APP_IMAGE}", quiet=True)
    wait_for_http("http://localhost:15230", timeout=300)
    times.append(round(time.time() - t0, 2))
    sh("docker rm -f install-test", quiet=True)
print("start-up times (s):", times, "-> median", statistics.median(times))
save_measurement("FL-1", statistics.median(times), "docker run -> first HTTP 200, median of 3 (Milestone 1)")
'''),
md(r'''
---
## Step 2 – Context of use: users and key tasks
Quality is always **quality for someone doing something**. Define 2–4 **personas** and 5–8 **key tasks**. They are reused later:
* Milestone 2: the usability walkthrough, the SUS survey, and the LLM personas;
* Milestone 3: the end-to-end tests (one test per key task → *functional completeness*).

**🔧 ADAPT:** write personas and tasks for your application, based on its documentation and README, not on guesses.
'''),
code(r'''
PERSONAS = [
    {"id": "P1", "name": "Student note-taker", "description": "University student, uses the web app on a laptop several times a day to capture class notes and to-dos; average digital skills; no time to read documentation."},
    {"id": "P2", "name": "Developer / self-hoster", "description": "Software developer who installs Memos on a home server, writes Markdown and code snippets, cares about speed, keyboard use and the API."},
    {"id": "P3", "name": "Older occasional user", "description": "Retired teacher, 68 years old, uses the app weekly to keep a reading journal; low vision (uses browser zoom) and little patience for hidden menus."},
]
TASKS = [
    {"id": "T1", "task": "Sign in to the application", "success": "The timeline with the user's memos is shown"},
    {"id": "T2", "task": "Create a memo with a #tag", "success": "The new memo appears at the top of the timeline with its tag"},
    {"id": "T3", "task": "Find all memos with a given tag", "success": "Only memos with that tag are listed"},
    {"id": "T4", "task": "Search memos by a word in the text", "success": "Matching memos are listed"},
    {"id": "T5", "task": "Edit an existing memo", "success": "The memo shows the new content"},
    {"id": "T6", "task": "Delete a memo", "success": "The memo disappears from the timeline"},
    {"id": "T7", "task": "Pin a memo and archive another", "success": "The pinned memo is shown first; the archived one moves to Archived"},
    {"id": "T8", "task": "Sign out", "success": "The sign-in page is shown"},
]
display(pd.DataFrame(PERSONAS)); display(pd.DataFrame(TASKS))
'''),
md(r'''
---
## Step 3 – Quality model, criteria, metrics, and scoring rubric

### 3.1 ISO/IEC 25010:2023 product quality model
The 2023 revision has **9 characteristics**. Compared with 2011, *usability* became **interaction capability** (with new sub-characteristics *inclusivity*, *user engagement*, *self-descriptiveness*), *portability* became **flexibility** (adds *scalability*), and **safety** is new.
'''),
code(r'''
ISO25010_2023 = {
    "Functional suitability": ["Functional completeness", "Functional correctness", "Functional appropriateness"],
    "Performance efficiency": ["Time behaviour", "Resource utilization", "Capacity"],
    "Compatibility": ["Co-existence", "Interoperability"],
    "Interaction capability": ["Appropriateness recognizability", "Learnability", "Operability", "User error protection",
                               "User engagement", "Inclusivity", "User assistance", "Self-descriptiveness"],
    "Reliability": ["Faultlessness", "Availability", "Fault tolerance", "Recoverability"],
    "Security": ["Confidentiality", "Integrity", "Non-repudiation", "Accountability", "Authenticity", "Resistance"],
    "Maintainability": ["Modularity", "Reusability", "Analysability", "Modifiability", "Testability"],
    "Flexibility": ["Adaptability", "Scalability", "Installability", "Replaceability"],
    "Safety": ["Operational constraint", "Risk identification", "Fail safe", "Hazard warning", "Safe integration"],
}
pd.DataFrame([(c, ", ".join(s), len(s)) for c, s in ISO25010_2023.items()],
             columns=["Characteristic", "Sub-characteristics", "#"])
'''),
md(r'''
### 3.2 Scope decision
Not every characteristic is relevant (or measurable in eight weeks). State **explicitly** what is in and out of scope and why. For Memos:

| Characteristic | In scope? | Justification |
|---|---|---|
| Functional suitability | ✅ | Users must complete their key tasks |
| Performance efficiency | ✅ | Self-hosted on small servers; must stay responsive |
| Compatibility | ❌ (partially) | Single container; API interoperability is covered by the API tests |
| Interaction capability | ✅ | Daily-use app; usability and accessibility drive adoption |
| Reliability | ✅ | Notes must never be lost |
| Security | ✅ | Stores personal data; exposed to the Internet by self-hosters |
| Maintainability | ✅ | Open-source project: the code is the product's future |
| Flexibility | ✅ (installability only) | Ease of self-hosting is a selling point |
| Safety | ❌ | No physical or health hazards in a note-taking app |
| *Licensing* (not in ISO 25010) | ✅ | Organizational criterion: can we legally use and redistribute it? |

### 3.3 Criteria, metrics, and thresholds
Each criterion has:
* a **metric** (what number we measure), a **unit**, a **tool**, and the **milestone** that measures it;
* a **direction** (`higher` or `lower` is better);
* **four thresholds** T1 < T2 < T3 < T4 (for *higher*) or T1 > T2 > T3 > T4 (for *lower*) that convert the raw value into a **score from 1 (poor) to 5 (excellent)**:  `score = 1 + number of thresholds the value reaches`.

Thresholds must come from **published references** whenever possible, and you cite them in the report: SUS grades (Sauro & Lewis, 2016), Lighthouse score bands (≥ 90 = good), SonarQube rating bands (A ≤ 5 % debt), Google's web-performance guidance, and so on. Never choose thresholds *after* seeing the results.

**🔧 ADAPT:** keep the structure, but review every metric and threshold for your application.
'''),
code(r'''
C = lambda **kw: kw
CRITERIA = [
 C(id="FS-1", char="Functional suitability", sub="Functional completeness", criterion="Key user tasks can be completed",
   metric="% of key tasks (T1–T8) completed by automated end-to-end UI tests", unit="%", tool="Playwright", milestone="M3",
   direction="higher", thresholds=[50, 70, 85, 100], local_weight=0.5),
 C(id="FS-2", char="Functional suitability", sub="Functional correctness", criterion="Functions give correct results",
   metric="% of functional test cases (UI + API) that pass", unit="%", tool="Playwright + pytest", milestone="M3",
   direction="higher", thresholds=[70, 80, 90, 98], local_weight=0.5),
 C(id="IC-1", char="Interaction capability", sub="Operability / User engagement", criterion="Perceived usability",
   metric="Mean SUS score of human participants", unit="0–100", tool="SUS questionnaire", milestone="M2",
   direction="higher", thresholds=[51.7, 62.7, 71.1, 80.8], local_weight=0.35),
 C(id="IC-2", char="Interaction capability", sub="Appropriateness recognizability / Learnability / User error protection",
   criterion="Conformance to usability heuristics", metric="Distinct heuristic problems with severity ≥ 3 (major or catastrophic)",
   unit="count", tool="Nielsen heuristic evaluation", milestone="M2", direction="lower", thresholds=[8, 5, 3, 1], local_weight=0.25),
 C(id="IC-3", char="Interaction capability", sub="Inclusivity", criterion="Automated accessibility audit",
   metric="Mean Lighthouse accessibility score of the key pages", unit="0–100", tool="Lighthouse", milestone="M2",
   direction="higher", thresholds=[50, 70, 90, 98], local_weight=0.2),
 C(id="IC-4", char="Interaction capability", sub="Inclusivity", criterion="WCAG violations",
   metric="Distinct axe rules violated with impact serious or critical", unit="count", tool="axe-core", milestone="M2",
   direction="lower", thresholds=[10, 6, 3, 0], local_weight=0.2),
 C(id="PE-1", char="Performance efficiency", sub="Time behaviour", criterion="API response time under nominal load",
   metric="p95 HTTP response time with 20 virtual users", unit="ms", tool="k6", milestone="M3",
   direction="lower", thresholds=[1000, 500, 250, 100], local_weight=0.4),
 C(id="PE-2", char="Performance efficiency", sub="Capacity", criterion="Behaviour under stress",
   metric="% of failed HTTP requests with 100 virtual users", unit="%", tool="k6", milestone="M3",
   direction="lower", thresholds=[5, 2, 1, 0.1], local_weight=0.3),
 C(id="PE-3", char="Performance efficiency", sub="Resource utilization", criterion="Memory used under load",
   metric="Peak memory of the application container during the load tests", unit="MiB", tool="docker stats", milestone="M3",
   direction="lower", thresholds=[2048, 1024, 512, 256], local_weight=0.3),
 C(id="RE-1", char="Reliability", sub="Faultlessness", criterion="Reliability issues in the code",
   metric="SonarQube reliability rating (1 = A … 5 = E)", unit="rating", tool="SonarQube", milestone="M3",
   direction="lower", thresholds=[4, 3, 2, 1], local_weight=0.6),
 C(id="RE-2", char="Reliability", sub="Availability / Fault tolerance", criterion="Correct responses under load",
   metric="% of k6 checks passed during the load test", unit="%", tool="k6", milestone="M3",
   direction="higher", thresholds=[90, 95, 99, 99.9], local_weight=0.4),
 C(id="SE-1", char="Security", sub="Resistance", criterion="Dynamic scan alerts",
   metric="Distinct ZAP alert types with risk High or Medium", unit="count", tool="OWASP ZAP", milestone="M4",
   direction="lower", thresholds=[6, 3, 1, 0], local_weight=0.35),
 C(id="SE-2", char="Security", sub="Integrity (supply chain)", criterion="Known vulnerable components",
   metric="HIGH + CRITICAL CVEs in the image and dependencies", unit="count", tool="Trivy", milestone="M4",
   direction="lower", thresholds=[20, 10, 3, 0], local_weight=0.35),
 C(id="SE-3", char="Security", sub="Confidentiality / Integrity", criterion="Static security findings",
   metric="Semgrep ERROR findings + SonarQube vulnerabilities", unit="count", tool="Semgrep + SonarQube", milestone="M4",
   direction="lower", thresholds=[10, 5, 2, 0], local_weight=0.3),
 C(id="MA-1", char="Maintainability", sub="Analysability / Modifiability", criterion="Technical debt",
   metric="SonarQube technical debt ratio", unit="%", tool="SonarQube", milestone="M3",
   direction="lower", thresholds=[50, 20, 10, 5], local_weight=0.4),
 C(id="MA-2", char="Maintainability", sub="Modularity / Reusability", criterion="Duplicated code",
   metric="Duplicated lines density", unit="%", tool="SonarQube", milestone="M3",
   direction="lower", thresholds=[20, 10, 5, 3], local_weight=0.3),
 C(id="MA-3", char="Maintainability", sub="Testability", criterion="Automated tests in the code base",
   metric="Test LOC / production LOC of the back end", unit="%", tool="line count", milestone="M3",
   direction="higher", thresholds=[5, 10, 20, 40], local_weight=0.3),
 C(id="FL-1", char="Flexibility", sub="Installability", criterion="Ease of installation",
   metric="Seconds from docker run to the first HTTP answer (median of 3)", unit="s", tool="timer", milestone="M1",
   direction="lower", thresholds=[120, 60, 20, 5], local_weight=1.0),
 C(id="LG-1", char="Licensing (non-ISO)", sub="License compliance", criterion="Dependency licenses",
   metric="Dependencies with copyleft, restricted, or unknown licenses that need legal review", unit="count", tool="ScanCode",
   milestone="M4", direction="lower", thresholds=[10, 5, 2, 0], local_weight=0.6),
 C(id="LG-2", char="Licensing (non-ISO)", sub="License clarity", criterion="Clarity of the project's own licensing",
   metric="ScanCode license clarity score", unit="0–100", tool="ScanCode", milestone="M4",
   direction="higher", thresholds=[40, 60, 80, 95], local_weight=0.4),
]
crit = pd.DataFrame(CRITERIA)
crit[["id", "char", "sub", "metric", "unit", "tool", "milestone", "direction", "thresholds"]]
'''),
md(r'''
### 3.4 The scoring function
The same rule is implemented in Python (here) and as an Excel formula (Step 6). Test it before you trust it.
'''),
code(r'''
def score(raw, direction, thresholds):
    """Convert a raw measurement into a 1–5 score using 4 thresholds."""
    if raw is None or (isinstance(raw, float) and np.isnan(raw)):
        return None
    if direction == "higher":
        return 1 + sum(raw >= t for t in thresholds)
    return 1 + sum(raw <= t for t in thresholds)

# Unit tests of the rubric
assert score(85.0, "higher", [51.7, 62.7, 71.1, 80.8]) == 5     # SUS 85 -> A -> 5
assert score(60.0, "higher", [51.7, 62.7, 71.1, 80.8]) == 2
assert score(0, "lower", [10, 6, 3, 0]) == 5                     # no axe violations -> 5
assert score(7, "lower", [10, 6, 3, 0]) == 2
assert score(1500, "lower", [1000, 500, 250, 100]) == 1          # very slow -> 1
for c in CRITERIA:   # thresholds must be ordered in the direction of "better"
    t = c["thresholds"]
    assert (t == sorted(t)) if c["direction"] == "higher" else (t == sorted(t, reverse=True)), c["id"]
print("scoring function and thresholds OK")
'''),
md(r'''
---
## Step 4 – Weights with the Analytic Hierarchy Process (AHP)
Weights express **how much each characteristic matters to the stakeholders** in the context of use (Step 2). Simply guessing percentages is hard to defend. **AHP** (Saaty) asks only *pairwise* questions: “For a note-taking app used daily by students, how much more important is *interaction capability* than *maintainability*?”, answered on the 1–9 scale:

| Value | Meaning |
|---|---|
| 1 | equally important |
| 3 | moderately more important |
| 5 | strongly more important |
| 7 | very strongly more important |
| 9 | extremely more important |
| 2, 4, 6, 8 | intermediate values; reciprocals (1/3, 1/5 …) when the column element is more important |

The weights are the normalized **principal eigenvector** of the pairwise matrix. The **consistency ratio (CR)** checks that the judgments do not contradict each other (A > B, B > C, but C > A). **CR must be below 0.10**; otherwise revise the judgments.

**🔧 ADAPT:** fill in the upper triangle with *your* judgments for *your* context of use. Justify the strongest ones in the report.
'''),
code(r'''
GROUPS = ["Functional suitability", "Interaction capability", "Security", "Reliability",
          "Performance efficiency", "Maintainability", "Licensing (non-ISO)", "Flexibility"]
# Upper triangle: JUDGMENTS[(row, column)] = how much more important row is than column (1..9).
J = {
 ("Functional suitability", "Interaction capability"): 1, ("Functional suitability", "Security"): 1,
 ("Functional suitability", "Reliability"): 2, ("Functional suitability", "Performance efficiency"): 2,
 ("Functional suitability", "Maintainability"): 3, ("Functional suitability", "Licensing (non-ISO)"): 4,
 ("Functional suitability", "Flexibility"): 4,
 ("Interaction capability", "Security"): 1, ("Interaction capability", "Reliability"): 2,
 ("Interaction capability", "Performance efficiency"): 2, ("Interaction capability", "Maintainability"): 3,
 ("Interaction capability", "Licensing (non-ISO)"): 3, ("Interaction capability", "Flexibility"): 4,
 ("Security", "Reliability"): 1, ("Security", "Performance efficiency"): 2, ("Security", "Maintainability"): 2,
 ("Security", "Licensing (non-ISO)"): 3, ("Security", "Flexibility"): 3,
 ("Reliability", "Performance efficiency"): 1, ("Reliability", "Maintainability"): 2,
 ("Reliability", "Licensing (non-ISO)"): 2, ("Reliability", "Flexibility"): 3,
 ("Performance efficiency", "Maintainability"): 1, ("Performance efficiency", "Licensing (non-ISO)"): 2,
 ("Performance efficiency", "Flexibility"): 2,
 ("Maintainability", "Licensing (non-ISO)"): 1, ("Maintainability", "Flexibility"): 2,
 ("Licensing (non-ISO)", "Flexibility"): 1,
}
n = len(GROUPS)
A = np.ones((n, n))
for (r, c), v in J.items():
    i, j = GROUPS.index(r), GROUPS.index(c)
    A[i, j], A[j, i] = v, 1 / v

eigvals, eigvecs = np.linalg.eig(A)
k = np.argmax(eigvals.real)
w = np.abs(eigvecs[:, k].real); w = w / w.sum()
lambda_max = eigvals[k].real
CI = (lambda_max - n) / (n - 1)
RI = {1: 0, 2: 0, 3: 0.58, 4: 0.90, 5: 1.12, 6: 1.24, 7: 1.32, 8: 1.41, 9: 1.45, 10: 1.49}[n]   # Saaty's random index
CR = CI / RI
char_weights = dict(zip(GROUPS, w))
display(pd.DataFrame(A, index=GROUPS, columns=[g.split()[0] for g in GROUPS]).round(2))
print(f"lambda_max = {lambda_max:.3f}   CI = {CI:.4f}   CR = {CR:.4f}  ->", "CONSISTENT ✅" if CR < 0.10 else "INCONSISTENT ❌ revise the judgments")
'''),
code(r'''
# Global weight of each criterion = weight of its characteristic × local weight inside the characteristic.
for g in GROUPS:   # local weights of a characteristic must add up to 1
    s = crit.loc[crit.char == g, "local_weight"].sum()
    assert abs(s - 1) < 1e-9, f"local weights of {g} add up to {s}"
crit["char_weight"] = crit["char"].map(char_weights)
crit["weight"] = crit["char_weight"] * crit["local_weight"]
assert abs(crit["weight"].sum() - 1) < 1e-9

fig, ax = plt.subplots(1, 2, figsize=(13, 4.5))
pd.Series(char_weights).sort_values().plot.barh(ax=ax[0], color="#4C72B0", title="Characteristic weights (AHP)")
crit.set_index("id")["weight"].sort_values().plot.barh(ax=ax[1], color="#55A868", title="Global criterion weights")
for a in ax: a.set_xlabel("weight")
plt.tight_layout(); plt.savefig(M1 / "weights.png", dpi=150); plt.show()
crit[["id", "char", "criterion", "char_weight", "local_weight", "weight"]].round(3)
'''),
md(r'''
### Sensitivity check
A robust plan does not depend on one judgment. In Milestone 4 you will check whether the final ranking of strengths and weaknesses changes when each characteristic weight is varied ±20 %. For now, look at the chart: if one criterion carries more than ~20 % of the total weight, the final score depends heavily on a single tool. Is that what you want?
'''),
md(r'''
---
## Step 5 – AI as an evaluation tool: ask an LLM to propose a plan, then verify it
LLMs can propose criteria quickly, but they also **invent sub-characteristics, mix up the 2011 and 2023 versions of the standard, and give weights without a justification grounded in the context**. Here we:
1. ask the local model for a plan, with a JSON schema so that the answer is machine-readable;
2. **verify** every characteristic and sub-characteristic against the official 2023 list;
3. compare its weights with ours (rank correlation and mean absolute difference);
4. decide what to adopt, and write the decisions in the report.
'''),
code(r'''
plan_schema = {
  "type": "object",
  "properties": {"characteristics": {"type": "array", "items": {"type": "object", "properties": {
      "name": {"type": "string"}, "weight": {"type": "number"}, "rationale": {"type": "string"},
      "criteria": {"type": "array", "items": {"type": "object", "properties": {
          "subcharacteristic": {"type": "string"}, "metric": {"type": "string"}, "tool": {"type": "string"}},
          "required": ["subcharacteristic", "metric", "tool"]}}},
      "required": ["name", "weight", "rationale", "criteria"]}}},
  "required": ["characteristics"]}

prompt = f"""You are a software quality evaluator. Prepare an evaluation plan based on the ISO/IEC 25010:2023
product quality model for this application.

Application: {APP_NAME} {APP_VERSION}. {APP_DESCRIPTION}
Project facts: {json.dumps({k: profile[k] for k in ['stars','contributors','license_spdx','median_days_between_releases','last_push']})}
Personas: {json.dumps([p['name'] + ': ' + p['description'] for p in PERSONAS])}
Key tasks: {json.dumps([t['task'] for t in TASKS])}
Available tools: Playwright, k6, SonarQube, Lighthouse, axe, SUS questionnaire, OWASP ZAP, Trivy, Semgrep, ScanCode.

Select the relevant quality characteristics (and licensing if relevant), give each a weight (weights sum to 1)
with a one-sentence rationale, and for each characteristic 1-3 measurable criteria (sub-characteristic,
metric, tool)."""
llm_plan = ask_llm(prompt, schema=plan_schema, num_ctx=8192, purpose="M1 propose evaluation plan")
(M1 / "llm_plan.json").write_text(json.dumps(llm_plan, indent=2))
for ch in llm_plan["characteristics"]:
    print(f"\n■ {ch['name']}  (weight {ch['weight']}) — {ch['rationale']}")
    for c in ch["criteria"]:
        print(f"   - {c['subcharacteristic']}: {c['metric']}  [{c['tool']}]")
'''),
code(r'''
# 1) Verify names against the official ISO/IEC 25010:2023 model
norm = lambda s: re.sub(r"[^a-z]", "", s.lower())
official_chars = {norm(c): c for c in ISO25010_2023}
official_subs = {norm(s): (c, s) for c, subs in ISO25010_2023.items() for s in subs}
rows = []
for ch in llm_plan["characteristics"]:
    ok_char = norm(ch["name"]) in official_chars or "licens" in ch["name"].lower()
    for c in ch["criteria"]:
        ok_sub = norm(c["subcharacteristic"]) in official_subs
        rows.append({"LLM characteristic": ch["name"], "valid characteristic (2023)": ok_char,
                     "LLM sub-characteristic": c["subcharacteristic"], "valid sub-characteristic (2023)": ok_sub,
                     "metric": c["metric"], "tool": c["tool"]})
verif = pd.DataFrame(rows)
verif.to_csv(M1 / "llm_plan_verification.csv", index=False)
print(f"Characteristics valid: {verif.drop_duplicates('LLM characteristic')['valid characteristic (2023)'].mean():.0%}   "
      f"Sub-characteristics valid: {verif['valid sub-characteristic (2023)'].mean():.0%}")
verif
'''),
code(r'''
# 2) Compare the LLM's weights with our AHP weights
from scipy.stats import spearmanr
def map_group(name):
    nn = norm(name)
    for g in GROUPS:
        if norm(g.split(" (")[0]) == nn or (g.startswith("Licensing") and "licens" in nn):
            return g
    # 2011 names and common short forms that LLMs use
    legacy = {"usability": "Interaction capability", "portability": "Flexibility",
              "performance": "Performance efficiency", "efficiency": "Performance efficiency",
              "functionality": "Functional suitability", "licensing": "Licensing (non-ISO)",
              "legal": "Licensing (non-ISO)", "installability": "Flexibility"}
    return legacy.get(nn)

llm_w = {}
for ch in llm_plan["characteristics"]:
    g = map_group(ch["name"])
    if g: llm_w[g] = llm_w.get(g, 0) + ch["weight"]
total = sum(llm_w.values()) or 1
cmp = pd.DataFrame({"ours (AHP)": pd.Series(char_weights),
                    "LLM (renormalized)": pd.Series({g: llm_w.get(g, 0) / total for g in GROUPS})})
cmp["difference"] = cmp["LLM (renormalized)"] - cmp["ours (AHP)"]
rho, pval = spearmanr(cmp["ours (AHP)"], cmp["LLM (renormalized)"])
mad = cmp["difference"].abs().mean()
display(cmp.round(3))
print(f"Characteristics the LLM did not cover: {[g for g in GROUPS if g not in llm_w] or 'none'}")
print(f"LLM characteristics outside our groups: {[ch['name'] for ch in llm_plan['characteristics'] if not map_group(ch['name'])] or 'none'}")
print(f"Spearman rank correlation = {rho:.2f} (p = {pval:.3f});  mean absolute weight difference = {mad:.3f}")
cmp[["ours (AHP)", "LLM (renormalized)"]].plot.barh(figsize=(8, 4), title="Characteristic weights: ours vs. LLM")
plt.tight_layout(); plt.savefig(M1 / "weights_ours_vs_llm.png", dpi=150); plt.show()
'''),
md(r'''
### What to write about the AI comparison (in your report)
* Which characteristics or sub-characteristics did the LLM **invent or take from the 2011 version** (e.g., *usability*, *portability*, *maturity*)? The verification table shows them.
* Did it propose **metrics that cannot be measured** with the available tools, or that are vague ("good UX")?
* How different are its weights (Spearman ρ, mean absolute difference)? **Whose rationale is grounded in the personas and tasks?**
* Which ideas did you **adopt** (cite them as AI-assisted) and which did you **reject**, and why?

The model runs at temperature 0 (greedy decoding: the same prompt always gives the same plan, whatever the seed). To see how stable the advice is, run the cell again with `temperature=0.7` and a few different `seed` values: if the plan changes a lot, that instability is itself a finding about using LLMs for planning.
'''),
md(r'''
---
## Step 6 – Build the weighted scoring matrix (Excel)
The matrix is the backbone of the midterm. The *Raw value* column is empty now; Milestones 2–4 fill it automatically from `evaluation/results/measurements.json`, and you can also type values by hand. The *Score* and *Weighted score* columns are **live Excel formulas**, so the matrix stays correct when you edit a value or a weight.

Score formula (row 2): `=IF(Q2="","",IF(I2="higher",1+COUNTIF(J2:M2,"<="&Q2),1+COUNTIF(J2:M2,">="&Q2)))`

First we save the plan as JSON (Milestones 2–4 read it). Then the next cell writes the matrix code to a small module, **`scoring_matrix.py`** (`%%writefile` saves the cell as a file), so that notebooks 02–04 can reuse exactly the same code.
'''),
code(r'''
plan = {"application": {"name": APP_NAME, "version": APP_VERSION, "repo": APP_REPO},
        "personas": PERSONAS, "tasks": TASKS, "groups": GROUPS,
        "ahp": {"matrix": A.round(4).tolist(), "lambda_max": lambda_max, "CI": CI, "CR": CR},
        "criteria": crit.to_dict(orient="records")}
PLAN_FILE.write_text(json.dumps(plan, indent=2, default=float))
print("Plan saved to", PLAN_FILE)
'''),
code(r'''
%%writefile scoring_matrix.py
"""Weighted scoring matrix helpers. Written by notebook 01 and reused by notebooks 02-04."""
import pandas as pd
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment
from openpyxl.utils import get_column_letter


def score(raw, direction, thresholds):
    """Convert a raw measurement into a 1-5 score using 4 thresholds."""
    if raw is None or (isinstance(raw, float) and raw != raw):
        return None
    if direction == "higher":
        return 1 + sum(raw >= t for t in thresholds)
    return 1 + sum(raw <= t for t in thresholds)


def status(plan, measurements):
    """Table of every criterion with its raw value, score and weighted score so far."""
    rows = []
    for c in plan["criteria"]:
        m = measurements.get(c["id"], {})
        s = score(m.get("value"), c["direction"], c["thresholds"])
        rows.append({"id": c["id"], "characteristic": c["char"], "criterion": c["criterion"],
                     "milestone": c["milestone"], "weight": round(c["weight"], 4), "raw value": m.get("value"),
                     "unit": c["unit"], "score": s, "weighted": None if s is None else round(s * c["weight"], 4),
                     "source": m.get("source", "")})
    return pd.DataFrame(rows)


def write_scoring_matrix(path, plan, measurements=None):
    measurements = measurements or {}
    wb = Workbook(); ws = wb.active; ws.title = "Scoring matrix"
    head = ["ID", "Characteristic", "Sub-characteristic", "Criterion", "Metric", "Unit", "Tool", "Milestone",
            "Direction", "T1", "T2", "T3", "T4", "Char. weight", "Local weight", "Global weight",
            "Raw value", "Score (1-5)", "Weighted score", "Evidence / source"]
    ws.append(head)
    for c in plan["criteria"]:
        r = ws.max_row + 1
        meas = measurements.get(c["id"], {})
        ws.append([c["id"], c["char"], c["sub"], c["criterion"], c["metric"], c["unit"], c["tool"], c["milestone"],
                   c["direction"], *c["thresholds"], round(c["char_weight"], 4), c["local_weight"], f"=N{r}*O{r}",
                   meas.get("value"),
                   f'=IF(Q{r}="","",IF(I{r}="higher",1+COUNTIF(J{r}:M{r},"<="&Q{r}),1+COUNTIF(J{r}:M{r},">="&Q{r})))',
                   f'=IF(R{r}="","",P{r}*R{r})', meas.get("source", "")])
        ws[f"Q{r}"].fill = PatternFill("solid", fgColor="FFF2CC")       # input cells in yellow
    last = ws.max_row
    ws.append([])
    ws.append(["", "TOTAL"] + [""] * 13 + [f"=SUM(P2:P{last})", "", "", f"=SUM(S2:S{last})", "weighted score out of 5"])
    t = ws.max_row
    ws.append(["", "Weight measured so far"] + [""] * 13 + [f'=SUMIF(R2:R{last},"<>",P2:P{last})', "", "",
               f'=IF(P{t+1}=0,"",S{t}/P{t+1})', "score over the measured criteria (1-5)"])
    ws.append(["", "Overall percentage"] + [""] * 16 + [f'=IF(S{t+1}="","",S{t+1}/5)', "of the maximum score (5)"])
    for cell in ws[1]:
        cell.font = Font(bold=True, color="FFFFFF"); cell.fill = PatternFill("solid", fgColor="305496")
        cell.alignment = Alignment(wrap_text=True, vertical="center")
    for row in ws.iter_rows(min_row=t, max_row=t + 2):
        for cell in row:
            cell.font = Font(bold=True)
    ws[f"S{t+2}"].number_format = "0.0%"
    widths = [7, 22, 26, 28, 45, 8, 16, 9, 9, 7, 7, 7, 7, 9, 9, 9, 10, 9, 10, 40]
    for i, wdt in enumerate(widths, 1):
        ws.column_dimensions[get_column_letter(i)].width = wdt
    for row in ws.iter_rows(min_row=2, max_row=last):
        for cell in row:
            cell.alignment = Alignment(wrap_text=True, vertical="top")
    ws.freeze_panes = "B2"
    groups, ahp = plan["groups"], plan["ahp"]
    ws2 = wb.create_sheet("AHP")
    ws2.append([""] + groups + ["Weight"])
    weights = {c["char"]: c["char_weight"] for c in plan["criteria"]}
    for g, row in zip(groups, ahp["matrix"]):
        ws2.append([g] + row + [round(weights[g], 4)])
    ws2.append([])
    ws2.append(["lambda_max", round(ahp["lambda_max"], 4)]); ws2.append(["CI", round(ahp["CI"], 4)])
    ws2.append(["CR", round(ahp["CR"], 4), "must be < 0.10"])
    ws2.column_dimensions["A"].width = 26
    ws3 = wb.create_sheet("Scale")
    for line in [["Score", "Meaning"], [5, "Excellent: reaches T4"], [4, "Good: reaches T3"],
                 [3, "Acceptable: reaches T2"], [2, "Weak: reaches T1"], [1, "Poor: below T1"], [],
                 ["Direction 'higher': value >= threshold counts; 'lower': value <= threshold counts."]]:
        ws3.append(line)
    wb.save(path)
    return path
'''),
code(r'''
import importlib, scoring_matrix
importlib.reload(scoring_matrix)
from scoring_matrix import write_scoring_matrix, status

matrix_path = write_scoring_matrix(RESULTS_DIR / "scoring_matrix.xlsx", plan, load_measurements())
print("Scoring matrix written to", matrix_path)
# Final sanity checks
assert CR < 0.10, "AHP judgments are inconsistent"
assert abs(crit.weight.sum() - 1) < 1e-9
assert crit.id.is_unique
assert set(crit.milestone) <= {"M1", "M2", "M3", "M4"}
assert all(scoring_matrix.score(c["thresholds"][2], c["direction"], c["thresholds"]) == 4 for c in CRITERIA)
print(crit.groupby("milestone")["weight"].agg(["count", "sum"]).rename(columns={"count": "#criteria", "sum": "total weight"}).round(3))
status(plan, load_measurements())
'''),
md(r'''
---
## ✅ Milestone 1 deliverables checklist
- [ ] **Application profile:** what it does, version and commit evaluated, project facts (`app_profile.json`, `lines_of_code.csv`)
- [ ] **Context of use:** personas and key tasks
- [ ] **Scope:** characteristics in and out of scope, with justification
- [ ] **Criteria table:** sub-characteristic, metric, unit, tool, milestone, direction, thresholds, *with references for the thresholds*
- [ ] **Weights:** AHP matrix, CR < 0.10, justification of the strongest judgments (`weights.png`)
- [ ] **AI usage:** the LLM-proposed plan, its verification against ISO/IEC 25010:2023, what you adopted and rejected (`llm_plan.json`, `llm_plan_verification.csv`, `weights_ours_vs_llm.png`)
- [ ] **Scoring matrix:** `evaluation/results/scoring_matrix.xlsx`
- [ ] **Presentation (10 min):** app and context (2 min), model and criteria (3 min), weights (2 min), AI comparison (2 min), next steps (1 min)

### 🔧 Applying this notebook to your application
1. Edit `course_config.py` (SECTION 1) and re-run notebook 00.
2. Re-write the personas and tasks (Step 2) from the documentation of *your* app.
3. Revisit scope, metrics, and thresholds (Step 3). A metric must be measurable with the course tools.
4. Re-do the AHP judgments for *your* context (Step 4) until CR < 0.10.
5. Run the AI comparison (Step 5) and write your reflection.
'''),
]

build("01_Milestone1_Evaluation_Plan.ipynb", cells)
