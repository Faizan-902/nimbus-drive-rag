# Verification report

The test corpus has 16 fictional business files. No original sample documents, Drive credentials, Drive IDs or index files are included in this repository.

## Requirement coverage

| Assignment item | Implementation | Verification |
|---|---|---|
| A. OAuth or service account, fetch Drive PDFs, Docs and text, POST /sync-drive, local storage | Google Application Default Credentials and AuthorizedSession, Drive v3 list, media download, DOCX export, SQLite | Direct and impersonated credential construction tested with stub credentials. HTTP simulation covers pagination, folders, downloads, export and reuse. Actual native Docs converted and exported separately. Live service-account impersonation and Drive identity verified. Live folder sync passed with Viewer access, 11/11 answers and 13/13 unchanged files reused. |
| B. Extract, normalize, split, attach doc_id, file_name and source=gdrive | processing/extract.py and search/store.py | Both export tables and PDF rows checked. Document IDs and source tags checked on every live indexed passage. Local records intentionally use local. |
| C. Embedding model and batching | mxbai-embed-large via Ollama | Real inference on the corpus. Unit test verifies batch sizes 16, 16, 1 for 33 inputs and unit vector normalization. |
| D. Chunk text, embeddings, metadata and FAISS | SQLite stores the durable rows. FAISS IndexFlatIP is rebuilt in memory for each filtered query. | Both sample runs reload vectors across requests. Edit and removal checks detect stale chunks. |
| E–F. POST /ask, query vector, top relevant chunks, LLM, answer and sources | FastAPI, FAISS, lexical reranking, Llama 3.2 3B and citation validation | Two rounds of 11 questions on both adapters with real local models. Invalid citation and unknown-file tests also passed. |
| Expected architecture and flexible stack | api, connectors, processing, embedding, search packages. Python 3.12, FastAPI, FAISS, Ollama | Imports, unit tests and local Uvicorn HTTP requests passed. Docker Desktop on Apple silicon passed the offline, live and HTTP checks below. |
| Strong candidate criteria | Header-aware rows, page windows, relevance cutoff, typed requests, evidence and source names | The second-page travel rate and embedded handbook fact were found. Whitespace and oversized requests return 422. |
| Exceptional criteria | Version-based incremental sync, persisted vector reuse, LRU query cache, exact filename filter, asynchronous endpoints | Tests cover no-change sync, mutation, cache, filtering, rollback and 409 conflict. Blocking stages run on a worker thread in sequence. No durable job queue or parallel ingestion. |
| Deliverables | Git repository, setup and architecture README, sample outputs, this report | Deployment is optional and was omitted. The service is intended for a single trusted user. |

## Docker verification

Tested on Docker Desktop with Engine 29.9.2, Compose v5.6.1 and a Linux ARM64 image running Python 3.12.16. Ollama ran on the host and was reached from the container via host.docker.internal. The app ran as UID 10001 with a read-only root filesystem, a read-only ADC mount and a writable SQLite volume. The Drive API reported that the impersonated account could read the test folder and could not edit it.

| Test | Observed result |
|---|---|
| Build, startup, schema health check and pip check | Passed |
| Offline pytest inside the image with networking disabled | 18/18 passed |
| Live Drive test inside a fresh container | 11/11 passed, 9 indexed documents, 4 expected skips, 83 chunks, 13 reused on repeat sync |
| Host HTTP test against the published port | 11/11 passed with source and evidence checks. Blank input returned 422. |
| Compose container replacement | SQLite integrity check passed and all 83 chunks survived. A filename-filtered refund question returned 14 days before re-sync. The next sync reused 13 records. |
| Simulated Drive change test inside Docker | 22/22 passed across two rounds. The edited file was reindexed, the renamed file reused and the deleted file removed. |

The live Docker tests made read-only requests against the original Drive folder. The live mutation run below used the native Python environment and disposable Drive copies. These suites repeat the same 11 questions. Docker testing covered the Mac ARM64 environment only. The FastAPI TestClient dependency emitted a deprecation warning during tests.

## Extended testing

| Scenario | Observed result |
|---|---|
| Original and additional HTTP questions | 11/11 and 41/41 passed on the original Drive index. The additional suite checked answer terms, sources, numeric evidence, clarification and abstention with three workers. |
| All sample table cells | 117/117 matched the expected row and field, covering 36 travel rows and 3 leave rows, each with 3 fields. This checks embedding, retrieval and cell selection against the index. It does not independently validate PDF extraction or run 117 LLM generations. |
| Concurrent HTTP requests | 16 workers, 304 expected responses. One sync succeeded and three returned 409. 100 snapshot reads and 100 unknown-document queries succeeded, and 100 blank queries returned 422. The 95th percentile was 32 ms for the 300 lightweight requests on the final local run. This excludes sync and model inference. |
| File churn | 200 initial files with duplicate basenames, five rounds of edits, renames, deletions and re-additions, 160 current passages each round. Every path and passage matched the filesystem. Repeated syncs reused all current files. This offline test uses synthetic vectors. |
| Dense input | An isolated Docker index with real Ollama indexed 900 CJK characters, 900 alternating digits and punctuation, and a normal text file. All three stored passages matched their inputs and the next sync reused all three. |
| Original regression checks | 18/18 offline tests passed on the host and in Docker. Both simulated Drive rounds passed 22/22 combined. Desktop and mobile browser smoke checks passed. |

The first probes exposed compact tier notation, incomplete rate questions, plural employment categories, a missing password-length result and confusion between late payment and late delivery. Retrieval now normalizes common variants and favors full row keys. A matching labelled row can supply multiple exact cells. The server asks for missing travel keys and checks that a named late event appears in evidence. These are English-language heuristics. The new questions are regression cases used during tuning, so these results cannot estimate accuracy on unseen documents.

### Additional answer checks

17 further questions covered invoice and CCTV retention, the training deadline, supplier penalties, theft reporting, MFA, refund exceptions, travel rates and leave. The first pass missed three facts, returned a model error on invoice retention and failed to correct an incorrect proposed leave allowance. The revised code can quote a single matching sentence from a uniquely retrieved passage. It also distinguishes a proposed leave quantity from a grade or tier key. The retest returned 30 days for CCTV, 8 years for invoices, 24 hours for a theft report, no restocking fee and 6 earned days for an intern. Unit tests cover invalid JSON, unsupported quantities, ambiguous sentences and multiple candidate passages.

The 52 HTTP checks use expected terms, source names and evidence metadata. Additional checks compare numeric terms with the cited passages. These checks do not evaluate every clause in a generated answer. A number can appear in the source in a different context.

## Interactive 3D checks

The browser test covers the typing pulse, return to idle, continued animation during a held request, pause during generation, cleanup after a simulated 503, a successful retry with the refund policy, and a second question in a 320-pixel viewport. Rendering stops after the answer. The animation follows the HTTP request lifecycle. It does not require streaming model output.

Chrome passed drag, keyboard, play/pause, reduced-motion startup and hidden-renderer checks. The orb recovered after simulated WebGL context loss. With WebGL disabled, the static logo appeared and the refund query still returned 14 days. With a 390 × 844 viewport, Chrome issued 30 draws per second over a 1.5-second sample. This is a desktop browser measurement, not a physical phone benchmark. Both themes were checked at ten widths.

## Workspace and PDF checks

The redesigned workspace was rendered in both light and dark themes at 320, 365, 375, 390, 610, 790, 820, 1024, 1050 and 1360 pixels wide. No horizontal overflow was detected. The theme survived a reload, opening Documents focused search and Escape closed the drawer. The browser test covers editing a question, the new-question keyboard shortcut, restoring a recent question with the original document scope and clearing the list. The refund passage highlighted 14 days and 7 working days. The composer moves below expanded sources so the passage and Drive link remain accessible.


- Chrome via Playwright on desktop and a 375-pixel mobile viewport passed the sync, library details, suggestion, refund citation, single-document leave query, unsupported question, skipped-file list and help flows. A simulated 503 showed a retry action and the retried question returned a real answer. No uncaught browser errors were observed.
- A separate local-mode Docker container started with an empty folder. Adding a fictional Project Juniper PDF produced one passage. Document-scoped questions returned INR 1,850 and the Cedar portal, both citing the PDF. A repeat sync reused the file. Deleting the temporary copy and syncing removed it and its passage. This check did not upload a file to Drive.
- API tests cover duplicate filenames selected by ID, the library snapshot, static assets, malformed model output and invalid DOCX XML. During overlapping browser and HTTP tests the second sync returned the expected 409. Both suites passed when run separately.

## Live Drive integration

The Python application used real Drive v3 requests, Google Docs exports, local Ollama inference, SQLite and FAISS through FastAPI. The original nested Drive folder passed **11/11 questions** and an unchanged sync. For the mutation run, the owner session copied the 13 eligible files into a separate flat Drive folder. The app remained a Viewer throughout. The same 11 questions passed both before and after the changes, **22/22 checks**. These runs reuse the same questions.

| Live sync on disposable copies | Newly indexed | Reused | Removed | New skips | Chunks |
|---|---:|---:|---:|---:|---:|
| Initial | 9 | 0 | 0 | 4 | 83 |
| Unchanged | 0 | 13 | 0 | 0 | 83 |
| PDF revision, SOP rename and leave removal | 1 | 11 | 1 | 0 | 79 |
| Unchanged after edits | 0 | 12 | 0 | 0 | 79 |

The owner session replaced the PDF bytes in place, renamed the SOP and moved the native leave Doc to Trash. The test confirmed stable IDs for both retained files, removal of the old policy text and leave chunks, updated citations and abstention for intern leave. The original folder was checked separately over localhost HTTP after the changes. It retained the 14-day answer, six earned leaves and original SOP name.

Run `python -m tests.live_drive` for the read-only original folder test. See the [setup instructions](README.md#google-drive-setup) for the optional `--changes` test on disposable copies.

## Measured results

- Python 3.12.13 on Apple silicon. Ollama model IDs 468836162de7 for embeddings and a80c4f17acd5 for generation. Temperature 0 and seed 42. Generation can still vary.
- **18 pytest tests passed**. Dependency deprecation warnings came from Starlette TestClient and native bindings. Ruff and uv pip check passed.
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

The live app used Application Default Credentials to impersonate a service account with a read-only Drive token. Drive confirmed the original folder was readable and could not be edited by that identity. The application downloaded the Latin-1 file and parsed both actual native Google Docs via DOCX export. The upload tool rejected the zero-byte file, so its Drive copy contains one newline. The local test covers the original zero-byte file. An earlier 404 on the folder lookup prompted a new 503 response with setup guidance and a regression test for preserving the previous snapshot.

For a larger deployment, enforce identity and ACLs before retrieval, track changes and revocation, cap file sizes and OCR resources, persist a versioned search index and move sync to a queue. The current full listing and exact vector scan are linear. Prompt filtering is a heuristic and valid citation IDs do not prove entailment. Layout detection assumes aligned PDF columns and a header row. Thresholds were tuned on this small corpus and need independent evaluation. Model outages preserve the previous snapshot, which may contain recently revoked documents.
