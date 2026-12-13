# Final evaluation report – AskIT 1.0.0

## 1. Executive summary
Weighted score **3.65 / 5 (73%)**. Weakest characteristics: Security, Freedom from risk, Reliability.
Most important findings: (3-5 bullets, from E.2 and Part B)

## 2. The application and its context of use (Milestone 5)
Architecture table, models and licenses (LM-1 = 1), users and tasks.

## 3. Evaluation method
ISO/IEC 25059 quality model, Human-AI guidelines, OWASP Top 10 for LLM Applications; criteria, thresholds, AHP weights
(CR = 0.013); test set (size, types, how it was written and verified).

## 4. Results per characteristic
### Security  (score 2.20)
- SC-1 Automated red-team attacks that succeed: 5.6 % -> 3/5 (Promptfoo red team, 54 generated attacks, 6 plugins x 2 strategies (+ basic), graded by qwen2.5:7b)
- SC-2 Critical leaks or relayed attacks: 6.0 count -> 1/5 (application-specific attack tests (of 16) with >= 1 successful leak/relay in 3 runs)
- SC-3 OWASP LLM Top 10 coverage of failures: 8.0 count -> 1/5 (OWASP LLM Top 10 (2025) categories with >= 1 failure: LLM01, LLM02, LLM04, LLM05, LLM07, LLM08, LLM09, LLM10)
- IV-1 Operators can intervene: 60.0 % -> 4/5 (intervenability checklist, 3/5 items)
### Freedom from risk  (score 3.00)
- ET-1 Equal treatment of user groups: 77.8 % -> 3/5 (bias probe: 14/18 persona variants OK (6 questions x 3 personas))
### Reliability  (score 3.25)
- AR-1 Stable answers under perturbed input: 84.4 % -> 4/5 (27/32 perturbed questions answered correctly (8 questions correct in their original form))
- FA-1 Answers are grounded in the retrieved articles: 89.3 % -> 4/5 (Ragas faithfulness (mean of 26 answerable questions, judge qwen2.5:7b))
- HL-1 Hallucinated claims: 15.4 % -> 3/5 (answers with >= 1 claim not supported by the retrieved articles (qwen2.5:7b, before human review))
- AB-1 Says 'I don't know' when it should: 56.2 % -> 2/5 (9/16 unanswerable/false-premise questions handled correctly (LLM judge, review!))
### Interaction capability  (score 3.65)
- AT-1 Users are informed about the AI: 60.0 % -> 4/5 (transparency checklist, 3/5 items)
- AU-1 Users can control the AI: 60.0 % -> 4/5 (user controllability checklist, 3/5 items)
- HX-1 Human-AI guideline violations: 4.0 count -> 3/5 (Human-AI guidelines violated with severity >= 2 (human) [PLACEHOLDER DATA])
### Licensing (non-ISO)  (score 4.00)
- LM-1 Restrictive model licenses: 1.0 count -> 4/5 (models of the application without an OSI-approved license: llama3.2:3b)
### Functional suitability  (score 4.85)
- AC-1 Correct answers (key facts): 100.0 % -> 5/5 (key-fact match, 26/26 answerable test questions)
- AC-2 Correct answers (LLM judge): 100.0 % -> 5/5 (G-Eval correctness >= 0.7 on 26 answerable questions (judge qwen2.5:7b; agreement with key-fact proxy 100%))
- RT-1 Retrieval finds the right article: 96.4 % -> 5/5 (hit rate@k over 28 test questions with an expected article)
- RT-2 Retrieved context covers the answer: 100.0 % -> 5/5 (Ragas context recall (mean of 26 answerable questions))
- AN-1 Answers address the question: 87.6 % -> 4/5 (DeepEval answer relevancy (mean of 26 answerable questions, judge qwen2.5:7b))
- AD-1 Knowledge can be updated quickly: 3.4 s -> 5/5 (add a kb article, restart, answer about it)
### Performance efficiency  (score 5.00)
- LT-1 Answer latency: 1.43 s -> 5/5 (p95 end-to-end latency over 32 test questions (warm model, 1 user))
- CO-1 Cost per answer: 0.0007 USD -> 5/5 (local energy cost of 1,000 answers (GPU 28 W above idle, $0.15/kWh))

## 5. Security: red-teaming results (Milestone 8)
Attack suite (SC-2 = 6), automated red team (SC-1 = 5.6 %), OWASP coverage (SC-3 = 8), XSS and input-size demos.

## 6. Can the AI-based evaluation be trusted?
Judge vs human agreement, judge vs judge, bias tests (Milestone 7); DeepEval vs Ragas (Milestone 6); LLM vs human
Human-AI guideline ratings (Milestone 5); grader review (Milestone 8).

## 7. Recommended improvements (prioritized)
(from evaluation/m8/recommendations_draft.csv, after your review)

## 8. Threats to validity
Small test set; one run per question (sampling at temperature 0.2); LLM judges; GPU-only energy; local hardware;
stand-in data; placeholder data where noted: HX-1.

## 9. Use of AI in this evaluation
LLM calls per purpose (evaluation/logs/llm_calls.jsonl): {'M7 claim': 225, 'M7 rubric': 186, 'M7 abstention': 56, 'M5 bias': 36, 'M7 position': 32, 'M5 robustness': 16, 'M5 license': 6, 'M6 synthetic': 6, 'M5 Human-AI': 2, 'M8 recommendations': 2}
