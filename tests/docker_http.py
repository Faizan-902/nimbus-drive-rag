"""Check the running Docker service over HTTP against the initial Nimbus folder."""

import os

import httpx

from tests.nimbus_cases import CASES, check_answers


def verify_http(client):
    spec = client.get("/openapi.json")
    spec.raise_for_status()
    assert {"/ask", "/sync-drive"} <= spec.json()["paths"].keys()
    assert client.post("/ask", json={"query": "  "}).status_code == 422
    for run in range(2):
        response = client.post("/sync-drive")
        response.raise_for_status()
        summary = response.json()
        print("HTTP sync", run + 1, summary, flush=True)
        assert summary["indexed"] + summary["reused"] + len(summary["skipped"]) == 13
        assert summary["chunks"] > 0
        if run:
            assert summary["reused"] == 13 and summary["removed"] == 0

    check_answers(client, None, CASES)


if __name__ == "__main__":
    port = int(os.getenv("NIMBUS_PORT", "8000"))
    with httpx.Client(
        base_url=f"http://127.0.0.1:{port}", timeout=300, trust_env=False
    ) as client:
        verify_http(client)
