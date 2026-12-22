from app.schemas.job_analysis import JobAnalysis
from app.services.job_skill_filter import clean_skills
from app.services.llm import analyze_job_description


def analyze_job_text(
    job_description: str,
) -> JobAnalysis:
    result = analyze_job_description(job_description)

    analysis = JobAnalysis.model_validate(result)
    analysis.skills = clean_skills(analysis.skills)
    return analysis
