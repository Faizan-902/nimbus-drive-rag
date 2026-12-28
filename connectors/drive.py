"""A complete listing is the deletion boundary. Never swallow listing errors."""

import hashlib
import os
import re
from dataclasses import dataclass
from pathlib import Path

DOC = "application/vnd.google-apps.document"
FOLDER = "application/vnd.google-apps.folder"
WORD = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
KINDS = {DOC: "docx", WORD: "docx", "text/plain": "txt", "application/pdf": "pdf"}
BLOCKED = {"archive", "restricted"}


@dataclass(frozen=True)
class File:
    id: str
    name: str
    path: str
    version: str
    kind: str
    native: bool = False


class FolderAccessError(Exception):
    """The configured folder is missing or inaccessible to this identity."""


class Drive:
    source = "gdrive"

    def __init__(self, root, client):
        if not re.fullmatch(r"[A-Za-z0-9_-]+", root):
            raise ValueError("Expected a Drive folder ID")
        self.root, self.client = root, client

    @classmethod
    def connect(cls):
        import google.auth
        from google.auth.transport.requests import AuthorizedSession

        root = os.environ["DRIVE_FOLDER_ID"]
        scopes = ["https://www.googleapis.com/auth/drive.readonly"]
        target = os.getenv("DRIVE_SERVICE_ACCOUNT")
        if target:
            from google.auth import impersonated_credentials

            if not re.fullmatch(
                r"[a-z0-9-]+@[a-z0-9-]+\.iam\.gserviceaccount\.com", target
            ):
                raise ValueError("Expected a service account email")
            source, _ = google.auth.default(
                scopes=["https://www.googleapis.com/auth/cloud-platform"]
            )
            credentials = impersonated_credentials.Credentials(
                source_credentials=source,
                target_principal=target,
                target_scopes=scopes,
                lifetime=1800,
            )
        else:
            credentials, _ = google.auth.default(scopes=scopes)
        return cls(root, AuthorizedSession(credentials))

    def get(self, suffix="", **params):
        response = self.client.get(
            "https://www.googleapis.com/drive/v3/files" + suffix,
            params=params,
            timeout=60,
        )
        if suffix == "/" + self.root and response.status_code == 404:
            raise FolderAccessError(
                "Drive folder unavailable. Check DRIVE_FOLDER_ID and share the folder "
                "with the configured account as Viewer."
            )
        response.raise_for_status()
        return response

    def files(self):
        folder = self.get(
            "/" + self.root, fields="mimeType,trashed,name", supportsAllDrives="true"
        ).json()
        if (
            folder["mimeType"] != FOLDER
            or folder.get("trashed")
            or folder["name"].strip().casefold() in BLOCKED
        ):
            raise ValueError("Invalid root")
        yield from self.walk(self.root, "")

    def walk(self, parent, prefix):
        token = None
        while True:
            result = self.get(
                q=f"'{parent}' in parents and trashed = false",
                fields="nextPageToken,incompleteSearch,files(id,name,mimeType,version,sha256Checksum)",
                pageSize=1000,
                pageToken=token,
                supportsAllDrives="true",
                includeItemsFromAllDrives="true",
            ).json()
            if result.get("incompleteSearch"):
                raise RuntimeError("Incomplete listing")
            for item in result["files"]:
                fid, name, mime = item["id"], item["name"], item["mimeType"]
                path = prefix + name
                if mime == FOLDER:
                    if name.strip().casefold() not in BLOCKED:
                        yield from self.walk(fid, path + "/")
                else:
                    # Renames can change Drive's version without changing file bytes.
                    # Native Google Docs have no binary checksum.
                    checksum = item.get("sha256Checksum") if mime != DOC else None
                    revision = (
                        f"sha256:{checksum}" if checksum else str(item["version"])
                    )
                    yield File(
                        fid,
                        name,
                        path,
                        revision,
                        KINDS.get(mime, ""),
                        mime == DOC,
                    )
            token = result.get("nextPageToken")
            if not token:
                break

    def read(self, file):
        if file.native:
            return self.get(f"/{file.id}/export", mimeType=WORD).content
        return self.get("/" + file.id, alt="media", supportsAllDrives="true").content


class Local:
    """Offline fixture adapter. IDs follow inodes across renames on one volume."""

    source = "local"

    def __init__(self, root):
        self.root = Path(root).resolve(strict=True)
        if not self.root.is_dir() or self.root.name.casefold() in BLOCKED:
            raise ValueError("Invalid root")

    def files(self):
        def fail(exc):
            raise exc

        for folder, dirs, names in os.walk(self.root, onerror=fail):
            dirs[:] = sorted(
                d
                for d in dirs
                if d.strip().casefold() not in BLOCKED and not d.startswith(".")
            )
            for name in sorted(names):
                path = Path(folder) / name
                if name.startswith(".") or path.is_symlink():
                    continue
                stat = path.stat()
                kind = path.suffix.lower()[1:]
                yield File(
                    f"{stat.st_dev}-{stat.st_ino}",
                    name,
                    str(path.relative_to(self.root)),
                    hashlib.sha256(path.read_bytes()).hexdigest(),
                    kind if kind in KINDS.values() else "",
                )

    def read(self, file):
        return (self.root / file.path).read_bytes()


def configured():
    root = os.getenv("LOCAL_DIR")
    return Local(root) if root else Drive.connect()
