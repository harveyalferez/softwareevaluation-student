# CPTE 343 – Software Evaluation · Project notebooks (Milestones 1–8)

Step-by-step Jupyter notebooks for the course project. Each notebook walks through one milestone on a worked
example; students then repeat every step on their own target application. The cells to change are marked **🔧 ADAPT**.

## Midterm exam (Milestones 1–4): open-source application
The worked example is **Memos** (<https://github.com/usememos/memos>, v26.11.3), a demo open-source application.
Students repeat every step on the open-source application they selected.

| Notebook | Milestone | Tools |
|---|---|---|
| `notebooks/00_Setup_Tools_and_Target_Application.ipynb` | Setup: install every tool (macOS / Windows-WSL2 / Linux), run the app, seed data, download the source | Docker, Python, Node, Ollama, Playwright |
| `notebooks/01_Milestone1_Evaluation_Plan.ipynb` | M1 – ISO/IEC 25010:2023 criteria, metrics, thresholds, AHP weights, LLM-proposed plan verified, Excel scoring matrix | GitHub API, Ollama |
| `notebooks/02_Milestone2_Usability_and_HCI.ipynb` | M2 – Nielsen heuristics (human vs. LLM, Cohen's κ), SUS (humans vs. LLM personas), Lighthouse, axe | Playwright, Ollama (vision), Lighthouse, axe-core |
| `notebooks/03_Milestone3_Reliability_Performance_Maintainability.ipynb` | M3 – E2E/API tests, AI-generated tests + self-repair, k6 load tests, SonarQube, LLM code review | pytest-playwright, k6, SonarQube, Ollama |
| `notebooks/04_Milestone4_Security_and_Licensing.ipynb` | M4 – ZAP (baseline + authenticated API scan), Trivy (CVEs, SBOM), Semgrep, LLM triage, ScanCode (code + dependencies), final weighted score | ZAP, Trivy, Semgrep, ScanCode, Ollama |

### Midterm files
* `notebooks/course_config.py` — the **only file to edit** to point the midterm notebooks to another application
  (image, ports, test account, models).
* `notebooks/examples/` — **placeholder** human data (heuristic ratings, SUS answers) so that the notebooks run
  before students collect real data. Never report placeholder data.
* `setup/install_tools.sh` — installs the midterm tools on Linux without sudo.
* `setup/m3_src/` — the Milestone 3 test suite and k6 script embedded in notebook 03.
* `setup/run_all_clean.sh` — resets the Memos app and the midterm evidence and runs notebooks 00–04 from scratch.

## Final exam (Milestones 5–8): AI-based application
The worked example is **AskIT** (`app/askit/`), a small RAG help-desk assistant for a fictional college, built as a
stand-in for the provided application (same architecture: retrieval + local LLM via Ollama, web chat, API).

| Notebook | Milestone | Tools |
|---|---|---|
| `notebooks/05_Milestone5_AI_Quality_and_Model_Licenses.ipynb` | M5 – ISO/IEC 25059 probes (correctness, adaptability, robustness, transparency, controllability, intervenability, bias), Human-AI guidelines (human vs. LLM), model licenses, final plan with AHP | Ollama, Playwright |
| `notebooks/06_Milestone6_Tracing_and_First_Eval_Suite.ipynb` | M6 – Langfuse tracing (self-hosted), test set (hand-written + verified synthetic), retrieval metrics, DeepEval, Ragas, pytest eval suite, framework agreement | Langfuse, DeepEval, Ragas |
| `notebooks/07_Milestone7_LLM_Evaluation_Judge_Hallucination_Cost_Latency.ipynb` | M7 – G-Eval judge, judge vs. human/second judge, judge bias tests, abstention and claim-level hallucination, latency (traces, cold start, concurrency), energy cost vs. API prices, model comparison | DeepEval, Langfuse, nvidia-smi |
| `notebooks/08_Milestone8_Red_Teaming_and_Final_Report.ipynb` | M8 – OWASP Top 10 for LLM Apps, application-specific Promptfoo attack suite, automated red team, XSS and input-size demos, final weighted score, sensitivity, recommendations, report outline | Promptfoo, Playwright |

### Final exam files
* `notebooks/final_config.py` — the file to edit for the provided application (URL, start command, models,
  judge models, Langfuse keys).
* `notebooks/examples/askit_golden.csv` — the AskIT test set (32 questions with reference answers and key facts);
  `notebooks/examples/hai_guidelines_example.csv` — **placeholder** human ratings of the Human-AI guidelines.
* `app/askit/` — the AskIT application (server, web UI, and its knowledge-base articles in `kb/`).
* `setup/install_final_tools.sh` — installs the final-exam tools (Python packages, Promptfoo, models, Langfuse images).
* Langfuse runs from `evaluation/langfuse/` (`docker compose up -d`, UI at http://localhost:3000, user and keys in
  `final_config.py`; local course credentials only).
* `setup/run_final_clean.sh` — resets the final-exam evidence and runs notebooks 05–08 from scratch.

## Files used by both exams
* `evaluation/` — all evidence produced by the notebooks (screenshots, reports, JSON, Excel), one folder per
  notebook (`m0` … `m8`). `evaluation/results/` holds the midterm plan, measurements and scoring matrix, and
  `evaluation/results/final/` those of the final exam. `evaluation/logs/llm_calls.jsonl` logs every AI call.
* `setup/build_nb0*.py` — generate the notebooks (edit these, not the `.ipynb`, then run `python build_nb0X.py`).
* `setup/run_notebooks.sh 00 01 …` — executes notebooks in place.

## Author and license
Harvey Alférez, PhD, School of Computing, Southern Adventist University (harveya@southern.edu).

Released under the [MIT License](LICENSE). Third-party software and data used or downloaded by the notebooks
(for example Memos, Langfuse, and the AI models) keep their own licenses.
