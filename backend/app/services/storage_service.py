"""File storage abstraction for resumes.

``LocalStorage`` writes under ``settings.local_storage_root`` (default
``<repo>/storage/resumes``). Azure Blob / AWS S3 backends are planned and should
implement the same ``StorageBackend`` protocol, then be returned by ``get_storage``.
"""

from pathlib import Path
from typing import Protocol

from app.core.config import settings


class StorageError(RuntimeError):
    """Raised when a file cannot be stored, read or removed."""


class StorageBackend(Protocol):
    name: str

    def save(self, key: str, data: bytes) -> None: ...

    def read(self, key: str) -> bytes: ...

    def delete(self, key: str) -> None: ...

    def exists(self, key: str) -> bool: ...


class LocalStorage:
    """Stores files on the local filesystem (development default)."""

    name = "local"

    def __init__(self, root: str | Path) -> None:
        self.root = Path(root).resolve()

    def _resolve(self, key: str) -> Path:
        path = (self.root / key).resolve()
        if path != self.root and self.root not in path.parents:
            raise StorageError("Invalid storage key.")
        return path

    def save(self, key: str, data: bytes) -> None:
        path = self._resolve(key)
        try:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(data)
        except OSError as exc:
            raise StorageError("Could not write file to storage.") from exc

    def read(self, key: str) -> bytes:
        try:
            return self._resolve(key).read_bytes()
        except OSError as exc:
            raise StorageError("Could not read file from storage.") from exc

    def delete(self, key: str) -> None:
        try:
            self._resolve(key).unlink(missing_ok=True)
        except OSError as exc:
            raise StorageError("Could not delete file from storage.") from exc

    def exists(self, key: str) -> bool:
        return self._resolve(key).is_file()


def get_storage() -> StorageBackend:
    """Return the configured storage backend (read per call so tests can override settings)."""
    if settings.storage_backend == "local":
        return LocalStorage(settings.local_storage_root)
    raise StorageError(f"Storage backend '{settings.storage_backend}' is not implemented yet.")
