# Nimbus Drive Q&A

A single-user FastAPI service that answers questions over one Google Drive folder. It runs two local models through Ollama. The sample runner can use the original folder on disk or simulate Drive HTTP responses. No external model key is needed.

**[▶ Watch the Nimbus demo](https://drive.google.com/file/d/1JG6neA1268-LMX31Yy9xnoqM6lBHnxRc/view?usp=drive_link)** · [Run with Docker Compose](#docker-compose-with-live-google-drive) · [Verification report](VERIFICATION.md)

![Nimbus workspace with the sample document library and suggested questions](docs/workspace.png)

## Ask a question

After starting Nimbus with [Docker](#docker-compose-with-live-google-drive) or [Python](#run-on-a-mac), open [the workspace](http://127.0.0.1:8000/). Keep this single-user app on localhost. Anyone who can reach it can query the index and see file metadata.

1. Click **Sync Drive**. In local mode the button says **Sync files**. Open the library details to see the last successful sync, passage count and skipped files.
2. Try **What is our refund policy?** with the sample library. Expand the citation to read the passage. Drive sources link to the original file.
3. To test a new PDF, open **Documents** and click **Open Drive folder**, upload the PDF there and wait for the upload to finish. Click **Sync Drive** again. Reopen **Documents** (the stacked layers icon on a phone), search for its filename and select it.
4. Ask about a fact specific to that PDF. Check its filename, page and passage in the answer. If it is missing, check the skipped files and confirm the service account can read it. Changes become searchable after a successful sync.
5. Choose **All documents** to clear the filter. **New question** clears the on-screen answers. Each question is independent, so include the subject each time.

Select the pencil to edit a question or use **History** to restore one with its original document filter. The last 15 successful requests stay in this tab’s memory. Clear them from that menu or reload the page. Press **⌘ K** on Mac or **Ctrl K** on Windows/Linux to start a new question.

Open a source to see the filename, page or section, and original passage. Highlighting shows where quantities in the answer also appear in the source. Check the surrounding words, especially deadlines and exceptions.

<details>
<summary>See a refund answer with its source expanded</summary>

![Refund answer with the 14-day window and 7 working day processing time highlighted in the source](docs/answer.png)

</details>

Typing gives the orb a brief glow and speeds up the flow of color. During follow-up questions it appears beside the send button. While an answer is pending, the orb moves next to Nimbus with a rotating ring. The animation stops on completion or failure. It indicates a pending request without estimating progress. Typing effects run locally. Only submitting a question sends its text to the API.

Drag the 3D orb or focus it and use the arrow keys to rotate it. Click, tap or press Space to pause and resume. It starts paused when your device requests reduced motion. The WebGL 2 renderer in [orb.js](api/web/orb.js) traces light through a glass sphere in the browser. It stops drawing while hidden and falls back to the static logo if WebGL is unavailable. No extra packages or remote assets are needed.

Use the moon or sun in the top bar to switch between light and [dark mode](docs/dark.png). The browser remembers the theme across reloads. Open **Documents** to check skipped files, open API docs or access your Drive folder. Escape closes the drawer.

The interface uses plain HTML, CSS and JavaScript served by FastAPI. No frontend build is required. `GET /library` reads the last committed SQLite snapshot. Only syncing contacts Drive for updates. The question box calls `POST /ask` with a query and, when selected, a document ID. The suggested questions use known sample filenames and can disappear with a different collection.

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

The optional `file_name` filter matches exactly. For duplicate filenames, pass a `doc_id` from `GET /library`. Omit both for an unrestricted question across the index. Each successful answer includes source names and evidence with document ID, source, location and original normalized passage. For example, with evidence omitted for brevity,

```json
{"answer":"Grade and city tier: G7, Tier 2. Hotel (INR): 6400.","sources":["Travel_Expense_Policy.pdf"]}
```

An empty index or low relevance produces an abstention with empty arrays. If the model fails to give a supported answer, the app can use a uniquely matched factual sentence or table lookup. Otherwise it abstains on invalid citations. A blank or oversized question returns 422. A second concurrent sync returns 409. Unreadable model answers without a matching fallback return 502, model timeouts return 504 and other upstream or indexing failures return 503. Sync waits for the commit and reports newly indexed files, new skips, reused versions (including prior skips), removed IDs and total searchable chunks.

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
- Normalize Unicode and whitespace, strip known repeated headers and overt injected instructions, and decode UTF-8 with Latin-1 fallback. Apply RapidOCR to image-only PDF pages. Text windows stay within a page or logical block, prefer line or sentence endings, and overlap by up to about 100 characters. Table rows repeat their headers. If Ollama rejects an input for exceeding its token window, the embedder isolates the long input, recursively embeds both halves and normalizes their mean. The complete passage stays available for citations.
- SQLite persists extracted documents as chunks, vectors, IDs, paths and versions. For binary files the connector compares SHA-256 checksums when available. Native Google Docs and files without a checksum use Drive versions. An unchanged content identifier avoids downloading, parsing and embedding. Missing IDs are removed after a complete listing. Replacement cascades to old chunks. Model calls happen before publication. Async routes run blocking work in a thread pool. One process owns the sync lock.
- FAISS IndexFlatIP uses inner products of unit vectors, equal to cosine similarity. A lexical bonus rewards term overlap and a further bonus favors fully specified table keys. For straightforward table lookups the server copies requested cells from an unambiguous matching row. It asks for a missing grade or tier when needed. A penalty for one late event cannot establish the penalty for a different event. If a generated quantity is missing from the cited text, the app falls back to a matching quote or abstains. This check cannot establish whether a number has the correct meaning. The query embedding cache holds 256 entries. Answers are regenerated so edits appear immediately after sync. See [verification](VERIFICATION.md) for evidence and limitations.

## Tests

```sh
python -m pytest -q
python -m tests.sample "$HOME/Downloads/nimbus_sample_data"
python -m tests.sample "$HOME/Downloads/nimbus_sample_data" --mock-drive
```

The first command needs no credentials or running models. The next two use Ollama and temporary copies of the samples. They overwrite their respective JSON reports in examples/. The mock run substitutes only the Drive transport and identity setup. It returns the supplied DOCX bytes on export requests. The separate live test uses real credentials and a temporary DB.

## Docker Compose with live Google Drive

The API, document parsers, OCR, FAISS and SQLite run in the container. Ollama runs on the host so it can use the Mac GPU. Start Docker Desktop and Ollama, pull the two models listed above, and complete the Google Drive setup through creation of your local Application Default Credentials (ADC). Stop any native server using port 8000 or set `NIMBUS_PORT` to another free port.

Run these commands from the repository root. Substitute your folder ID and service account email. If you use an isolated gcloud configuration, point GOOGLE_APPLICATION_CREDENTIALS at its ADC file.

```sh
export DRIVE_FOLDER_ID="replace-with-folder-id"
export DRIVE_SERVICE_ACCOUNT="nimbus-drive-reader@your-project-id.iam.gserviceaccount.com"
export GOOGLE_APPLICATION_CREDENTIALS="${CLOUDSDK_CONFIG:-$HOME/.config/gcloud}/application_default_credentials.json"
export COMPOSE_PROJECT_NAME=nimbus-live
test -r "$GOOGLE_APPLICATION_CREDENTIALS" && docker compose up --build -d --wait
docker compose ps
curl -fsS -X POST "http://127.0.0.1:${NIMBUS_PORT:-8000}/sync-drive"
curl -fsS "http://127.0.0.1:${NIMBUS_PORT:-8000}/ask" \
  -H 'Content-Type: application/json' -d '{"query":"What is our refund policy?"}'
```

Open [Nimbus](http://127.0.0.1:8000/) or [API docs](http://127.0.0.1:8000/docs) on the default port. Compose checks that FastAPI serves its schema. A successful sync and answer additionally verify Drive and Ollama. The server listens on host loopback only. Docker Desktop reaches Ollama at `http://host.docker.internal:11434`. Set NIMBUS_OLLAMA_URL to override that address. Use a trusted endpoint because it receives questions and document text.

Compose mounts one credential file read-only at /run/secrets/google_adc. The non-root API process must be able to read it. Never add it to the image or repository. The source ADC may grant broader privileges than the impersonated Drive reader. Run only trusted code with that mount. If using direct service-account ADC, unset DRIVE_SERVICE_ACCOUNT. The app uses a read-only root filesystem with temporary space at /tmp and a named volume for /app/data. Protect the volume as sensitive data. Use a different COMPOSE_PROJECT_NAME for each user and corpus.

### Container checks

Run the offline tests without credentials. The dependency check uses the running service. The live test expects the original Nimbus corpus and uses a fresh temporary database to check Drive metadata, native Docs and source IDs inside a one-off container. Tests are mounted from the checkout.

```sh
docker run --rm --network none -v "$PWD/tests:/app/tests:ro" nimbus-drive-rag:local python -m pytest -q -p no:cacheprovider
docker compose exec -T api python -m pip check
docker compose run --rm -T -v "$PWD/tests:/app/tests:ro" api python -m tests.live_drive
```

For HTTP verification from the host, run `python -m tests.docker_http` in an environment with httpx. It needs no Google credentials on the client. The running service handles authentication. This exercises the published port and both endpoints, including an unchanged sync. To check persistence, run `docker compose up -d --force-recreate --wait api` and ask a question before syncing again.

To test the interface, use Chrome and a running instance on port 8000 with the original sample Drive folder already synced. Run this separately from the HTTP checks to avoid simultaneous sync requests. Playwright is optional and runs on the host.

```sh
uv run --with playwright python tests/browser_smoke.py
uv run --with playwright python tests/browser_orb.py
```

### Extended checks

Run these from the host against the original, synced sample folder on port 8000. Run one command at a time. The concurrency check starts four sync requests, so let any existing sync finish first.

```sh
python -m tests.extended_http
python -m tests.concurrent_http
docker compose exec -T api python - < tests/table_sweep.py
```

The extended suite asks 41 questions with three workers. The concurrency suite checks 304 requests, including invalid input and overlapping syncs. The table sweep checks 117 cell lookups against the stored rows using real query embeddings. It skips answer generation. See [test results and limitations](VERIFICATION.md#extended-testing).

### Simulated Drive changes

To exercise edits, renames and deletions with a simulated Drive transport and real local models, run this command with the sample folder on your Mac. The container makes changes only to temporary copies.

```sh
docker run --rm --read-only --tmpfs /tmp --tmpfs /app/examples \
  -e HOME=/tmp -e OLLAMA_HOST=http://host.docker.internal:11434 \
  -v "$PWD/tests:/app/tests:ro" -v "$HOME/Downloads/nimbus_sample_data:/fixtures:ro" \
  nimbus-drive-rag:local python -m tests.sample /fixtures --mock-drive
```

Inspect logs or stop the service with

```sh
docker compose logs --tail=50 api
docker compose down
```

Stopping with `down` retains the index. Starting again with the same project name reuses it. Adding `-v` deletes the project volumes, including the index. Avoid that flag unless you intend to reset it.

### Local sample container

For the local fixture adapter, build the same image and supply only the sample directory. Use a separate volume.

```sh
docker build -t nimbus-drive-rag:local .
docker run --rm -p 127.0.0.1:8000:8000 \
  -e OLLAMA_HOST=http://host.docker.internal:11434 \
  -e LOCAL_DIR=/fixtures -v "$HOME/Downloads/nimbus_sample_data/drive_upload:/fixtures:ro" \
  -v nimbus-local-index:/app/data nimbus-drive-rag:local
```
