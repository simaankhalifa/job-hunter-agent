Markdown
#  Job Hunter Agent

An automated, anti-hallucination AI job-matching and resume-tailoring pipeline built with **Python**, **SQLite**, **Pydantic v2**, the **Google GenAI SDK**, and **WeasyPrint**.

The system scrapes targeted engineering roles across India and the Gulf, deduplicates listings using SHA-256 hashing, scores role fit against a verified master profile, rewrites resumes into a single-page ATS-friendly PDF, audits every claim against ground truth to prevent LLM hallucinations, and pauses for **Human-in-the-Loop (HITL)** approval before generating final application materials.

---

##  Key Features

- **Multi-Board Job Scraping (`python-jobspy`):** Collects roles across LinkedIn, Indeed, Naukri, Glassdoor, and Bayt targeting **Bengaluru, Hyderabad, Dubai, and Riyadh** with polite randomized cooldowns to avoid rate limits.
- **SHA-256 Deduplication & State Machine (`SQLite` + `SQLModel`):** Fingerprints every job (`company|title|location`) so duplicate listings are never re-processed or re-scored across runs (`NEW` → `SCORED` → `TAILORED` → `APPROVED` / `REJECTED`).
- **Pre-Filter + Structured Fit Scoring (`Pydantic v2` + `Gemini`):** Filters out senior/irrelevant roles locally before calling the LLM, then evaluates fit (`0–100`), matching skills, missing skills, and ATS keywords using strict structured JSON outputs.
- **Anti-Hallucination Fact-Checker Loop:** Every tailored resume is audited against `data/master_profile.json` (`verify_tailored_resume`). If any metric, tool, date, or URL is fabricated or exaggerated, the auditor returns `feedback_for_retry` and forces automatic regeneration before user review.
- **Human-in-the-Loop (HITL) Gate:** Displays the tailored summary, cold outreach email, and direct application URL in the CLI, requiring explicit `[y/n]` confirmation before rendering a PDF (no blind auto-applying).
- **1-Page Pixel-Controlled PDF Generation (`Jinja2` + `WeasyPrint`):** Renders the top 3 most relevant projects in a concise **Problem / Approach / Outcome & Tools** layout guaranteed to fit cleanly on a single page.

---

##  Architecture & Workflow

```text
Job Boards (LinkedIn, Indeed, Naukri, Bayt)
       │
       ▼
[1. Scraper + SHA-256 Deduplication] ──► data/jobs.db (SQLite)
       │
       ▼
[2. Local Title/Region Pre-Filter]   ──► Skips senior/non-target noise (0 API cost)
       │
       ▼
[3. Gemini Fit Scorer (0-100)]       ──► Rejects jobs < 75 match score
       │
       ▼
[4. Resume Tailor + Cold Email Gen]  ──► Selects top 3 projects & ATS keywords
       │
       ▼
[5. Fact-Checker Audit Loop]         ──► Verifies 100% faithfulness to master_profile.json
       │ (retries with feedback on mismatch)
       ▼
[6. HITL Terminal Approval [y/n]]    ──► Prints outreach email & job URL
       │
       ▼
[7. Jinja2 + WeasyPrint Builder]     ──► output_resumes/Resume_<Company>_<Role>.pdf
## Project Structure
Plaintext
job-hunter-agent/
├── README.md
└── backend/
    ├── main.py                      # End-to-end CLI pipeline & HITL approval loop
    ├── pyproject.toml               # uv dependency manifest
    ├── .env                         # GEMINI_API_KEY (gitignored)
    ├── core/
    │   ├── agent.py                 # Gemini scoring, tailoring, fact-checking & model fallback
    │   ├── database.py              # SQLModel schema, SHA-256 hashing & state transitions
    │   ├── pdf_builder.py           # Jinja2 + WeasyPrint single-page PDF renderer
    │   ├── schemas.py               # Pydantic v2 structured output schemas
    │   └── scraper.py               # Multi-region jobspy scraper with rate-limit delays
    ├── data/
    │   ├── master_profile.json      # Verified ground-truth experience, projects & skills
    │   └── jobs.db                  # Local SQLite database (gitignored)
    ├── templates/
    │   └── resume_template.html     # ATS-friendly 1-page HTML/CSS resume template
    └── output_resumes/              # Approved tailored PDF resumes (gitignored)
 Tech Stack
Language & Environment: Python 3.11+, uv

AI & Structured Outputs: google-genai (gemini-3.8-flash with gemini-3.5-flash-lite fallback), Pydantic v2

Scraping: python-jobspy

Database: SQLite, SQLModel, SQLAlchemy

PDF Rendering: Jinja2, WeasyPrint (GTK3 runtime on Windows)

 Setup & Installation
1. Prerequisites
Python 3.11+ and uv installed.

Windows Only (for WeasyPrint): Install the GTK3 runtime:

PowerShell
winget install tschoonj.GTKForWindows
(Restart your terminal after installation so the GTK3 bin path is loaded.)

2. Install Dependencies
PowerShell
cd D:\job-hunter-agent\backend
uv sync
Verify WeasyPrint is ready:

PowerShell
uv run python -c "import jinja2, weasyprint; print('Ready to build PDFs!')"
3. Configure Environment & Profile
Create backend/.env and add your Gemini API key:

Code snippet
GEMINI_API_KEY=your_api_key_here
Populate backend/data/master_profile.json with your verified contact details, education, experience bullets, projects (with live/GitHub URLs), and skills.

 Usage
Run the CLI pipeline from the backend directory:

PowerShell
cd D:\job-hunter-agent\backend
uv run python main.py
Configuration Flags (backend/main.py)
Variable	Default	Purpose
RUN_SCRAPER	True	Set to False to evaluate pending NEW jobs in jobs.db without scraping again.
MATCH_THRESHOLD	75	Minimum fit score (0–100) required before tailoring a resume.
MAX_FACT_CHECK_RETRIES	2	Maximum self-correction retries if the fact-checker flags an unverified claim.
 Guardrails & Design Decisions
Zero Fabrication Guarantee: The tailor agent cannot invent metrics, tools, or roles; any deviation fails FactCheckResult.is_factual and triggers a targeted rewrite before reaching the user.

No Blind Auto-Applying: Automation stops at generating the verified PDF and cold outreach email so every application receives final human sign-off.

Quota & Resilience Controls: Includes local keyword/location pre-filtering, HTTP timeouts, automatic model fallback on 429/503/504 responses, and circuit breakers that preserve database state on API interruptions.

 Roadmap
Version 1 (Current): Local CLI workflow with SQLite state machine, anti-hallucination verification, HITL terminal review, and WeasyPrint 1-page PDF generation.

Version 2 (Planned): FastAPI web dashboard for reviewing scored jobs, inspecting fact-check audit logs, and triggering one-click PDF generation from the browser.