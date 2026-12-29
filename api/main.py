import logging
import threading
from pathlib import Path

import httpx
import requests
from fastapi import FastAPI, HTTPException
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from google.auth.exceptions import GoogleAuthError
from pydantic import BaseModel, ConfigDict, Field

from connectors.drive import FolderAccessError, configured
from search import answer, store

app = FastAPI(title="Nimbus Drive Q&A")
writer = threading.Lock()
web = Path(__file__).parent / "web"
app.mount("/assets", StaticFiles(directory=web), name="assets")


@app.get("/", include_in_schema=False)
def home():
    return FileResponse(web / "index.html", headers={"Cache-Control": "no-cache"})


@app.get("/library")
async def library():
    return await execute(store.library)


class Question(BaseModel):
    model_config = ConfigDict(
        str_strip_whitespace=True,
        extra="forbid",
        json_schema_extra={"examples": [{"query": "What is our refund policy?"}]},
    )
    query: str = Field(min_length=1, max_length=500)
    doc_id: str | None = Field(None, min_length=1, max_length=512)
    file_name: str | None = Field(None, min_length=1, max_length=255)


def synchronize():
    if not writer.acquire(blocking=False):
        raise HTTPException(409, "A sync is already running")
    try:
        return store.sync(configured())
    finally:
        writer.release()


async def execute(fn, *args):
    try:
        return await run_in_threadpool(fn, *args)
    except HTTPException:
        raise
    except FolderAccessError as exc:
        raise HTTPException(503, str(exc)) from exc
    except answer.InvalidAnswer as exc:
        raise HTTPException(502, str(exc)) from exc
    except httpx.TimeoutException as exc:
        raise HTTPException(
            504, "Ollama took too long. Try again after the model finishes loading."
        ) from exc
    except httpx.HTTPStatusError as exc:
        detail = (
            "An Ollama model is missing. Install mxbai-embed-large and llama3.2:3b."
            if exc.response.status_code == 404
            else "Ollama could not process this request. Check the model and retry."
        )
        raise HTTPException(503, detail) from exc
    except httpx.RequestError as exc:
        raise HTTPException(
            503, "Cannot reach Ollama. Start Ollama on the host and try again."
        ) from exc
    except GoogleAuthError as exc:
        raise HTTPException(
            503,
            "Google authentication failed. Check your credentials and service account permissions.",
        ) from exc
    except requests.RequestException as exc:
        raise HTTPException(
            503,
            "Drive could not return the files. Check your connection and folder permissions.",
        ) from exc
    except Exception as exc:
        logging.getLogger(__name__).error(
            "Failed %s (%s)", fn.__name__, type(exc).__name__
        )
        raise HTTPException(
            503, "Operation failed. Check data, credentials and model availability."
        ) from exc


@app.post("/sync-drive")
async def sync_drive():
    return await execute(synchronize)


@app.post("/ask")
async def ask(question: Question):
    return await execute(
        answer.ask, question.query, question.file_name, question.doc_id
    )
