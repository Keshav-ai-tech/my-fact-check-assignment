"""
app.py
Fact-Check Agent — Main Streamlit Application
"""

import os
import json
import logging
import streamlit as st
from dotenv import load_dotenv

from extractor import process_pdf
from verifier import verify_all_claims
from utils import build_summary_stats, format_verdict_emoji, format_confidence

# ── Setup ─────────────────────────────────────────────────────────
load_dotenv()
logging.basicConfig(level=logging.INFO)

# ── Page Config ───────────────────────────────────────────────────
st.set_page_config(
    page_title="Fact-Check Agent",
    page_icon="🔍",
    layout="wide",
    initial_sidebar_state="expanded",

)

# ── Custom CSS ────────────────────────────────────────────────────
st.markdown("""
<style>
@import url('https://fonts.googleapis.com/css2?family=Syne:wght@400;600;700;800&family=DM+Mono:wght@400;500&display=swap');

/* ── Root & Background ── */
:root {
    --bg: #0a0e1a;
    --surface: #111827;
    --surface2: #1a2235;
    --border: #1e2d45;
    --accent: #00d4ff;
    --accent2: #7c3aff;
    --green: #00c974;
    --orange: #ff8c00;
    --red: #ff3d5e;
    --text: #e2e8f0;
    --muted: #64748b;
    --font-display: 'Syne', sans-serif;
    --font-mono: 'DM Mono', monospace;
    --hero-gradient: linear-gradient(135deg, #ffffff 0%, var(--accent) 60%, var(--accent2) 100%);
}

html, body, [data-testid="stAppViewContainer"] {
    background-color: var(--bg) !important;
    color: var(--text) !important;
    font-family: var(--font-display) !important;
}

[data-testid="stHeader"] { background: transparent !important; }
[data-testid="stToolbar"] { display: none !important; }
footer { display: none !important; }
[data-testid="stSidebar"] { background: var(--surface) !important; }

/* ── Main container ── */
.main .block-container {
    padding: 2rem 3rem !important;
    max-width: 1200px !important;
}

/* ── Hero Header ── */
.hero {
    text-align: center;
    padding: 3rem 0 2rem;
    border-bottom: 1px solid var(--border);
    margin-bottom: 2.5rem;
}
.hero-badge {
    display: inline-block;
    background: linear-gradient(135deg, #00d4ff22, #7c3aff22);
    border: 1px solid var(--accent);
    color: var(--accent);
    font-family: var(--font-mono);
    font-size: 0.7rem;
    letter-spacing: 0.15em;
    padding: 0.3rem 0.9rem;
    border-radius: 20px;
    margin-bottom: 1.2rem;
    text-transform: uppercase;
}
.hero h1 {
    font-family: var(--font-display);
    font-size: 3.2rem;
    font-weight: 800;
    background: var(--hero-gradient);
    -webkit-background-clip: text;
    -webkit-text-fill-color: transparent;
    background-clip: text;
    margin: 0.3rem 0;
    line-height: 1.1;
}
.hero p {
    color: var(--muted);
    font-size: 1.1rem;
    font-weight: 400;
    max-width: 580px;
    margin: 0.8rem auto 0;
    line-height: 1.6;
}

/* ── Upload Zone ── */
.upload-zone {
    background: var(--surface);
    border: 1.5px dashed var(--border);
    border-radius: 16px;
    padding: 2.5rem;
    text-align: center;
    transition: border-color 0.2s;
    margin-bottom: 1.5rem;
}
.upload-zone:hover { border-color: var(--accent); }

/* ── Stats Bar ── */
.stats-bar {
    display: flex;
    gap: 1rem;
    margin: 1.5rem 0 2rem;
    flex-wrap: wrap;
}
.stat-card {
    flex: 1;
    min-width: 140px;
    background: var(--surface);
    border: 1px solid var(--border);
    border-radius: 12px;
    padding: 1.2rem 1rem;
    text-align: center;
}
.stat-number {
    font-family: var(--font-display);
    font-size: 2.2rem;
    font-weight: 800;
    line-height: 1;
    margin-bottom: 0.3rem;
}
.stat-label {
    font-family: var(--font-mono);
    font-size: 0.7rem;
    letter-spacing: 0.1em;
    color: var(--muted);
    text-transform: uppercase;
}
.stat-total .stat-number { color: var(--text); }
.stat-verified .stat-number { color: var(--green); }
.stat-inaccurate .stat-number { color: var(--orange); }
.stat-false .stat-number { color: var(--red); }
.stat-risk .stat-number { color: var(--accent2); }

/* ── Claim Card ── */
.claim-card {
    background: var(--surface);
    border: 1px solid var(--border);
    border-radius: 14px;
    padding: 1.4rem 1.6rem;
    margin-bottom: 1rem;
    transition: border-color 0.2s, box-shadow 0.2s;
    position: relative;
    overflow: hidden;
}
.claim-card:hover {
    border-color: #2a3a55;
    box-shadow: 0 4px 20px rgba(0,0,0,0.3);
}
.claim-card::before {
    content: '';
    position: absolute;
    left: 0; top: 0; bottom: 0;
    width: 4px;
    border-radius: 4px 0 0 4px;
}
.claim-card.verified::before { background: var(--green); }
.claim-card.inaccurate::before { background: var(--orange); }
.claim-card.false::before { background: var(--red); }
.claim-card.error::before { background: var(--muted); }

.claim-header {
    display: flex;
    align-items: flex-start;
    gap: 0.8rem;
    margin-bottom: 0.8rem;
}
.verdict-badge {
    display: inline-flex;
    align-items: center;
    gap: 0.3rem;
    padding: 0.25rem 0.7rem;
    border-radius: 20px;
    font-family: var(--font-mono);
    font-size: 0.7rem;
    font-weight: 500;
    letter-spacing: 0.05em;
    white-space: nowrap;
    flex-shrink: 0;
}
.verdict-badge.verified { background: #00c97422; color: var(--green); border: 1px solid #00c97444; }
.verdict-badge.inaccurate { background: #ff8c0022; color: var(--orange); border: 1px solid #ff8c0044; }
.verdict-badge.false { background: #ff3d5e22; color: var(--red); border: 1px solid #ff3d5e44; }
.verdict-badge.error { background: #64748b22; color: var(--muted); border: 1px solid #64748b44; }

.claim-text {
    font-size: 0.95rem;
    font-weight: 600;
    color: var(--text);
    line-height: 1.4;
    flex: 1;
}
.claim-category {
    font-family: var(--font-mono);
    font-size: 0.65rem;
    color: var(--muted);
    text-transform: uppercase;
    letter-spacing: 0.1em;
    margin-bottom: 0.5rem;
}
.claim-explanation {
    font-size: 0.88rem;
    color: #94a3b8;
    line-height: 1.5;
    margin-bottom: 0.6rem;
}
.corrected-fact {
    background: #ff8c0011;
    border: 1px solid #ff8c0033;
    border-radius: 8px;
    padding: 0.6rem 0.8rem;
    font-size: 0.85rem;
    color: var(--orange);
    margin-bottom: 0.6rem;
    line-height: 1.4;
}
.corrected-fact.false-fact {
    background: #ff3d5e11;
    border-color: #ff3d5e33;
    color: var(--red);
}
.sources-list {
    display: flex;
    flex-wrap: wrap;
    gap: 0.4rem;
    margin-top: 0.5rem;
}
.source-chip {
    font-family: var(--font-mono);
    font-size: 0.68rem;
    color: var(--accent);
    background: #00d4ff11;
    border: 1px solid #00d4ff33;
    border-radius: 6px;
    padding: 0.2rem 0.5rem;
    text-decoration: none;
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
    max-width: 300px;
}
.confidence-bar {
    height: 3px;
    border-radius: 2px;
    background: var(--border);
    margin-top: 0.8rem;
    overflow: hidden;
}
.confidence-fill {
    height: 100%;
    border-radius: 2px;
    transition: width 0.5s ease;
}

/* ── Progress ── */
.progress-status {
    background: var(--surface2);
    border: 1px solid var(--border);
    border-radius: 10px;
    padding: 1rem 1.2rem;
    font-family: var(--font-mono);
    font-size: 0.82rem;
    color: var(--accent);
    margin: 1rem 0;
}

/* ── Buttons ── */
.stButton > button {
    background: linear-gradient(135deg, var(--accent), var(--accent2)) !important;
    color: #000 !important;
    font-family: var(--font-display) !important;
    font-weight: 700 !important;
    font-size: 1rem !important;
    border: none !important;
    border-radius: 10px !important;
    padding: 0.7rem 2.5rem !important;
    cursor: pointer !important;
    transition: opacity 0.2s !important;
    width: 100% !important;
}
.stButton > button:hover { opacity: 0.85 !important; }

/* ── File uploader ── */
[data-testid="stFileUploaderDropzone"] {
    background: var(--surface2) !important;
    border: 1.5px dashed var(--border) !important;
    border-radius: 12px !important;
}
[data-testid="stFileUploaderDropzone"]:hover {
    border-color: var(--accent) !important;
}
[data-testid="stFileUploaderDropzone"] * {
    color: var(--text) !important;
    opacity: 1 !important;
}
[data-testid="stFileUploaderDropzone"] small {
    font-weight: 500 !important;
}
[data-testid="stFileUploaderDropzone"] button {
    background-color: var(--accent) !important;
    border: 1px solid var(--accent) !important;
    border-radius: 8px !important;
    font-weight: 600 !important;
    padding: 0.4rem 1.2rem !important;
    transition: opacity 0.2s !important;
}
[data-testid="stFileUploaderDropzone"] button,
[data-testid="stFileUploaderDropzone"] button * {
    color: #000000 !important;
}
[data-testid="stFileUploaderDropzone"] button:hover {
    opacity: 0.9 !important;
}

/* ── Download button ── */
[data-testid="stDownloadButton"] > button {
    background: var(--surface2) !important;
    color: var(--text) !important;
    border: 1px solid var(--border) !important;
    font-family: var(--font-mono) !important;
    font-size: 0.8rem !important;
    border-radius: 8px !important;
    width: auto !important;
}

/* ── Divider ── */
hr { border-color: var(--border) !important; }

/* ── Alert boxes ── */
[data-testid="stAlert"] {
    background: var(--surface) !important;
    border-radius: 10px !important;
}
</style>
""", unsafe_allow_html=True)


# ── API Key Helper ─────────────────────────────────────────────────
def get_api_keys():
    """Get API keys from Streamlit secrets or environment variables."""
    gemini_key = None
    tavily_key = None

    # Try Streamlit secrets first (for deployed app)
    try:
        gemini_key = st.secrets.get("GEMINI_API_KEY")
        tavily_key = st.secrets.get("TAVILY_API_KEY")
    except Exception:
        pass

    # Fall back to environment variables (for local dev)
    if not gemini_key:
        gemini_key = os.getenv("GEMINI_API_KEY")
    if not tavily_key:
        tavily_key = os.getenv("TAVILY_API_KEY")

    return gemini_key, tavily_key


# ── Render Claim Card ──────────────────────────────────────────────
def render_claim_card(result: dict, index: int):
    verdict = result.get("verdict", "Error")
    verdict_class = verdict.lower() if verdict in ["Verified", "Inaccurate", "False"] else "error"
    emoji = format_verdict_emoji(verdict)
    confidence = result.get("confidence", 0.0)
    category = result.get("category", "statistic")
    claim_text = result.get("claim", "")
    explanation = result.get("explanation", "")
    corrected_fact = result.get("corrected_fact")
    sources = result.get("sources_used", [])
    search_query = result.get("search_query", "")

    # Confidence bar color
    conf_color = {
        "Verified": "#00c974",
        "Inaccurate": "#ff8c00",
        "False": "#ff3d5e",
    }.get(verdict, "#64748b")

    corrected_html = ""
    if corrected_fact and verdict in ["Inaccurate", "False"]:
        fact_class = "false-fact" if verdict == "False" else ""
        corrected_html = f"""
        <div class="corrected-fact {fact_class}">
            <strong>{'❌ Correct fact:' if verdict == 'False' else '⚠️ Correction:'}</strong> {corrected_fact}
        </div>
        """

    sources_html = ""
    if sources:
        chips = ""
        for url in sources[:3]:
            display = url.replace("https://", "").replace("http://", "")[:50]
            chips += f'<a href="{url}" target="_blank" class="source-chip">🔗 {display}</a>'
        sources_html = f'<div class="sources-list">{chips}</div>'

    # Details collapsible
    details_html = ""
    if search_query or sources_html:
        details_html = f"""
        <details style="margin-top: 0.8rem; cursor: pointer;">
            <summary style="font-family: var(--font-mono); font-size: 0.72rem; color: var(--muted); outline: none;">🔍 View verification trace</summary>
            <div style="margin-top: 0.6rem; padding: 0.8rem; background: var(--surface2); border: 1px solid var(--border); border-radius: 8px; font-size: 0.8rem;">
                {f'<div style="margin-bottom: 0.5rem; font-family: var(--font-mono);"><strong>Query:</strong> <span style="color: var(--accent);">{search_query}</span></div>' if search_query else ''}
                {f'<div><strong>Source links:</strong>{sources_html}</div>' if sources_html else ''}
            </div>
        </details>
        """

    html = f"""
    <div class="claim-card {verdict_class}">
        <div class="claim-category">#{index} · {category}</div>
        <div class="claim-header">
            <span class="verdict-badge {verdict_class}">{emoji} {verdict}</span>
            <span class="claim-text">"{claim_text}"</span>
        </div>
        <div class="claim-explanation">{explanation}</div>
        {corrected_html}
        {details_html}
        <div class="confidence-bar">
            <div class="confidence-fill" style="width:{int(confidence*100)}%; background:{conf_color};"></div>
        </div>
    </div>
    """
    st.markdown(html, unsafe_allow_html=True)


# ── Render Summary Stats ───────────────────────────────────────────
def render_summary(stats: dict):
    risk = stats["risk_score"]
    
    # Cap risk visual bar at 100
    visual_risk = min(risk, 100.0)
    
    # Determine risk label and color
    if risk < 25:
        risk_color = "var(--green)"
        risk_label = "Low Risk (Highly Factual)"
    elif risk < 50:
        risk_color = "var(--orange)"
        risk_label = "Moderate Risk (Check Corrections)"
    else:
        risk_color = "var(--red)"
        risk_label = "High Risk (Multiple Errors Flagged)"
        
    html = f"""
    <div class="stats-bar">
        <div class="stat-card stat-total">
            <div class="stat-number">{stats['total']}</div>
            <div class="stat-label">Total Claims</div>
        </div>
        <div class="stat-card stat-verified">
            <div class="stat-number">{stats['verified']}</div>
            <div class="stat-label">✅ Verified</div>
        </div>
        <div class="stat-card stat-inaccurate">
            <div class="stat-number">{stats['inaccurate']}</div>
            <div class="stat-label">⚠️ Inaccurate</div>
        </div>
        <div class="stat-card stat-false">
            <div class="stat-number">{stats['false']}</div>
            <div class="stat-label">❌ False</div>
        </div>
        <div class="stat-card stat-risk">
            <div class="stat-number">{risk}%</div>
            <div class="stat-label">Risk Score</div>
        </div>
    </div>
    
    <div style="margin: 1.5rem 0 2.5rem; background: var(--surface); border: 1px solid var(--border); border-radius: 16px; padding: 1.5rem 2rem;">
        <div style="display: flex; justify-content: space-between; align-items: center; margin-bottom: 0.8rem;">
            <span style="font-family: var(--font-display); font-size: 1.1rem; font-weight: 700; color: var(--text);">Document Factuality Index</span>
            <span style="font-family: var(--font-mono); font-size: 0.85rem; font-weight: 600; color: {risk_color}; letter-spacing: 0.05em;">{risk_label}</span>
        </div>
        <div style="height: 10px; background: rgba(255,255,255,0.05); border-radius: 6px; overflow: hidden; position: relative;">
            <div style="height: 100%; width: {visual_risk}%; background: linear-gradient(90deg, var(--green) 0%, var(--orange) 50%, var(--red) 100%); border-radius: 6px; transition: width 1s ease-in-out;"></div>
        </div>
        <div style="display: flex; justify-content: space-between; margin-top: 0.6rem; font-family: var(--font-mono); font-size: 0.65rem; color: var(--muted); letter-spacing: 0.05em;">
            <span>✅ RELIABLE (0-25%)</span>
            <span>⚠️ ATTENTION (25-50%)</span>
            <span>❌ SUSPECT (50%+)</span>
        </div>
    </div>
    """
    st.markdown(html, unsafe_allow_html=True)


# ── Main App ───────────────────────────────────────────────────────
def main():
    # Initialize session state for analysis results
    if "claims" not in st.session_state:
        st.session_state.claims = []
    if "results" not in st.session_state:
        st.session_state.results = []
    if "stats" not in st.session_state:
        st.session_state.stats = None
    if "uploaded_filename" not in st.session_state:
        st.session_state.uploaded_filename = ""

    # ── Hero Header ──
    st.markdown("""
    <div class="hero">
        <div class="hero-badge">Gemini-Powered · Live Web Verification</div>
        <h1>Fact-Check Agent</h1>
        <p>Upload any PDF. We extract every factual claim and cross-reference it against live web data — flagging what's true, outdated, or false.</p>
    </div>
    """, unsafe_allow_html=True)

    # ── API Keys ──
    gemini_key, tavily_key = get_api_keys()

    # Allow manual key entry in sidebar if not set
    with st.sidebar:
        # Force premium dark mode styling and ensure text is properly white
        theme_css = """
        :root {
            --bg: #0a0e1a;
            --surface: #111827;
            --surface2: #1a2235;
            --border: #1e2d45;
            --text: #ffffff;
            --muted: #94a3b8;
            --hero-gradient: linear-gradient(135deg, #ffffff 0%, var(--accent) 60%, var(--accent2) 100%);
        }
        body, html, [data-testid="stAppViewContainer"], [data-testid="stSidebar"], [data-testid="stMarkdownContainer"] p, [data-testid="stMarkdownContainer"] li {
            color: #ffffff !important;
        }
        /* Ensure all text labels and descriptions are white */
        [data-testid="stWidgetLabel"] p, 
        [data-testid="stFileUploaderDropzone"] *, 
        [data-testid="stMarkdown"] p,
        [data-testid="stText"] p,
        p, span, label, small {
            color: #ffffff !important;
        }
        /* Keep button text dark for contrast */
        [data-testid="stFileUploaderDropzone"] button,
        [data-testid="stFileUploaderDropzone"] button * {
            color: #000000 !important;
        }
        .stButton > button {
            color: #000000 !important;
        }
        """
        st.markdown(f"<style>{theme_css}</style>", unsafe_allow_html=True)
        st.markdown("---")

        st.markdown("### 🔑 API Keys")
        st.markdown("*Keys are only used for this session and never stored.*")
        
        if not gemini_key:
            gemini_key = st.text_input(
                "Gemini API Key",
                type="password",
                placeholder="AIzaSy...",
                help="Get a free API key at aistudio.google.com",
            )
        else:
            st.success("✅ Gemini key loaded")

        if not tavily_key:
            tavily_key = st.text_input(
                "Tavily API Key (Optional)",
                type="password",
                placeholder="tvly-...",
                help="Optional. If omitted, the app automatically falls back to DuckDuckGo search (100% free).",
            )
        else:
            st.success("✅ Tavily key loaded")

        st.markdown("---")
        st.markdown("### ℹ️ About")
        st.markdown("""
        **How it works:**
        1. Extracts factual claims from your PDF
        2. Searches the live web (Tavily or free DuckDuckGo fallback)
        3. Gemini 3.1 Flash Lite verifies accuracy and returns a verdict

        **Verdict types:**
        - ✅ **Verified** — matches recent sources
        - ⚠️ **Inaccurate** — outdated or wrong figure
        - ❌ **False** — no evidence found
        """)

    # ── Upload Section ──
    col1, col2, col3 = st.columns([1, 2, 1])
    with col2:
        uploaded_file = st.file_uploader(
            "Drop your PDF here",
            type=["pdf"],
            help="Max 10MB. Text-based PDFs only (not scanned images).",
            label_visibility="collapsed",
        )

        if uploaded_file:
            file_size_mb = uploaded_file.size / (1024 * 1024)
            st.markdown(f"📄 **{uploaded_file.name}** — {file_size_mb:.1f} MB")

            if file_size_mb > 10:
                st.error("❌ File too large. Maximum size is 10MB.")
                return

            # If file has changed, clear the state
            if uploaded_file.name != st.session_state.uploaded_filename:
                st.session_state.claims = []
                st.session_state.results = []
                st.session_state.stats = None
                st.session_state.uploaded_filename = uploaded_file.name
        else:
            # File removed, reset state
            if st.session_state.uploaded_filename:
                st.session_state.claims = []
                st.session_state.results = []
                st.session_state.stats = None
                st.session_state.uploaded_filename = ""

        check_button = st.button("🔍 Check Facts", disabled=not uploaded_file)

    # ── Processing ──
    if check_button and uploaded_file:
        if not gemini_key:
            st.error("❌ Please enter your Gemini API key in the sidebar.")
            return

        pdf_bytes = uploaded_file.read()

        # ── Step 1: Extract Text & Claims ──
        with st.spinner("📄 Reading PDF and extracting claims..."):
            extraction = process_pdf(pdf_bytes, gemini_key)

        if extraction.get("error"):
            st.error(f"❌ {extraction['error']}")
            return

        claims = extraction.get("claims", [])

        if not claims:
            st.warning("⚠️ No specific factual claims were found in this document. Try a document with statistics, dates, or financial figures.")
            return

        st.session_state.claims = claims
        st.success(f"✅ Found **{len(claims)} factual claims** to verify")

        # ── Step 2: Verify Claims ──
        st.markdown("---")
        st.markdown("### 🔎 Verifying Claims...")

        progress_bar = st.progress(0)
        status_box = st.empty()

        all_results = []

        def progress_callback(current, total, claim_text):
            pct = current / total
            progress_bar.progress(pct)
            status_box.markdown(
                f'<div class="progress-status">⚡ Checking claim {current}/{total}: "{claim_text[:80]}..."</div>',
                unsafe_allow_html=True,
            )

        try:
            all_results = verify_all_claims(
                claims,
                gemini_key,
                tavily_key,
                progress_callback=progress_callback,
            )
            st.session_state.results = all_results
            st.session_state.stats = build_summary_stats(all_results)
        except Exception as e:
            st.error(f"❌ Verification error: {str(e)}")
            return
        finally:
            progress_bar.empty()
            status_box.empty()

    # ── Step 3: Display Results from Cache ──
    if st.session_state.results:
        st.markdown("---")
        st.markdown("## 📊 Fact-Check Report")

        stats = st.session_state.stats
        all_results = st.session_state.results
        
        render_summary(stats)

        # Filter tabs
        tab_all, tab_false, tab_inaccurate, tab_verified = st.tabs([
            f"All ({stats['total']})",
            f"❌ False ({stats['false']})",
            f"⚠️ Inaccurate ({stats['inaccurate']})",
            f"✅ Verified ({stats['verified']})",
        ])

        def render_filtered(tab, filter_verdict=None):
            with tab:
                filtered = all_results if filter_verdict is None else [
                    r for r in all_results if r.get("verdict") == filter_verdict
                ]
                if not filtered:
                    st.markdown(
                        f'<div style="color: #64748b; text-align:center; padding: 2rem; font-family: var(--font-mono); font-size:0.85rem;">No claims in this category.</div>',
                        unsafe_allow_html=True,
                    )
                else:
                    for i, result in enumerate(filtered, 1):
                        render_claim_card(result, i)

        render_filtered(tab_all)
        render_filtered(tab_false, "False")
        render_filtered(tab_inaccurate, "Inaccurate")
        render_filtered(tab_verified, "Verified")

        # ── Download Report ──
        st.markdown("---")
        st.markdown("### 💾 Download Report")

        report_data = {
            "document": st.session_state.uploaded_filename,
            "summary": stats,
            "claims": all_results,
        }
        report_json = json.dumps(report_data, indent=2, default=str)

        col_a, col_b, _ = st.columns([1, 1, 2])
        with col_a:
            st.download_button(
                label="📥 Download JSON Report",
                data=report_json,
                file_name=f"factcheck_{st.session_state.uploaded_filename.replace('.pdf','')}.json",
                mime="application/json",
            )

        # Plain text report
        txt_lines = [
            f"FACT-CHECK REPORT — {st.session_state.uploaded_filename}",
            "=" * 60,
            f"Total Claims: {stats['total']} | Verified: {stats['verified']} | Inaccurate: {stats['inaccurate']} | False: {stats['false']}",
            f"Risk Score: {stats['risk_score']}%",
            "",
        ]
        for i, r in enumerate(all_results, 1):
            txt_lines.append(f"[{i}] {format_verdict_emoji(r.get('verdict','?'))} {r.get('verdict','?').upper()}")
            txt_lines.append(f"    Claim: {r.get('claim','')}")
            txt_lines.append(f"    Explanation: {r.get('explanation','')}")
            if r.get("corrected_fact"):
                txt_lines.append(f"    Correction: {r.get('corrected_fact')}")
            if r.get("sources_used"):
                txt_lines.append(f"    Sources: {', '.join(r['sources_used'][:2])}")
            txt_lines.append("")

        with col_b:
            st.download_button(
                label="📄 Download TXT Report",
                data="\n".join(txt_lines),
                file_name=f"factcheck_{st.session_state.uploaded_filename.replace('.pdf','')}.txt",
                mime="text/plain",
            )

    # ── Empty State ──
    elif not uploaded_file:
        st.markdown("""
        <div style="text-align:center; padding: 3rem 1rem; color: var(--text);">
            <div style="font-size: 3rem; margin-bottom: 1rem;">📄</div>
            <div style="font-family: 'DM Mono', monospace; font-size: 0.85rem; letter-spacing: 0.05em;">
                Upload a PDF above to begin fact-checking
            </div>
        </div>
        """, unsafe_allow_html=True)


if __name__ == "__main__":
    main()

