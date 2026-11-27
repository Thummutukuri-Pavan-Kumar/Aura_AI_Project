
import asyncio
import hashlib
import logging
import os
import tempfile
from dataclasses import dataclass
from pathlib import Path
from uuid import UUID, uuid4

from fastapi import UploadFile

logger = logging.getLogger(__name__)

CHUNK_SIZE = 1024 * 1024  # 1 MB


class DocumentStorageError(Exception):
    """Raised when document storage operations fail."""


class DocumentTooLargeError(Exception):
    """Raised when an uploaded document exceeds the permitted size."""


class InvalidPDFError(Exception):
    """Raised when an uploaded file does not have a valid PDF signature."""


@dataclass(frozen=True, slots=True)
class StoredDocument:
    """Metadata returned after successfully storing a document."""

    storage_key: str
    file_size_bytes: int
    sha256: str


def _resolve_storage_path(storage_dir: Path, storage_key: str) -> Path:
    """Resolve a generated storage key to a safe path inside storage."""

    if not storage_key.endswith(".pdf") or len(storage_key) != 36:
        raise DocumentStorageError("Invalid document storage key.")

    try:
        UUID(storage_key[:-4])
    except ValueError:
        raise DocumentStorageError("Invalid document storage key.") from None

    root = storage_dir.resolve()
    destination = (root / storage_key).resolve()

    if destination.parent != root:
        raise DocumentStorageError("Invalid document storage path.")

    return destination
def get_stored_document_path(
    storage_key: str,
    *,
    storage_dir: Path,
) -> Path:
    """Return a safely resolved path for a stored PDF."""

    return _resolve_storage_path(storage_dir, storage_key)

def _resolve_quarantine_path(
    storage_dir: Path,
    quarantine_key: str,
) -> Path:
    """Resolve a generated quarantine key safely."""

    if (
        not quarantine_key.startswith(".delete-")
        or not quarantine_key.endswith(".tmp")
        or len(quarantine_key) != 44
    ):
        raise DocumentStorageError("Invalid quarantine storage key.")

    identifier = quarantine_key[len(".delete-") : -len(".tmp")]

    try:
        UUID(hex=identifier)
    except ValueError:
        raise DocumentStorageError(
            "Invalid quarantine storage key."
        ) from None

    root = storage_dir.resolve()
    destination = (root / quarantine_key).resolve()

    if destination.parent != root:
        raise DocumentStorageError("Invalid quarantine storage path.")

    return destination


async def store_document(
    upload_file: UploadFile,
    *,
    storage_dir: Path,
    max_size_bytes: int,
) -> StoredDocument:
    """Validate and securely store an uploaded PDF."""

    if max_size_bytes <= 0:
        raise ValueError("Maximum document size must be positive.")

    temporary_path: Path | None = None

    try:
        storage_dir.mkdir(parents=True, exist_ok=True)
        root = storage_dir.resolve()

        file_descriptor, temporary_name = tempfile.mkstemp(
            prefix=".upload-",
            suffix=".tmp",
            dir=root,
        )
        temporary_path = Path(temporary_name)

        file_size = 0
        sha256 = hashlib.sha256()
        signature_checked = False

        with os.fdopen(file_descriptor, "wb") as output_file:
            while chunk := await upload_file.read(CHUNK_SIZE):
                file_size += len(chunk)

                if file_size > max_size_bytes:
                    raise DocumentTooLargeError(
                        "The uploaded document exceeds the permitted size."
                    )

                if not signature_checked:
                    if b"%PDF-" not in chunk[:1024]:
                        raise InvalidPDFError(
                            "The uploaded file does not have a valid PDF signature."
                        )
                    signature_checked = True

                sha256.update(chunk)

                await asyncio.to_thread(output_file.write, chunk)

            if file_size == 0 or not signature_checked:
                raise InvalidPDFError(
                    "The uploaded PDF is empty or invalid."
                )

            await asyncio.to_thread(output_file.flush)
            await asyncio.to_thread(os.fsync, output_file.fileno())

        storage_key = f"{uuid4().hex}.pdf"
        destination = _resolve_storage_path(storage_dir, storage_key)

        if destination.exists():
            raise DocumentStorageError(
                "Could not allocate a unique document storage key."
            )

        os.replace(temporary_path, destination)
        temporary_path = None

        logger.info(
            "Document stored successfully: key=%s size=%s",
            storage_key,
            file_size,
        )

        return StoredDocument(
            storage_key=storage_key,
            file_size_bytes=file_size,
            sha256=sha256.hexdigest(),
        )

    except (DocumentTooLargeError, InvalidPDFError):
        raise

    except OSError as exc:
        logger.exception("Document storage operation failed.")
        raise DocumentStorageError(
            "Unable to store the uploaded document."
        ) from exc

    finally:
        if temporary_path is not None:
            try:
                temporary_path.unlink(missing_ok=True)
            except OSError:
                logger.exception(
                    "Failed to remove temporary document upload."
                )

        await upload_file.close()


def quarantine_stored_document(
    storage_key: str,
    *,
    storage_dir: Path,
) -> str | None:
    """Atomically move a stored PDF to a temporary quarantine filename."""

    try:
        document_path = _resolve_storage_path(storage_dir, storage_key)

        if not document_path.exists():
            logger.warning(
                "Document file was already missing: key=%s",
                storage_key,
            )
            return None

        quarantine_key = f".delete-{uuid4().hex}.tmp"
        quarantine_path = _resolve_quarantine_path(
            storage_dir,
            quarantine_key,
        )

        os.replace(document_path, quarantine_path)

        logger.info(
            "Document moved to quarantine: key=%s",
            storage_key,
        )

        return quarantine_key

    except DocumentStorageError:
        raise

    except OSError as exc:
        logger.exception(
            "Failed to quarantine document: key=%s",
            storage_key,
        )
        raise DocumentStorageError(
            "Unable to prepare the document for deletion."
        ) from exc


def restore_quarantined_document(
    storage_key: str,
    quarantine_key: str,
    *,
    storage_dir: Path,
) -> None:
    """Restore a quarantined PDF to its original storage key."""

    try:
        document_path = _resolve_storage_path(storage_dir, storage_key)
        quarantine_path = _resolve_quarantine_path(
            storage_dir,
            quarantine_key,
        )

        if not quarantine_path.exists():
            raise DocumentStorageError(
                "The quarantined document could not be found."
            )

        if document_path.exists():
            raise DocumentStorageError(
                "The original document path is already occupied."
            )

        os.replace(quarantine_path, document_path)

        logger.info(
            "Quarantined document restored: key=%s",
            storage_key,
        )

    except DocumentStorageError:
        raise

    except OSError as exc:
        logger.exception(
            "Failed to restore quarantined document: key=%s",
            storage_key,
        )
        raise DocumentStorageError(
            "Unable to restore the document after deletion failed."
        ) from exc


def finalize_quarantined_document(
    quarantine_key: str,
    *,
    storage_dir: Path,
) -> None:
    """Permanently remove a quarantined document."""

    try:
        quarantine_path = _resolve_quarantine_path(
            storage_dir,
            quarantine_key,
        )
        quarantine_path.unlink(missing_ok=True)

        logger.info(
            "Quarantined document permanently removed: key=%s",
            quarantine_key,
        )

    except DocumentStorageError:
        raise

    except OSError as exc:
        logger.exception(
            "Failed to finalize document deletion: key=%s",
            quarantine_key,
        )
        raise DocumentStorageError(
            "Unable to permanently remove the quarantined document."
        ) from exc


def delete_stored_document(
    storage_key: str,
    *,
    storage_dir: Path,
) -> None:
    """Delete a stored document using its generated storage key."""

    try:
        document_path = _resolve_storage_path(storage_dir, storage_key)
        document_path.unlink(missing_ok=True)

    except DocumentStorageError:
        raise

    except OSError as exc:
        logger.exception(
            "Failed to delete stored document: key=%s",
            storage_key,
        )
        raise DocumentStorageError(
            "Unable to delete the stored document."
        ) from exc
