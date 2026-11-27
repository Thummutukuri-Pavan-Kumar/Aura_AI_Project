
import logging
from dataclasses import dataclass
from pathlib import Path

from pypdf import PdfReader
from pypdf.errors import EmptyFileError, PdfReadError

logger = logging.getLogger(__name__)


class DocumentExtractionError(Exception):
    """Base exception for PDF extraction failures."""


class InvalidPDFError(DocumentExtractionError):
    """Raised when a PDF is invalid or cannot be parsed."""


class EmptyPDFError(DocumentExtractionError):
    """Raised when a PDF contains no pages or no file data."""


class EncryptedPDFError(DocumentExtractionError):
    """Raised when a PDF is encrypted and requires a password."""


@dataclass(frozen=True, slots=True)
class ExtractedPage:
    """Text extracted from one PDF page."""

    page_number: int
    text: str

    @property
    def has_text(self) -> bool:
        """Return whether the page contains meaningful text."""

        return bool(self.text.strip())


@dataclass(frozen=True, slots=True)
class PDFExtractionResult:
    """Structured result of extracting text from a PDF."""

    page_count: int
    pages: tuple[ExtractedPage, ...]

    @property
    def total_characters(self) -> int:
        """Return the total number of extracted characters."""

        return sum(len(page.text) for page in self.pages)

    @property
    def has_extractable_text(self) -> bool:
        """Return whether at least one page contains meaningful text."""

        return any(page.has_text for page in self.pages)

    @property
    def empty_page_numbers(self) -> tuple[int, ...]:
        """Return page numbers without extractable text."""

        return tuple(
            page.page_number for page in self.pages if not page.has_text
        )


def _normalize_page_text(text: str | None) -> str:
    """Normalize extracted text without removing internal line breaks."""

    if not text:
        return ""

    normalized = text.replace("\x00", "")
    normalized = normalized.replace("\r\n", "\n").replace("\r", "\n")

    return normalized.strip()


def extract_pdf_text(pdf_path: Path) -> PDFExtractionResult:
    """
    Extract text from a PDF file while preserving page boundaries.

    Args:
        pdf_path: Path to the PDF file stored in private document storage.

    Returns:
        PDFExtractionResult containing page-level extracted text.

    Raises:
        EmptyPDFError: If the file is empty or has no pages.
        EncryptedPDFError: If the PDF requires a password.
        InvalidPDFError: If the PDF cannot be parsed.
        DocumentExtractionError: If page text extraction fails.
        FileNotFoundError: If the file does not exist.
    """

    pdf_path = Path(pdf_path)

    if not pdf_path.exists():
        raise FileNotFoundError("The PDF file does not exist.")

    if not pdf_path.is_file():
        raise InvalidPDFError("The supplied path is not a regular file.")

    try:
        if pdf_path.stat().st_size == 0:
            raise EmptyPDFError("The PDF file is empty.")

        reader = PdfReader(str(pdf_path), strict=False)

        if reader.is_encrypted:
            raise EncryptedPDFError(
                "Password-protected PDFs are not supported."
            )

        page_count = len(reader.pages)

        if page_count == 0:
            raise EmptyPDFError("The PDF contains no pages.")

        extracted_pages: list[ExtractedPage] = []

        for index, page in enumerate(reader.pages, start=1):
            try:
                extracted_text = page.extract_text()
            except Exception as exc:
                logger.error(
                    "PDF text extraction failed on page %s (%s).",
                    index,
                    type(exc).__name__,
                )
                raise DocumentExtractionError(
                    f"Failed to extract text from PDF page {index}."
                ) from exc

            extracted_pages.append(
                ExtractedPage(
                    page_number=index,
                    text=_normalize_page_text(extracted_text),
                )
            )

        result = PDFExtractionResult(
            page_count=page_count,
            pages=tuple(extracted_pages),
        )

        logger.info(
            "PDF extraction completed: pages=%s, characters=%s, "
            "extractable_text=%s.",
            result.page_count,
            result.total_characters,
            result.has_extractable_text,
        )

        return result

    except (EmptyPDFError, EncryptedPDFError):
        raise

    except (EmptyFileError, PdfReadError, OSError, ValueError) as exc:
        logger.warning(
            "Unable to parse PDF (%s).",
            type(exc).__name__,
        )
        raise InvalidPDFError(
            "The uploaded file could not be parsed as a valid PDF."
        ) from exc
