import random
import time
from typing import Dict, List
from jobspy import scrape_jobs
from core.database import add_new_job

# 1. Roles you want to target
TARGET_ROLES: List[str] = [
    "AI ML Engineer",
    "Applied AI Engineer",
    "Data Scientist",
    "Junior Data Scientist",
    "Machine Learning Engineer",
    "Generative AI Developer",
]

# 2. Regions with their matching job boards and country_indeed codes
SEARCH_TARGETS: List[Dict] = [
    {
        "location": "Bengaluru, India",
        "country_indeed": "India",
        "sites": ["linkedin", "indeed", "naukri", "glassdoor"],
    },
    {
        "location": "Hyderabad, India",
        "country_indeed": "India",
        "sites": ["linkedin", "indeed", "naukri"],
    },
    {
        "location": "Dubai, United Arab Emirates",
        "country_indeed": "United Arab Emirates",
        "sites": ["linkedin", "indeed", "bayt"],  # Bayt is the top Gulf/UAE board
    },
    {
        "location": "Riyadh, Saudi Arabia",
        "country_indeed": "Saudi Arabia",
        "sites": ["linkedin", "indeed", "bayt"],
    },
]


def fetch_and_store_jobs(
    roles: List[str] = TARGET_ROLES,
    targets: List[Dict] = SEARCH_TARGETS,
    results_wanted: int = 1,
    hours_old: int = 72,
) -> int:
    """Loops across multiple roles and India/Gulf locations and saves unique jobs with polite delays."""
    total_new_count = 0

    for target_idx, target in enumerate(targets):
        search_location = target["location"]
        country = target["country_indeed"]
        sites = target["sites"]

        for role_idx, role in enumerate(roles):
            print(f"Scraping {role} in {search_location} via {sites}...")
            try:
                jobs_df = scrape_jobs(
                    site_name=sites,
                    search_term=role,
                    location=search_location,
                    results_wanted=results_wanted,
                    hours_old=hours_old,
                    country_indeed=country,
                    linkedin_fetch_description=True,
                )
            except Exception as e:
                print(f"-> Warning: Scrape failed for '{role}' in '{search_location}': {e}")
                time.sleep(random.uniform(8.0, 12.0))
                continue

            if jobs_df is None or jobs_df.empty:
                print("-> No jobs found.")
            else:
                batch_new = 0
                for _, row in jobs_df.iterrows():
                    title = str(row.get("title") or "").strip()
                    company = str(row.get("company") or "").strip()
                    job_location = str(row.get("location") or search_location).strip()
                    job_url = str(row.get("job_url") or "").strip()
                    description = str(row.get("description") or "").strip()

                    if not title or title.lower() == "nan" or not description or description.lower() == "nan":
                        continue

                    saved = add_new_job(
                        title=title,
                        company=company or "Unknown Company",
                        location=job_location,
                        job_url=job_url,
                        description=description,
                    )

                    if saved:
                        batch_new += 1
                        total_new_count += 1

                print(f"Found {len(jobs_df)} listings | {batch_new} new jobs saved.")

            # Polite randomized pause between role searches (skip after the very last search)
            is_last_target = target_idx == len(targets) - 1
            is_last_role = role_idx == len(roles) - 1
            if not (is_last_target and is_last_role):
                pause_seconds = random.uniform(5.0, 10.0)
                print(f"⏳ Pausing {pause_seconds:.1f}s to avoid rate limits...")
                time.sleep(pause_seconds)

        # Extra cooldown between cities
        if target_idx < len(targets) - 1:
            city_cooldown = random.uniform(10.0, 15.0)
            print(f"🌍 City cooldown: waiting {city_cooldown:.1f}s before next region...\n")
            time.sleep(city_cooldown)

    print(f"\nTotal brand-new jobs saved across all searches: {total_new_count}")
    return total_new_count