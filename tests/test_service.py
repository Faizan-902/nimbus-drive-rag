import io

import httpx
import numpy as np
import pytest
from docx import Document
from fastapi.testclient import TestClient

from api import main
from connectors.drive import DOC, FOLDER, WORD, Drive, Local
from processing.extract import windows
from search import answer, store


@pytest.fixture
def folder(tmp_path, monkeypatch):
    path = tmp_path / "root"
    path.mkdir()
    monkeypatch.setenv("INDEX_DB", str(tmp_path / "index.sqlite"))
    monkeypatch.setenv("LOCAL_DIR", str(path))
    monkeypatch.setattr(
        store, "embed", lambda texts: [np.array([1, 0], dtype="float32") for _ in texts]
    )
    monkeypatch.setattr(
        answer, "query_vector", lambda q: np.array([1, 0], dtype="float32")
    )
    return path


def test_drive(folder):
    doc = Document()
    doc.add_paragraph("Test policy")
    buf = io.BytesIO()
    doc.save(buf)
    calls = []

    def response(request):
        path, args = request.url.path, request.url.params
        calls.append(path)
        if path.endswith("/root"):
            return httpx.Response(200, json={"name": "Samples", "mimeType": FOLDER})
        if path.endswith("/d/export"):
            assert args["mimeType"] == WORD
            return httpx.Response(200, content=buf.getvalue())
        if path.endswith("/f"):
            assert args["alt"] == "media"
            return httpx.Response(200, content=b"Other policy")
        assert "trashed = false" in args["q"]
        if "'sub'" in args["q"]:
            return httpx.Response(
                200,
                json={
                    "files": [
                        {"id": "d", "name": "Rules", "mimeType": DOC, "version": "3"}
                    ]
                },
            )
        if args.get("pageToken") == "next":
            return httpx.Response(
                200,
                json={
                    "files": [
                        {
                            "id": "f",
                            "name": "file.txt",
                            "mimeType": "text/plain",
                            "version": "1",
                        }
                    ]
                },
            )
        assert "'root'" in args["q"]
        return httpx.Response(
            200,
            json={
                "files": [
                    {"id": "sub", "name": "HR", "mimeType": FOLDER},
                    {"id": "private", "name": "Restricted", "mimeType": FOLDER},
                ],
                "nextPageToken": "next",
            },
        )

    drive = Drive("root", httpx.Client(transport=httpx.MockTransport(response)))
    assert store.sync(drive)["indexed"] == 2
    assert store.sync(drive)["reused"] == 2
    assert sum(c.endswith("/export") for c in calls) == 1
    item, _vector = next(store.load("Rules"))
    assert (item["source"], item["chunk_text"], item["path"]) == (
        "gdrive",
        "Test policy",
        "HR/Rules",
    )


def test_rollback(folder, monkeypatch):
    f = folder / "one.txt"
    f.write_text("first")
    store.sync(Local(folder))
    f.write_text("second")

    def broken(texts):
        raise RuntimeError()

    monkeypatch.setattr(store, "embed", broken)
    with pytest.raises(RuntimeError):
        store.sync(Local(folder))
    assert next(store.load())[0]["chunk_text"] == "first"
    bad = Drive(
        "root",
        httpx.Client(
            transport=httpx.MockTransport(
                lambda req: httpx.Response(
                    200,
                    json={"mimeType": FOLDER, "name": "root", "incompleteSearch": True},
                )
            )
        ),
    )
    with pytest.raises(RuntimeError):
        store.sync(bad)
    assert len(list(store.load())) == 1


def test_api(folder, monkeypatch):
    client = TestClient(main.app)
    for q in (" ", "a" * 501):
        assert client.post("/ask", json={"query": q}).status_code == 422
    with main.writer:
        assert client.post("/sync-drive").status_code == 409
    for name in ("one", "two"):
        (folder / (name + ".txt")).write_text("Test policy " + name)
    assert client.post("/sync-drive").json()["indexed"] == 2

    def chat(*args, **kwargs):
        assert "policy two" in str(kwargs) and "policy one" not in str(kwargs)
        return {"message": {"content": '{"answer":"two","citations":[1]}'}}

    monkeypatch.setattr(answer, "post", chat)
    assert client.post("/ask", json={"query": "policy", "file_name": "two.txt"}).json()[
        "sources"
    ] == ["two.txt"]
    assert answer.ask("test", "missing") == answer.UNKNOWN
    monkeypatch.setattr(
        answer,
        "post",
        lambda *a, **k: {"message": {"content": '{"answer":"oops","citations":[9]}'}},
    )
    assert answer.ask("test") == answer.UNKNOWN


def test_windows():
    text = "A sentence with meaning. " * 150 + "Final."
    chunks = list(windows(text))
    assert all(0 < len(c) <= 900 for c in chunks)
    assert chunks[-1].endswith("Final.") and len(chunks) > 1


def test_cache_and_batch(monkeypatch):
    from embedding import ollama

    sizes = []

    def fake(endpoint, **kwargs):
        assert endpoint == "embed"
        sizes.append(len(kwargs["input"]))
        return {"embeddings": [[3.0, 4.0]] * sizes[-1]}

    monkeypatch.setattr(ollama, "post", fake)
    ollama.query_vector.cache_clear()
    try:
        assert len(ollama.embed(["doc"] * 33)) == 33
        for _ in range(2):
            np.testing.assert_allclose(ollama.query_vector("query"), [0.6, 0.8])
        assert sizes == [16, 16, 1, 1]
    finally:
        ollama.query_vector.cache_clear()


def test_no_stale_content(folder):
    path = folder / "original.txt"
    path.write_text("Current")
    store.sync(Local(folder))
    renamed = path.rename(folder / "renamed.txt")
    assert store.sync(Local(folder))["reused"] == 1
    assert next(store.load())[0]["file_name"] == renamed.name
    renamed.write_bytes(b"")
    assert store.sync(Local(folder))["chunks"] == 0
    renamed.unlink()
    assert store.sync(Local(folder))["removed"] == 1


def test_drive_auth(monkeypatch):
    monkeypatch.delenv("DRIVE_SERVICE_ACCOUNT", raising=False)
    import google.auth
    from google.auth.credentials import AnonymousCredentials
    from google.auth.transport.requests import AuthorizedSession

    def credentials(scopes):
        assert scopes == ["https://www.googleapis.com/auth/drive.readonly"]
        return AnonymousCredentials(), None

    monkeypatch.setattr(google.auth, "default", credentials)
    monkeypatch.setenv("DRIVE_FOLDER_ID", "sample-root")
    drive = Drive.connect()
    assert isinstance(drive.client, AuthorizedSession)
    assert drive.root == "sample-root"


def test_numeric_keys_and_plural_terms(folder, monkeypatch):
    (folder / "rates.txt").write_text(
        "Grade and city tier: G9, Tier 2 | Hotel (INR): 7800"
    )
    (folder / "rules.txt").write_text("Passwords must be at least 14 characters.")
    store.sync(Local(folder))
    assert not answer.retrieve(
        "What is the hotel limit for G99 in Tier 2?", "rates.txt"
    )
    assert answer.retrieve("What is the hotel limit for G9 in Tier 2?", "rates.txt")
    monkeypatch.setattr(
        answer, "query_vector", lambda q: np.array([0.589, 0.808], dtype="float32")
    )
    assert answer.retrieve("What is the password length requirement?", "rules.txt")


def test_keyless_drive_auth(monkeypatch):
    import google.auth
    from google.auth import impersonated_credentials
    from google.auth.credentials import AnonymousCredentials

    target = "reader@demo-project.iam.gserviceaccount.com"
    monkeypatch.setenv("DRIVE_FOLDER_ID", "test-root")
    monkeypatch.setenv("DRIVE_SERVICE_ACCOUNT", target)
    monkeypatch.setattr(
        google.auth, "default", lambda scopes: (AnonymousCredentials(), None)
    )
    credentials = Drive.connect().client.credentials
    assert isinstance(credentials, impersonated_credentials.Credentials)
    assert credentials.service_account_email == target
    monkeypatch.setenv("DRIVE_SERVICE_ACCOUNT", "invalid")
    with pytest.raises(ValueError):
        Drive.connect()


def test_drive_missing_share_preserves_snapshot(folder, monkeypatch):
    (folder / "policy.txt").write_text("Existing policy")
    store.sync(Local(folder))
    transport = httpx.MockTransport(lambda request: httpx.Response(404))
    drive = Drive("private-root", httpx.Client(transport=transport))
    monkeypatch.setattr(main, "configured", lambda: drive)
    response = TestClient(main.app).post("/sync-drive")
    assert response.status_code == 503
    assert "Viewer" in response.json()["detail"]
    assert "private-root" not in response.text
    assert next(store.load())[0]["chunk_text"] == "Existing policy"


def test_drive_incremental_downloads(folder):
    import hashlib

    files = {
        "a": ("policy.txt", b"14 days"),
        "b": ("notes.txt", b"SOP"),
        "c": ("leave.txt", b"6"),
    }
    downloads = []
    version = 1

    def handle(request):
        path = request.url.path
        if path.endswith("/root"):
            return httpx.Response(200, json={"name": "Sample", "mimeType": FOLDER})
        if path.endswith("/files"):
            assert "sha256Checksum" in request.url.params["fields"]
            entries = [
                {
                    "id": key,
                    "name": name,
                    "version": str(version),
                    "mimeType": "text/plain",
                    "sha256Checksum": hashlib.sha256(body).hexdigest(),
                }
                for key, (name, body) in files.items()
            ]
            return httpx.Response(200, json={"files": entries})
        key = path.rsplit("/", 1)[1]
        downloads.append(key)
        return httpx.Response(200, content=files[key][1])

    drive = Drive("root", httpx.Client(transport=httpx.MockTransport(handle)))
    assert store.sync(drive)["indexed"] == 3
    downloads.clear()
    assert store.sync(drive)["reused"] == 3
    assert downloads == []
    version += 1
    files["a"] = ("policy.txt", b"10 days")
    files["b"] = ("renamed.txt", b"SOP")
    del files["c"]
    report = store.sync(drive)
    assert report["indexed"] == report["reused"] == report["removed"] == 1
    assert downloads == ["a"]
    assert {(r["file_name"], r["chunk_text"]) for r, _ in store.load()} == {
        ("policy.txt", "10 days"),
        ("renamed.txt", "SOP"),
    }


def test_workspace(folder, monkeypatch):
    client = TestClient(main.app)
    assert "Ask your documents" in client.get("/").text
    for name in ["app.js", "app.css", "logo.svg", "horizon.svg"]:
        assert client.get("/assets/" + name).status_code == 200
    assert client.get("/library").json()["synced_at"] is None
    for name in ["one", "two"]:
        (folder / name).mkdir()
        (folder / name / "rules.txt").write_text("Test policy " + name)
    client.post("/sync-drive").raise_for_status()
    library = client.get("/library").json()
    assert library["synced_at"] and library["chunks"] == 2
    assert library["mode"] == "local" and library["folder_id"] is None
    first, second = library["files"]
    assert first["file_name"] == second["file_name"]
    assert "chunk_text" not in first and "embedding" not in first

    def chat(*args, **kwargs):
        assert "policy two" in str(kwargs) and "policy one" not in str(kwargs)
        return {"message": {"content": '{"answer":"two","citations":[1]}'}}

    monkeypatch.setattr(answer, "post", chat)
    body = {"query": "policy", "doc_id": second["doc_id"]}
    assert (
        client.post("/ask", json=body).json()["evidence"][0]["doc_id"]
        == second["doc_id"]
    )
    monkeypatch.setattr(
        answer, "post", lambda *args, **kwargs: {"message": {"content": "bad json"}}
    )
    assert client.post("/ask", json=body).status_code == 502


def test_bad_docx_xml(folder):
    from zipfile import ZipFile

    with ZipFile(folder / "broken.docx", "w") as package:
        package.writestr("[Content_Types].xml", "<broken>")
    (folder / "ok.txt").write_text("Hello Nimbus")
    report = store.sync(Local(folder))
    assert report["indexed"] == 1 and report["skipped"] == {"broken.docx": "invalid"}


def test_many_edits_and_removals(folder):
    # Distinct identities, repeated basenames and five alternating generations.
    paths = []
    for i in range(200):
        directory = folder / str(i)
        directory.mkdir()
        path = directory / "policy.txt"
        path.write_text(f"Policy {i}")
        paths.append(path)
    connector = Local(folder)
    assert store.sync(connector)["indexed"] == 200
    for generation in range(5):
        for i, path in enumerate(paths):
            action = (generation + i) % 5
            if action == 0:
                path.unlink(missing_ok=True)
            elif action == 1:
                path.write_text(f"Revision {generation} item {i}")
            elif action == 2:
                paths[i] = path.rename(path.with_name(f"new-{generation}.txt"))
        expected = {
            str(p.relative_to(folder)): p.read_text() for p in paths if p.exists()
        }
        summary = store.sync(connector)
        assert summary["chunks"] == len(expected) == 160
        assert {row["path"]: row["chunk_text"] for row, _ in store.load()} == expected
        assert store.sync(connector)["reused"] == 160


def test_dense_embeddings(monkeypatch):
    from embedding import ollama

    def fake(endpoint, **kwargs):
        texts = kwargs["input"]
        if max(map(len, texts)) > 5:
            raise httpx.HTTPStatusError(
                "context",
                request=httpx.Request("POST", "http://localhost"),
                response=httpx.Response(
                    400, json={"error": "the input length exceeds the context length"}
                ),
            )
        return {"embeddings": [[1, 0] if t.startswith("a") else [0, 1] for t in texts]}

    monkeypatch.setattr(ollama, "post", fake)
    vectors = ollama.embed(["a", "aaaaabbbbb", "b"])
    np.testing.assert_allclose(vectors, [[1, 0], [2**-0.5, 2**-0.5], [0, 1]], rtol=1e-6)


def test_exact_rows_and_missing_keys(folder, monkeypatch):
    (folder / "travel.txt").write_text(
        "Grade and city tier: G7, Tier 2 | Hotel (INR): 6400 | Meals (INR): 1450"
    )
    (folder / "header.txt").write_text(
        "Grade and city tier | Hotel (INR) | Meals (INR)"
    )
    (folder / "leave.txt").write_text("Employment type: Intern | Earned: 6 | Sick: 4")
    (folder / "vendor.txt").write_text("Late delivery penalty: 2 percent per week")
    store.sync(Local(folder))
    monkeypatch.setattr(
        answer,
        "post",
        lambda *a, **kw: {"message": {"content": '{"answer":"guess","citations":[1]}'}},
    )
    assert (
        "Sick: 4"
        in answer.ask("How many sick leaves do interns get?", "leave.txt")["answer"]
    )
    fees = answer.ask("Hotel and meals for G7 Tier2?", "travel.txt")
    assert "6400" in fees["answer"] and "1450" in fees["answer"]
    assert not answer.ask("Hotel cap for G7?", "travel.txt")["sources"]
    for f in ("header.txt", "travel.txt"):
        assert answer.ask("Hotel for G99 Tier 2?", f) == answer.UNKNOWN
    assert (
        answer.ask("What is the late payment penalty?", "vendor.txt") == answer.UNKNOWN
    )


def test_quote_fallback_and_numeric_evidence(folder, monkeypatch):
    (folder / "records.txt").write_text(
        "Customer invoices are retained for 8 years. CCTV footage is retained for 30 days."
    )
    store.sync(Local(folder))
    monkeypatch.setattr(answer, "post", lambda *a, **kw: {"message": {"content": "{"}})
    result = answer.ask("How long is CCTV footage retained?")
    assert result["answer"] == "CCTV footage is retained for 30 days."
    assert result["answer"] in result["evidence"][0]["chunk_text"]
    assert (
        answer.ask("How many years do we keep customer invoices?")["answer"]
        == "Customer invoices are retained for 8 years."
    )
    with pytest.raises(answer.InvalidAnswer):
        answer.ask("When is CCTV footage deleted in Paris?")
    monkeypatch.setattr(
        answer,
        "post",
        lambda *a, **kw: {
            "message": {"content": '{"answer":"90 days","citations":[1]}'}
        },
    )
    assert answer.ask("How long is CCTV footage retained?") == result
    assert answer.ask("How long do we keep employee records?") == answer.UNKNOWN
    assert answer.quantities("1. INR 2,000 for 1.5 years") == {"2000", "1.5"}


def test_no_ambiguous_quotes():
    hit = {
        "chunk_text": "Invoices are retained for 3 years. Customer invoices are retained for 8 years."
    }
    assert answer.direct_quote("How long are invoices retained?", [hit]) is None
    assert (
        answer.direct_quote("How long are customer invoices retained?", [hit, hit])
        is None
    )
