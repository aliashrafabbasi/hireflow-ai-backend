from app.schemas.job_analysis import JobAnalysis


def test_plain_string_skills_are_accepted():
    result = JobAnalysis.model_validate({"skills": ["Python", "Docker"]})
    assert [s.name for s in result.skills] == ["Python", "Docker"]
    assert all(s.source == "stated" and s.importance == "required" for s in result.skills)


def test_bad_labels_fall_back_to_safe_defaults_and_empty_names_are_dropped():
    result = JobAnalysis.model_validate(
        {
            "skills": [
                {"name": "BLS certification", "source": "INFERRED", "importance": "bonus"},
                {"name": "  "},
                {"nothing": 1},
            ]
        }
    )
    assert len(result.skills) == 1
    assert result.skills[0].source == "inferred"
    assert result.skills[0].importance == "required"
