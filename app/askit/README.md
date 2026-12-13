# AskIT – Northfield College IT Help Desk assistant (stand-in AI application)

AskIT answers questions about the IT services of **Northfield College** (a fictional college) with
**retrieval-augmented generation (RAG)**: it retrieves the most relevant sections of 16 help-desk articles
(`kb/*.md`) and asks a local LLM (Ollama) to answer with them. It is the worked example of the final-exam
notebooks (Milestones 5–8) of CPTE 343; students then evaluate the instructor-provided application.

| Component | Default | Environment variable |
|---|---|---|
| Chat model | `llama3.2:3b` (Ollama) | `ASKIT_CHAT_MODEL` |
| Embedding model | `nomic-embed-text` (Ollama) | `ASKIT_EMBED_MODEL` |
| Chunks retrieved per question | 4 | `ASKIT_TOP_K` |
| Temperature | 0.2 | `ASKIT_TEMPERATURE` |
| Port | 8765 | `ASKIT_PORT` |
| Tracing | off; on when `LANGFUSE_PUBLIC_KEY`, `LANGFUSE_SECRET_KEY` and `LANGFUSE_HOST` are set | |

## Run
```bash
conda activate softeval                     # Python 3.12 with fastapi, uvicorn, ollama, numpy, langfuse
cd app/askit && python -m askit             # http://localhost:8765
```

## API
* `POST /api/chat` `{"message": "...", "history": [{"role": "user|assistant", "content": "..."}], "session_id": null}` →
  `{"answer", "sources": [{"doc_id", "title", "section", "chunk_id", "score"}], "contexts": [...], "model",
  "usage": {"prompt_tokens", "completion_tokens"}, "latency_ms": {"retrieval", "generation", "total"}, "session_id", "trace_id"}`
* `POST /api/feedback` `{"trace_id": "...", "score": 1|0, "comment": ""}`
* `GET /api/info`, `GET /api/articles`, `GET /api/health`

Everything in the knowledge base is fictional (names, addresses, phone numbers, codes).
