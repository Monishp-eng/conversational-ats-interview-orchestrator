from backend.agents.resume_screening.main import calculate_ats_match


JOB_DESCRIPTION = (
    "Python FastAPI Backend Developer with microservices, Docker, Kubernetes, "
    "PostgreSQL, and system design experience."
)


def test_ats_score_rewards_matching_required_skills():
    strong_resume = (
        "Python FastAPI Backend Developer with PostgreSQL, Docker, Kubernetes, "
        "microservices and system design experience. 5 years experience. "
        "Developed a microservices project using Python and FastAPI."
    )
    weak_resume = "Graphic designer with Figma and branding experience. 5 years experience."

    strong = calculate_ats_match(strong_resume, JOB_DESCRIPTION)
    weak = calculate_ats_match(weak_resume, JOB_DESCRIPTION)

    assert strong["ats_score"] > weak["ats_score"]
    assert strong["ats_score"] >= 80
    assert weak["ats_score"] < 15



def test_ats_score_identifies_missing_requirements():
    result = calculate_ats_match("Python FastAPI developer with 2 years experience.", JOB_DESCRIPTION)

    assert result["matched_skills"] == ["Python", "FastAPI"]
    assert {"Docker", "Kubernetes", "PostgreSQL", "Microservices", "System design"}.issubset(
        result["missing_skills"]
    )
    assert result["ats_score"] != 70.0
