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
        matrix = np.asarray(
            post("embed", model=MODEL, input=batch, truncate=False)["embeddings"],
            dtype="float32",
        )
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
