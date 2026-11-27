
import logging
from dataclasses import dataclass

import tiktoken

from app.modules.documents.extraction import PDFExtractionResult

logger = logging.getLogger(__name__)

DEFAULT_CHUNK_SIZE = 800
DEFAULT_CHUNK_OVERLAP = 120
DEFAULT_TOKENIZER_ENCODING = "o200k_base"
PAGE_SEPARATOR = "\n\n"


class ChunkingError(Exception):
    """Raised when document text cannot be chunked."""


@dataclass(frozen=True, slots=True)
class TextChunk:
    """A token-aware text chunk with its original PDF page range."""

    chunk_index: int
    content: str
    token_count: int
    page_start: int
    page_end: int


@dataclass(frozen=True, slots=True)
class _PageTokenRange:
    """Token positions belonging to one original PDF page."""

    start: int
    end: int
    page_number: int


def chunk_extracted_pdf(
    extraction: PDFExtractionResult,
    *,
    chunk_size: int = DEFAULT_CHUNK_SIZE,
    chunk_overlap: int = DEFAULT_CHUNK_OVERLAP,
    encoding_name: str = DEFAULT_TOKENIZER_ENCODING,
) -> tuple[TextChunk, ...]:
    """
    Split extracted PDF text into overlapping, token-aware chunks.

    Text from adjacent non-empty pages can belong to the same chunk.
    Page boundaries are separated using newlines, and original page
    ranges are retained through page_start and page_end.

    Args:
        extraction: Result returned by the PDF extraction module.
        chunk_size: Maximum number of tokenizer tokens per chunk.
        chunk_overlap: Number of tokens shared between adjacent chunks.
        encoding_name: Name of the tiktoken encoding to use.

    Returns:
        An immutable tuple of TextChunk objects.

    Raises:
        ChunkingError: If configuration, input data or tokenizer is invalid.
    """

    if chunk_size <= 0:
        raise ChunkingError("Chunk size must be greater than zero.")

    if chunk_overlap < 0:
        raise ChunkingError("Chunk overlap cannot be negative.")

    if chunk_overlap >= chunk_size:
        raise ChunkingError(
            "Chunk overlap must be smaller than the chunk size."
        )

    if extraction.page_count < 0:
        raise ChunkingError("PDF page count cannot be negative.")

    if len(extraction.pages) != extraction.page_count:
        raise ChunkingError(
            "Extracted page data does not match the PDF page count."
        )

    try:
        encoding = tiktoken.get_encoding(encoding_name)
    except ValueError as exc:
        raise ChunkingError(
            f"Unsupported tokenizer encoding: {encoding_name}."
        ) from exc

    non_empty_pages: list[tuple[int, list[int]]] = []
    previous_page_number = 0

    for page in extraction.pages:
        if not 1 <= page.page_number <= extraction.page_count:
            raise ChunkingError(
                f"Invalid PDF page number: {page.page_number}."
            )

        if page.page_number <= previous_page_number:
            raise ChunkingError(
                "PDF pages must be in strictly increasing order."
            )

        previous_page_number = page.page_number

        if not page.text.strip():
            continue

        page_tokens = encoding.encode(page.text)

        if page_tokens:
            non_empty_pages.append((page.page_number, page_tokens))

    if not non_empty_pages:
        logger.info(
            "No extractable text available for chunking: pages=%s.",
            extraction.page_count,
        )
        return ()

    all_tokens: list[int] = []
    page_ranges: list[_PageTokenRange] = []
    separator_tokens = encoding.encode(PAGE_SEPARATOR)

    for index, (page_number, page_tokens) in enumerate(non_empty_pages):
        start = len(all_tokens)
        all_tokens.extend(page_tokens)

        # Assign the page separator to the preceding page's token range.
        if index < len(non_empty_pages) - 1:
            all_tokens.extend(separator_tokens)

        page_ranges.append(
            _PageTokenRange(
                start=start,
                end=len(all_tokens),
                page_number=page_number,
            )
        )

    chunks: list[TextChunk] = []
    step_size = chunk_size - chunk_overlap

    for start in range(0, len(all_tokens), step_size):
        end = min(start + chunk_size, len(all_tokens))
        chunk_tokens = all_tokens[start:end]

        content = encoding.decode(chunk_tokens)

        if not content.strip():
            continue

        overlapping_pages = [
            page_range.page_number
            for page_range in page_ranges
            if page_range.start < end and page_range.end > start
        ]

        if not overlapping_pages:
            raise ChunkingError(
                "Unable to determine the source pages for a text chunk."
            )

        chunks.append(
            TextChunk(
                chunk_index=len(chunks),
                content=content,
                token_count=len(chunk_tokens),
                page_start=overlapping_pages[0],
                page_end=overlapping_pages[-1],
            )
        )

        if end == len(all_tokens):
            break

    result = tuple(chunks)

    logger.info(
        "Document chunking completed: pages=%s, chunks=%s, "
        "tokens=%s, chunk_size=%s, overlap=%s.",
        extraction.page_count,
        len(result),
        len(all_tokens),
        chunk_size,
        chunk_overlap,
    )

    return result
