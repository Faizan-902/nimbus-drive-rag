# Nimbus Drive Q&A

A single-user FastAPI service that answers questions over one Google Drive folder. It runs two local models through Ollama. The sample runner can use the original folder on disk or simulate Drive HTTP responses. No external model key is needed.

## Run on a Mac

Use Python 3.12 and Ollama. Run commands from this repository. Start the Ollama desktop app or run `ollama serve` in another terminal. Pull missing models once.

```sh
ollama pull mxbai-embed-large
ollama pull llama3.2:3b
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
export LOCAL_DIR="$HOME/Downloads/nimbus_sample_data/drive_upload"
export INDEX_DB=data/local.sqlite
uvicorn api.main:app --host 127.0.0.1 --port 8000 --workers 1
```

With uv, the equivalent environment setup is `uv venv --python 3.12 .venv && source .venv/bin/activate && uv pip install -r requirements.txt`. The source material is supplied separately. Point LOCAL_DIR at drive_upload so the future revision stays out of the initial index.

Open [interactive API docs](http://127.0.0.1:8000/docs) or run in another terminal.

```sh
curl -fsS -X POST http://127.0.0.1:8000/sync-drive
curl -fsS http://127.0.0.1:8000/ask -H 'Content-Type: application/json' \
  -d '{"query":"What is our refund policy?"}'
curl -fsS http://127.0.0.1:8000/ask -H 'Content-Type: application/json' \
  -d '{"query":"What is the hotel limit for grade G7 in a Tier 2 city?","file_name":"Travel_Expense_Policy.pdf"}'
```

The optional file_name filter matches exactly. Each successful answer includes source names and evidence with document ID, source, location and original normalized passage. For example, with evidence omitted for brevity,

```json
{"answer":"Grade and city tier: G7, Tier 2. Hotel (INR): 6400.","sources":["Travel_Expense_Policy.pdf"]}
```

An empty index, low relevance or invalid citation produces an abstention with empty arrays. A blank or oversized question returns 422. A second concurrent sync returns 409. An upstream or indexing failure returns 503. Sync waits for the commit and reports newly indexed files, new skips, reused versions (including prior skips), removed IDs and total searchable chunks.

## Google Drive setup

1. Use a project where you can enable the Drive API, IAM API and IAM Service Account Credentials API. For keyless local testing, install the Google Cloud CLI and use the following commands with your project ID. These commands create a dedicated account without any project-wide roles. If you already have a dedicated account, skip creation and set SA to its email.

```sh
export PROJECT_ID="your-project-id"
gcloud auth login
gcloud services enable drive.googleapis.com iam.googleapis.com iamcredentials.googleapis.com --project="$PROJECT_ID"
gcloud iam service-accounts create nimbus-drive-reader --project="$PROJECT_ID"
export SA="nimbus-drive-reader@$PROJECT_ID.iam.gserviceaccount.com"
gcloud iam service-accounts add-iam-policy-binding "$SA" --project="$PROJECT_ID" \
  --member="user:$(gcloud config get-value account)" --role=roles/iam.serviceAccountTokenCreator
gcloud auth application-default login
```

2. Give that account Viewer access to the dedicated Nimbus_RAG_Test folder. Upload the **contents** of drive_upload with subfolders. Save Compliance_Policy.docx and Leave_Policy.docx as native Google Docs and remove the two originals from this folder. Copy the folder ID from its Drive URL.
3. Stop the local instance. Activate the environment, configure the source and run the read-only integration suite. It uses a temporary database, checks the initial ingestion, verifies that a repeat sync reuses all files, and asks all 11 sample questions with source and evidence checks.

```sh
unset LOCAL_DIR
export DRIVE_SERVICE_ACCOUNT="$SA"
export DRIVE_FOLDER_ID="replace-with-folder-id"
export INDEX_DB=data/drive.sqlite
python -m tests.live_drive
uvicorn api.main:app --host 127.0.0.1 --port 8000 --workers 1
```

DRIVE_SERVICE_ACCOUNT enables [service account impersonation](https://docs.cloud.google.com/docs/authentication/use-service-account-impersonation). Google Auth uses your existing Application Default Credentials to request a 30-minute token scoped to Drive read-only. Keep the Token Creator grant limited to this service account. If your environment already supplies service account credentials directly, unset DRIVE_SERVICE_ACCOUNT and use those credentials through ADC. Keep all credential files outside the repository.

4. For the optional live change test, point DRIVE_FOLDER_ID at a disposable copy of the initial corpus with Viewer access. Run `python -m tests.live_drive --changes`. The script performs the initial checks, then pauses. As the owner of the copy, apply these changes in Drive before pressing Enter.

   - Upload sync_changes/Refund_Policy.pdf as a new **version** of the existing PDF, keeping its file ID.
   - Rename IT_Security_SOP.txt to SOP-SEC-014.txt.
   - Move the Leave_Policy Google Doc to Trash.

   The test checks file IDs, removal of stale chunks, the new 10-day window, the renamed citation and abstention on intern leave. It repeats all 11 questions and performs a final unchanged sync. The connector makes only read requests. Restore DRIVE_FOLDER_ID to the original folder before starting the server.

Use a fresh INDEX_DB when switching folders, users, model revisions or parsing rules. The API reads the last successful snapshot until a new sync commits. Keep it on loopback. There is no application login, per-user Drive ACL replication or immediate revocation. Anyone with access to this API can read indexed evidence. Protect the database like the documents.

## Architecture

```text
POST /sync-drive
  connectors/drive.py     list versions recursively and download changes
  processing/extract.py   PDF / OCR / DOCX / text -> labelled passages
  embedding/ollama.py     batches of up to 16 -> normalized float32 vectors
  search/store.py         SQLite files + chunks in one transaction

POST /ask
  api/main.py             validate query and optional file name
  search/store.py         load matching passages and persisted vectors
  search/answer.py        FAISS exact search + term overlap -> up to 4 passages
  embedding/ollama.py     Llama 3.2 -> structured answer and citation IDs
  search/answer.py        resolve IDs, preserve table values, return evidence
```

- The Drive adapter follows page tokens, walks subfolders and exports Google Docs as DOCX to keep tables. The sample adapter uses filesystem IDs and content hashes. Archive and Restricted are excluded at traversal by folder name. This policy assumes a shared audience and a trusted folder layout.
- Normalize Unicode and whitespace, strip known repeated headers and overt injected instructions, and decode UTF-8 with Latin-1 fallback. Apply RapidOCR to image-only PDF pages. Text windows stay within a page or logical block, prefer line or sentence endings, and overlap by up to about 100 characters. Table rows repeat their headers.
- SQLite persists extracted documents as chunks, vectors, IDs, paths and versions. For binary files the connector compares SHA-256 checksums when available. Native Google Docs and files without a checksum use Drive versions. An unchanged content identifier avoids downloading, parsing and embedding. Missing IDs are removed after a complete listing. Replacement cascades to old chunks. Model calls happen before publication. Async routes run blocking work in a thread pool. One process owns the sync lock.
- FAISS IndexFlatIP uses inner products of unit vectors, equal to cosine similarity. A lexical bonus rewards exact identifiers. The query embedding cache holds 256 entries. Answers are regenerated so edits appear immediately after sync. See [verification](VERIFICATION.md) for evidence and limitations.

## Tests

```sh
python -m pytest -q
python -m tests.sample "$HOME/Downloads/nimbus_sample_data"
python -m tests.sample "$HOME/Downloads/nimbus_sample_data" --mock-drive
```

The first command needs no credentials or running models. The next two use Ollama and temporary copies of the samples. They overwrite their respective JSON reports in examples/. The mock run substitutes only the Drive transport and identity setup. It returns the supplied DOCX bytes on export requests. The separate live test uses real credentials and a temporary DB.

## Optional container

Build with `docker build -t nimbus-rag .`. For Docker Desktop with a reachable host Ollama endpoint, run

```sh
docker run --rm -p 127.0.0.1:8000:8000 \
  -e OLLAMA_HOST=http://host.docker.internal:11434 \
  -e LOCAL_DIR=/fixtures -v "$LOCAL_DIR:/fixtures:ro" \
  -v nimbus-index:/app/data nimbus-rag
```

For Drive, replace the fixture mount and LOCAL_DIR with a read-only credential mount, GOOGLE_APPLICATION_CREDENTIALS and DRIVE_FOLDER_ID. Use a separate volume. Docker networking must allow the container to reach the model server.
