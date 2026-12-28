"""Simulate Drive's HTTP boundary with the real fixture bytes as export payloads."""

import hashlib
import mimetypes
import re

import httpx

from connectors.drive import DOC, FOLDER, WORD, Drive


def simulated(root):
    def identity(path):
        return str(path.stat().st_ino)

    def handle(request):
        suffix = request.url.path.removeprefix("/drive/v3/files")
        params = request.url.params
        if suffix == "/root":
            return httpx.Response(
                200, json={"name": "Samples", "mimeType": FOLDER, "trashed": False}
            )
        paths = {identity(f): f for f in root.rglob("*") if not f.name.startswith(".")}
        paths["root"] = root
        if not suffix:
            parent = re.fullmatch(
                r"'([^']+)' in parents and trashed = false", params["q"]
            )[1]
            folder = paths[parent]
            assert folder.name not in {"Restricted", "Archive"}
            files = []
            for file in sorted(folder.iterdir()):
                if file.name.startswith("."):
                    continue
                native = file.suffix == ".docx"
                mime = (
                    FOLDER
                    if file.is_dir()
                    else DOC
                    if native
                    else mimetypes.guess_type(file.name)[0]
                )
                files.append(
                    {
                        "id": identity(file),
                        "mimeType": mime,
                        "name": file.stem if native else file.name,
                        "version": str(file.stat().st_ctime_ns),
                        "sha256Checksum": None
                        if file.is_dir() or native
                        else hashlib.sha256(file.read_bytes()).hexdigest(),
                    }
                )
            return httpx.Response(200, json={"files": files})
        file = paths[suffix.split("/")[1]]
        if file.suffix == ".docx":
            assert suffix.endswith("/export") and params["mimeType"] == WORD
        else:
            assert params["alt"] == "media"
        return httpx.Response(200, content=file.read_bytes())

    return Drive("root", httpx.Client(transport=httpx.MockTransport(handle)))
