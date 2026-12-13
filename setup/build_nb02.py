from nbbuild import build, md, code

cells = [
md(r'''
# CPTE 343 – Midterm · Notebook 02
# Milestone 2 – Usability and HCI (due Feb 9)

**Goal:** evaluate the *interaction capability* of the application (ISO/IEC 25010:2023) in four ways, and measure **how far an LLM agrees with human evaluators**:

| Step | Method | Who / what | Criterion in the plan |
|---|---|---|---|
| 1 | Capture the key screens (Playwright) | automated | evidence |
| 2 | **Heuristic evaluation** (Nielsen's 10 heuristics) | you (and classmates) | IC-2 |
| 3 | **LLM-based heuristic evaluation** of the same screens | local vision model | (AI as evaluator) |
| 4 | **Agreement**: percent agreement, Cohen's κ, weighted κ | analysis | (AI trust) |
| 5 | **SUS** survey: humans and LLM "personas" | participants + LLM | IC-1 |
| 6 | **Lighthouse** audits | automated | IC-3 |
| 7 | **axe** accessibility testing (WCAG 2.x) | automated | IC-4 |

**What you hand in:** a short report (heuristic findings with severities and screenshots, SUS results, human-vs-LLM agreement with your interpretation, the accessibility issues with the WCAG criteria they violate, recommendations) and a 10-minute presentation.

### Tools for this milestone (installed in notebook 00)
* **Playwright + Chromium**: `pip install playwright` then `python -m playwright install chromium`
* **axe-core for Playwright**: `pip install axe-playwright-python`
* **Lighthouse**: Node.js ≥ 22 and `npm install -g lighthouse` (check: `lighthouse --version`)
* **Ollama** with a vision model: `ollama pull qwen2.5vl:7b` (8 GB laptops: `gemma3:4b`)
* **scikit-learn / scipy** for κ and statistical tests

Make sure the application is running (`docker start memos`) before you continue.
'''),
code(r'''
from course_config import *
import pandas as pd, numpy as np, requests, socket, tempfile
import matplotlib.pyplot as plt
from IPython.display import Image, display, Markdown
from playwright.sync_api import sync_playwright
from scoring_matrix import status
pd.set_option("display.max_colwidth", 90); pd.set_option("display.width", 200)

M2 = milestone_dir(2)
SHOTS = M2 / "screens"; SHOTS.mkdir(exist_ok=True)
plan = json.loads(PLAN_FILE.read_text())          # personas and tasks from Milestone 1
wait_for_http(APP_URL)
for name in ["lighthouse", "node"]:
    print(f"{name:12s}", "✅" if which(name) else "❌ not found: start Jupyter from a terminal where it works")
print("Vision model:", VISION_MODEL)
'''),
md(r'''
---
## Step 1 – Capture the key screens
A heuristic evaluation is done **screen by screen**, while walking through the key tasks of Milestone 1. We pick 6 screens that cover tasks T1–T8 and capture, for each one:
* a **screenshot** (for the report, for human evaluators, and for the vision LLM);
* the **accessibility tree** (`aria_snapshot`): a text description of the elements a screen reader sees. It gives the LLM the exact labels, which it cannot always read from a small screenshot.

**🔧 ADAPT:** define the screens of your application. Each screen is a function that brings the browser to that state. Use Playwright's *codegen* to discover selectors: `python -m playwright codegen http://localhost:5230` opens a browser and writes the code for what you click.
'''),
code(r'''
def sign_in(page):
    page.goto(f"{APP_URL}/auth")
    page.get_by_role("textbox", name="Username").fill(TEST_USER)
    page.get_by_role("textbox", name="Password").fill(TEST_PASSWORD)
    page.get_by_role("button", name="Sign in").click()
    page.wait_for_url(f"{APP_URL}/")
    page.wait_for_timeout(1500)

def first_memo_url(page):
    page.goto(f"{APP_URL}/"); page.wait_for_timeout(1000)
    return APP_URL + page.locator("article").first.get_by_role("link").first.get_attribute("href")

# id, name, purpose (shown to evaluators and to the LLM), function that opens the screen
SCREENS = [
    ("S1", "Sign-in page", "The user signs in (task T1).", None),   # captured before signing in
    ("S2", "Timeline / home", "The user writes new memos and browses existing ones (T2, T3).",
        lambda pg: (pg.goto(f"{APP_URL}/"), pg.wait_for_timeout(1500))),
    ("S3", "Memo actions menu", "The user opens the '...' menu of a memo to edit, pin, archive or delete it (T5, T6, T7).",
        lambda pg: (pg.goto(f"{APP_URL}/"), pg.wait_for_timeout(1500),
                    pg.locator("article").first.get_by_role("button", name="More").click(), pg.wait_for_timeout(600))),
    ("S4", "Search dialog", "The user searches memos by a word (T4).",
        lambda pg: (pg.goto(f"{APP_URL}/"), pg.wait_for_timeout(1500),
                    pg.get_by_role("button", name="Search").click(), pg.wait_for_timeout(600))),
    ("S5", "Settings", "The user changes account settings and preferences.",
        lambda pg: (pg.goto(f"{APP_URL}/setting"), pg.wait_for_timeout(1500))),
    ("S6", "Memo detail page", "The user opens one memo to read, comment on or share it.",
        lambda pg: (pg.goto(first_memo_url(pg)), pg.wait_for_timeout(1500))),
]

def capture_screens():
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page(viewport={"width": 1280, "height": 800})
        page.goto(f"{APP_URL}/auth"); page.wait_for_timeout(1500)                 # S1 before signing in
        page.screenshot(path=SHOTS / "S1.png")
        (SHOTS / "S1.aria.txt").write_text(page.locator("body").aria_snapshot())
        sign_in(page)
        for sid, name, purpose, open_screen in SCREENS[1:]:
            open_screen(page)
            page.screenshot(path=SHOTS / f"{sid}.png")
            (SHOTS / f"{sid}.aria.txt").write_text(page.locator("body").aria_snapshot())
        browser.close()

run_in_thread(capture_screens)
for sid, name, purpose, _ in SCREENS:
    display(Markdown(f"**{sid} – {name}.** {purpose}"))
    display(Image(filename=SHOTS / f"{sid}.png", width=640))
'''),
md(r'''
---
## Step 2 – Human heuristic evaluation (Nielsen)
**Procedure** (Nielsen, 1994):
1. Each evaluator works **alone** first (3–5 evaluators find ~75 % of the problems). Ask two classmates to evaluate your app as well; you evaluate theirs.
2. Walk through the key tasks **twice**: first to get a feel for the flow, then screen by screen.
3. For every screen × heuristic, record the **severity** of the worst problem (0 if none) and describe it.
4. Merge the lists, discuss, and agree on final severities.

| Severity | Meaning |
|---|---|
| 0 | Not a usability problem |
| 1 | Cosmetic: fix only if there is extra time |
| 2 | Minor: low priority |
| 3 | Major: important to fix, high priority |
| 4 | Catastrophe: imperative to fix before release |

The 10 heuristics are below. The next cell creates the template **`evaluation/m2/heuristic_eval_human.csv`** (60 rows = 6 screens × 10 heuristics). Open it in Excel or LibreOffice, fill in `severity` and `problem`, save it as CSV, and run the cell again.

> ⚠️ Until you fill it in, the notebook uses **placeholder example ratings** from `examples/heuristic_eval_example.csv` so that every cell runs. **Placeholder data must never appear in your report.**
'''),
code(r'''
HEURISTICS = {
 "H1": ("Visibility of system status", "The design should always keep users informed about what is going on, through appropriate feedback within a reasonable amount of time."),
 "H2": ("Match between system and the real world", "The design should speak the users' language: words, phrases, and concepts familiar to the user, rather than internal jargon."),
 "H3": ("User control and freedom", "Users often perform actions by mistake. They need a clearly marked 'emergency exit' to leave the unwanted action (undo, cancel, back)."),
 "H4": ("Consistency and standards", "Users should not have to wonder whether different words, situations, or actions mean the same thing. Follow platform and industry conventions."),
 "H5": ("Error prevention", "Good error messages are important, but the best designs prevent problems from occurring in the first place (constraints, confirmations)."),
 "H6": ("Recognition rather than recall", "Minimize the user's memory load by making elements, actions, and options visible."),
 "H7": ("Flexibility and efficiency of use", "Shortcuts, hidden from novice users, may speed up the interaction for the expert user."),
 "H8": ("Aesthetic and minimalist design", "Interfaces should not contain information that is irrelevant or rarely needed."),
 "H9": ("Help users recognize, diagnose, and recover from errors", "Error messages should be expressed in plain language, precisely indicate the problem, and constructively suggest a solution."),
 "H10": ("Help and documentation", "It is best if the system does not need explanation; however, it may be necessary to provide documentation to help users complete their tasks."),
}
human_file = M2 / "heuristic_eval_human.csv"
if not human_file.exists():
    pd.DataFrame([{"screen_id": s[0], "screen": s[1], "heuristic_id": h, "heuristic": HEURISTICS[h][0],
                   "severity": "", "problem": "", "recommendation": ""} for s in SCREENS for h in HEURISTICS]
                ).to_csv(human_file, index=False)
    print("Template created:", human_file)

human = pd.read_csv(human_file)
USING_EXAMPLE_HEURISTICS = human["severity"].isna().all()
if USING_EXAMPLE_HEURISTICS:
    print("⚠️  heuristic_eval_human.csv is still empty -> using PLACEHOLDER example ratings (replace them!)")
    human = pd.read_csv(EXAMPLES_DIR / "heuristic_eval_example.csv")
human["severity"] = human["severity"].astype(int)
human = human[["screen_id", "heuristic_id", "severity", "problem"]]
pd.crosstab(human.screen_id, human.heuristic_id, values=human.severity, aggfunc="max")[list(HEURISTICS)]
'''),
code(r'''
# Problems with severity >= 3 (major or catastrophic): criterion IC-2 of the plan
major = human[human.severity >= 3].copy()
major["heuristic"] = major.heuristic_id.map(lambda h: HEURISTICS[h][0])
display(major[["screen_id", "heuristic_id", "heuristic", "severity", "problem"]])
n_major = major.problem.str.lower().str.strip().nunique()
print(f"Distinct problems with severity >= 3: {n_major}")
save_measurement("IC-2", int(n_major), "Heuristic evaluation (human), severity >= 3" + (" [PLACEHOLDER DATA]" if USING_EXAMPLE_HEURISTICS else ""))
'''),
md(r'''
---
## Step 3 – LLM-based heuristic evaluation
We give the **same screens** to a local vision-language model, together with:
* the **definitions** of the 10 heuristics and the severity scale (without them, small models make up their own definitions);
* the **purpose** of the screen and the **accessibility tree** (exact labels);
* a **JSON schema**, so that the answer can be compared automatically.

LLMs are **non-deterministic** and sensitive to the prompt. We therefore run the evaluation **3 times with different seeds at temperature 0.7** and use the **median** severity, and we measure the LLM's **self-consistency** across runs. A model that disagrees with itself cannot be trusted to agree with humans.

> Why temperature 0.7? At **temperature 0** the model always picks the most likely token (greedy decoding), so **the seed has no effect and every run is identical**. Repeating the run would then tell us nothing about variability. Sampling at a moderate temperature shows how stable the judgments really are.
'''),
code(r'''
heur_text = "\n".join(f"{h}. {n}: {d}" for h, (n, d) in HEURISTICS.items())
schema = {"type": "object", "properties": {"ratings": {"type": "array", "items": {"type": "object", "properties": {
            "heuristic_id": {"type": "string", "enum": list(HEURISTICS)},
            "severity": {"type": "integer", "minimum": 0, "maximum": 4},
            "problem": {"type": "string"}}, "required": ["heuristic_id", "severity", "problem"]}}},
          "required": ["ratings"]}

def llm_heuristic_eval(sid, name, purpose, seed):
    aria = (SHOTS / f"{sid}.aria.txt").read_text()[:3500]
    prompt = f"""You are an expert usability evaluator performing a heuristic evaluation (Nielsen).
Application: {APP_NAME}. {APP_DESCRIPTION}
Screen {sid} - {name}. Purpose: {purpose}

Nielsen's 10 usability heuristics:
{heur_text}

Severity scale: 0 = not a usability problem, 1 = cosmetic, 2 = minor, 3 = major, 4 = catastrophe.

The screenshot of the screen is attached. Its accessibility tree (exact labels and roles) is:
{aria}

For EACH of the 10 heuristics (H1..H10) give the severity of the worst problem you can see on THIS screen
(0 if none) and describe the problem in one sentence (empty string if severity is 0).
Base every rating on concrete evidence visible in the screenshot or the accessibility tree."""
    out = ask_llm(prompt, model=VISION_MODEL, images=[SHOTS / f"{sid}.png"], schema=schema,
                  seed=seed, temperature=0.7, num_ctx=12288, purpose=f"M2 heuristic evaluation {sid} seed {seed}")
    rows = {r["heuristic_id"]: r for r in out["ratings"]}
    return [{"screen_id": sid, "heuristic_id": h, "run": seed,
             "severity": rows.get(h, {}).get("severity"), "problem": rows.get(h, {}).get("problem", "")}
            for h in HEURISTICS]

SEEDS = [1, 2, 3]
llm_rows = []
t0 = time.time()
for sid, name, purpose, _ in SCREENS:
    for seed in SEEDS:
        llm_rows += llm_heuristic_eval(sid, name, purpose, seed)
    print(f"{sid} done ({time.time()-t0:.0f}s)")
llm_runs = pd.DataFrame(llm_rows)
missing = llm_runs.severity.isna().sum()
print(f"{len(llm_runs)} ratings, {missing} missing (the model skipped a heuristic) -> filled with 0")
llm_runs["severity"] = llm_runs.severity.fillna(0).astype(int)
llm_runs.to_csv(M2 / "heuristic_eval_llm_runs.csv", index=False)
'''),
code(r'''
# The LLM's rating = median of the 3 runs (rounded down); keep the problem text of the first run
llm = (llm_runs.groupby(["screen_id", "heuristic_id"])
       .agg(severity=("severity", lambda s: int(np.floor(np.median(s)))), problem=("problem", "first"))
       .reset_index())
llm.to_csv(M2 / "heuristic_eval_llm.csv", index=False)
pd.crosstab(llm.screen_id, llm.heuristic_id, values=llm.severity, aggfunc="max")[list(HEURISTICS)]
'''),
md(r'''
---
## Step 4 – How far do the human and the LLM evaluations agree?
Each of the 60 *items* (screen × heuristic) has a human severity and an LLM severity. We compute:

* **Percent agreement**: the share of items with the same rating. It is easy to read, but inflated by chance (if both say "0" most of the time, they agree by luck).
* **Cohen's κ**: agreement corrected for chance, κ = (p_o − p_e)/(1 − p_e). We compute it on the **binary** decision *is there a real problem?* (severity ≥ 2).
* **Quadratic-weighted κ** on the full 0–4 scale: disagreeing by 1 level is penalized less than by 4 levels.

Interpretation (Landis & Koch, 1977): < 0 poor · 0–0.20 slight · 0.21–0.40 fair · 0.41–0.60 moderate · 0.61–0.80 substantial · 0.81–1 almost perfect.
'''),
code(r'''
from sklearn.metrics import cohen_kappa_score, confusion_matrix

def landis_koch(k):
    return ("poor" if k < 0 else "slight" if k <= .2 else "fair" if k <= .4 else "moderate" if k <= .6
            else "substantial" if k <= .8 else "almost perfect")

def kappa_safe(a, b, **kw):
    k = cohen_kappa_score(a, b, **kw)
    return 0.0 if np.isnan(k) else k     # undefined when a rater gives the same answer to every item

pair = human.merge(llm, on=["screen_id", "heuristic_id"], suffixes=("_human", "_llm"))
h, l = pair.severity_human, pair.severity_llm
hb, lb = (h >= 2).astype(int), (l >= 2).astype(int)
agreement = {
    "items": len(pair),
    "exact agreement (0-4)": (h == l).mean(),
    "agreement within 1 level": ((h - l).abs() <= 1).mean(),
    "binary agreement (problem yes/no)": (hb == lb).mean(),
    "Cohen kappa (binary)": kappa_safe(hb, lb),
    "quadratic weighted kappa (0-4)": kappa_safe(h, l, weights="quadratic"),
    "mean severity human": h.mean(), "mean severity LLM": l.mean(),
    "problems found (sev>=2) human": int(hb.sum()), "problems found (sev>=2) LLM": int(lb.sum()),
}
# Self-consistency of the LLM: mean pairwise weighted kappa between its runs
runs = llm_runs.pivot_table(index=["screen_id", "heuristic_id"], columns="run", values="severity")
pairs = [(a, b) for i, a in enumerate(SEEDS) for b in SEEDS[i + 1:]]
agreement["LLM self-consistency (mean weighted kappa between runs)"] = np.mean(
    [kappa_safe(runs[a], runs[b], weights="quadratic") for a, b in pairs])
agr = pd.Series(agreement).to_frame("value")
agr["interpretation"] = [landis_koch(v) if "kappa" in k else "" for k, v in agreement.items()]
agr.to_csv(M2 / "heuristic_agreement.csv")
if USING_EXAMPLE_HEURISTICS: print("⚠️  computed against PLACEHOLDER human ratings")
agr.style.format({"value": "{:.2f}"})
'''),
code(r'''
fig, ax = plt.subplots(1, 2, figsize=(12, 4.2))
cm = confusion_matrix(h, l, labels=range(5))
ax[0].imshow(cm, cmap="Blues")
for i in range(5):
    for j in range(5):
        ax[0].text(j, i, cm[i, j], ha="center", va="center", color="black")
ax[0].set_xlabel("LLM severity"); ax[0].set_ylabel("Human severity"); ax[0].set_title("Confusion matrix (60 items)")
ax[0].set_xticks(range(5)); ax[0].set_yticks(range(5))
by_h = pair.groupby("heuristic_id")[["severity_human", "severity_llm"]].mean().reindex(list(HEURISTICS))
by_h.plot.bar(ax=ax[1], title="Mean severity per heuristic", rot=0)
plt.tight_layout(); plt.savefig(M2 / "heuristic_agreement.png", dpi=150); plt.show()
'''),
code(r'''
# The largest disagreements: read them! They show *why* the LLM and the humans differ.
pair["diff"] = pair.severity_llm - pair.severity_human
worst = pair.reindex(pair["diff"].abs().sort_values(ascending=False).index).head(10)
worst[["screen_id", "heuristic_id", "severity_human", "severity_llm", "problem_human", "problem_llm"]]
'''),
md(r'''
### Interpreting the comparison (write this in your report)
* **Over-reporting:** small models often flag generic "problems" (e.g., *"no help button"* on every screen) and give non-zero severities everywhere. Count the LLM problems that you consider **false positives** after looking at the screen.
* **Under-reporting:** LLMs miss problems that require **interaction** (what happens after a click, an error, a delay), because they see one static screenshot.
* **Self-consistency:** if the runs disagree with each other, the evaluation depends on luck. Report it.
* **Genuinely new findings:** did the LLM find a real problem that you missed? Add it to your list (and say it came from the LLM).
* Try the **larger model** or a different prompt (e.g., a persona) and see whether κ changes.
'''),
md(r'''
---
## Step 5 – System Usability Scale (SUS)
SUS (Brooke, 1996) is a 10-item questionnaire answered **after** using the system (1 = strongly disagree … 5 = strongly agree). Score: odd items contribute *(answer − 1)*, even items *(5 − answer)*; the sum × 2.5 gives 0–100. The average SUS across hundreds of studies is **68**.

**Procedure:** ask **at least 5 participants** (classmates, family) to perform tasks T1–T8 **without help**, then fill in the SUS. Record the answers in **`evaluation/m2/sus_human.csv`** (template created below). Note any task a participant could not complete; that is a finding for *functional suitability* and *learnability*.

Then we ask the LLM to answer the SUS **as each persona** from Milestone 1, after "seeing" the key screens. This *synthetic user* approach is popular but controversial; the comparison shows how far it can be trusted.
'''),
code(r'''
SUS_ITEMS = [
 "I think that I would like to use this system frequently.",
 "I found the system unnecessarily complex.",
 "I thought the system was easy to use.",
 "I think that I would need the support of a technical person to be able to use this system.",
 "I found the various functions in this system were well integrated.",
 "I thought there was too much inconsistency in this system.",
 "I would imagine that most people would learn to use this system very quickly.",
 "I found the system very cumbersome to use.",
 "I felt very confident using the system.",
 "I needed to learn a lot of things before I could get going with this system.",
]
Q = [f"Q{i}" for i in range(1, 11)]

def sus_score(answers):
    a = list(answers)
    return 2.5 * sum((a[i] - 1) if i % 2 == 0 else (5 - a[i]) for i in range(10))

def sus_grade(s):   # Sauro & Lewis (2016) curved grading scale
    for cut, g in [(84.1, "A+"), (80.8, "A"), (78.9, "A-"), (77.2, "B+"), (74.1, "B"), (72.6, "B-"),
                   (71.1, "C+"), (65.0, "C"), (62.7, "C-"), (51.7, "D")]:
        if s >= cut: return g
    return "F"

assert sus_score([5, 1] * 5) == 100 and sus_score([1, 5] * 5) == 0 and sus_score([3] * 10) == 50

sus_file = M2 / "sus_human.csv"
if not sus_file.exists():
    pd.DataFrame(columns=["respondent"] + Q).to_csv(sus_file, index=False)
    print("Template created:", sus_file)
sus_h = pd.read_csv(sus_file)
USING_EXAMPLE_SUS = len(sus_h) == 0
if USING_EXAMPLE_SUS:
    print("⚠️  sus_human.csv is empty -> using PLACEHOLDER example answers (replace them!)")
    sus_h = pd.read_csv(EXAMPLES_DIR / "sus_example.csv")
assert sus_h[Q].isin([1, 2, 3, 4, 5]).all().all(), "answers must be integers 1..5"
sus_h["SUS"] = sus_h[Q].apply(sus_score, axis=1)
sus_h
'''),
code(r'''
from scipy import stats
def summarize(scores):
    s = pd.Series(scores, dtype=float)
    half = stats.t.ppf(0.975, len(s) - 1) * s.std(ddof=1) / np.sqrt(len(s)) if len(s) > 1 else np.nan
    return {"n": len(s), "mean": s.mean(), "sd": s.std(ddof=1), "95% CI low": s.mean() - half,
            "95% CI high": s.mean() + half, "grade": sus_grade(s.mean())}
human_sus = summarize(sus_h.SUS)
print({k: (round(v, 1) if isinstance(v, float) else v) for k, v in human_sus.items()})
save_measurement("IC-1", round(human_sus["mean"], 1),
                 f"SUS, n={human_sus['n']} participants" + (" [PLACEHOLDER DATA]" if USING_EXAMPLE_SUS else ""))
'''),
code(r'''
sus_schema = {"type": "object", "properties": {
    "answers": {"type": "array", "items": {"type": "integer", "minimum": 1, "maximum": 5}, "minItems": 10, "maxItems": 10},
    "comment": {"type": "string"}}, "required": ["answers", "comment"]}
items_text = "\n".join(f"{i+1}. {t}" for i, t in enumerate(SUS_ITEMS))
tasks_text = "\n".join(f"- {t['task']}" for t in plan["tasks"])
key_screens = [SHOTS / f"{s}.png" for s in ("S2", "S3", "S4")]

llm_sus_rows = []
for persona in plan["personas"]:
    for seed in SEEDS:
        prompt = f"""Role-play this person: {persona['name']}. {persona['description']}
You have just used the web application {APP_NAME} ({APP_DESCRIPTION}) to perform these tasks:
{tasks_text}
The attached screenshots show the main screens you used (timeline, memo actions menu, search dialog).

Now answer the System Usability Scale questionnaire AS THIS PERSON, honestly, considering their skills and needs.
For each statement answer 1 (strongly disagree) to 5 (strongly agree):
{items_text}
Return the 10 answers in order and a one-sentence comment in the persona's voice."""
        out = ask_llm(prompt, model=VISION_MODEL, images=key_screens, schema=sus_schema, seed=seed,
                      temperature=0.7, num_ctx=12288, purpose=f"M2 SUS persona {persona['id']} seed {seed}")
        a = [min(5, max(1, int(x))) for x in out["answers"][:10]]
        if len(a) == 10:
            llm_sus_rows.append({"respondent": f"{persona['id']}-s{seed}", "persona": persona["name"],
                                 **dict(zip(Q, a)), "SUS": sus_score(a), "comment": out["comment"]})
sus_l = pd.DataFrame(llm_sus_rows)
sus_l.to_csv(M2 / "sus_llm.csv", index=False)
sus_l[["respondent", "persona"] + Q + ["SUS", "comment"]]
'''),
code(r'''
llm_sus = summarize(sus_l.SUS)
u = stats.mannwhitneyu(sus_h.SUS, sus_l.SUS, alternative="two-sided")
cmp = pd.DataFrame({"Humans": human_sus, "LLM personas": llm_sus}).T
display(cmp.round(1))
print(f"Mann-Whitney U = {u.statistic:.1f}, p = {u.pvalue:.3f}  ->",
      "no significant difference detected" if u.pvalue >= 0.05 else "the distributions differ significantly")
if USING_EXAMPLE_SUS: print("⚠️  human side = PLACEHOLDER data")

# Item-level comparison: where does the LLM answer differently from humans?
item_cmp = pd.DataFrame({"Humans": sus_h[Q].mean(), "LLM personas": sus_l[Q].mean()})
item_cmp.index = [f"{q} ({'+' if i % 2 == 0 else '−'})" for i, q in enumerate(Q)]
fig, ax = plt.subplots(1, 2, figsize=(13, 4))
item_cmp.plot.bar(ax=ax[0], rot=0, title="Mean answer per SUS item (+ positive, − negative wording)")
ax[0].set_ylim(1, 5)
ax[1].boxplot([sus_h.SUS, sus_l.SUS], tick_labels=["Humans", "LLM personas"]); ax[1].axhline(68, ls="--", c="gray")
ax[1].set_title("SUS score distribution (dashed = average 68)"); ax[1].set_ylim(0, 100)
plt.tight_layout(); plt.savefig(M2 / "sus_comparison.png", dpi=150); plt.show()
sus_l.groupby("persona").SUS.agg(["mean", "std"]).round(1)
'''),
md(r'''
**Questions for your report:** Are the LLM personas more positive than real users (a known bias of synthetic respondents)? Do they distinguish the older low-vision persona from the developer? How much do the answers vary between seeds? Would you trust synthetic SUS scores to replace a real survey? To *pilot* a survey?
'''),
md(r'''
---
## Step 6 – Lighthouse audits
[Google Lighthouse](https://developer.chrome.com/docs/lighthouse) audits a page for **accessibility, performance, best practices, and SEO** (scores 0–100: ≥ 90 good, 50–89 needs improvement, < 50 poor). Its accessibility audits are a subset of the **axe-core** rules.

**Auditing pages behind a login.** Lighthouse opens its own browser, which is not signed in. We therefore start Chromium with a *remote-debugging port*, sign in with Playwright, and tell Lighthouse to attach to that browser (`--port`), so it shares the session cookies. `--disable-storage-reset` keeps the session alive.

Equivalent command line for a public page: `lighthouse http://localhost:5230/auth --preset=desktop --output=html --output-path=report.html`
'''),
code(r'''
LH_DIR = M2 / "lighthouse"; LH_DIR.mkdir(exist_ok=True)
PAGES = {"signin": "/auth", "timeline": "/", "settings": "/setting", "memo": None}   # memo URL found at run time

def free_port():
    s = socket.socket(); s.bind(("127.0.0.1", 0)); port = s.getsockname()[1]; s.close(); return port

def lighthouse(url, name, port):
    base = LH_DIR / name
    cmd = (f"lighthouse '{url}' --port={port} --preset=desktop --disable-storage-reset --quiet "
           f"--only-categories=accessibility,performance,best-practices,seo "
           f"--output=json --output=html --output-path='{base}'")
    subprocess.run(cmd, shell=True, executable="/bin/bash", check=True, capture_output=True, text=True)
    return json.loads(Path(f"{base}.report.json").read_text())

def run_lighthouse_all():
    port = free_port()
    results = {}
    with sync_playwright() as p:
        ctx = p.chromium.launch_persistent_context(tempfile.mkdtemp(), headless=True,
                                                   args=[f"--remote-debugging-port={port}"])
        page = ctx.new_page()
        results["signin"] = lighthouse(f"{APP_URL}/auth", "signin", port)     # before signing in
        sign_in(page)
        PAGES["memo"] = first_memo_url(page).replace(APP_URL, "")
        for name in ["timeline", "settings", "memo"]:
            results[name] = lighthouse(APP_URL + PAGES[name], name, port)
        ctx.close()
    return results

t0 = time.time()
lh = run_in_thread(run_lighthouse_all)
print(f"Lighthouse finished in {time.time()-t0:.0f}s; HTML reports in {LH_DIR}")
lh_scores = pd.DataFrame({name: {c: round(v["score"] * 100) for c, v in r["categories"].items()}
                          for name, r in lh.items()}).T
lh_scores["final URL"] = [r["finalDisplayedUrl"] for r in lh.values()]
lh_scores
'''),
code(r'''
# Sanity check: did Lighthouse audit the signed-in pages, or was it redirected to the sign-in page?
for name, r in lh.items():
    if name != "signin" and "/auth" in r["finalDisplayedUrl"]:
        print(f"⚠️ {name} was redirected to the sign-in page: the session was not shared")

# Failed accessibility audits (score < 1) per page
rows = []
for name, r in lh.items():
    for ref in r["categories"]["accessibility"]["auditRefs"]:
        a = r["audits"][ref["id"]]
        if a.get("score") is not None and a["score"] < 1 and a.get("scoreDisplayMode") == "binary":
            rows.append({"page": name, "audit": ref["id"], "title": a["title"], "weight": ref["weight"],
                         "elements": len((a.get("details") or {}).get("items", []))})
lh_fail = pd.DataFrame(rows)
lh_fail.to_csv(M2 / "lighthouse_accessibility_failures.csv", index=False)
mean_a11y = lh_scores["accessibility"].mean()
save_measurement("IC-3", round(float(mean_a11y), 1), f"Lighthouse accessibility, mean of {len(lh_scores)} pages")
lh_fail.pivot_table(index=["audit", "title"], columns="page", values="elements", aggfunc="sum", fill_value=0)
'''),
md(r'''
---
## Step 7 – Accessibility testing with axe-core
[axe-core](https://github.com/dequelabs/axe-core) is the most widely used accessibility rules engine. Each violation has an **impact** (minor, moderate, serious, critical) and **tags** that map it to **WCAG 2.x success criteria** (e.g., `wcag143` = 1.4.3 *Contrast (Minimum)*). Unlike Lighthouse, we can run axe **in any state of the UI**: here also with the actions menu and the search dialog open.

> Automated tools find only **~30–40 % of accessibility problems**. Complement them with a manual check: keyboard-only navigation (Tab / Shift-Tab / Enter / Esc), 200 % zoom, and a screen reader (VoiceOver on macOS, NVDA on Windows).
'''),
code(r'''
from axe_playwright_python.sync_playwright import Axe

def run_axe_all():
    axe = Axe()
    results = {}
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page(viewport={"width": 1280, "height": 800})
        page.goto(f"{APP_URL}/auth"); page.wait_for_timeout(1500)
        results["S1"] = axe.run(page).response
        sign_in(page)
        for sid, name, purpose, open_screen in SCREENS[1:]:
            open_screen(page)
            results[sid] = axe.run(page).response
        browser.close()
    return results

axe_res = run_in_thread(run_axe_all)
(M2 / "axe_results.json").write_text(json.dumps(axe_res, indent=1))
rows = []
for sid, r in axe_res.items():
    for v in r["violations"]:
        wcag = [t for t in v["tags"] if t.startswith("wcag") and t[4:].isdigit()]
        rows.append({"screen": sid, "rule": v["id"], "impact": v["impact"], "nodes": len(v["nodes"]),
                     "wcag": ", ".join(f"{t[4]}.{t[5]}.{t[6:]}" for t in wcag) or "best practice",
                     "description": v["help"], "help_url": v["helpUrl"]})
axe_df = pd.DataFrame(rows)
axe_df.to_csv(M2 / "axe_violations.csv", index=False)
impact_order = ["critical", "serious", "moderate", "minor"]
summary = (axe_df.groupby(["rule", "impact", "wcag", "description"])
           .agg(screens=("screen", lambda s: ", ".join(sorted(set(s)))), nodes=("nodes", "sum")).reset_index())
summary["impact"] = pd.Categorical(summary.impact, impact_order, ordered=True)
summary.sort_values(["impact", "nodes"], ascending=[True, False])
'''),
code(r'''
serious_rules = sorted(set(axe_df[axe_df.impact.isin(["serious", "critical"])].rule))
print("Distinct rules with serious/critical impact:", serious_rules)
save_measurement("IC-4", len(serious_rules), "axe-core, distinct serious/critical rules over 6 screens")

# Lighthouse (static pages) vs axe (also dynamic states): which rules did each find?
lh_rules, axe_rules = set(lh_fail.audit) if len(lh_fail) else set(), set(axe_df.rule)
print("Found by both      :", sorted(lh_rules & axe_rules))
print("Only by Lighthouse :", sorted(lh_rules - axe_rules))
print("Only by axe        :", sorted(axe_rules - lh_rules))
axe_df.pivot_table(index="screen", columns="impact", values="rule", aggfunc="count", fill_value=0)
'''),
md(r'''
---
## Step 8 – Summary of Milestone 2
'''),
code(r'''
st = status(plan, load_measurements())
display(st[st.milestone.isin(["M1", "M2"])])
print(f"LLM vs human heuristic agreement: weighted kappa = {agreement['quadratic weighted kappa (0-4)']:.2f} "
      f"({landis_koch(agreement['quadratic weighted kappa (0-4)'])}); "
      f"SUS humans {human_sus['mean']:.1f} vs LLM personas {llm_sus['mean']:.1f}")
if USING_EXAMPLE_HEURISTICS or USING_EXAMPLE_SUS:
    print("\n⚠️  Some results use PLACEHOLDER data. Collect real data before writing the report.")
'''),
md(r'''
## ✅ Milestone 2 deliverables checklist
- [ ] Screenshots of the 6 key screens (`evaluation/m2/screens/`)
- [ ] **Your** heuristic evaluation (`heuristic_eval_human.csv`), with problems, severities, and recommendations; the merged list from ≥ 2 evaluators
- [ ] LLM heuristic evaluation (3 runs), the agreement table (percent agreement, κ, weighted κ, self-consistency) and the **largest disagreements explained**
- [ ] SUS with ≥ 5 real participants: mean, 95 % CI, grade; LLM-persona SUS and the comparison
- [ ] Lighthouse scores and failed audits for 4 pages (HTML reports in `evaluation/m2/lighthouse/`)
- [ ] axe violations with impact and WCAG criteria; the Lighthouse-vs-axe comparison; the results of a manual keyboard check
- [ ] Prioritized recommendations (severity × number of affected users)
- [ ] Updated scoring matrix values: IC-1, IC-2, IC-3, IC-4
- [ ] 10-minute presentation

### 🔧 Applying this notebook to your application
1. Re-define `sign_in()` and the `SCREENS` list (use `python -m playwright codegen <your app URL>`).
2. Do the human evaluation and the SUS survey with real people; remove the placeholder data.
3. Adjust `PAGES` for Lighthouse (4 representative pages, at least one behind the login).
4. Keep the LLM prompts, but update the screen purposes and the personas.
'''),
]

build("02_Milestone2_Usability_and_HCI.ipynb", cells)
