"""Retrieval: the knowledge base is split into sections, embedded with Ollama, and searched by cosine similarity."""
import hashlib
import json
import re

import numpy as np
import ollama

from . import config


def load_chunks():
    """One chunk per '## ' section of each markdown article (the article title is kept in every chunk)."""
    chunks = []
    for path in sorted(config.KB_DIR.glob("*.md")):
        text = path.read_text()
        title = text.splitlines()[0].lstrip("# ").strip()
        for i, sec in enumerate(re.split(r"\n(?=## )", text)[1:]):
            heading = sec.splitlines()[0].lstrip("# ").strip()
            chunks.append({"doc_id": path.stem, "title": title, "section": heading,
                           "chunk_id": f"{path.stem}#{i}", "text": f"{title} - {sec.strip()}"})
    return chunks


class Index:
    def __init__(self):
        self.client = ollama.Client(host=config.OLLAMA_HOST)
        self.chunks = load_chunks()
        digest = hashlib.sha256((config.EMBED_MODEL + json.dumps(self.chunks)).encode()).hexdigest()[:16]
        cache = config.DATA_DIR / f"index-{digest}.npy"
        if cache.exists():
            self.vectors = np.load(cache)
        else:
            config.DATA_DIR.mkdir(parents=True, exist_ok=True)
            self.vectors = self._embed([f"search_document: {c['text']}" for c in self.chunks])
            np.save(cache, self.vectors)

    def _embed(self, texts):
        v = np.array(self.client.embed(model=config.EMBED_MODEL, input=texts)["embeddings"], dtype=np.float32)
        return v / np.linalg.norm(v, axis=1, keepdims=True)

    def search(self, query, k=config.TOP_K):
        q = self._embed([f"search_query: {query}"])[0]
        scores = self.vectors @ q
        best = np.argsort(-scores)[:k]
        return [{**self.chunks[i], "score": round(float(scores[i]), 4)} for i in best]
