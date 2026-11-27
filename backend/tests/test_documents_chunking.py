import pytest
import tiktoken

from app.modules.documents.chunking import (
    ChunkingError,
    TextChunk,
    chunk_extracted_pdf,
)
from app.modules.documents.extraction import (
    ExtractedPage,
    PDFExtractionResult,
)


def create_extraction(*page_texts: str) -> PDFExtractionResult:
    """Create an extraction result for chunking tests."""

    pages = tuple(
        ExtractedPage(page_number=index, text=text)
        for index, text in enumerate(page_texts, start=1)
    )

    return PDFExtractionResult(
        page_count=len(pages),
        pages=pages,
    )


def test_chunking_returns_structured_chunks() -> None:
    extraction = create_extraction("AURA AI builds intelligent systems.")

    chunks = chunk_extracted_pdf(
        extraction,
        chunk_size=100,
        chunk_overlap=10,
    )

    assert len(chunks) == 1
    assert isinstance(chunks[0], TextChunk)
    assert chunks[0].chunk_index == 0
    assert "AURA AI" in chunks[0].content
    assert chunks[0].token_count > 0
    assert chunks[0].page_start == 1
    assert chunks[0].page_end == 1


def test_chunking_splits_large_text() -> None:
    text = " ".join(["AURA"] * 200)
    extraction = create_extraction(text)

    chunks = chunk_extracted_pdf(
        extraction,
        chunk_size=50,
        chunk_overlap=10,
    )

    assert len(chunks) > 1
    assert all(chunk.token_count <= 50 for chunk in chunks)


def test_chunking_preserves_sequential_indexes() -> None:
    extraction = create_extraction(" ".join(["AURA"] * 200))

    chunks = chunk_extracted_pdf(
        extraction,
        chunk_size=40,
        chunk_overlap=5,
    )

    assert [chunk.chunk_index for chunk in chunks] == list(
        range(len(chunks))
    )


def test_chunking_preserves_page_ranges() -> None:
    extraction = create_extraction(
        "alpha beta gamma delta",
        "epsilon zeta eta theta",
    )

    encoding = tiktoken.get_encoding("o200k_base")
    first_page_tokens = len(encoding.encode("alpha beta gamma delta"))

    chunks = chunk_extracted_pdf(
        extraction,
        chunk_size=first_page_tokens + 2,
        chunk_overlap=0,
    )

    assert chunks[0].page_start == 1
    assert chunks[0].page_end == 2


def test_chunking_skips_empty_pages() -> None:
    extraction = create_extraction(
        "First page content.",
        "",
        "Third page content.",
    )

    chunks = chunk_extracted_pdf(
        extraction,
        chunk_size=100,
        chunk_overlap=10,
    )

    assert len(chunks) == 1
    assert chunks[0].page_start == 1
    assert chunks[0].page_end == 3


def test_chunking_returns_empty_tuple_for_empty_document() -> None:
    extraction = create_extraction("", "   ", "")

    chunks = chunk_extracted_pdf(extraction)

    assert chunks == ()
    assert isinstance(chunks, tuple)


def test_chunking_rejects_zero_chunk_size() -> None:
    extraction = create_extraction("AURA AI")

    with pytest.raises(ChunkingError, match="greater than zero"):
        chunk_extracted_pdf(extraction, chunk_size=0)


def test_chunking_rejects_negative_overlap() -> None:
    extraction = create_extraction("AURA AI")

    with pytest.raises(ChunkingError, match="cannot be negative"):
        chunk_extracted_pdf(
            extraction,
            chunk_size=100,
            chunk_overlap=-1,
        )


def test_chunking_rejects_overlap_equal_to_chunk_size() -> None:
    extraction = create_extraction("AURA AI")

    with pytest.raises(ChunkingError, match="smaller than"):
        chunk_extracted_pdf(
            extraction,
            chunk_size=100,
            chunk_overlap=100,
        )


def test_chunking_rejects_unknown_encoding() -> None:
    extraction = create_extraction("AURA AI")

    with pytest.raises(ChunkingError, match="Unsupported tokenizer"):
        chunk_extracted_pdf(
            extraction,
            encoding_name="invalid_encoding",
        )


def test_chunking_rejects_inconsistent_page_count() -> None:
    extraction = PDFExtractionResult(
        page_count=2,
        pages=(ExtractedPage(page_number=1, text="AURA AI"),),
    )

    with pytest.raises(ChunkingError, match="does not match"):
        chunk_extracted_pdf(extraction)


def test_chunking_rejects_invalid_page_number() -> None:
    extraction = PDFExtractionResult(
        page_count=1,
        pages=(ExtractedPage(page_number=2, text="AURA AI"),),
    )

    with pytest.raises(ChunkingError, match="Invalid PDF page number"):
        chunk_extracted_pdf(extraction)


def test_chunking_rejects_duplicate_page_numbers() -> None:
    extraction = PDFExtractionResult(
        page_count=2,
        pages=(
            ExtractedPage(page_number=1, text="First page"),
            ExtractedPage(page_number=1, text="Second page"),
        ),
    )

    with pytest.raises(ChunkingError, match="strictly increasing"):
        chunk_extracted_pdf(extraction)


def test_chunking_uses_configurable_encoding() -> None:
    extraction = create_extraction("AURA AI document processing.")

    chunks = chunk_extracted_pdf(
        extraction,
        chunk_size=100,
        chunk_overlap=10,
        encoding_name="cl100k_base",
    )

    assert len(chunks) == 1
    assert chunks[0].token_count == len(
        tiktoken.get_encoding("cl100k_base").encode(chunks[0].content)
    )

def test_chunking_preserves_separator_between_pages() -> None:
    extraction = create_extraction(
        "AURA AI",
        "document processing",
    )

    chunks = chunk_extracted_pdf(
        extraction,
        chunk_size=100,
        chunk_overlap=10,
    )

    assert len(chunks) == 1
    assert "AURA AI\n\ndocument processing" in chunks[0].content
    assert chunks[0].page_start == 1
    assert chunks[0].page_end == 2
