# CPTE 343 – Software Evaluation · Project notebooks (Milestones 1–8)

Step-by-step Jupyter notebooks for the course project. Each midterm notebook walks through one milestone on a demo
open-source application, **Memos** (<https://github.com/usememos/memos>, v26.11.3). Students then repeat every
step on the open-source application they selected; the cells to change are marked **🔧 ADAPT**.

| Notebook | Milestone | Tools |
|---|---|---|
| `notebooks/00_Setup_Tools_and_Target_Application.ipynb` | Setup: install every tool (macOS / Windows-WSL2 / Linux), run the app, seed data, download the source | Docker, Python, Node, Ollama, Playwright |
| `notebooks/01_Milestone1_Evaluation_Plan.ipynb` | M1 – ISO/IEC 25010:2023 criteria, metrics, thresholds, AHP weights, LLM-proposed plan verified, Excel scoring matrix | GitHub API, Ollama |
| `notebooks/02_Milestone2_Usability_and_HCI.ipynb` | M2 – Nielsen heuristics (human vs. LLM, Cohen's κ), SUS (humans vs. LLM personas), Lighthouse, axe | Playwright, Ollama (vision), Lighthouse, axe-core |
| `notebooks/03_Milestone3_Reliability_Performance_Maintainability.ipynb` | M3 – E2E/API tests, AI-generated tests + self-repair, k6 load tests, SonarQube, LLM code review | pytest-playwright, k6, SonarQube, Ollama |
| `notebooks/04_Milestone4_Security_and_Licensing.ipynb` | M4 – ZAP (baseline + authenticated API scan), Trivy (CVEs, SBOM), Semgrep, LLM triage, ScanCode (code + dependencies), final weighted score | ZAP, Trivy, Semgrep, ScanCode, Ollama |

## Final exam (Milestones 5–8): AI-based application
The worked example is **AskIT** (`app/askit/`), a small RAG help-desk assistant for a fictional college, built as a
stand-in for the instructor-provided application (same architecture: retrieval + local LLM via Ollama, web chat, API).

| Notebook | Milestone | Tools |
|---|---|---|
| `notebooks/05_Milestone5_AI_Quality_and_Model_Licenses.ipynb` | M5 – ISO/IEC 25059 probes (correctness, adaptability, robustness, transparency, controllability, intervenability, bias), Human-AI guidelines (human vs. LLM), model licenses, final plan with AHP | Ollama, Playwright |
| `notebooks/06_Milestone6_Tracing_and_First_Eval_Suite.ipynb` | M6 – Langfuse tracing (self-hosted), test set (hand-written + verified synthetic), retrieval metrics, DeepEval, Ragas, pytest eval suite, framework agreement | Langfuse, DeepEval, Ragas |
| `notebooks/07_Milestone7_LLM_Evaluation_Judge_Hallucination_Cost_Latency.ipynb` | M7 – G-Eval judge, judge vs. human/second judge, judge bias tests, abstention and claim-level hallucination, latency (traces, cold start, concurrency), energy cost vs. API prices, model comparison | DeepEval, Langfuse, nvidia-smi |
| `notebooks/08_Milestone8_Red_Teaming_and_Final_Report.ipynb` | M8 – OWASP Top 10 for LLM Apps, application-specific Promptfoo attack suite, automated red team, XSS and input-size demos, final weighted score, sensitivity, recommendations, report outline | Promptfoo, Playwright |

* `notebooks/final_config.py` — the file to edit for the instructor's application (URL, start command, models,
  judge models, Langfuse keys). The final exam keeps its own plan and measurements in `evaluation/results/final/`.
* `notebooks/examples/askit_golden.csv` — the AskIT test set (32 questions with reference answers and key facts);
  `hai_guidelines_example.csv` — **placeholder** human ratings of the Human-AI guidelines.
* `setup/install_final_tools.sh` — installs the final-exam tools (Python packages, Promptfoo, models, Langfuse images).
* Langfuse runs from `evaluation/langfuse/` (`docker compose up -d`, UI at http://localhost:3000, user and keys in
  `final_config.py`; local course credentials only).

## Midterm files
* `notebooks/course_config.py` — the **only file to edit** to point the notebooks to another application
  (image, ports, test account, models).
* `notebooks/examples/` — **placeholder** human data (heuristic ratings, SUS answers) so that the notebooks run
  before students collect real data. Never report placeholder data.
* `evaluation/` — all evidence produced by the notebooks (screenshots, reports, JSON, Excel); `evaluation/results/`
  holds the plan, the measurements and the final scoring matrix; `evaluation/logs/llm_calls.jsonl` logs every AI call.
* `setup/` — how the notebooks are built and run (for the instructor):
  * `install_tools.sh` installs everything on Linux without sudo;
  * `build_nb0*.py` generate the notebooks (edit these, not the `.ipynb`, then run `python build_nb0X.py`);
  * `m3_src/` holds the Milestone 3 test suite and k6 script embedded in notebook 03;
  * `run_notebooks.sh 00 01 …` executes notebooks in place; `run_all_clean.sh` resets the midterm app and evidence
    and runs notebooks 00–04 from scratch; `run_final_clean.sh` does the same for notebooks 05–08.

## Running over SSH (keeps running when the laptop sleeps)
```bash
tmux new -s myjob
bash ~/Projects/softwareevaluation/setup/run_all_clean.sh     # or: run_notebooks.sh 03
# detach: Ctrl-b d      re-attach: tmux attach -t myjob
```

## Notes for the instructor
* **Rate limiting:** Memos ≥ 0.31 rate-limits the API (600 req/min per user). Notebook 03 demonstrates the limiter
  (HTTP 429) and runs the k6 capacity tests against a throw-away instance started with `MEMOS_RATE_LIMIT=false`.
* **Real defect found:** the API accepts an empty memo (HTTP 200) although the UI forbids it
  (`test_api_rejects_empty_memo` fails by design).
* **Throw-away instances:** the k6 tests (nb 03) and ZAP's active API scan (nb 04) target extra containers
  (`memos-perf`, `memos-scan`) started with `MEMOS_RATE_LIMIT=false` and deleted afterwards; the rate limiter
  otherwise turns 70 % of the load-test requests and the scanner's probes into HTTP 429 (false "SQL injection"
  alerts). The evaluated `memos` instance keeps its default configuration.
* SonarQube's admin password is changed by notebook 03 to the value in `course_config.py`.
