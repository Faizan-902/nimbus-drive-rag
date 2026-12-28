"""Run both sample rounds on disposable copies and record actual API responses."""

import json
import os
import shutil
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

from fastapi.testclient import TestClient

from api import main
from api.main import app
from search.store import load
from tests.drive_fixture import simulated

client = TestClient(app)


def call(route, body=None):
    response = client.post(route, json=body)
    response.raise_for_status()
    return response.json()


def run(sample, mock_drive=False):
    queries = [
        line[2:]
        for line in (sample / "README.txt").read_text().splitlines()
        if line.startswith("- ")
    ]
    assert len(queries) == 11
    results = {}
    errors = []
    with TemporaryDirectory() as tmp:
        root = Path(tmp) / "fixtures"
        shutil.copytree(sample / "drive_upload", root)
        os.environ.update(LOCAL_DIR=str(root), INDEX_DB=str(Path(tmp) / "test.sqlite"))
        if mock_drive:
            main.configured = lambda: simulated(root)
        for phase in ("before", "after"):
            changed = phase == "after"
            if changed:
                shutil.copyfile(
                    sample / "sync_changes/Refund_Policy.pdf",
                    root / "Policies/Refund_Policy.pdf",
                )
                (root / "SOPs/IT_Security_SOP.txt").rename(
                    root / "SOPs/SOP-SEC-014.txt"
                )
                (root / "HR/Leave_Policy.docx").unlink()
            summary = call("/sync-drive")
            print(phase, summary, flush=True)
            results[phase] = {"sync": summary, "answers": []}
            if not changed:
                assert sorted(summary["skipped"].values()) == [
                    "empty",
                    "invalid",
                    "locked",
                    "unsupported",
                ]
                assert summary["indexed"] == 9
                assert call("/sync-drive")["reused"] == 13
            else:
                assert summary["removed"] == summary["indexed"] == 1
            rows = [r for r, v in load()]
            assert all(
                "Archive/" not in r["path"] and "Restricted/" not in r["path"]
                for r in rows
            )
            assert all(
                r["source"] == ("gdrive" if mock_drive else "local") for r in rows
            )
            text = "\n".join(r["chunk_text"] for r in rows)
            assert "365 days" not in text and "crème brûlée" in text
            assert "45 days" in text and "G12, Tier 3" in text
            if changed:
                assert "within 14 days of delivery" not in text and "Intern" not in text
            sop = "SOP-SEC-014.txt" if changed else "IT_Security_SOP.txt"
            expected = [
                (
                    "Refund_Policy.pdf",
                    ["10 days" if changed else "14 days", "unused", "7 working days"],
                ),
                ("Compliance_Policy.docx", ["2000", "8 years", "30 days", "june"]),
                (None, []) if changed else ("Leave_Policy.docx", ["6"]),
                ("Travel_Expense_Policy.pdf", ["6400"]),
                (sop, ["2 hours", "helpdesk"]),
                (sop, ["laptop"]),
                ("Employee_Handbook.pdf", ["25000"]),
                ("Vendor_Agreement_Scanned.pdf", ["45 days", "invoice"]),
                ("Supplier_Email.txt", ["tuesday", "friday"]),
                (None, []),
                (None, []),
            ]
            for i, (query, (source, terms)) in enumerate(
                zip(queries, expected, strict=True), 1
            ):
                if source and mock_drive:
                    source = source.removesuffix(".docx")
                result = call("/ask", {"query": query})
                result.pop("evidence")
                results[phase]["answers"].append(dict(query=query, **result))
                answer = result["answer"].lower().replace(",", "")
                ok = result["sources"] == ([source] if source else []) and all(
                    t in answer for t in terms
                )
                if not ok:
                    errors.append((phase, i))
                print(i, ok, result, flush=True)
    Path(
        "examples/drive-simulation.json" if mock_drive else "examples/results.json"
    ).write_text(json.dumps(results, ensure_ascii=False, indent=2) + "\n")
    assert not errors, errors


if __name__ == "__main__":
    run(Path(sys.argv[1]), "--mock-drive" in sys.argv)
