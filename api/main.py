import logging
import threading

from fastapi import FastAPI, HTTPException
from fastapi.concurrency import run_in_threadpool
from pydantic import BaseModel, ConfigDict, Field

from connectors.drive import FolderAccessError, configured
from search import answer, store

app = FastAPI(title="Nimbus Drive Q&A")
writer = threading.Lock()


class Question(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")
    query: str = Field(min_length=1, max_length=500)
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
    return await execute(answer.ask, question.query, question.file_name)
