"""
verifier.py
Web search via Tavily + LLM verdict for each extracted claim.
"""

import time
import logging
from typing import Optional

from prompts import VERIFICATION_SYSTEM_PROMPT, build_verification_prompt, build_search_query
from utils import safe_parse_json, validate_verdict, generate_content_with_retry

logger = logging.getLogger(__name__)

SEARCH_RESULTS_PER_CLAIM = 3   # Number of web results to fetch per claim
DELAY_BETWEEN_CLAIMS = 0.5     # Seconds to wait between claims (rate limiting)


def search_web(query: str, tavily_api_key: str) -> list[dict]:
    """
    Search the live web using Tavily API.
    Returns list of result dicts with title, url, content.
    """
    try:
        from tavily import TavilyClient
        client = TavilyClient(api_key=tavily_api_key)
        response = client.search(
            query=query,
            search_depth="basic",
            max_results=SEARCH_RESULTS_PER_CLAIM,
            include_answer=False,
        )
        results = response.get("results", [])
        cleaned = []
        for r in results:
            cleaned.append({
                "title": r.get("title", ""),
                "url": r.get("url", ""),
                "content": r.get("content", ""),
                "score": r.get("score", 0),
            })
        return cleaned

    except Exception as e:
        logger.warning(f"Tavily search failed for query '{query[:50]}': {e}")
        return []


def search_web_ddg(query: str) -> list[dict]:
    """
    Search the live web using DuckDuckGo search (free HTML scraping fallback).
    Returns list of result dicts with title, url, content.
    """
    import requests
    import re
    import html as html_lib
    from urllib.parse import unquote

    headers = {
        "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
    }
    url = f"https://lite.duckduckgo.com/lite/?q={query}"
    
    try:
        r = requests.get(url, headers=headers, timeout=10)
        r.raise_for_status()
        html_text = r.text
        
        results = []
        pattern = r'href="([^"]*)"\s+class=\'result-link\'[^>]*>(.*?)</a>'
        matches = list(re.finditer(pattern, html_text, re.DOTALL))
        
        for i, match in enumerate(matches[:SEARCH_RESULTS_PER_CLAIM]):
            raw_url = match.group(1)
            title = re.sub(r'<[^>]+>', '', match.group(2)).strip()
            
            # Clean the URL
            url = raw_url
            if 'uddg=' in raw_url:
                uddg_match = re.search(r'uddg=([^&]*)', raw_url)
                if uddg_match:
                    url = unquote(uddg_match.group(1))
            if url.startswith("//"):
                url = "https:" + url
            
            # Find snippet
            start_pos = match.end()
            end_pos = matches[i+1].start() if i+1 < len(matches) else len(html_text)
            sub_text = html_text[start_pos:end_pos]
            
            snippet = ""
            snippet_match = re.search(r'class=\'result-snippet\'[^>]*>(.*?)</td>', sub_text, re.DOTALL)
            if snippet_match:
                snippet = re.sub(r'<[^>]+>', '', snippet_match.group(1)).strip()
                snippet = html_lib.unescape(snippet)
                
            title = html_lib.unescape(title)
            
            results.append({
                "title": title,
                "url": url,
                "content": snippet,
                "score": 1.0
            })
        return results
    except Exception as e:
        logger.warning(f"DuckDuckGo search fallback failed: {e}")
        return []




def get_verdict_from_llm(
    claim: str,
    search_results: list,
    api_key: str,
) -> dict:
    """
    Send claim + search results to Gemini for verdict.
    Returns a validated verdict dict.
    """
    import google.generativeai as genai
    genai.configure(api_key=api_key)
    prompt = build_verification_prompt(claim, search_results)

    try:
        model = genai.GenerativeModel(
            model_name="gemini-3.1-flash-lite",
            system_instruction=VERIFICATION_SYSTEM_PROMPT,
        )
        response = generate_content_with_retry(
            model,
            prompt,
            generation_config={"response_mime_type": "application/json"}
        )
        response_text = response.text
        parsed = safe_parse_json(response_text)

        if parsed is None or not isinstance(parsed, dict):
            logger.warning(f"Could not parse verdict JSON for claim: {claim[:80]}")
            return {
                "verdict": "False",
                "confidence": 0.3,
                "explanation": "Could not verify — search or parsing error occurred.",
                "corrected_fact": None,
                "sources_used": [],
            }

        return validate_verdict(parsed)
    except Exception as e:
        logger.error(f"Gemini API error during verification: {e}")
        return {
            "verdict": "False",
            "confidence": 0.1,
            "explanation": f"API error: {str(e)[:100]}",
            "corrected_fact": None,
            "sources_used": [],
        }


def verify_single_claim(
    claim: dict,
    gemini_api_key: str,
    tavily_api_key: Optional[str],
) -> dict:
    """
    Full verification pipeline for one claim:
    1. Build search query
    2. Search web (Tavily, falls back to DuckDuckGo if key is missing/fails)
    3. Get LLM verdict
    Returns enriched claim dict with verdict fields.
    """
    claim_text = claim["claim"]
    category = claim.get("category", "statistic")

    result = {
        **claim,
        "verdict": "Error",
        "confidence": 0.0,
        "explanation": "Verification could not be completed.",
        "corrected_fact": None,
        "sources_used": [],
        "search_query": "",
    }

    try:
        # Step 1: Build search query
        search_query = build_search_query(claim_text, category)
        result["search_query"] = search_query

        # Step 2: Search web
        search_results = []
        if tavily_api_key and tavily_api_key.strip():
            search_results = search_web(search_query, tavily_api_key)
            
        if not search_results:
            # Fall back to DuckDuckGo Search
            logger.info(f"Using DuckDuckGo search fallback for query: {search_query[:50]}")
            search_results = search_web_ddg(search_query)

        # Step 3: Get LLM verdict
        verdict = get_verdict_from_llm(claim_text, search_results, gemini_api_key)
        result.update(verdict)

    except Exception as e:
        if "auth" in str(e).lower() or "api_key" in str(e).lower() or "401" in str(e):
            result["explanation"] = "Invalid Gemini API key."
            raise
        logger.error(f"Error verifying claim '{claim_text[:60]}': {e}")
        result["explanation"] = f"Verification error: {str(e)[:100]}"

    return result


def verify_all_claims(
    claims: list[dict],
    gemini_api_key: str,
    tavily_api_key: Optional[str],
    progress_callback=None,
) -> list[dict]:
    """
    Verify a list of claims one by one.
    Calls progress_callback(current, total, claim_text) if provided.
    Returns list of enriched claim dicts with verdicts.
    """
    results = []
    total = len(claims)

    for i, claim in enumerate(claims):
        claim_text = claim.get("claim", "")

        if progress_callback:
            progress_callback(i + 1, total, claim_text)

        verified = verify_single_claim(claim, gemini_api_key, tavily_api_key)
        results.append(verified)

        # Rate limiting: small delay between claims
        if i < total - 1:
            time.sleep(DELAY_BETWEEN_CLAIMS)

    return results

