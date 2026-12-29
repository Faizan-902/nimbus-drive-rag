import os
from functools import lru_cache

import httpx
import numpy as np

MODEL = "mxbai-embed-large"
LLM = "llama3.2:3b"
URL = os.getenv("OLLAMA_HOST", "http://127.0.0.1:11434").rstrip("/")
if "://" not in URL:
    URL = "http://" + URL


def post(endpoint, **payload):
    response = httpx.post(URL + "/api/" + endpoint, json=payload, timeout=150)
    response.raise_for_status()
    return response.json()


def embed(texts):
    vectors = []
    for i in range(0, len(texts), 16):
        batch = texts[i : i + 16]
        try:
            matrix = np.asarray(
                post("embed", model=MODEL, input=batch, truncate=False)["embeddings"],
                dtype="float32",
            )
        except httpx.HTTPStatusError as exc:
            # Token density varies widely even at the same character count.
            if (
                exc.response.status_code != 400
                or "exceeds the context length" not in exc.response.text
            ):
                raise
            if len(batch) > 1:
                mid = len(batch) // 2
                vectors.extend(embed(batch[:mid]))
                vectors.extend(embed(batch[mid:]))
                continue
            text = batch[0]
            if len(text) < 2:
                raise
            mid = len(text) // 2
            # Retain both halves and the original citation boundaries.
            matrix = np.mean(embed([text[:mid], text[mid:]]), axis=0, keepdims=True)
        if matrix.ndim != 2:
            raise ValueError("Invalid embedding dimensions")
        norms = np.linalg.norm(matrix, axis=1, keepdims=True)
        if len(matrix) != len(batch) or not np.all(np.isfinite(norms) & (norms > 0)):
            raise ValueError("Invalid embeddings")
        vectors.extend(matrix / norms)
    return vectors


@lru_cache(maxsize=256)
def query_vector(query):
    return embed(["Represent this sentence for searching relevant passages: " + query])[
        0
    ]
