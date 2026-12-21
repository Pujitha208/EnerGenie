"""PDF text extraction for electricity bills."""

from io import BytesIO
from pathlib import Path
from typing import Union

from pypdf import PdfReader


class BillPDFError(ValueError):
    """Raised when a PDF bill cannot be read or contains no extractable text."""


def is_ocr_available() -> bool:
    """Return True if optional OCR packages AND external tesseract binary are available."""
    import shutil

    try:
        import pdf2image  # noqa: F401
        import pytesseract  # noqa: F401
    except ImportError:
        return False
    return shutil.which("tesseract") is not None


def extract_text_from_pdf(source: Union[Path, str, bytes]) -> str:
    """Extract plain text from a PDF file path or raw PDF bytes."""
    try:
        if isinstance(source, (str, Path)):
            path = Path(source)
            if not path.exists():
                raise BillPDFError(f"PDF file not found: {path}")
            reader = PdfReader(str(path))
        elif isinstance(source, (bytes, bytearray)):
            if not source:
                raise BillPDFError("Uploaded PDF is empty.")
            reader = PdfReader(BytesIO(source))
        else:
            raise BillPDFError("Unsupported PDF source type.")
    except BillPDFError:
        raise
    except Exception as exc:
        raise BillPDFError(f"Failed to parse PDF file: {exc}") from exc

    pages_text: list[str] = []
    for page in reader.pages:
        text = page.extract_text() or ""
        if text.strip():
            pages_text.append(text.strip())

    combined = "\n".join(pages_text).strip()
    if not combined:
        raise BillPDFError("No extractable text found in PDF. Scanned image PDFs are not supported without OCR.")
    return combined
