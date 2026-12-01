from typing import List, Optional
from pydantic import Field, BaseModel


# 1. MASTER PROFILE SCHEMAS (Your Truth - matches data/master_profile.json)

class ExperienceItem(BaseModel):
    role: str
    company: str
    duration: str
    bullets: List[str]


class ProjectItem(BaseModel):
    name: str
    url: Optional[str] = None
    tech_stack: List[str]
    bullets: List[str]


class MasterProfile(BaseModel):
    full_name: str
    email: str
    phone: str
    location: str
    linkedin_url: Optional[str] = None
    github_url: Optional[str] = None
    summary: str
    skills: List[str]
    experience: List[ExperienceItem]
    projects: List[ProjectItem]
    education: List[str]
    courses: List[str] = Field(default_factory=list)


# 2. JOB SCORING SCHEMA (STEP 2 OUTPUT)

class jobScoreResult(BaseModel):
    match_score: int = Field(
        ge=0,
        le=100,
        description="Fit score from 0 to 100 comparing the candidate's profile to the job description."
    )
    should_apply: bool = Field(
        description="True if match_score >= 75 and the candidate meets core role requirements."
    )
    mactching_skills: List[str] = Field(
        default_factory=list,
        description="Skills present in both the job description and the candidate's MasterProfile."
    )
    missing_skills: List[str] = Field(
        default_factory=list,
        description="Important skills requested in the job description that the candidate does NOT have."
    )
    ats_keywords: List[str] = Field(
        default_factory=list,
        description="Top 5-8 exact keywords/phrases from the job post that should be highlighted in the resume."
    )
    reasoning: str = Field(
        description="2-sentence plain-English explanation of why this score was given."
    )


# 3. RESUME TAILORING SCHEMA (STEP 3 OUTPUT - matches resume_template.html)

class TailoredProjectItem(BaseModel):
    title: str = Field(
        description="Exact project name from MasterProfile."
    )
    url: Optional[str] = Field(
        default="",
        description="Exact GitHub or live URL from MasterProfile."
    )
    problem: str = Field(
        description="1 concise sentence describing the problem solved."
    )
    approach: str = Field(
        description="1-2 concise sentences explaining the technical approach."
    )
    outcome_tools: str = Field(
        description="Metrics/results achieved followed by 'Tools: ...' using only verified tools."
    )


class SkillsCategories(BaseModel):
    languages: str = Field(
        description="Comma-separated programming languages from MasterProfile (e.g., Python, SQL)."
    )
    ml_ds_frameworks: str = Field(
        description="Comma-separated ML/DS libraries from MasterProfile relevant to the job."
    )
    tools_platforms: str = Field(
        description="Comma-separated tools, databases, and cloud/deployment platforms from MasterProfile."
    )
    other: str = Field(
        description="Comma-separated other relevant skills from MasterProfile."
    )


class TailoredResumeResult(BaseModel):
    tailored_summary: str = Field(
        description="Rewritten 3-4 line professional summary aligned with the target role."
    )
    tailored_skills: SkillsCategories = Field(
        description="Candidate's verified skills grouped into the 4 exact resume categories."
    )
    tailored_experience: List[ExperienceItem] = Field(
        description="Experience entries with bullets rephrased to emphasize matching ATS keywords."
    )
    tailored_projects: List[TailoredProjectItem] = Field(
        description="Top 3 most relevant projects formatted into Problem, Approach, and Outcome/Tools."
    )
    outreach_email_subject: str = Field(
        description="Short, professional subject line for a cold email to recruiter or hiring manager."
    )
    outreach_email_body: str = Field(
        description="Concise 5-6 sentence outreach email connecting candidate projects to the company needs."
    )


# 4. ANTI-HALLUCINATION SCHEMA (STEP 4 GATE)

class FactCheckResult(BaseModel):
    is_factual: bool = Field(
        description="True ONLY if 100% of tools, metrics, roles, and claims exist in the Master Profile."
    )
    hallucinated_claims: List[str] = Field(
        default_factory=list,
        description="Exact list of any invented skills, tools, numbers, or fake experience found in the tailored draft."
    )
    feedback_for_retry: str = Field(
        default="",
        description="Instructions telling the tailor agent what to remove if is_factual is False."
    )