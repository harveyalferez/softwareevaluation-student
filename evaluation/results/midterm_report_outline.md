# Midterm evaluation of Memos 26.11.3 - report outline

*Commit 09a874553a76, evaluated 2026-12-10. Overall weighted score: **3.80 / 5 (76%)**.*
> ⚠️ Criteria ['IC-2', 'IC-1'] still use PLACEHOLDER data.


## 1. Application and context of use (Milestone 1)
- Personas: Student note-taker; Developer / self-hoster; Older occasional user
- Key tasks: Sign in to the application; Create a memo with a #tag; Find all memos with a given tag; Search memos by a word in the text; Edit an existing memo; Delete a memo; Pin a memo and archive another; Sign out

## 2. Evaluation plan
- 20 criteria over 8 characteristics; AHP CR = 0.010

## 3. Results per characteristic
| Characteristic | Weight | Score (1-5) |
|---|---|---|
| Licensing (non-ISO) | 0.06 | 2.80 |
| Security | 0.17 | 3.05 |
| Reliability | 0.13 | 3.20 |
| Interaction capability | 0.20 | 3.25 |
| Maintainability | 0.08 | 4.40 |
| Functional suitability | 0.21 | 4.50 |
| Flexibility | 0.05 | 5.00 |
| Performance efficiency | 0.10 | 5.00 |

## 4. Strengths
- **FS-1 Key user tasks can be completed**: 100.0 % (score 5)
- **FS-2 Functions give correct results**: 94.1 % (score 4)
- **RE-2 Correct responses under load**: 100.0 % (score 5)
- **FL-1 Ease of installation**: 2.19 s (score 5)
- **SE-2 Known vulnerable components**: 1.0 count (score 4)
- **IC-2 Conformance to usability heuristics**: 3.0 count (score 4)
- **PE-1 API response time under nominal load**: 60.1 ms (score 5)
- **MA-1 Technical debt**: 0.0 % (score 5)
- **PE-2 Behaviour under stress**: 0.0 % (score 5)
- **PE-3 Memory used under load**: 115.9 MiB (score 5)
- **MA-3 Automated tests in the code base**: 85.8 % (score 5)
- **LG-2 Clarity of the project's own licensing**: 80.0 0–100 (score 4)

## 5. Weaknesses and recommendations
- **RE-1 Reliability issues in the code**: 4.0 rating (score 2) → recommendation: …
- **SE-3 Static security findings**: 9.0 count (score 2) → recommendation: …
- **LG-1 Dependency licenses**: 8.0 count (score 2) → recommendation: …

## 6. Sensitivity
- Overall score range under ±20 % weight changes: 3.77–3.83

## 7. Use of AI (required by the course AI policy)
- 67 local LLM calls (qwen2.5-coder:7b, qwen2.5vl:7b) via Ollama, logged in evaluation/logs/llm_calls.jsonl:
  - M4 triage Semgrep: 26 calls
  - M2 heuristic evaluation: 18 calls
  - M2 SUS persona: 9 calls
  - M3 code review: 4 calls
  - M4 triage SonarQube: 4 calls
  - M4 license obligations: 2 calls
  - smoke test: 1 calls
  - M1 propose evaluation: 1 calls
  - M3 generate Playwright: 1 calls
  - M3 self-repair Playwright: 1 calls
- For each use: what the AI produced, how you verified it, what you accepted/rejected.

## 8. Threats to validity
- Single local machine; small data set; placeholder data (if any) replaced; tool false positives/negatives.

## Presentation (10 min)
1. App and context (1 min)  2. Plan and weights (1 min)  3. Usability and accessibility (2 min)
4. Reliability, performance, maintainability (2 min)  5. Security and licensing (2 min)  6. Final score, sensitivity, recommendations (1.5 min)  7. What AI did well and badly (0.5 min)