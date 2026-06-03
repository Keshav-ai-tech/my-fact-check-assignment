"""
extractor.py
PDF text extraction + LLM-based claim extraction.
Uses PyMuPDF as primary parser, pdfplumber as fallback.
"""

import io
import logging
from typing import Optional

from prompts import EXTRACTION_SYSTEM_PROMPT, build_extraction_prompt
from utils import safe_parse_json, truncate_text, validate_claim_list, generate_content_with_retry

logger = logging.getLogger(__name__)

MAX_PDF_CHARS = 15000  # ~5–8 pages of text
MAX_CLAIMS = 20        # Cap to manage API costs


def extract_text_from_pdf(pdf_bytes: bytes) -> tuple[str, str]:
    """
    Extract plain text from PDF bytes.
    Returns (text, method_used).
    Tries PyMuPDF first, falls back to pdfplumber.
    """
    # ── Try PyMuPDF ──────────────────────────────────────────────
    try:
        import fitz  # PyMuPDF
        doc = fitz.open(stream=pdf_bytes, filetype="pdf")
        pages_text = []
        for page in doc:
            pages_text.append(page.get_text("text"))
        doc.close()
        text = "\n\n".join(pages_text).strip()
        if len(text) > 100:
            return text, "PyMuPDF"
    except Exception as e:
        logger.info(f"PyMuPDF not available (using pdfplumber fallback): {e}")

    # ── Fallback: pdfplumber ──────────────────────────────────────
    try:
        import pdfplumber
        with pdfplumber.open(io.BytesIO(pdf_bytes)) as pdf:
            pages_text = []
            for page in pdf.pages:
                t = page.extract_text()
                if t:
                    pages_text.append(t)
        text = "\n\n".join(pages_text).strip()
        if len(text) > 100:
            return text, "pdfplumber"
    except Exception as e:
        logger.warning(f"pdfplumber failed: {e}")

    return "", "none"


def is_scanned_pdf(text: str, pdf_bytes: bytes) -> bool:
    """
    Heuristic: if extracted text is very short but PDF has pages,
    it's likely a scanned/image-only PDF.
    """
    if len(text) < 50:
        try:
            import pdfplumber
            with pdfplumber.open(io.BytesIO(pdf_bytes)) as pdf:
                num_pages = len(pdf.pages)
                return num_pages > 0
        except Exception:
            pass
    return False



def extract_claims_with_llm(
    document_text: str,
    api_key: str,
) -> list[dict]:
    """
    Send document text to Gemini and extract factual claims as structured JSON.
    Returns a list of claim dicts.
    """
    import google.generativeai as genai
    genai.configure(api_key=api_key)
    truncated_text = truncate_text(document_text, MAX_PDF_CHARS)
    prompt = build_extraction_prompt(truncated_text)

    try:
        model = genai.GenerativeModel(
            model_name="gemini-3.1-flash-lite",
            system_instruction=EXTRACTION_SYSTEM_PROMPT,
        )
        response = generate_content_with_retry(
            model,
            prompt,
            generation_config={"response_mime_type": "application/json"}
        )
        response_text = response.text
        parsed = safe_parse_json(response_text)

        if parsed is None:
            logger.error("LLM returned unparseable JSON for claim extraction")
            return []

        if not isinstance(parsed, list):
            logger.error(f"LLM returned non-list: {type(parsed)}")
            return []

        claims = validate_claim_list(parsed)

        # Cap at MAX_CLAIMS
        if len(claims) > MAX_CLAIMS:
            logger.info(f"Capping claims from {len(claims)} to {MAX_CLAIMS}")
            claims = claims[:MAX_CLAIMS]

        return claims

    except Exception as e:
        logger.error(f"Gemini API error during extraction: {e}")
        raise



def process_pdf(pdf_bytes: bytes, api_key: str) -> dict:
    """
    Full extraction pipeline:
    1. Extract text from PDF
    2. Check if it's a scanned PDF
    3. Extract claims via LLM

    Returns dict with keys: text, claims, method, error (if any)
    """
    result = {
        "text": "",
        "claims": [],
        "method": "none",
        "char_count": 0,
        "error": None,
        "is_scanned": False,
    }

    # Step 1: Extract text
    text, method = extract_text_from_pdf(pdf_bytes)
    result["text"] = text
    result["method"] = method
    result["char_count"] = len(text)

    # Step 2: Check for scanned PDF
    if not text or len(text.strip()) < 50:
        if is_scanned_pdf(text, pdf_bytes):
            result["is_scanned"] = True
            result["error"] = (
                "This PDF appears to be a scanned image. "
                "Text extraction is not supported for image-only PDFs. "
                "Please use a PDF with selectable text."
            )
        else:
            result["error"] = "Could not extract any text from this PDF."
        return result

    # Step 3: Extract claims
    try:
        claims = extract_claims_with_llm(text, api_key)
        result["claims"] = claims
    except Exception as e:
        result["error"] = f"Claim extraction failed: {str(e)}"

    return result
