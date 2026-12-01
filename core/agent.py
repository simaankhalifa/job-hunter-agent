import os
from dotenv import load_dotenv
from google import genai
from google.genai import types
from core.schemas import (
    MasterProfile,
    jobScoreResult,
    TailoredResumeResult,
    FactCheckResult,
)

load_dotenv()

# 60-second timeout per request
client = genai.Client(http_options=types.HttpOptions(timeout=60_000))

MODELS_TO_TRY = [
    "gemini-3.8-flash",
    "gemini-3.5-flash-lite",
]


def load_master_profile(path: str = "data/master_profile.json") -> MasterProfile:
    with open(path, "r", encoding="utf-8") as f:
        return MasterProfile.model_validate_json(f.read())


def _generate_with_fallback(prompt: str, schema, temperature: float):
    """Calls Gemini with minimal thinking overhead and falls back on 503/504 errors."""
    last_error = None
    for model_name in MODELS_TO_TRY:
        try:
            config_kwargs = {
                "response_mime_type": "application/json",
                "response_schema": schema,
                "temperature": temperature,
            }
            # Keep reasoning minimal on 3.8-flash so structured JSON returns in 2-4s without 504 timeouts
            if "3.8" in model_name:
                config_kwargs["thinking_config"] = types.ThinkingConfig(
                    thinking_level="minimal"
                )

            return client.models.generate_content(
                model=model_name,
                contents=prompt,
                config=types.GenerateContentConfig(**config_kwargs),
            )
        except Exception as e:
            last_error = e
            err_msg = str(e)
            if any(code in err_msg for code in ("503", "504", "UNAVAILABLE", "DEADLINE_EXCEEDED")):
                print(f"⚠️ {model_name} slow/overloaded ({err_msg[:35]}...). Switching to next model...")
                continue
            raise
    raise last_error


# STEP 1: SCORE JOB FIT (0-100)
def score_job(profile: MasterProfile, job_title: str, company: str, job_desc: str) -> jobScoreResult:
    """Evaluates how well your master profile matches a specific job posting."""
    # Trim ultra-long scraped descriptions to 6,000 chars to prevent latency spikes
    clean_desc = job_desc[:6000]

    prompt = f"""
You are an expert technical recruiter. Compare the candidate's verified profile against the job description.
Be strict and realistic. Only count skills and experiences explicitly present in the candidate's profile.

CANDIDATE PROFILE:
{profile.model_dump_json(indent=2)}

TARGET JOB:
TITLE: {job_title} at {company}
Description:
{clean_desc}
"""
    response = _generate_with_fallback(prompt, jobScoreResult, temperature=0.1)
    return jobScoreResult.model_validate_json(response.text)


# STEP 2: TAILOR RESUME BULLETS
def tailor_resume(
    profile: MasterProfile,
    job_title: str,
    company: str,
    job_desc: str,
    feedback: str = "",
) -> TailoredResumeResult:
    """Rewrites summary, categorizes skills, and formats top 3 projects into Problem/Approach/Outcome."""
    retry_note = f"\nPREVIOUS DRAFT FAILED FACT-CHECK. FIX THIS:\n{feedback}\n" if feedback else ""
    clean_desc = job_desc[:6000]

    prompt = f"""
You are a precision resume writer. Tailor the candidate's resume for the target job below so it fits cleanly on ONE page.
{retry_note}
STRICT RULES:
1. Use ONLY facts, metrics, tools, companies, dates, URLs, and projects present in the CANDIDATE PROFILE.
2. NEVER invent new metrics, degrees, job titles, or tools the candidate has not used.
3. Keep `tailored_summary` to 3-4 concise lines aligned with the target role.
4. Keep exact `role`, `company`, and `duration` in `tailored_experience`, refining bullets to highlight matching ATS keywords honestly.
5. Select ONLY the TOP 3 most relevant projects from `projects` (do NOT include all 4, to keep the resume 1 page). Keep each project's exact `name` (as `title`) and `url`, and rewrite its details into concise `problem`, `approach`, and `outcome_tools` (metrics + 'Tools: ...').
6. Organize ONLY verified skills from the profile into the 4 categories: `languages`, `ml_ds_frameworks`, `tools_platforms`, and `other`.

CANDIDATE PROFILE:
{profile.model_dump_json(indent=2)}

TARGET JOB:
Title: {job_title} at {company}
Description:
{clean_desc}
"""
    response = _generate_with_fallback(prompt, TailoredResumeResult, temperature=0.2)
    return TailoredResumeResult.model_validate_json(response.text)


# STEP 3: ANTI-HALLUCINATION FACT CHECKER
def verify_tailored_resume(
    profile: MasterProfile, tailored: TailoredResumeResult
) -> FactCheckResult:
    """Audits the AI-tailored resume against the original MasterProfile to catch any fake claims."""
    prompt = f"""
You are a strict compliance auditor. Compare the TAILORED RESUME against the ORIGINAL MASTER PROFILE.
Check every single skill, tool, metric, date, company name, URL, and claim in the tailored resume.
Note: Rephrasing verified bullets into Problem / Approach / Outcome format is allowed as long as all facts, tools, and metrics exist in the Original Master Profile.
IF ANY detail was invented, exaggerated, or is missing from the original profile, set is_factual to false and list it.

ORIGINAL MASTER PROFILE:
{profile.model_dump_json(indent=2)}

TAILORED RESUME (TO AUDIT):
{tailored.model_dump_json(indent=2)}
"""
    response = _generate_with_fallback(prompt, FactCheckResult, temperature=0.0)
    return FactCheckResult.model_validate_json(response.text)