"""Read-only integration checks for the original Nimbus_RAG_Test Drive folder."""

import argparse
import os
from pathlib import Path
from tempfile import TemporaryDirectory

from fastapi.testclient import TestClient

from api.main import app
from connectors.drive import Drive
from search.store import load
from tests.nimbus_cases import CASES, check_answers


def verify(client, files):
    by_id = {f.id: f.name for f in files}
    native = {f.name for f in files if f.native}
    assert {"Leave_Policy", "Compliance_Policy"} <= native, (
        "Expected native Google Docs"
    )
    for run in range(2):
        response = client.post("/sync-drive")
        response.raise_for_status()
        summary = response.json()
        print("Sync", run + 1, summary, flush=True)
        if run == 0:
            assert summary["indexed"] == 9
            assert sorted(summary["skipped"].values()) == [
                "empty",
                "invalid",
                "locked",
                "unsupported",
            ]
        else:
            assert summary["reused"] == len(files)
            assert summary["indexed"] == summary["removed"] == 0

    rows = [r for r, _ in load()]
    assert all(
        r["source"] == "gdrive" and by_id[r["doc_id"]] == r["file_name"] for r in rows
    )
    content = "\n".join(r["chunk_text"] for r in rows)
    assert "365 days" not in content and "crème brûlée" in content
    assert all(not r["path"].startswith(("Restricted/", "Archive/")) for r in rows)
    check_answers(client, by_id, CASES)


def verify_changes(client, original):
    """Check a controlled edit, rename, and removal on a disposable Drive copy."""
    before = {f.name: f.id for f in original}
    current = list(Drive.connect().files())
    after = {f.name: f.id for f in current}
    assert after["Refund_Policy.pdf"] == before["Refund_Policy.pdf"]
    assert after["SOP-SEC-014.txt"] == before["IT_Security_SOP.txt"]
    assert set(after.values()) == set(before.values()) - {before["Leave_Policy"]}

    response = client.post("/sync-drive")
    response.raise_for_status()
    report = response.json()
    print("Changed sync", report, flush=True)
    assert report["removed"] == 1 and not report["skipped"]
    assert report["indexed"] + report["reused"] == len(current)
    assert report["indexed"] == 1
    rows = [row for row, _ in load()]
    assert all(row["doc_id"] != before["Leave_Policy"] for row in rows)
    assert all(row["file_name"] != "IT_Security_SOP.txt" for row in rows)
    assert not any("within 14 days of delivery" in row["chunk_text"] for row in rows)

    cases = []
    for question, name, terms in CASES:
        if name == "Refund_Policy.pdf":
            terms = ["10 days", "unused", "7 working days"]
        elif name == "IT_Security_SOP.txt":
            name = "SOP-SEC-014.txt"
        elif name == "Leave_Policy":
            name, terms = None, []
        cases.append((question, name, terms))
    check_answers(client, {f.id: f.name for f in current}, cases)
    repeat = client.post("/sync-drive")
    repeat.raise_for_status()
    print("Repeat changed sync", repeat.json(), flush=True)
    assert repeat.json()["reused"] == len(current)
    assert repeat.json()["removed"] == repeat.json()["indexed"] == 0


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--changes",
        action="store_true",
        help="Wait for manual edits on a disposable copy and verify a second round.",
    )
    args = parser.parse_args()
    if os.getenv("LOCAL_DIR") or not os.getenv("DRIVE_FOLDER_ID"):
        raise SystemExit("Unset LOCAL_DIR and configure DRIVE_FOLDER_ID first.")
    files = list(Drive.connect().files())
    with TemporaryDirectory() as temp:
        os.environ["INDEX_DB"] = str(Path(temp) / "live.sqlite")
        with TestClient(app) as client:
            verify(client, files)
            if args.changes:
                input(
                    "Apply the refund revision, SOP rename and leave removal, then press Enter: "
                )
                verify_changes(client, files)
