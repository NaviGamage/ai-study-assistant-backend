import fitz  # PyMuPDF
import logging
from config.settings import get_settings

logger = logging.getLogger(__name__)
settings = get_settings()


def extract_text_from_pdf(pdf_bytes: bytes) -> tuple[str, int]:
    """
    Extract text content from PDF bytes.
    Returns: (extracted_text, page_count)
    """
    try:
        doc = fitz.open(stream=pdf_bytes, filetype="pdf")
        page_count = len(doc)
        full_text = []

        for page_num, page in enumerate(doc):
            text = page.get_text("text")
            if text.strip():
                full_text.append(f"\n--- Page {page_num + 1} ---\n{text}")

        doc.close()
        combined = "\n".join(full_text)

        # Trim if text exceeds max length for Gemini token limit
        if len(combined) > settings.max_text_length:
            logger.warning(f"Text truncated from {len(combined)} to {settings.max_text_length} chars")
            combined = combined[:settings.max_text_length] + "\n\n[... Document truncated ...]"

        logger.info(f"✅ Extracted {len(combined)} chars from {page_count} pages")
        return combined, page_count

    except Exception as e:
        logger.error(f"PDF extraction failed: {e}")
        raise ValueError(f"Failed to read PDF: {str(e)}")


def validate_pdf_size(pdf_bytes: bytes) -> bool:
    """Validate that PDF file size is within the allowed limit."""
    size_mb = len(pdf_bytes) / (1024 * 1024)
    max_mb = settings.max_pdf_size_mb
    if size_mb > max_mb:
        raise ValueError(f"PDF file size ({size_mb:.1f}MB) exceeds limit ({max_mb}MB)")
    return True


def chunk_text(text: str, chunk_size: int = 8000) -> list[str]:
    """
    Split long text into chunks for Gemini API character limit management.
    Tries to split on page boundaries where possible.
    """
    if len(text) <= chunk_size:
        return [text]

    chunks = []
    pages = text.split("--- Page ")
    current_chunk = ""

    for page in pages:
        if len(current_chunk) + len(page) < chunk_size:
            current_chunk += page
        else:
            if current_chunk:
                chunks.append(current_chunk)
            current_chunk = page

    if current_chunk:
        chunks.append(current_chunk)

    return chunks