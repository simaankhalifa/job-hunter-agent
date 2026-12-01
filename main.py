import os
import time
from pathlib import Path
from dotenv import load_dotenv

from core.database import init_db, get_job_by_status, update_job_record
from core.scraper import fetch_and_store_jobs
from core.agent import (
    load_master_profile,
    score_job,
    tailor_resume,
    verify_tailored_resume,
)
from core.pdf_builder import build_resume_pdf

# Force working directory to D:\job-hunter-agent\backend
BACKEND_DIR = Path(__file__).resolve().parent
os.chdir(BACKEND_DIR)

load_dotenv()

MATCH_THRESHOLD = 75
MAX_FACT_CHECK_RETRIES = 2
MAX_CONSECUTIVE_503 = 5

# Keep False to process existing 'NEW' rows in SQLite first; set True for fresh scrapes
RUN_SCRAPER = False

RELEVANT_TITLE_KEYWORDS = (
    "ai",
    "ml",
    "machine learning",
    "data",
    "python",
    "nlp",
    "llm",
    "genai",
    "generative",
    "deep learning",
    "computer vision",
    "sdet",
    "automation",
    "qa",
    "test",
    "software engineer",
    "backend",
    "developer",
    "analyst",
    "scientist",
    "research",
)


def is_relevant_title(title: str) -> bool:
    """Fast local keyword check to skip non-tech roles before calling Gemini."""
    t = title.lower()
    return any(kw in t for kw in RELEVANT_TITLE_KEYWORDS)


def run_pipeline():
    print("=" * 60)
    print("🚀 STARTING JOB-HUNTER-AGENT (VERSION 1 CLI)")
    print("=" * 60)

    # 1. Initialize database & load verified MasterProfile
    init_db()
    profile = load_master_profile("data/master_profile.json")
    print(f"✅ Loaded master profile for: {profile.full_name}")

    # 2. Scrape job boards & store brand-new jobs in SQLite
    if RUN_SCRAPER:
        print("\n🔍 Scraping job boards...")
        new_count = fetch_and_store_jobs()
        print(f"📊 Newly added jobs in this run: {new_count}")
    else:
        print("\n⏭️ RUN_SCRAPER=False: Processing existing 'NEW' jobs in SQLite...")

    # 3. Fetch all pending 'NEW' jobs from SQLite
    pending_jobs = get_job_by_status("NEW")
    print(f"📋 Total 'NEW' jobs queued for evaluation: {len(pending_jobs)}")

    if not pending_jobs:
        print("😴 No pending jobs to evaluate. Exiting.")
        return

    consecutive_503_errors = 0

    # 4. Pre-filter -> Score -> Tailor -> Fact-Check -> HITL Review -> Build PDF
    for idx, job in enumerate(pending_jobs, start=1):
        print("\n" + "-" * 60)
        print(f"[{idx}/{len(pending_jobs)}] Evaluating: {job.title} @ {job.company} ({job.location})")

        if not job.description or len(job.description.strip()) < 50:
            print("⚠️ Skipping: Job description is empty or too short.")
            update_job_record(job.id, status="REJECTED")
            continue

        if not is_relevant_title(job.title):
            print(f"⏭️ Skipping non-matching title before API call: {job.title}")
            update_job_record(job.id, status="REJECTED")
            continue

        # Step A: Score Job Fit
        try:
            score_result = score_job(
                profile=profile,
                job_title=job.title,
                company=job.company,
                job_desc=job.description,
            )
            consecutive_503_errors = 0  # Reset counter on success
            time.sleep(2)  # Polite 2s pacing between API calls
        except Exception as e:
            err_msg = str(e)
            print(f"❌ Error scoring job (ID {job.id}): {err_msg}")
            if any(code in err_msg for code in ("503", "504", "UNAVAILABLE", "DEADLINE_EXCEEDED")):
                consecutive_503_errors += 1
                if consecutive_503_errors >= MAX_CONSECUTIVE_503:
                    print(
                        f"\n🛑 Stopping early: Gemini API returned {MAX_CONSECUTIVE_503} consecutive 503 overload errors."
                        "\n   Your remaining 'NEW' jobs are safely saved in data/jobs.db—run again in a few minutes."
                    )
                    break
            continue

        score = score_result.match_score
        print(f"🎯 Match Score: {score}/100 | Should Apply: {score_result.should_apply}")
        print(f"🧩 Missing Skills: {', '.join(score_result.missing_skills) or 'None'}")
        print(f"💡 Reasoning: {score_result.reasoning}")

        if score < MATCH_THRESHOLD or not score_result.should_apply:
            print(f"⏭️ Below threshold ({MATCH_THRESHOLD}). Marking as REJECTED.")
            update_job_record(
                job.id,
                status="REJECTED",
                match_score=score,
                score_json=score_result.model_dump_json(),
            )
            continue

        update_job_record(
            job.id,
            status="SCORED",
            match_score=score,
            score_json=score_result.model_dump_json(),
        )

        # Step B: Tailor Resume + Anti-Hallucination Fact-Checker Loop
        tailored_resume = None
        feedback = ""
        is_verified = False

        for attempt in range(1, MAX_FACT_CHECK_RETRIES + 2):
            print(f"✍️ Tailoring resume (Attempt {attempt})...")
            try:
                tailored_resume = tailor_resume(
                    profile=profile,
                    job_title=job.title,
                    company=job.company,
                    job_desc=job.description,
                    feedback=feedback,
                )
                time.sleep(2)
            except Exception as e:
                print(f"❌ Error tailoring resume: {e}")
                break

            print("🛡️ Running anti-hallucination fact-checker...")
            try:
                verification = verify_tailored_resume(
                    profile=profile,
                    tailored=tailored_resume,
                )
                time.sleep(2)
            except Exception as e:
                print(f"❌ Error during fact-check: {e}")
                break

            if verification.is_factual:
                print("✅ Fact-check PASSED: 100% faithful to MasterProfile.")
                is_verified = True
                break
            else:
                print(f"⚠️ Fact-check FAILED: {verification.hallucinated_claims}")
                feedback = verification.feedback_for_retry

        if not is_verified or tailored_resume is None:
            print("🚫 Failed factual verification after retries. Marking as REJECTED.")
            update_job_record(job.id, status="REJECTED")
            continue

        update_job_record(
            job.id,
            status="TAILORED",
            tailored_json=tailored_resume.model_dump_json(),
        )

        # Step C: Human-in-the-Loop (HITL) Terminal Review
        print("\n" + "*" * 60)
        print(f"🔥 HIGH MATCH FOUND: {job.title} @ {job.company} (Score: {score}/100)")
        print(f"🔗 Apply Link: {job.job_url}")
        print(f"\n📝 Tailored Summary:\n{tailored_resume.tailored_summary}")
        print(f"\n📧 Cold Email Subject: {tailored_resume.outreach_email_subject}")
        print(f"📧 Cold Email Body:\n{tailored_resume.outreach_email_body}")
        print("*" * 60)

        choice = input("\n👉 Generate 1-page tailored PDF resume for this job? [y/n]: ").strip().lower()

        if choice != "y":
            print("⏭️ Skipped by user. Marking as REJECTED.")
            update_job_record(job.id, status="REJECTED")
            continue

        # Step D: Build 1-Page PDF Resume
        try:
            pdf_path = build_resume_pdf(
                tailored_data=tailored_resume,
                company=job.company,
                job_title=job.title,
                linkedin_url=profile.linkedin_url or "https://linkedin.com/in/simaankhalifa",
                github_url=profile.github_url or "https://github.com/simaankhalifa",
                output_dir="output_resumes",
            )
            update_job_record(
                job.id,
                status="APPROVED",
                pdf_path=pdf_path,
            )
            print(f"\n🎉 PDF Generated Successfully: {pdf_path}")
            print(f"🔗 Apply directly here: {job.job_url}")
        except Exception as e:
            print(f"❌ Failed to generate PDF: {e}")

    print("\n" + "=" * 60)
    print("✅ PIPELINE RUN COMPLETE")
    print("=" * 60)


if __name__ == "__main__":
    run_pipeline()