from app.schemas.job_analysis import SkillItem
from app.services.job_skill_filter import MAX_INFERRED_REQUIRED, clean_skills


def S(name, source="inferred", importance="required"):
    return SkillItem(name=name, source=source, importance=importance)


def names(items):
    return [i.name for i in items]


def test_ai_made_credentials_and_soft_skills_are_dropped():
    out = clean_skills(
        [
            S("Registered Nurse (RN) license"),
            S("Bachelor of Science in Nursing (BSN)"),
            S("CPA certification"),
            S("Knowledge of GAAP"),
            S("Effective communication skills"),
            S("Team collaboration"),
            S("Attention to detail"),
            S("Medication administration"),
            S("Proficiency in Microsoft Excel"),
        ]
    )
    assert names(out) == ["Medication administration", "Proficiency in Microsoft Excel"]


def test_years_of_experience_are_never_skills_even_when_stated():
    out = clean_skills(
        [
            S("2+ years backend development experience", "stated"),
            S("5 years experience in digital marketing", "stated"),
            S("SEO", "stated"),
        ]
    )
    assert names(out) == ["SEO"]


def test_stated_credentials_and_soft_skills_are_kept():
    out = clean_skills(
        [
            S("Safety certification", "stated"),
            S("Bachelor's degree in Accounting", "stated"),
            S("Strong communication skills", "stated"),
        ]
    )
    assert len(out) == 3


def test_marketing_analytics_is_not_mistaken_for_a_soft_skill():
    assert names(clean_skills([S("Marketing analytics"), S("Google Analytics")])) == [
        "Marketing analytics",
        "Google Analytics",
    ]


def test_too_many_inferred_required_are_demoted():
    items = [S(f"Skill {i}") for i in range(9)] + [S("Stated one", "stated")]
    out = clean_skills(items)
    inferred_required = [i for i in out if i.source == "inferred" and i.importance == "required"]
    assert len(inferred_required) == MAX_INFERRED_REQUIRED
    assert next(i for i in out if i.name == "Stated one").importance == "required"


def test_never_returns_an_empty_list_when_everything_is_filtered():
    assert names(clean_skills([S("CPA certification")])) == ["CPA certification"]
