# 🔍 Fact-Check Agent

> **Automated PDF Claim Verification — Powered by Google Gemini 3.1 Flash Lite + Live Web Search**

Upload any PDF. The app reads every factual claim, cross-references it against live web data, and flags what's **Verified ✅**, **Inaccurate ⚠️**, or **False ❌** — complete with corrected facts and source links.

---

## 📸 What It Does

```
User uploads PDF
       ↓
Gemini 3.1 Flash Lite extracts all factual claims (stats, dates, figures)
       ↓
For each claim → Tavily (or free DuckDuckGo fallback) searches the live web
       ↓
Gemini 3.1 Flash Lite reads web results and returns a verdict
       ↓
Clean, interactive report: ✅ Verified | ⚠️ Inaccurate | ❌ False
```

---

## 🧠 How the Verdict System Works

| Verdict | Meaning |
|---------|---------|
| ✅ **Verified** | Claim matches at least one credible, recent web source |
| ⚠️ **Inaccurate** | The claim exists but the number, date, or figure is wrong or outdated |
| ❌ **False** | No evidence found, or all sources directly contradict the claim |

For every Inaccurate or False claim, the app shows:
- **What's wrong** — a 1–2 sentence explanation
- **The correct fact** — sourced from real web results
- **Source links** — so you can verify yourself
- **Trace dropdown** — visual debugging logs of the search query and sources used

---

## 🗂️ Project Structure

```
fact-check-agent/
│
├── app.py              ← Streamlit UI (upload, results display)
├── extractor.py        ← PDF parsing (pdfplumber) + LLM claim extraction
├── verifier.py         ← Web search (Tavily/DuckDuckGo) + LLM verdict per claim
├── prompts.py          ← All LLM prompt strings (edit here to tune behavior)
├── utils.py            ← JSON parsing, formatting, and exponential backoff retry logic
│
├── requirements.txt    ← Python dependencies (pinned versions)
├── README.md           ← This file
├── .gitignore          ← Excludes .env, venv/, __pycache__, and sample_claims.pdf
│
└── sample_claims.pdf   ← Sample PDF with true and false claims for instant testing
```

---

## ⚙️ Local Setup

### 1. Clone the Repository

```bash
git clone https://github.com/YOUR_USERNAME/fact-check-agent.git
cd fact-check-agent
```

### 2. Create a Virtual Environment

```bash
python -m venv venv
source venv/bin/activate        # On Windows: venv\Scripts\activate
```

### 3. Install Dependencies

```bash
pip install -r requirements.txt
```

### 4. Set Up API Keys

Create a `.env` file in the root directory:

```
GEMINI_API_KEY=your-gemini-key-here
TAVILY_API_KEY=your-tavily-key-here
```

**Where to get these keys:**
- **Gemini API key** → [aistudio.google.com](https://aistudio.google.dev/) (Free tier available)
- **Tavily API key (Optional)** → [app.tavily.com](https://app.tavily.com) (Free tier available. If omitted, the app automatically falls back to DuckDuckGo search at zero cost.)

### 5. Run the App

```bash
streamlit run app.py
```

The app will open at `http://localhost:8501`

---

## ☁️ Deployment (Streamlit Cloud)

### Step 1 — Push to GitHub
Make sure your repo is committed and pushed. The `.gitignore` file automatically ensures `.env` is never pushed to public repositories.

### Step 2 — Deploy on Streamlit Cloud
1. Go to [share.streamlit.io](https://share.streamlit.io)
2. Click **"Create app"**
3. Select your GitHub repository and set **Main file path** to `app.py`
4. Click **"Advanced settings..."** (next to Deploy button)
5. Select the **"Secrets"** tab in the sidebar and paste:

```toml
GEMINI_API_KEY = "your-gemini-key-here"
TAVILY_API_KEY = "your-tavily-key-here"
```

6. Click **Save** and then click **Deploy!**

---

## 🧪 Testing the App

### With the Sample PDF
Upload the generated **[sample_claims.pdf](sample_claims.pdf)** in your repository — it contains a pre-built mix of correct, inaccurate, and false claims (population, iPhone launch, Eiffel Tower height, heart transplant facts) to verify that the agent's logic is working perfectly.

---

## 🔧 Configuration & Settings

Key settings in `extractor.py` and `verifier.py`:
- `MAX_CLAIMS = 20` — Capping verified claims per document to manage API costs.
- `MAX_PDF_CHARS = 15000` — Maximum characters read from PDF (first ~5–8 pages).
- `SEARCH_RESULTS_PER_CLAIM = 3` — Number of web results fetched per claim.
- **Quota Recovery:** Built-in exponential backoff retries (`utils.generate_content_with_retry`) automatically recover from `429` Rate Limit warnings on free tier projects.

---

## 🛠️ Tech Stack

| Component | Technology |
|-----------|-----------|
| UI Framework | [Streamlit](https://streamlit.io) |
| PDF Parsing | [pdfplumber](https://github.com/jsvine/pdfplumber) (highly stable) |
| LLM (Extract + Verify) | [Google Gemini 3.1 Flash Lite](https://ai.google.dev/) |
| Web Search | [Tavily](https://tavily.com) (fallback: DuckDuckGo Lite Scraper) |
| Deployment | [Streamlit Community Cloud](https://share.streamlit.io) |

---

## 🔒 Security Notes

- API keys are **never** stored in the repository (blocked by `.gitignore`).
- Uploaded PDFs are processed in memory and **not saved to disk**.
- No user data is retained between sessions.

---

## 📄 License

MIT License — free to use and modify.
