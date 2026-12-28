# Verification report

The test corpus has 16 fictional business files. No original sample documents, Drive credentials, Drive IDs or index files are included in this repository.

## Requirement coverage

| Assignment item | Implementation | Verification |
|---|---|---|
| A. OAuth or service account, fetch Drive PDFs, Docs and text, POST /sync-drive, local storage | Google Application Default Credentials and AuthorizedSession, Drive v3 list, media download, DOCX export, SQLite | Direct and impersonated credential construction tested with stub credentials. HTTP simulation covers pagination, folders, downloads, export and reuse. Actual native Docs converted and exported separately. Live service-account impersonation and Drive identity verified. Full folder sync pending Viewer access. |
| B. Extract, normalize, split, attach doc_id, file_name and source=gdrive | processing/extract.py and search/store.py | Both export tables and PDF rows checked. Source tags checked on every indexed sample passage in simulation. Local records intentionally use local. |
| C. Embedding model and batching | mxbai-embed-large via Ollama | Real inference on the corpus. Unit test verifies batch sizes 16, 16, 1 for 33 inputs and unit vector normalization. |
| D. Chunk text, embeddings, metadata and FAISS | SQLite stores the durable rows. FAISS IndexFlatIP is rebuilt in memory for each filtered query. | Both sample runs reload vectors across requests. Edit and removal checks detect stale chunks. |
| E–F. POST /ask, query vector, top relevant chunks, LLM, answer and sources | FastAPI, FAISS, lexical reranking, Llama 3.2 3B and citation validation | Two rounds of 11 questions on both adapters with real local models. Invalid citation and unknown-file tests also passed. |
| Expected architecture and flexible stack | api, connectors, processing, embedding, search packages. Python 3.12, FastAPI, FAISS, Ollama | Imports, unit tests and local Uvicorn HTTP requests passed. A Dockerfile is supplied. Docker Desktop was unavailable, so the image was not built. |
| Strong candidate criteria | Header-aware rows, page windows, relevance cutoff, typed requests, evidence and source names | The second-page travel rate and embedded handbook fact were found. Whitespace and oversized requests return 422. |
| Exceptional criteria | Version-based incremental sync, persisted vector reuse, LRU query cache, exact filename filter, asynchronous endpoints | Tests cover no-change sync, mutation, cache, filtering, rollback and 409 conflict. Blocking stages run on a worker thread in sequence. No durable job queue or parallel ingestion. |
| Deliverables | Git repository, setup and architecture README, sample outputs, this report | Deployment is optional and was omitted. The service is intended for a single trusted user. |

## Measured results

- Python 3.12.13 on Apple silicon. Ollama model IDs 468836162de7 for embeddings and a80c4f17acd5 for generation. Temperature 0 and seed 42. Generation can still vary.
- **11 pytest tests passed**. Dependency deprecation warnings came from Starlette TestClient and native bindings. Ruff and uv pip check passed.
- **22/22 local checks** in [results.json](examples/results.json) and **22/22 simulated Drive checks** in [drive-simulation.json](examples/drive-simulation.json). Each run uses the same 11 questions twice. Checks compare expected filenames and key phrases or empty source lists. These are regression checks on known examples, not independent accuracy estimates. The reports omit the long evidence arrays.
- 16 entries minus two archived files and one restricted file left 13 candidates. Four skips covered password protection, corrupt PDF, empty text and unsupported PNG. Nine documents produced 83 chunks. The unchanged sync reused all 13 records. After replacing the refund PDF, renaming the SOP and trashing the leave file, one version was reindexed, 11 records reused and one removed. 79 chunks remained. The connector uses Drive's SHA-256 checksum for binary files when available. A separate HTTP regression test verifies that a metadata-only rename with a higher version does not cause a download. Native Docs and files without checksums use the Drive version and may be reprocessed after a rename.
- The scanned agreement used OCR. The Latin-1 file retained accented text. The supplier instruction claiming a 365-day refund window was removed before embedding. No compensation text entered the index.

| Question | First sync | After changes |
|---|---|---|
| Refund terms | 14 days from delivery, unused and in original packaging, exclusions, 7 working days to original payment method, no fee | 10 days with the same conditions |
| Compliance | Gift declaration above INR 2,000 within 5 working days, invoice retention 8 years, CCTV 30 days, reporting and no retaliation, annual training by 30 June | Same facts |
| Intern earned leave | 6 | Abstained |
| G7 Tier 2 hotel | INR 6,400 | Same |
| Lost laptop | Report to IT helpdesk within 2 hours | New SOP filename |
| SOP-SEC-014 | Laptop loss and security incidents | New SOP filename |
| Annual learning budget | INR 25,000 | Same |
| Kaveri payment | 45 days from invoice date | Same |
| Deliveries | Tuesday and Friday | Same |
| CEO salary | Abstained | Abstained |
| Stock options | Abstained | Abstained |

## Issues found and fixed

The small model initially returned empty citation arrays. Structured generation now requires a citation entry and uses zero for abstention. The server validates the range and maps IDs to retrieved evidence. For a uniquely selected table column it returns the cited cell verbatim because the model sometimes emitted punctuation instead of a number. Tightening the relevance window reduced adjacent rate rows in the prompt. A G99 probe originally selected G9. Numeric keys must now occur in the table key. Singular password missed plural passwords until term expansion was added. Retests returned no G99 rate and the correct 14 characters. Additional probes found INR 9,650 for G12 Tier 3, the Friday dessert and a paraphrased refund deadline.

## Boundaries

A separately authorized Drive connection was used to prepare and inspect the test folder. The zero-byte upload was rejected and represented by a newline on Drive. The unchanged local zero-byte fixture was tested. Native Docs were exported as DOCX and parsed, preserving the leave table and compliance values. A one-off replay of the initial Drive snapshot through the API returned the expected sources on 11/11 questions. That replay used the downloaded PDFs and text and both native exports. The connector could not decode Latin-1, so the replay used the local cafeteria file after matching its checksum to Drive metadata. The application used local Application Default Credentials to obtain a short-lived service-account token. Drive returned HTTP 200 for the expected service identity. Before folder sharing, Drive returned 404 on the root lookup. The API now returns a specific 503 with setup guidance. A regression test verifies that this failure preserves the prior snapshot. The mutation tests used disposable copies. The Drive folder stays in its initial state.

For a larger deployment, enforce identity and ACLs before retrieval, track changes and revocation, cap file sizes and OCR resources, persist a versioned search index and move sync to a queue. The current full listing and exact vector scan are linear. Prompt filtering is a heuristic and valid citation IDs do not prove entailment. Layout detection assumes aligned PDF columns and a header row. Thresholds were tuned on this small corpus and need independent evaluation. Model outages preserve the previous snapshot, which may contain recently revoked documents.
