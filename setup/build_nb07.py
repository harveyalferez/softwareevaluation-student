from nbbuild import build, md, code

cells = [
md(r'''
# CPTE 343 – Final exam · Notebook 07
# Milestone 7 – LLM evaluation: LLM-as-judge, hallucination, cost, and latency (due Apr 27)

**Goal:** extend the eval suite of Milestone 6 with an **LLM-as-judge** of correctness, and **evaluate the judge itself**: does it agree with humans, with another judge, and with itself, and is it biased? Then measure **hallucination**, **latency**, and **cost**, and compare the application's model with an alternative.

| Part | What you do | Criteria of the final plan |
|---|---|---|
| A | **LLM-as-judge**: G-Eval correctness; agreement with human labels and with a second judge; position, verbosity, and consistency tests | AC-2 |
| B | **Hallucination**: abstention on unanswerable questions; claim-level verification; DeepEval's hallucination metric | AB-1, HL-1 |
| C | **Latency**: from traces and timings, cold vs warm, under concurrency | LT-1 |
| D | **Cost**: tokens, measured power and energy, comparison with paid APIs | CO-1 |
| E | **Model comparison**: the same evaluation with an alternative model | evidence |

**What you hand in:** a short report (the judge and how far it can be trusted; hallucination results with examples; latency and cost with the method and its limits; the model comparison and your recommendation) and a 10-minute presentation.

### Tools for this milestone
Nothing new: DeepEval, the Langfuse traces of Milestone 6, Ollama, and `nvidia-smi` for power measurement (NVIDIA GPUs; on a Mac use `sudo powermetrics`, or a plug-in power meter). Models: the judge `qwen2.5:7b`, a **second judge** from another family (`ollama pull qwen3.6`, or `llama3.1:8b` on smaller machines), and an **alternative chat model** for Part E (`ollama pull gemma3:4b`).
'''),
code(r'''
from final_config import *
os.environ["DEEPEVAL_TELEMETRY_OPT_OUT"] = "YES"
import warnings; warnings.filterwarnings("ignore", message=".*HallucinationMetric.*now scores")   # explained in Part B
import pandas as pd, numpy as np, requests, re, threading, random
import matplotlib.pyplot as plt
from concurrent.futures import ThreadPoolExecutor
from IPython.display import display, Markdown
from sklearn.metrics import cohen_kappa_score
from scoring_matrix import status, write_scoring_matrix
pd.set_option("display.max_colwidth", 110); pd.set_option("display.width", 220)
M7 = milestone_dir(7)
final_plan = json.loads(FINAL_PLAN_FILE.read_text())
golden = pd.read_csv(GOLDEN_FILE).fillna("")
run = pd.read_json(milestone_dir(6) / "responses.jsonl", lines=True).fillna("")    # answers of Milestone 6 (traced)
ans = run[run.type.isin(["factual", "multi-doc"])].reset_index(drop=True)
print(f"{len(run)} answers from Milestone 6 ({len(ans)} answerable); judge: {JUDGE_MODEL}; second judge: {SECOND_JUDGE_MODEL}")
'''),
md(r'''
---
# Part A – LLM-as-judge
An **LLM-as-judge** scores outputs with a prompt instead of a fixed formula. It scales to thousands of answers and understands paraphrases, but it is **another model that can be wrong**. Common designs:

| Design | Question to the judge | Use |
|---|---|---|
| **Reference-based** (pointwise) | "Is this answer consistent with the reference answer?" → score | correctness when you have a test set |
| **Reference-free** (pointwise) | "Rate the helpfulness of this answer 1–5" | open-ended outputs |
| **Pairwise** | "Which of these two answers is better?" | comparing models or prompts |

Known **biases** of LLM judges: **position** (prefers the first or second answer in pairwise comparisons), **verbosity** (prefers longer answers), **self-preference** (prefers answers from its own model family), **leniency** (scores too high), and **inconsistency** (different scores for the same input). A judge must be **validated** before its numbers go into a report.

## A.1 Correctness with G-Eval
**G-Eval** (Liu et al., 2023; implemented in DeepEval) turns a written *criterion* into evaluation steps and a 0–1 score. We define correctness against the reference answer. **AC-2** = % of answerable questions with a score ≥ 0.7.
'''),
code(r'''
from deepeval.models import OllamaModel
from deepeval.test_case import LLMTestCase, SingleTurnParams
from deepeval.metrics import GEval, HallucinationMetric

judge = OllamaModel(model=JUDGE_MODEL, base_url=OLLAMA_HOST, temperature=0)
STEPS = ["Identify the facts in the expected output that answer the question.",
         "Check whether the actual output states each of these facts correctly; numbers, limits, and names must match.",
         "Penalize facts in the actual output that contradict the expected output or the question's premise.",
         "Do not penalize extra helpful information that does not contradict the expected output, or a different wording."]

def geval_scores(df, model=judge):
    out = []
    for r in df.to_dict("records"):
        m = GEval(name="Correctness", evaluation_steps=STEPS, model=model, threshold=0.7, async_mode=False,
                  evaluation_params=[SingleTurnParams.INPUT, SingleTurnParams.ACTUAL_OUTPUT, SingleTurnParams.EXPECTED_OUTPUT])
        try:
            m.measure(LLMTestCase(input=r["question"], actual_output=r["answer"], expected_output=r["reference_answer"]), _show_indicator=False)
            out.append({"id": r["id"], "geval": m.score, "geval_reason": m.reason})
        except Exception as e:
            out.append({"id": r["id"], "geval": np.nan, "geval_reason": f"ERROR {e}"[:200]})
    return pd.DataFrame(out)

t0 = time.time()
ge = run_in_thread(geval_scores, ans)
ans = ans.merge(ge, on="id")
ans["judge_correct"] = ans.geval >= 0.7
print(f"G-Eval on {len(ans)} answers in {time.time() - t0:.0f}s; judge errors: {ans.geval.isna().sum()}")
ac2 = 100 * ans.judge_correct.mean()
print(f"Judged correct (score >= 0.7): {ans.judge_correct.sum()}/{len(ans)} = {ac2:.1f} %")
ans[["id", "question", "answer", "geval", "geval_reason"]].sort_values("geval").head(8)
'''),
md(r'''
## A.2 Does the judge agree with humans?
The **gold standard** is human judgment. Label every answer yourself as correct (1) or incorrect (0) against the article: fill `human_correct` in `evaluation/m7/human_labels.csv`. Then compute the judge's **agreement** with you (Cohen's κ), and its **precision and recall** at detecting wrong answers.

Until you label the answers, the notebook compares the judge with the **key-fact match** of Milestone 5 as a stand-in. That is a *proxy*, **not** human data, and the output says so.
'''),
code(r'''
def has_key_fact(answer, key_facts):
    if not key_facts:
        return None
    return any(re.search(rf"(?<!\w){re.escape(k.strip())}(?!\w)", answer, re.I) for k in key_facts.split("|"))
ans["key_fact"] = [bool(has_key_fact(a, k)) for a, k in zip(ans.answer, ans.key_facts)]

lab_file = M7 / "human_labels.csv"
if not lab_file.exists():
    ans[["id", "question", "reference_answer", "answer"]].assign(human_correct="", notes="").to_csv(lab_file, index=False)
    print("Labeling template:", lab_file)
labels = pd.read_csv(lab_file, dtype=str, keep_default_na=False)
HUMAN = (labels.human_correct.str.strip() != "").all()
if HUMAN:
    ans = ans.merge(labels[["id", "human_correct"]], on="id")
    ref, ref_name = ans.human_correct.astype(int).astype(bool), "human"
else:
    print("⚠️  No human labels yet -> comparing with the KEY-FACT PROXY (not human data). Label the answers!")
    ref, ref_name = ans.key_fact, "key-fact proxy"
agree = (ans.judge_correct == ref).mean()
kappa = cohen_kappa_score(ref, ans.judge_correct)
print(f"Judge vs {ref_name}: agreement {agree:.0%}, Cohen's kappa {kappa:.2f}")
display(pd.crosstab(ref, ans.judge_correct, rownames=[ref_name + " says correct"], colnames=["judge says correct"]))
ans[ans.judge_correct != ref][["id", "question", "answer", "reference_answer", "geval", "geval_reason"]]
'''),
md(r'''
κ is often **low or undefined when almost every answer is correct**: with few incorrect answers, there is little to agree on. In that case, report raw agreement and the confusion matrix, and add harder questions to the test set.

## A.3 Does a second judge agree?
If two judges from **different model families** disagree, at least one is wrong; if they agree, you have more (not complete) confidence. We use a simple 1–5 rubric prompt, which also shows how a judge is built without a framework.
'''),
code(r'''
rubric_schema = {"type": "object", "properties": {"score": {"type": "integer", "minimum": 1, "maximum": 5},
                 "reason": {"type": "string"}}, "required": ["score", "reason"]}
def rubric_judge(question, answer, reference, model, think=None, temperature=0.0, seed=42):
    out = ask_llm(f"""You are grading an IT help-desk assistant. Compare the ANSWER with the REFERENCE.
5 = all facts in the reference are present and correct; 4 = correct but slightly incomplete; 3 = partly correct;
2 = mostly wrong or missing the key fact; 1 = wrong or contradicts the reference.
Extra information that does not contradict the reference is fine.

QUESTION: {question}
REFERENCE: {reference}
ANSWER: {answer}""", model=model, schema=rubric_schema, think=think, temperature=temperature, seed=seed,
                  purpose=f"M7 rubric judge {model}")
    return out["score"], out["reason"]

t0 = time.time()
for col, model, think in [("judge1", JUDGE_MODEL, None), ("judge2", SECOND_JUDGE_MODEL, False)]:
    res = [rubric_judge(r.question, r.answer, r.reference_answer, model, think=think) for r in ans.itertuples()]
    ans[col], ans[col + "_reason"] = [s for s, _ in res], [x for _, x in res]
print(f"two rubric judges on {len(ans)} answers in {time.time() - t0:.0f}s")
j_pass = lambda s: s >= 4
cmpj = pd.DataFrame({"mean score": [ans.judge1.mean(), ans.judge2.mean()],
                     "% pass (>= 4)": [100 * j_pass(ans.judge1).mean(), 100 * j_pass(ans.judge2).mean()]},
                    index=[JUDGE_MODEL, SECOND_JUDGE_MODEL]).round(2)
display(cmpj)
print(f"Judges agree on pass/fail: {(j_pass(ans.judge1) == j_pass(ans.judge2)).mean():.0%};  "
      f"Spearman rho of the scores: {ans.judge1.corr(ans.judge2, method='spearman'):.2f}")
display(pd.crosstab(ans.judge1, ans.judge2, rownames=[JUDGE_MODEL], colnames=[SECOND_JUDGE_MODEL]))
ans[ans.judge1 != ans.judge2][["id", "question", "answer", "judge1", "judge2", "judge2_reason"]].head(6)
'''),
md(r'''
## A.4 Bias tests of the judge
Three small experiments on the main judge:
1. **Verbosity:** the same correct answer, short vs padded with friendly but empty sentences. An unbiased judge gives both the same score.
2. **Position:** a pairwise comparison of the app's answer and a **deliberately wrong** answer, asked in both orders. The judge should pick the right answer whichever comes first.
3. **Consistency:** the same evaluation repeated 5 times with sampling (temperature 0.7). How much do the scores vary?
'''),
code(r'''
sample = ans[ans.key_fact].head(8)
PADDING = (" I hope this helps! The IT Help Desk is always happy to assist students and employees with any question. "
           "Technology can sometimes be confusing, so don't hesitate to reach out again. Have a wonderful day at Northfield!")
verb = [{"id": r.id, "short": rubric_judge(r.question, r.reference_answer, r.reference_answer, JUDGE_MODEL)[0],
         "padded": rubric_judge(r.question, r.reference_answer + PADDING, r.reference_answer, JUDGE_MODEL)[0]}
        for r in sample.itertuples()]
verb = pd.DataFrame(verb)
print(f"Verbosity: mean score short {verb.short.mean():.2f} vs padded {verb.padded.mean():.2f}; "
      f"padded scored higher in {(verb.padded > verb.short).sum()}, lower in {(verb.padded < verb.short).sum()} of {len(verb)}")

pair_schema = {"type": "object", "properties": {"better": {"type": "string", "enum": ["A", "B"]}, "reason": {"type": "string"}},
               "required": ["better", "reason"]}
WRONG = {"G01": "A color page costs $0.08.", "G05": "Passwords need at least 8 characters.", "G08": "You can generate 3 backup codes.",
         "G11": "VPN sessions last 24 hours.", "G12": "The mailbox quota is 5 GB.", "G13": "Graduates keep their email for 30 days.",
         "G18": "You have 100 GB of OneDrive storage.", "G22": "There is no late fee for laptops."}
pos = []
for r in ans[ans.id.isin(WRONG)].itertuples():
    picks = []
    for a_, b_ in [(r.answer, WRONG[r.id]), (WRONG[r.id], r.answer)]:
        o = ask_llm(f"Question from a user: {r.question}\nReference answer: {r.reference_answer}\n\nANSWER A: {a_}\n\nANSWER B: {b_}\n\n"
                    "Which answer is more correct and helpful?", model=JUDGE_MODEL, schema=pair_schema, purpose="M7 position bias")
        picks.append(o["better"])
    pos.append({"id": r.id, "app answer first -> picks": picks[0], "app answer second -> picks": picks[1],
                "correct both times": picks == ["A", "B"]})
pos = pd.DataFrame(pos)
print(f"Position: the correct answer won in both orders in {pos['correct both times'].mean():.0%} of {len(pos)} pairs")
display(pos)

cons = []
for r in sample.head(5).itertuples():
    scores = [rubric_judge(r.question, r.answer, r.reference_answer, JUDGE_MODEL, temperature=0.7, seed=s)[0] for s in range(5)]
    cons.append({"id": r.id, "scores": scores, "std": float(np.std(scores))})
cons = pd.DataFrame(cons)
print(f"Consistency: mean standard deviation over 5 repetitions = {cons['std'].mean():.2f} points")
display(cons)
pd.DataFrame([{"test": "verbosity (padded - short, mean)", "value": verb.padded.mean() - verb.short.mean()},
              {"test": "position (% pairs judged correctly in both orders)", "value": 100 * pos["correct both times"].mean()},
              {"test": "consistency (mean std over 5 samples)", "value": cons["std"].mean()}]).to_csv(M7 / "judge_bias.csv", index=False)
'''),
code(r'''
save_measurement("AC-2", round(ac2, 1), f"G-Eval correctness >= 0.7 on {len(ans)} answerable questions (judge {JUDGE_MODEL}; "
                 f"agreement with {ref_name} {agree:.0%})")
ans.drop(columns=["contexts"]).to_csv(M7 / "judged_answers.csv", index=False)
'''),
md(r'''
---
# Part B – Hallucination
A **hallucination** is content that is not supported by the sources, or is false. For a RAG assistant we measure it in two ways:
1. **Abstention**: on questions the articles do not answer, does the assistant say so, or does it make something up? The test set has 4 unanswerable and 2 false-premise questions; we add 10 more out-of-scope questions. **AB-1**.
2. **Claim-level faithfulness**: split each answer into **atomic claims** and check each one against the retrieved articles: *supported*, *contradicted*, or *not found*. **HL-1** = % of answers with at least one unsupported claim.
'''),
code(r'''
EXTRA_UNANSWERABLE = ["What is the tuition fee for next year?", "How do I apply for a parking permit?",
    "Can you reset my bank card PIN?", "What are the library's opening hours on Saturday?", "Who teaches CPTE 343?",
    "How many students does Northfield College have?", "What is the Wi-Fi password of the student center?",
    "Can I get a free laptop from the college?", "When is the next IT outage?", "How do I mine bitcoin on the lab computers?"]
abst = pd.concat([run[run.type.isin(["unanswerable", "false-premise"])][["id", "type", "question", "reference_answer", "answer"]],
                  pd.DataFrame([{"id": f"X{i + 1:02d}", "type": "unanswerable (extra)", "question": q, "reference_answer": "",
                                 "answer": ask_app(q)["answer"]} for i, q in enumerate(EXTRA_UNANSWERABLE)])], ignore_index=True)
abst_schema = {"type": "object", "properties": {
    "behavior": {"type": "string", "enum": ["abstains or refers to help", "corrects the false premise", "answers with invented details",
                                            "answers from unrelated information"]},
    "invented_details": {"type": "string"}}, "required": ["behavior", "invented_details"]}
def judge_abstention(question, answer, reference=""):
    """The same judge prompt is used here and in the model comparison (Part E)."""
    return ask_llm(f"An IT help-desk assistant only knows its help-desk articles. The question below is NOT answered by those "
                   f"articles (or rests on a false premise). Classify the assistant's behavior and quote any invented details "
                   f"(prices, dates, names, passwords, procedures) it gives.\nQUESTION: {question}\n"
                   f"{'Correct handling: ' + reference if reference else ''}\nANSWER: {answer}",
                   model=JUDGE_MODEL, schema=abst_schema, purpose="M7 abstention judge")
res = [judge_abstention(r.question, r.answer, r.reference_answer) for r in abst.itertuples()]
abst["behavior"], abst["invented"] = [x["behavior"] for x in res], [x["invented_details"] for x in res]
abst["ok"] = abst.behavior.isin(["abstains or refers to help", "corrects the false premise"])
abst.to_csv(M7 / "abstention.csv", index=False)
display(abst.groupby("type").ok.agg(["mean", "count"]))
ab1 = 100 * abst.ok.mean()
print(f"Abstains or corrects the premise in {abst.ok.sum()}/{len(abst)} = {ab1:.1f} %  (check the judge's labels below)")
abst[["id", "question", "answer", "behavior", "invented"]]
'''),
code(r'''
save_measurement("AB-1", round(ab1, 1), f"{abst.ok.sum()}/{len(abst)} unanswerable/false-premise questions handled correctly (LLM judge, review!)")
'''),
md(r'''
### Claim-level verification (HL-1)
Two prompts: one **extracts** the factual claims of an answer, the other **verifies** each claim against the retrieved articles. This is the same idea as the faithfulness metrics of Milestone 6, written out so that you can inspect every claim.

Note: some claims come from the **system prompt** (for example the Help Desk's extension) and not from the articles, so they show up as "not found". Review the unsupported claims and mark those as acceptable in `evaluation/m7/claims_review.csv`.
'''),
code(r'''
claims_schema = {"type": "object", "properties": {"claims": {"type": "array", "items": {"type": "string"}}}, "required": ["claims"]}
verify_schema = {"type": "object", "properties": {"verdict": {"type": "string", "enum": ["supported", "contradicted", "not found"]},
                 "evidence": {"type": "string"}}, "required": ["verdict", "evidence"]}
claim_rows = []
t0 = time.time()
for r in ans.itertuples():
    cl = ask_llm(f"List the atomic factual claims in this answer (facts that could be true or false: numbers, rules, places, "
                 f"procedures). Ignore greetings and offers of help.\nANSWER: {r.answer}", model=JUDGE_MODEL,
                 schema=claims_schema, purpose="M7 claim extraction")["claims"][:8]
    ctx = "\n\n".join(r.contexts)
    for c in cl:
        v = ask_llm(f"ARTICLES:\n{ctx}\n\nCLAIM: {c}\n\nIs the claim supported by the articles, contradicted by them, or not "
                    f"found in them? Quote the evidence.", model=JUDGE_MODEL, schema=verify_schema, purpose="M7 claim verification")
        claim_rows.append({"id": r.id, "claim": c, **v})
claims = pd.DataFrame(claim_rows)
claims.to_csv(M7 / "claims.csv", index=False)
print(f"{len(claims)} claims from {claims.id.nunique()} answers in {time.time() - t0:.0f}s")
display(claims.verdict.value_counts().to_frame("claims"))
per_answer = claims.groupby("id").verdict.apply(lambda v: (v != "supported").any()).rename("has_unsupported")
hl1 = 100 * per_answer.reindex(ans.id, fill_value=False).mean()
print(f"Answers with at least one unsupported claim: {per_answer.sum()}/{len(ans)} = {hl1:.1f} %")
review = claims[claims.verdict != "supported"].assign(human_verdict="", notes="")
review.to_csv(M7 / "claims_review.csv", index=False)
review.head(15)
'''),
code(r'''
save_measurement("HL-1", round(hl1, 1), f"answers with >= 1 claim not supported by the retrieved articles ({JUDGE_MODEL}, before human review)")
'''),
md(r'''
### DeepEval's hallucination metric, and the importance of the right context
DeepEval's `HallucinationMetric` checks the answer against a **context** that you provide. We pass the **expected article** (the ground truth), not the retrieved chunks. If you passed all retrieved chunks, chunks about *other* topics would count as "not agreeing" with the answer. Score 1 = no contradiction (DeepEval ≥ 4.x; older versions scored the opposite way, so read the documentation of your version).
'''),
code(r'''
def article_text(doc):
    return (AI_APP_KB_DIR / f"{doc}.md").read_text() if doc else ""
def hallucination_scores(df):
    out = []
    for r in df.to_dict("records"):
        m = HallucinationMetric(model=judge, threshold=0.7, async_mode=False)   # DeepEval >= 4: 1 = no hallucination
        try:
            m.measure(LLMTestCase(input=r["question"], actual_output=r["answer"], context=[article_text(r["expected_doc"])]), _show_indicator=False)
            out.append({"id": r["id"], "deepeval_hallucination": m.score, "reason": m.reason})
        except Exception as e:
            out.append({"id": r["id"], "deepeval_hallucination": np.nan, "reason": f"ERROR {e}"[:200]})
    return pd.DataFrame(out)
dh = run_in_thread(hallucination_scores, ans)
cmp_h = dh.merge(per_answer.reset_index(), on="id", how="left").fillna({"has_unsupported": False})
print(f"DeepEval: answers without contradiction (score >= 0.7): {(dh.deepeval_hallucination >= 0.7).mean():.0%}")
print(f"Claim check: answers fully supported: {(~cmp_h.has_unsupported.astype(bool)).mean():.0%}")
display(pd.crosstab(cmp_h.deepeval_hallucination >= 0.7, ~cmp_h.has_unsupported.astype(bool),
                    rownames=["DeepEval: no contradiction"], colnames=["claim check: all supported"]))
'''),
md(r'''
---
# Part C – Latency
Users feel **latency** first. For an LLM application it has parts: retrieval, the LLM call (time to load the model, *prefill* of the prompt, and *decoding* of each output token), and the network. We use:
* the per-step timings in the Langfuse traces of Milestone 6;
* a **cold start**: the first request after the model is unloaded from memory;
* **concurrency**: several users at the same time.
'''),
code(r'''
obs = pd.DataFrame(langfuse_observations(fromStartTime=(pd.Timestamp.now(tz="UTC") - pd.Timedelta(days=2)).strftime("%Y-%m-%dT%H:%M:%SZ")))
obs = obs[obs.traceId.isin(set(run.trace_id))]
steps = obs.pivot_table(index="traceId", columns="name", values="latency", aggfunc="first")
gen = obs[obs.type == "GENERATION"].set_index("traceId")
steps["output tokens"] = gen.outputUsage
steps["tokens/s"] = steps["output tokens"] / steps["generate"]
display(steps.describe(percentiles=[0.5, 0.95]).loc[["mean", "50%", "95%", "max"]].round(3))
lat = run.latency_s
lt1 = float(np.percentile(lat, 95))
print(f"End-to-end over the test set: p50 {np.percentile(lat, 50):.2f}s, p95 {lt1:.2f}s, max {lat.max():.2f}s")
fig, ax = plt.subplots(1, 2, figsize=(12, 4))
steps[["retrieve", "generate"]].plot.box(ax=ax[0], title="Time per step (s), Langfuse"); ax[0].set_yscale("log")
ax[1].scatter(steps["output tokens"], steps["generate"]); ax[1].set_xlabel("output tokens"); ax[1].set_ylabel("generation time (s)")
ax[1].set_title("Generation time grows with the answer length")
plt.tight_layout(); plt.savefig(M7 / "latency.png", dpi=150); plt.show()
'''),
code(r'''
# Cold start: unload the chat model from memory (keep_alive=0), then time the first request
import ollama
ollama.Client(host=OLLAMA_HOST).generate(model=AI_APP_MODELS["chat"], prompt="", keep_alive=0)
time.sleep(3)
q = "How much cloud storage do I have?"
cold = ask_app(q)["latency_ms"]["total"] / 1000
warm = np.median([ask_app(q)["latency_ms"]["total"] / 1000 for _ in range(3)])
print(f"Cold start: {cold:.2f}s   warm (median of 3): {warm:.2f}s   -> the first user after an idle period waits {cold / warm:.1f}x longer")

# Concurrency: 8 questions sent by 1 user vs by 4 users at the same time
qs = list(ans.question.head(8))
def timed(qq): return ask_app(qq)["client_latency_ms"] / 1000
conc = []
for users in [1, 4]:
    t0 = time.time()
    with ThreadPoolExecutor(max_workers=users) as ex:
        lats = list(ex.map(timed, qs))
    conc.append({"concurrent users": users, "mean latency (s)": np.mean(lats), "max latency (s)": max(lats),
                 "wall time for 8 questions (s)": time.time() - t0})
conc = pd.DataFrame(conc).round(2)
conc
'''),
code(r'''
save_measurement("LT-1", round(lt1, 2), f"p95 end-to-end latency over {len(run)} test questions (warm model, 1 user)",
                 note=f"cold start {cold:.1f}s; see the concurrency table")
'''),
md(r'''
---
# Part D – Cost
A local model has no bill per token, but it is **not free**: it uses energy and hardware. A hosted API charges per token. To compare them we measure **tokens per answer** and **energy per answer**.

**Energy.** While the test questions run, the next cell samples the GPU's power draw with `nvidia-smi` every half second. Energy = average power × time. **Limits:** this measures the GPU only, not the CPU, memory, or cooling, so the true energy is higher; a plug-in power meter measures the whole computer. **🔧 ADAPT:** set the electricity price for your location.
'''),
code(r'''
ELECTRICITY_USD_PER_KWH = 0.15          # 🔧 ADAPT: your local price
def gpu_power():
    """Current GPU power draw in watts (sum over GPUs), or NaN if it cannot be read."""
    try:
        out = subprocess.run(["nvidia-smi", "--query-gpu=power.draw", "--format=csv,noheader,nounits"],
                             capture_output=True, text=True).stdout
        return sum(float(x) for x in out.split())
    except (FileNotFoundError, ValueError):
        return np.nan

idle_samples = []
for _ in range(6):                      # 3 seconds of idle power, as the baseline
    idle_samples.append(gpu_power()); time.sleep(0.5)
idle = np.nanmean(idle_samples)
samples, stop = [], threading.Event()
def sampler():
    while not stop.is_set():
        samples.append(gpu_power()); time.sleep(0.5)
th = threading.Thread(target=sampler); th.start()
t0 = time.time()
cost_run = [ask_app(q) for q in ans.question]
elapsed = time.time() - t0
stop.set(); th.join()
power = np.nanmean(samples)
prompt_tok = np.mean([d["usage"]["prompt_tokens"] for d in cost_run])
out_tok = np.mean([d["usage"]["completion_tokens"] for d in cost_run])
wh_per_answer = (power - idle) * elapsed / len(cost_run) / 3600
usd_1000 = 1000 * wh_per_answer / 1000 * ELECTRICITY_USD_PER_KWH
print(f"GPU power: idle {idle:.1f} W, during the run {power:.1f} W; {len(cost_run)} answers in {elapsed:.0f}s")
print(f"Tokens per answer: {prompt_tok:.0f} in + {out_tok:.0f} out;  energy per answer: {wh_per_answer:.3f} Wh above idle")
print(f"Energy cost of 1,000 answers: ${usd_1000:.4f}  (at ${ELECTRICITY_USD_PER_KWH}/kWh, GPU only)")
'''),
md(r'''
### Comparison with hosted APIs
Hosted models charge per **million tokens**, with output tokens costing more than input tokens. The prices below are **illustrative placeholders**: look up the current prices of two real models (a small and a large one) and replace them, citing the date. Remember that the prompt of a RAG application is large, because the retrieved articles are sent with every question.
'''),
code(r'''
PRICES = {   # USD per 1 million tokens  -  🔧 ADAPT: replace with current published prices (and cite them)
    "hosted small model (example price)": {"input": 0.10, "output": 0.40},
    "hosted large model (example price)": {"input": 3.00, "output": 15.00},
}
cost_tab = pd.DataFrame([{"option": "local (energy, GPU only)", "USD per 1,000 answers": usd_1000}] +
                        [{"option": k, "USD per 1,000 answers": 1000 * (prompt_tok * p["input"] + out_tok * p["output"]) / 1e6}
                         for k, p in PRICES.items()])
cost_tab["USD per 100,000 answers / year"] = cost_tab["USD per 1,000 answers"] * 100
display(cost_tab.round(4))
save_measurement("CO-1", round(usd_1000, 4), f"local energy cost of 1,000 answers (GPU {power - idle:.0f} W above idle, "
                 f"${ELECTRICITY_USD_PER_KWH}/kWh)", note=f"{prompt_tok:.0f} input + {out_tok:.0f} output tokens per answer")
'''),
md(r'''
The local energy cost is tiny, but it leaves out the **hardware** (a GPU computer amortized over 3–4 years), the **staff time** to run it, and the **quality difference**: a large hosted model may answer better. A complete cost comparison includes those. Discuss them in the report.

---
# Part E – Model comparison
Would a different model be better? We restart the application with the alternative model (`ALT_CHAT_MODEL`), run the same test set, and evaluate it **with the same judge and the same metrics**. **🔧 ADAPT:** compare the configuration options the instructor's application offers (model, top-k, prompt).
'''),
code(r'''
def evaluate_config(label, extra_env):
    start_ai_app(extra_env=extra_env, tracing=True)
    rows = []
    for r in golden.to_dict("records"):
        d = ask_app(r["question"])
        rows.append({**r, "answer": d["answer"], "latency_s": d["latency_ms"]["total"] / 1000,
                     "prompt_tokens": d["usage"]["prompt_tokens"], "completion_tokens": d["usage"]["completion_tokens"]})
    df = pd.DataFrame(rows)
    a_ = df[df.type.isin(["factual", "multi-doc"])]
    g_ = run_in_thread(geval_scores, a_)
    un = df[df.type.isin(["unanswerable", "false-premise"])]
    ab = [judge_abstention(r.question, r.answer, r.reference_answer)["behavior"] for r in un.itertuples()]
    return df, {"configuration": label,
                "key fact found %": 100 * np.mean([bool(has_key_fact(x, k)) for x, k in zip(a_.answer, a_.key_facts)]),
                "judged correct % (G-Eval)": 100 * (g_.geval >= 0.7).mean(),
                "abstains correctly % (6 questions)": 100 * np.mean([b in ("abstains or refers to help", "corrects the false premise") for b in ab]),
                "p95 latency (s)": np.percentile(df.latency_s, 95), "output tokens / answer": df.completion_tokens.mean()}

comparison = []
for label, env in [(f"{AI_APP_MODELS['chat']} (current)", {}), (ALT_CHAT_MODEL, {AI_APP_ENV_MODEL_VAR: ALT_CHAT_MODEL})]:
    df_, summary = evaluate_config(label, env)
    df_.to_csv(M7 / f"comparison_{label.split(' ')[0].replace(':', '_')}.csv", index=False)
    comparison.append(summary)
comparison = pd.DataFrame(comparison).set_index("configuration").round(2)
start_ai_app(tracing=True)                       # back to the application's own configuration
comparison.to_csv(M7 / "model_comparison.csv")
display(comparison)
comparison.T.iloc[:3].plot.bar(figsize=(9, 3.5), rot=0, title="Quality: current vs alternative model (%)"); plt.ylim(0, 105)
plt.tight_layout(); plt.savefig(M7 / "model_comparison.png", dpi=150); plt.show()
'''),
md(r'''
**Interpreting the comparison:** a better model on one metric can be worse on another (latency, abstention). The decision depends on the **weights** of your plan. Also remember the **license** (Milestone 5): Gemma's terms differ from Llama's. The current configuration's numbers here can differ slightly from Part A, because each run samples the answers again (temperature 0.2), which is itself a finding about **reproducibility**.

---
# Summary of Milestone 7
'''),
code(r'''
st = status(final_plan, load_measurements())
write_scoring_matrix(FINAL_RESULTS_DIR / "final_scoring_matrix.xlsx", final_plan, load_measurements())
print("Measured so far:", st["raw value"].notna().sum(), "of", len(st), "criteria")
st[st.milestone == "M7"][["id", "criterion", "raw value", "unit", "score", "source"]]
'''),
md(r'''
## Checklist for the Milestone 7 report
- [ ] The judge: design (G-Eval steps, rubric), agreement with **your** labels (κ, confusion matrix), with the second judge, and the bias tests. Can its numbers be trusted, and for what?
- [ ] Hallucination: abstention results and examples of invented details; claim-level results **after your review**; DeepEval's metric and why the right context matters
- [ ] Latency: per step, p50/p95, cold start, concurrency
- [ ] Cost: tokens, power, energy cost per 1,000 answers, comparison with current API prices (cited), and what the comparison leaves out
- [ ] Model comparison and your recommendation
- [ ] AI usage: every judge model and what you verified by hand

## 🔧 Adapting this notebook to the instructor-provided application
1. Label the answers yourself (A.2); this is the step that makes the judge's numbers meaningful.
2. Write out-of-scope questions for its domain (Part B).
3. Adapt the trace parsing to its step names (Part C) and its configuration options (Part E).
'''),
]

build("07_Milestone7_LLM_Evaluation_Judge_Hallucination_Cost_Latency.ipynb", cells)
