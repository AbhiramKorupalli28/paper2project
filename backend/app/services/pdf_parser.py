"""PDF text extraction service for uploading research ideas in PDF format."""
from __future__ import annotations

import io
import re
from typing import Any

from pypdf import PdfReader

MAX_PDF_BYTES = 10 * 1024 * 1024  # 10 MB
MAX_IDEA_CHARS = 6000  # Matches IdeaInputRequest.idea_text max_length


def _clean_extracted_text(text: str) -> str:
    text = text.replace("\x00", " ").replace("\r\n", "\n").replace("\r", "\n")
    # Rejoin hyphenated line breaks common in academic PDFs
    text = re.sub(r"(\w)-\n(\w)", r"\1\2", text)
    # Collapse excessive blank lines and horizontal whitespace
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def _infer_title(reader: PdfReader, cleaned_text: str, filename: str) -> str:
    meta_title = ""
    try:
        if reader.metadata and reader.metadata.title:
            meta_title = str(reader.metadata.title).strip()
    except Exception:
        meta_title = ""

    generic_names = {"untitled", "document", "microsoft word", "pdf"}
    if meta_title and len(meta_title) >= 5 and meta_title.lower() not in generic_names:
        return meta_title[:300]

    for line in cleaned_text.splitlines():
        candidate = line.strip(" -–—•*")
        if 8 <= len(candidate) <= 200 and not candidate.lower().startswith(("abstract", "introduction", "page ")):
            return candidate[:300]

    stem = re.sub(r"\.pdf$", "", filename or "", flags=re.IGNORECASE)
    stem = re.sub(r"[_-]+", " ", stem).strip()
    return stem[:300] if stem else ""


def extract_idea_from_pdf(file_bytes: bytes, filename: str = "idea.pdf") -> dict[str, Any]:
    """Extract clean research idea text and metadata from uploaded PDF bytes."""
    if not file_bytes:
        raise ValueError("Uploaded PDF file is empty.")
    if len(file_bytes) > MAX_PDF_BYTES:
        raise ValueError("PDF file exceeds the 10 MB size limit.")
    if not file_bytes.lstrip().startswith(b"%PDF"):
        raise ValueError("File does not appear to be a valid PDF document.")

    try:
        reader = PdfReader(io.BytesIO(file_bytes))
    except Exception as exc:
        raise ValueError(f"Could not parse PDF file: {exc}") from exc

    if reader.is_encrypted:
        raise ValueError("Encrypted/password-protected PDFs are not supported. Please unlock and re-upload.")

    page_count = len(reader.pages)
    if page_count == 0:
        raise ValueError("Uploaded PDF contains no pages.")

    pages_text: list[str] = []
    for page in reader.pages:
        try:
            t = page.extract_text() or ""
            if t.strip():
                pages_text.append(t)
        except Exception:
            continue

    raw_text = "\n\n".join(pages_text)
    cleaned = _clean_extracted_text(raw_text)
    if len(cleaned) < 15:
        raise ValueError(
            "No readable text could be extracted from this PDF. It may be a scanned/image-only PDF."
        )

    warnings: list[str] = []
    truncated = False
    idea_text = cleaned
    if len(cleaned) > MAX_IDEA_CHARS:
        idea_text = cleaned[:MAX_IDEA_CHARS].rsplit(" ", 1)[0].strip()
        truncated = True
        warnings.append(
            f"PDF contained {len(cleaned):,} characters; trimmed to the first {len(idea_text):,} characters to fit the pipeline input limit."
        )

    if page_count > 10:
        warnings.append(
            f"Uploaded PDF has {page_count} pages. Please review the extracted summary below and edit if needed before analyzing."
        )

    title = _infer_title(reader, cleaned, filename)
    word_count = len(idea_text.split())

    return {
        "filename": filename,
        "title": title,
        "idea_text": idea_text,
        "page_count": page_count,
        "word_count": word_count,
        "truncated": truncated,
        "warnings": warnings,
    }
