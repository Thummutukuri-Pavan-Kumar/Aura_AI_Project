import hashlib
from io import BytesIO
from pathlib import Path
from uuid import uuid4

import pytest
from fastapi import UploadFile

from app.modules.documents.storage import (
    DocumentStorageError,
    DocumentTooLargeError,
    InvalidPDFError,
    _resolve_storage_path,
    delete_stored_document,
    finalize_quarantined_document,
    get_stored_document_path,
    quarantine_stored_document,
    restore_quarantined_document,
    store_document,
)


@pytest.fixture
def anyio_backend() -> str:
    return "asyncio"


def create_upload(content: bytes) -> UploadFile:
    return UploadFile(file=BytesIO(content), filename="sample.pdf")


def create_storage_key() -> str:
    return f"{uuid4().hex}.pdf"


@pytest.mark.anyio
async def test_store_document_successfully(tmp_path: Path) -> None:
    content = b"%PDF-1.4\nAURA AI document content"
    upload = create_upload(content)

    result = await store_document(
        upload, storage_dir=tmp_path, max_size_bytes=1024
    )

    stored_path = tmp_path / result.storage_key

    assert stored_path.exists()
    assert stored_path.read_bytes() == content
    assert result.file_size_bytes == len(content)
    assert result.sha256 == hashlib.sha256(content).hexdigest()
    assert len(result.storage_key) == 36


@pytest.mark.anyio
async def test_store_document_creates_storage_directory(
    tmp_path: Path,
) -> None:
    storage_dir = tmp_path / "private" / "documents"
    upload = create_upload(b"%PDF-1.4\nDocument content")

    result = await store_document(
        upload, storage_dir=storage_dir, max_size_bytes=1024
    )

    assert storage_dir.exists()
    assert (storage_dir / result.storage_key).is_file()


@pytest.mark.anyio
async def test_store_document_rejects_invalid_pdf_signature(
    tmp_path: Path,
) -> None:
    upload = create_upload(b"This is not a PDF document.")

    with pytest.raises(InvalidPDFError):
        await store_document(
            upload, storage_dir=tmp_path, max_size_bytes=1024
        )

    assert list(tmp_path.iterdir()) == []


@pytest.mark.anyio
async def test_store_document_rejects_empty_file(
    tmp_path: Path,
) -> None:
    upload = create_upload(b"")

    with pytest.raises(InvalidPDFError):
        await store_document(
            upload, storage_dir=tmp_path, max_size_bytes=1024
        )

    assert list(tmp_path.iterdir()) == []


@pytest.mark.anyio
async def test_store_document_rejects_oversized_file(
    tmp_path: Path,
) -> None:
    content = b"%PDF-1.4\n" + (b"A" * 100)
    upload = create_upload(content)

    with pytest.raises(DocumentTooLargeError):
        await store_document(
            upload, storage_dir=tmp_path, max_size_bytes=20
        )

    assert list(tmp_path.iterdir()) == []


@pytest.mark.anyio
async def test_store_document_rejects_non_positive_max_size(
    tmp_path: Path,
) -> None:
    upload = create_upload(b"%PDF-1.4\nDocument content")

    with pytest.raises(ValueError):
        await store_document(
            upload, storage_dir=tmp_path, max_size_bytes=0
        )


def test_resolve_storage_path_accepts_valid_key(tmp_path: Path) -> None:
    storage_key = create_storage_key()

    result = _resolve_storage_path(tmp_path, storage_key)

    assert result == tmp_path.resolve() / storage_key


@pytest.mark.parametrize(
    "storage_key",
    [
        "../outside.pdf",
        "../../outside.pdf",
        "invalid.txt",
        "z" * 32 + ".pdf",
        "",
    ],
)
def test_resolve_storage_path_rejects_invalid_keys(
    tmp_path: Path,
    storage_key: str,
) -> None:
    with pytest.raises(DocumentStorageError):
        _resolve_storage_path(tmp_path, storage_key)


def test_quarantine_and_restore_document(tmp_path: Path) -> None:
    storage_key = create_storage_key()
    document_path = tmp_path / storage_key
    content = b"%PDF-1.4\nAURA AI document"
    document_path.write_bytes(content)

    quarantine_key = quarantine_stored_document(
        storage_key, storage_dir=tmp_path
    )

    assert quarantine_key is not None
    assert not document_path.exists()
    assert (tmp_path / quarantine_key).exists()

    restore_quarantined_document(
        storage_key, quarantine_key, storage_dir=tmp_path
    )

    assert document_path.exists()
    assert document_path.read_bytes() == content
    assert not (tmp_path / quarantine_key).exists()


def test_quarantine_returns_none_for_missing_document(
    tmp_path: Path,
) -> None:
    result = quarantine_stored_document(
        create_storage_key(), storage_dir=tmp_path
    )

    assert result is None


def test_finalize_quarantined_document(tmp_path: Path) -> None:
    storage_key = create_storage_key()
    document_path = tmp_path / storage_key
    document_path.write_bytes(b"%PDF-1.4\nDocument")

    quarantine_key = quarantine_stored_document(
        storage_key, storage_dir=tmp_path
    )

    assert quarantine_key is not None

    quarantine_path = tmp_path / quarantine_key
    assert quarantine_path.exists()

    finalize_quarantined_document(
        quarantine_key, storage_dir=tmp_path
    )

    assert not quarantine_path.exists()
    assert not document_path.exists()


def test_delete_stored_document(tmp_path: Path) -> None:
    storage_key = create_storage_key()
    document_path = tmp_path / storage_key
    document_path.write_bytes(b"%PDF-1.4\nDocument")

    delete_stored_document(storage_key, storage_dir=tmp_path)

    assert not document_path.exists()


def test_delete_stored_document_is_idempotent(
    tmp_path: Path,
) -> None:
    storage_key = create_storage_key()

    delete_stored_document(storage_key, storage_dir=tmp_path)

    assert not (tmp_path / storage_key).exists()
def test_get_stored_document_path_returns_safe_path(
    tmp_path: Path,
) -> None:
    storage_key = create_storage_key()

    result = get_stored_document_path(
        storage_key,
        storage_dir=tmp_path,
    )

    assert result == tmp_path.resolve() / storage_key


def test_get_stored_document_path_rejects_invalid_key(
    tmp_path: Path,
) -> None:
    with pytest.raises(DocumentStorageError):
        get_stored_document_path(
            "../outside.pdf",
            storage_dir=tmp_path,
        )