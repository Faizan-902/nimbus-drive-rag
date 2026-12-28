"""Read-only, opt-in test against an initial Nimbus_RAG_Test Drive folder."""

import os
from pathlib import Path
from tempfile import TemporaryDirectory

from fastapi.testclient import TestClient

from api.main import app
from connectors.drive import Drive

if __name__ == "__main__":
    if os.getenv("LOCAL_DIR") or not os.getenv("DRIVE_FOLDER_ID"):
        raise SystemExit("Unset LOCAL_DIR and configure DRIVE_FOLDER_ID first.")
    drive = Drive.connect()
    native = {Path(f.name).stem for f in drive.files() if f.native}
    assert {"Leave_Policy", "Compliance_Policy"} <= native, native
    with TemporaryDirectory() as temp:
        os.environ["INDEX_DB"] = str(Path(temp) / "live.sqlite")
        with TestClient(app) as client:
            response = client.post("/sync-drive")
            response.raise_for_status()
            print(response.json())
            for query, expected in [
                ("What is our refund policy?", "14 days"),
                ("How many earned leaves does an intern get?", "6"),
                ("When are supplier deliveries?", "tuesday"),
            ]:
                response = client.post("/ask", json={"query": query})
                response.raise_for_status()
                result = response.json()
                assert expected in result["answer"].lower(), result
                assert result["evidence"] and all(
                    row["source"] == "gdrive" for row in result["evidence"]
                )
                print(query, result["answer"], result["sources"])
