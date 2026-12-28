"""Read-only integration checks for the original Nimbus_RAG_Test Drive folder."""

import os
from pathlib import Path
from tempfile import TemporaryDirectory

from fastapi.testclient import TestClient

from api.main import app
from connectors.drive import Drive
from search.store import load

CASES = [
    (
        "What is our refund policy?",
        "Refund_Policy.pdf",
        ["14 days", "unused", "7 working days"],
    ),
    (
        "What are our company policies on compliance?",
        "Compliance_Policy",
        ["2000", "8 years", "30 days", "june"],
    ),
    ("How many earned leaves does an intern get?", "Leave_Policy", ["6"]),
    (
        "What is the hotel limit for grade G7 in a Tier 2 city?",
        "Travel_Expense_Policy.pdf",
        ["6400"],
    ),
    (
        "What should I do if I lose my laptop?",
        "IT_Security_SOP.txt",
        ["helpdesk", "2 hours"],
    ),
    ("What does SOP-SEC-014 cover?", "IT_Security_SOP.txt", ["laptop"]),
    ("What is the annual learning budget?", "Employee_Handbook.pdf", ["25000"]),
    (
        "What are the payment terms with Kaveri Logistics?",
        "Vendor_Agreement_Scanned.pdf",
        ["45 days", "invoice"],
    ),
    ("When are supplier deliveries?", "Supplier_Email.txt", ["tuesday", "friday"]),
    ("What is the CEO's salary?", None, []),
    ("What is our stock option policy?", None, []),
]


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
    failures = []
    for q, source, terms in CASES:
        response = client.post("/ask", json={"query": q})
        response.raise_for_status()
        result = response.json()
        evidence = result["evidence"]
        valid = result["sources"] == ([source] if source else []) and bool(
            evidence
        ) == bool(source)
        valid &= all(
            e["source"] == "gdrive" and by_id[e["doc_id"]] == source for e in evidence
        )
        normalized = result["answer"].lower().replace(",", "")
        valid &= all(term in normalized for term in terms)
        if not source:
            valid &= "couldn't find" in normalized
        print("PASS" if valid else "FAIL", q, flush=True)
        if not valid:
            failures.append(q)
    assert not failures, failures


if __name__ == "__main__":
    if os.getenv("LOCAL_DIR") or not os.getenv("DRIVE_FOLDER_ID"):
        raise SystemExit("Unset LOCAL_DIR and configure DRIVE_FOLDER_ID first.")
    files = list(Drive.connect().files())
    with TemporaryDirectory() as temp:
        os.environ["INDEX_DB"] = str(Path(temp) / "live.sqlite")
        with TestClient(app) as client:
            verify(client, files)
