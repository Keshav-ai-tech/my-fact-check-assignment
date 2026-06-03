"""
utils.py
Utility functions: JSON parsing, formatting, retry helpers.
"""

import json
import re
import logging
from typing import Optional

logger = logging.getLogger(__name__)


def safe_parse_json(text: str) -> Optional[dict | list]:
    """
    Safely parse JSON from LLM output.
    Handles cases where the model wraps JSON in markdown code blocks.
    """
    if not text:
        return None

    # Strip markdown code fences if present
    text = text.strip()
    text = re.sub(r"^```(?:json)?\s*", "", text)
    text = re.sub(r"\s*```$", "", text)
    text = text.strip()

    try:
        return json.loads(text)
    except json.JSONDecodeError:
        # Try to find JSON array or object within the text
        # Look for array
        array_match = re.search(r"\[.*\]", text, re.DOTALL)
        if array_match:
            try:
                return json.loads(array_match.group())
            except json.JSONDecodeError:
                pass

        # Look for object
        obj_match = re.search(r"\{.*\}", text, re.DOTALL)
        if obj_match:
            try:
                return json.loads(obj_match.group())
            except json.JSONDecodeError:
                pass

        logger.warning(f"Could not parse JSON from LLM output: {text[:200]}")
        return None


def format_verdict_emoji(verdict: str) -> str:
    mapping = {
        "Verified": "✅",
        "Inaccurate": "⚠️",
        "False": "❌",
    }
    return mapping.get(verdict, "❓")


def format_confidence(confidence: float) -> str:
    """Convert 0-1 confidence to human-readable string."""
    if confidence >= 0.85:
        return "High confidence"
    elif confidence >= 0.6:
        return "Medium confidence"
    else:
        return "Low confidence"


def truncate_text(text: str, max_chars: int = 15000) -> str:
    """
    Truncate document text to avoid exceeding LLM context limits.
    Tries to cut at a sentence boundary.
    """
    if len(text) <= max_chars:
        return text

    truncated = text[:max_chars]
    # Try to end at last sentence
    last_period = truncated.rfind(".")
    if last_period > max_chars * 0.8:
        truncated = truncated[:last_period + 1]

    return truncated + "\n\n[Document truncated for processing — first portion shown]"


def clean_claim_text(claim: str) -> str:
    """Clean up extracted claim text for display."""
    claim = claim.strip()
    claim = re.sub(r"\s+", " ", claim)
    if len(claim) > 300:
        claim = claim[:297] + "..."
    return claim


def get_verdict_color(verdict: str) -> str:
    """Return CSS color class for verdict."""
    colors = {
        "Verified": "green",
        "Inaccurate": "orange",
        "False": "red",
    }
    return colors.get(verdict, "gray")


def build_summary_stats(results: list) -> dict:
    """Compute summary statistics from a list of verdict results."""
    total = len(results)
    verified = sum(1 for r in results if r.get("verdict") == "Verified")
    inaccurate = sum(1 for r in results if r.get("verdict") == "Inaccurate")
    false = sum(1 for r in results if r.get("verdict") == "False")
    errors = sum(1 for r in results if r.get("verdict") == "Error")

    return {
        "total": total,
        "verified": verified,
        "inaccurate": inaccurate,
        "false": false,
        "errors": errors,
        "risk_score": round((inaccurate + false * 2) / max(total, 1) * 100, 1),
    }


def validate_claim_list(claims: list) -> list:
    """
    Validate and clean the list of claims returned by the LLM.
    Ensures each claim has required fields.
    """
    valid = []
    for i, c in enumerate(claims):
        if not isinstance(c, dict):
            continue
        claim_text = c.get("claim", "").strip()
        if not claim_text or len(claim_text) < 10:
            continue
        valid.append({
            "id": c.get("id", i + 1),
            "claim": clean_claim_text(claim_text),
            "category": c.get("category", "statistic"),
            "source_sentence": c.get("source_sentence", claim_text),
        })
    return valid


def validate_verdict(verdict_obj: dict) -> dict:
    """
    Validate and clean verdict returned by LLM.
    Provides safe defaults if fields are missing.
    """
    valid_verdicts = {"Verified", "Inaccurate", "False"}
    verdict = verdict_obj.get("verdict", "False")
    if verdict not in valid_verdicts:
        verdict = "False"

    try:
        confidence = float(verdict_obj.get("confidence", 0.5))
    except (TypeError, ValueError):
        confidence = 0.5

    return {
        "verdict": verdict,
        "confidence": confidence,
        "explanation": verdict_obj.get("explanation", "Could not determine verdict."),
        "corrected_fact": verdict_obj.get("corrected_fact", None),
        "sources_used": verdict_obj.get("sources_used", []),
    }


def generate_content_with_retry(model, prompt, generation_config=None, max_retries=5, initial_delay=2.0):
    """
    Generate content with exponential backoff on 429 Rate Limit/Quota Exceeded errors.
    """
    import time
    delay = initial_delay
    for attempt in range(max_retries):
        try:
            if generation_config:
                return model.generate_content(prompt, generation_config=generation_config)
            else:
                return model.generate_content(prompt)
        except Exception as e:
            err_str = str(e).lower()
            is_rate_limit = any(x in err_str for x in ["429", "quota", "rate limit", "exhausted", "resource"])
            if is_rate_limit and attempt < max_retries - 1:
                logger.warning(f"Rate limit hit (429/quota). Retrying in {delay:.1f}s (Attempt {attempt+1}/{max_retries})... Error: {e}")
                time.sleep(delay)
                delay *= 2.0  # Exponential backoff
            else:
                raise e

