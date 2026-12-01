import os
import re
from pathlib import Path
from jinja2 import Environment, FileSystemLoader
from weasyprint import HTML
from core.schemas import TailoredResumeResult


def _safe_filename(text: str) -> str:
    """Removes invalid Windows filename characters and replaces spaces with underscores."""
    cleaned = re.sub(r'[\\/*?:"<>|]', "", text).strip()
    return re.sub(r"\s+", "_", cleaned)


def build_resume_pdf(
    tailored_data: TailoredResumeResult,
    company: str,
    job_title: str,
    linkedin_url: str = "https://linkedin.com/in/simaankhalifa",
    github_url: str = "https://github.com/simaankhalifa",
    output_dir: str = "output_resumes",
) -> str:
    """
    Renders tailored resume data into templates/resume_template.html
    and saves a single-page PDF using WeasyPrint.
    """
    Path(output_dir).mkdir(parents=True, exist_ok=True)

    env = Environment(loader=FileSystemLoader("templates"))
    template = env.get_template("resume_template.html")

    html_content = template.render(
        linkedin_url=linkedin_url,
        github_url=github_url,
        tailored_summary=tailored_data.tailored_summary,
        tailored_experience=tailored_data.tailored_experience,
        tailored_projects=tailored_data.tailored_projects,
        tailored_skills=tailored_data.tailored_skills,
    )

    safe_company = _safe_filename(company) or "Company"
    safe_role = _safe_filename(job_title) or "Role"
    pdf_path = os.path.join(output_dir, f"Resume_{safe_company}_{safe_role}.pdf")

    HTML(string=html_content).write_pdf(pdf_path)
    return pdf_path