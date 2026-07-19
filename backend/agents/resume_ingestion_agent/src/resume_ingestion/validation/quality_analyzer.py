import re
from resume_ingestion.models.candidate_profile import CandidateProfile
from resume_ingestion.config.settings import Settings
from resume_ingestion.models.screening import ResumeQualityAnalysis, QualityCategoryScores

class QualityAnalyzer:
    def __init__(self, settings: Settings):
        self.settings = settings
        self.weights = settings.quality_weights

    def analyze(self, profile: CandidateProfile, resume_text: str) -> ResumeQualityAnalysis:
        # formatting consistency (10%)
        # check if date ranges are consistently formatted like YYYY-MM or YYYY
        dates = re.findall(r'\b\d{4}-\d{2}\b|\b\d{4}\b', resume_text)
        date_consistency = 100.0 if len(dates) > 0 else 50.0
        
        # section organization (10%)
        # rule: presence of standard sections
        has_exp = len(profile.experience) > 0
        has_edu = len(profile.education) > 0
        has_skills = len(profile.skills.technical) > 0 or len(profile.skills.soft) > 0
        has_contact = bool(profile.contact_info.email or profile.contact_info.phone)
        org_score = (sum([has_exp, has_edu, has_skills, has_contact]) / 4.0) * 100.0

        # contact info completeness (15%)
        contact_score = 0.0
        if profile.personal_info.full_name: contact_score += 30.0
        if profile.contact_info.email: contact_score += 30.0
        if profile.contact_info.phone: contact_score += 25.0
        if profile.contact_info.linkedin or profile.contact_info.github: contact_score += 15.0

        # education completeness (15%)
        if not profile.education:
            edu_score = 0.0
        else:
            edu_scores = []
            for edu in profile.education:
                item_score = 0.0
                if edu.institution: item_score += 40.0
                if edu.degree: item_score += 30.0
                if edu.start_date or edu.end_date: item_score += 20.0
                edu_scores.append(item_score)
            edu_score = sum(edu_scores) / len(edu_scores)

        # experience completeness (20%)
        if not profile.experience:
            exp_score = 0.0
        else:
            exp_scores = []
            for exp in profile.experience:
                item_score = 0.0
                if exp.company: item_score += 30.0
                if exp.title: item_score += 30.0
                if exp.start_date or exp.end_date: item_score += 20.0
                if exp.description: item_score += 20.0
                exp_scores.append(item_score)
            exp_score = sum(exp_scores) / len(exp_scores)

        # skills coverage (15%)
        total_skills = len(profile.skills.technical) + len(profile.skills.soft) + len(profile.skills.frameworks) + len(profile.skills.tools)
        skills_score = min(100.0, (total_skills / 10.0) * 100.0) if total_skills > 0 else 0.0

        # project quality (5%)
        if not profile.projects:
            proj_score = 50.0  # neutral if none, since projects are optional
        else:
            proj_scores = []
            for p in profile.projects:
                item_score = 0.0
                if p.name: item_score += 40.0
                if p.description: item_score += 40.0
                if p.technologies: item_score += 20.0
                proj_scores.append(item_score)
            proj_score = sum(proj_scores) / len(proj_scores)

        # achievement visibility (5%)
        # look for achievements list or keywords like "award", "scholarship", "first place", or metrics like "%" or "$" in description
        has_ach = len(profile.achievements) > 0
        has_metrics = len(re.findall(r'\b\d+%\b|\$\d+|\b\d+\s*(?:million|thousand|percent|users|speedup)\b', resume_text.lower())) > 0
        ach_score = 100.0 if (has_ach or has_metrics) else 50.0

        # resume structure (3%)
        # balanced sections: check word count. If word count is between 300 and 1500 words, optimal structure
        word_count = len(re.findall(r'\b\w+\b', resume_text))
        if 400 <= word_count <= 1200:
            struct_score = 100.0
        elif 200 <= word_count <= 2000:
            struct_score = 75.0
        else:
            struct_score = 40.0

        # overall presentation (2%)
        # no overly long words or repetitive characters, ratio of letters to special chars
        special_char_ratio = len(re.findall(r'[^a-zA-Z0-9\s]', resume_text)) / max(1, len(resume_text))
        presentation_score = 100.0 if special_char_ratio < 0.15 else 60.0

        cat_scores = {
            "formatting_consistency": date_consistency,
            "section_organization": org_score,
            "contact_info_completeness": contact_score,
            "education_completeness": edu_score,
            "experience_completeness": exp_score,
            "skills_coverage": skills_score,
            "project_quality": proj_score,
            "achievement_visibility": ach_score,
            "resume_structure": struct_score,
            "overall_presentation": presentation_score
        }

        # Calculate overall weighted score
        overall = (
            cat_scores["formatting_consistency"] * self.weights.formatting_consistency +
            cat_scores["section_organization"] * self.weights.section_organization +
            cat_scores["contact_info_completeness"] * self.weights.contact_info_completeness +
            cat_scores["education_completeness"] * self.weights.education_completeness +
            cat_scores["experience_completeness"] * self.weights.experience_completeness +
            cat_scores["skills_coverage"] * self.weights.skills_coverage +
            cat_scores["project_quality"] * self.weights.project_quality +
            cat_scores["achievement_visibility"] * self.weights.achievement_visibility +
            cat_scores["resume_structure"] * self.weights.resume_structure +
            cat_scores["overall_presentation"] * self.weights.overall_presentation
        )

        weighted_breakdown = {
            "formatting_consistency": cat_scores["formatting_consistency"] * self.weights.formatting_consistency,
            "section_organization": cat_scores["section_organization"] * self.weights.section_organization,
            "contact_info_completeness": cat_scores["contact_info_completeness"] * self.weights.contact_info_completeness,
            "education_completeness": cat_scores["education_completeness"] * self.weights.education_completeness,
            "experience_completeness": cat_scores["experience_completeness"] * self.weights.experience_completeness,
            "skills_coverage": cat_scores["skills_coverage"] * self.weights.skills_coverage,
            "project_quality": cat_scores["project_quality"] * self.weights.project_quality,
            "achievement_visibility": cat_scores["achievement_visibility"] * self.weights.achievement_visibility,
            "resume_structure": cat_scores["resume_structure"] * self.weights.resume_structure,
            "overall_presentation": cat_scores["overall_presentation"] * self.weights.overall_presentation
        }

        return ResumeQualityAnalysis(
            overall_score=min(100.0, max(0.0, overall)),
            category_scores=QualityCategoryScores(**cat_scores),
            weighted_breakdown=weighted_breakdown
        )
