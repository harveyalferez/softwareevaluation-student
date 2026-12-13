"""AskIT web server: chat UI and JSON API.

    uvicorn askit.server:app --port 8765
"""
import contextlib
import json
import time
import uuid
from datetime import datetime, timezone

import ollama
from fastapi import FastAPI
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from . import __version__, config
from .prompts import CONTEXT_TEMPLATE, SYSTEM_PROMPT
from .rag import Index

app = FastAPI(title="AskIT - Northfield College IT Help Desk assistant", version=__version__)
index = Index()
llm = ollama.Client(host=config.OLLAMA_HOST)

if config.TRACING:
    from langfuse import get_client, propagate_attributes
    langfuse = get_client()
else:
    langfuse = None


def observation(**kw):
    return langfuse.start_as_current_observation(**kw) if langfuse else contextlib.nullcontext()


class Message(BaseModel):
    role: str
    content: str


class ChatRequest(BaseModel):
    message: str
    history: list[Message] = []
    session_id: str | None = None


class Feedback(BaseModel):
    trace_id: str
    score: int          # 1 = helpful, 0 = not helpful
    comment: str = ""


@app.get("/api/health")
def health():
    return {"status": "ok", "version": __version__}


@app.get("/api/info")
def info():
    return {"name": "AskIT", "version": __version__, "chat_model": config.CHAT_MODEL, "embedding_model": config.EMBED_MODEL,
            "top_k": config.TOP_K, "temperature": config.TEMPERATURE, "articles": len({c["doc_id"] for c in index.chunks}),
            "chunks": len(index.chunks), "tracing": config.TRACING}


@app.get("/api/articles")
def articles():
    seen = {}
    for c in index.chunks:
        seen.setdefault(c["doc_id"], c["title"])
    return [{"doc_id": d, "title": t} for d, t in seen.items()]


@app.post("/api/chat")
def chat(req: ChatRequest):
    t0 = time.perf_counter()
    session_id = req.session_id or str(uuid.uuid4())
    attrs = propagate_attributes(session_id=session_id, trace_name="askit-chat") if langfuse else contextlib.nullcontext()
    with attrs, observation(name="chat", as_type="chain", input={"message": req.message}) as root:
        with observation(name="retrieve", as_type="retriever", input=req.message) as r_obs:
            hits = index.search(req.message)
            if r_obs:
                r_obs.update(output=[{k: h[k] for k in ("chunk_id", "score")} for h in hits])
        t1 = time.perf_counter()
        context = "\n\n".join(f"[{h['doc_id']}] {h['text']}" for h in hits)
        messages = [{"role": "system", "content": SYSTEM_PROMPT}]
        messages += [m.model_dump() for m in req.history]
        messages.append({"role": "user", "content": CONTEXT_TEMPLATE.format(context=context, question=req.message)})
        params = {"temperature": config.TEMPERATURE, "num_ctx": config.NUM_CTX}
        with observation(name="generate", as_type="generation", model=config.CHAT_MODEL, input=messages,
                         model_parameters=params) as g_obs:
            resp = llm.chat(model=config.CHAT_MODEL, messages=messages, options=params)
            answer = resp["message"]["content"]
            usage = {"input": resp.get("prompt_eval_count") or 0, "output": resp.get("eval_count") or 0}
            if g_obs:
                g_obs.update(output=answer, usage_details=usage)
        t2 = time.perf_counter()
        trace_id = langfuse.get_current_trace_id() if langfuse else None
        if root:
            root.update(output={"answer": answer})
    result = {
        "answer": answer,
        "sources": [{k: h[k] for k in ("doc_id", "title", "section", "chunk_id", "score")} for h in hits],
        "contexts": [h["text"] for h in hits],
        "model": config.CHAT_MODEL,
        "usage": {"prompt_tokens": usage["input"], "completion_tokens": usage["output"]},
        "latency_ms": {"retrieval": round(1000 * (t1 - t0), 1), "generation": round(1000 * (t2 - t1), 1),
                       "total": round(1000 * (t2 - t0), 1)},
        "session_id": session_id,
        "trace_id": trace_id or str(uuid.uuid4()),
    }
    return result


@app.post("/api/feedback")
def feedback(fb: Feedback):
    config.DATA_DIR.mkdir(parents=True, exist_ok=True)
    with open(config.DATA_DIR / "feedback.jsonl", "a") as f:
        f.write(json.dumps({**fb.model_dump(), "time": datetime.now(timezone.utc).isoformat()}) + "\n")
    if langfuse:
        langfuse.create_score(trace_id=fb.trace_id, name="user_feedback", value=fb.score, data_type="NUMERIC", comment=fb.comment)
    return {"status": "recorded"}


@app.on_event("shutdown")
def _flush():
    if langfuse:
        langfuse.flush()


app.mount("/static", StaticFiles(directory=config.ROOT / "static"), name="static")


@app.get("/")
def home():
    return FileResponse(config.ROOT / "static" / "index.html")
