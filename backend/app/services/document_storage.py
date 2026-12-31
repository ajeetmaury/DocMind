"""Private local PDF storage adapter."""

import hashlib
from pathlib import Path
from uuid import uuid4

from fastapi import UploadFile


class UploadTooLarge(ValueError):
    """Upload exceeded the configured byte limit."""


class LocalDocumentStorage:
    def __init__(self, root: Path, max_bytes: int):
        self.root = root.resolve()
        self.max_bytes = max_bytes

    async def save_upload(self, upload: UploadFile) -> tuple[str, int, str]:
        self.root.mkdir(mode=0o700, parents=True, exist_ok=True)
        key = f"{uuid4().hex}.pdf"
        target = (self.root / key).resolve()
        if target.parent != self.root:
            raise ValueError("Invalid storage key")
        size = 0
        digest = hashlib.sha256()
        try:
            with target.open("xb") as output:
                while data := await upload.read(1024 * 1024):
                    size += len(data)
                    if size > self.max_bytes:
                        raise UploadTooLarge
                    if size == len(data) and not data.startswith(b"%PDF-"):
                        raise ValueError("Invalid PDF signature")
                    digest.update(data)
                    output.write(data)
            if size == 0:
                raise ValueError("PDF file is empty")
            return key, size, digest.hexdigest()
        except Exception:
            target.unlink(missing_ok=True)
            raise

    def path_for(self, key: str) -> Path:
        path = (self.root / key).resolve()
        if path.parent != self.root or Path(key).name != key:
            raise ValueError("Invalid storage key")
        return path

    def delete(self, key: str) -> None:
        self.path_for(key).unlink(missing_ok=True)
