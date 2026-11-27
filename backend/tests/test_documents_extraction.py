
from pathlib import Path

import pytest
from pypdf import PdfWriter

from app.modules.documents.extraction import (
    DocumentExtractionError,
    EmptyPDFError,
    EncryptedPDFError,
    ExtractedPage,
    InvalidPDFError,
    PDFExtractionResult,
    extract_pdf_text,
)


def create_text_pdf(path: Path, text: str) -> None:
    """Create a minimal one-page PDF containing extractable text."""

    stream = f"BT /F1 12 Tf 72 720 Td ({text}) Tj ET".encode("ascii")

    objects = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        (
            b"<< /Type /Page /Parent 2 0 R "
            b"/MediaBox [0 0 612 792] "
            b"/Resources << /Font << /F1 4 0 R >> >> "
            b"/Contents 5 0 R >>"
        ),
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
        (
            b"<< /Length "
            + str(len(stream)).encode("ascii")
            + b" >>\nstream\n"
            + stream
            + b"\nendstream"
        ),
    ]

    pdf = bytearray(b"%PDF-1.4\n")
    offsets = [0]

    for index, obj in enumerate(objects, start=1):
        offsets.append(len(pdf))
        pdf.extend(f"{index} 0 obj\n".encode("ascii"))
        pdf.extend(obj)
        pdf.extend(b"\nendobj\n")

    xref_offset = len(pdf)

    pdf.extend(f"xref\n0 {len(objects) + 1}\n".encode("ascii"))
    pdf.extend(b"0000000000 65535 f \n")

    for offset in offsets[1:]:
        pdf.extend(f"{offset:010d} 00000 n \n".encode("ascii"))

    pdf.extend(
        (
            f"trailer\n<< /Size {len(objects) + 1} /Root 1 0 R >>\n"
            f"startxref\n{xref_offset}\n%%EOF\n"
        ).encode("ascii")
    )

    path.write_bytes(pdf)


def create_blank_pdf(path: Path, page_count: int = 1) -> None:
    """Create a valid PDF containing blank pages."""

    writer = PdfWriter()

    for _ in range(page_count):
        writer.add_blank_page(width=612, height=792)

    with path.open("wb") as file:
        writer.write(file)


def test_extract_pdf_text_successfully(tmp_path: Path) -> None:
    pdf_path = tmp_path / "sample.pdf"
    create_text_pdf(pdf_path, "Hello AURA AI")

    result = extract_pdf_text(pdf_path)

    assert isinstance(result, PDFExtractionResult)
    assert result.page_count == 1
    assert result.pages[0].page_number == 1
    assert "Hello AURA AI" in result.pages[0].text
    assert result.has_extractable_text
    assert result.total_characters > 0


def test_extract_pdf_preserves_page_numbers(tmp_path: Path) -> None:
    pdf_path = tmp_path / "blank.pdf"
    create_blank_pdf(pdf_path, page_count=3)

    result = extract_pdf_text(pdf_path)

    assert result.page_count == 3
    assert [page.page_number for page in result.pages] == [1, 2, 3]


def test_extract_pdf_detects_blank_pages(tmp_path: Path) -> None:
    pdf_path = tmp_path / "blank.pdf"
    create_blank_pdf(pdf_path, page_count=2)

    result = extract_pdf_text(pdf_path)

    assert not result.has_extractable_text
    assert result.empty_page_numbers == (1, 2)
    assert result.total_characters == 0


def test_extract_pdf_raises_for_missing_file(tmp_path: Path) -> None:
    with pytest.raises(FileNotFoundError):
        extract_pdf_text(tmp_path / "missing.pdf")


def test_extract_pdf_rejects_directory(tmp_path: Path) -> None:
    with pytest.raises(InvalidPDFError):
        extract_pdf_text(tmp_path)


def test_extract_pdf_rejects_empty_file(tmp_path: Path) -> None:
    pdf_path = tmp_path / "empty.pdf"
    pdf_path.write_bytes(b"")

    with pytest.raises(EmptyPDFError):
        extract_pdf_text(pdf_path)


def test_extract_pdf_rejects_invalid_file(tmp_path: Path) -> None:
    pdf_path = tmp_path / "invalid.pdf"
    pdf_path.write_bytes(b"This is not a valid PDF document.")

    with pytest.raises(InvalidPDFError):
        extract_pdf_text(pdf_path)


def test_extract_pdf_rejects_encrypted_pdf(tmp_path: Path) -> None:
    pdf_path = tmp_path / "encrypted.pdf"

    writer = PdfWriter()
    writer.add_blank_page(width=612, height=792)
    writer.encrypt(user_password="test-password")

    with pdf_path.open("wb") as file:
        writer.write(file)

    with pytest.raises(EncryptedPDFError):
        extract_pdf_text(pdf_path)


def test_extracted_page_has_text_property() -> None:
    page_with_text = ExtractedPage(page_number=1, text="AURA AI")
    empty_page = ExtractedPage(page_number=2, text="   ")

    assert page_with_text.has_text
    assert not empty_page.has_text


def test_extraction_result_calculates_empty_pages() -> None:
    result = PDFExtractionResult(
        page_count=3,
        pages=(
            ExtractedPage(page_number=1, text="First page"),
            ExtractedPage(page_number=2, text=""),
            ExtractedPage(page_number=3, text="Third page"),
        ),
    )

    assert result.has_extractable_text
    assert result.empty_page_numbers == (2,)
    assert result.total_characters == len("First pageThird page")


def test_extraction_result_detects_no_text() -> None:
    result = PDFExtractionResult(
        page_count=2,
        pages=(
            ExtractedPage(page_number=1, text=""),
            ExtractedPage(page_number=2, text="   "),
        ),
    )

    assert not result.has_extractable_text
    assert result.empty_page_numbers == (1, 2)


def test_document_extraction_error_is_base_exception() -> None:
    assert issubclass(EmptyPDFError, DocumentExtractionError)
    assert issubclass(EncryptedPDFError, DocumentExtractionError)
    assert issubclass(InvalidPDFError, DocumentExtractionError)
