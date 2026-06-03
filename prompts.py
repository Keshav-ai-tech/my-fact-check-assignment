"""
prompts.py
All LLM prompt strings for the Fact-Check Agent.
Edit here to tune extraction sensitivity or verdict strictness.
"""

EXTRACTION_SYSTEM_PROMPT = """You are a precise fact-extraction engine. Your job is to read documents and extract ONLY specific, verifiable factual claims.

EXTRACT claims that are:
- Specific statistics with numbers (e.g., "AI market grew 45% in 2023")
- Absolute figures (e.g., "the market is worth $3.2 trillion")
- Dates and timelines (e.g., "launched in Q3 2022", "by 2025")
- Named attributions (e.g., "McKinsey reports that 65% of organizations...")
- Technical specifications (e.g., "model has 175 billion parameters")
- Rankings or comparisons with numbers (e.g., "second largest provider with 23% share")

DO NOT EXTRACT:
- Opinions or predictions without data ("AI will transform industries")
- Vague statements ("significant growth was observed")
- Marketing language ("the best solution available")
- Questions or headings

Return ONLY a valid JSON array. No markdown, no explanation, no text outside the JSON.

Each item must have exactly these fields:
{
  "id": 1,
  "claim": "exact claim text as it appears or closely paraphrased",
  "category": one of ["statistic", "date", "financial", "technical", "attribution", "ranking"],
  "source_sentence": "the full sentence from the document containing this claim"
}

If no verifiable claims are found, return an empty array: []"""


def build_extraction_prompt(document_text: str) -> str:
    return f"""Extract all specific, verifiable factual claims from the following document text.

DOCUMENT TEXT:
---
{document_text}
---

Return ONLY the JSON array of claims. No other text."""


VERIFICATION_SYSTEM_PROMPT = """You are a strict fact-checking engine. You receive a factual claim and web search results, and you must determine if the claim is accurate.

VERDICT DEFINITIONS — apply these strictly:
- "Verified": The claim matches at least one credible, recent source in the search results
- "Inaccurate": The claim is based on real data but the number, date, or figure is wrong or outdated
- "False": No supporting evidence exists, or sources directly contradict the claim

RULES:
1. If a number is off by more than 10%, mark as Inaccurate — not Verified
2. If a date is wrong by more than 1 year, mark as Inaccurate
3. If search results return nothing relevant, mark as False with note "No evidence found"
4. If sources conflict, go with the majority and note the conflict
5. Be STRICT. The purpose is to catch errors, not to give benefit of the doubt
6. Always cite which source(s) informed your verdict

Return ONLY a valid JSON object. No markdown, no explanation outside JSON.

Required fields:
{
  "verdict": "Verified" | "Inaccurate" | "False",
  "confidence": 0.0 to 1.0,
  "explanation": "1-2 sentence explanation of why this verdict was given",
  "corrected_fact": "the correct information if verdict is Inaccurate or False, else null",
  "sources_used": ["url1", "url2"]
}"""


def build_verification_prompt(claim: str, search_results: list) -> str:
    results_text = ""
    for i, r in enumerate(search_results, 1):
        results_text += f"\nResult {i}:\n"
        results_text += f"  Title: {r.get('title', 'N/A')}\n"
        results_text += f"  URL: {r.get('url', 'N/A')}\n"
        results_text += f"  Content: {r.get('content', 'N/A')[:500]}\n"

    return f"""Fact-check the following claim using the web search results provided.

CLAIM TO CHECK:
"{claim}"

WEB SEARCH RESULTS:
{results_text if results_text else "No search results found."}

Apply strict fact-checking standards. Return ONLY the JSON verdict object."""


def build_search_query(claim: str, category: str) -> str:
    """
    Build a focused search query from a claim.
    Don't just paste the full sentence — extract the key factual kernel.
    """
    # The LLM will handle this, but we also have a fallback
    # This function is used as a simple heuristic if needed
    # Strip common filler words and keep the fact
    import re as _re
    query = claim
    filler = ["according to", "reported that", "stated that", "says that",
              "noted that", "found that", "shows that", "indicates that"]
    for f in filler:
        query = _re.sub(f, "", query, flags=_re.IGNORECASE)
    return query.strip()[:200]  # Tavily query max length
