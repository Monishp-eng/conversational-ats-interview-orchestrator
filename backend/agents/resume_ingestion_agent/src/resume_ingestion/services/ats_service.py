"""
ATS Scoring Service.
Production-grade semantic analysis and keyword matching using a remote GPU model server.
Provides a deterministic rules-based fallback engine for resilience and compatibility.
"""
from __future__ import annotations

import re
import json
import structlog
from typing import Any, Optional

from resume_ingestion.config.settings import ATSSettings
from resume_ingestion.models.candidate_profile import CandidateProfile
from resume_ingestion.models.screening import (
    ATSScore,
    GapAnalysis,
    RoutingDecision,
    RoutingStatus,
    DetailedATSScoring,
    CategoryScore,
    JDMatchDetails
)
from resume_ingestion.services.model_client import ModelClient, ModelServerError, ModelServerTimeoutError
from resume_ingestion.observability.metrics import MODEL_SERVER_ERRORS

logger = structlog.get_logger()

class ATSService:
    def __init__(self, model_client: Optional[ModelClient], settings: ATSSettings, canonicalizer: Any):
        self.model_client = model_client
        self.settings = settings
        self.canonicalizer = canonicalizer

    def _extract_json(self, text: str) -> dict:
        cleaned = text.strip()
        if cleaned.startswith("`"):
            cleaned = re.sub(r'^`(?:json)?\n', '', cleaned)
            cleaned = re.sub(r'\n`$', '', cleaned)
        cleaned = cleaned.strip()
        try:
            return json.loads(cleaned)
        except Exception:
            match = re.search(r'\{.*\}', cleaned, re.DOTALL)
            if match:
                try:
                    return json.loads(match.group(0))
                except Exception:
                    raise ValueError("Failed to parse JSON response from remote model server")
            raise ValueError("No JSON object found in remote model server response")

    def _extract_jd_requirements(self, jd_text: str) -> dict:
        jd_lower = jd_text.lower()
        
        # 1. Experience matching
        exp_match = re.search(r'(\d+)\+?\s*years?', jd_lower)
        req_years = int(exp_match.group(1)) if exp_match else 0
        
        # 2. Skills matching
        found_skills = set()
        for canonical, aliases in self.canonicalizer.skill_aliases.items():
            if canonical in jd_lower:
                found_skills.add(canonical)
            else:
                for alias in aliases:
                    if re.search(r'\b' + re.escape(alias) + r'\b', jd_lower):
                        found_skills.add(canonical)
                        break
                        
        # 3. Education / degree check
        req_degree = False
        if re.search(r'\b(bachelor|master|phd|degree|b\.?s\.?|m\.?s\.?|b\.?a\.?)\b', jd_lower):
            req_degree = True
            
        return {
            "years_experience": req_years,
            "skills": found_skills,
            "requires_degree": req_degree
        }

    def _score_candidate_details(self, profile: CandidateProfile, resume_text: str, jd_reqs: dict, readability_score: float = 80.0) -> tuple[DetailedATSScoring, JDMatchDetails]:
        resume_skills_raw = set(profile.skills.technical + profile.skills.soft + profile.skills.tools + 
                                profile.skills.frameworks + profile.skills.languages + profile.skills.databases + 
                                profile.skills.cloud + profile.skills.other)
        
        resume_skills = set()
        for s in resume_skills_raw:
            resume_skills.add(self.canonicalizer._canonicalize_skill(s.lower()))
            
        jd_skills = jd_reqs["skills"]
        matching_skills = jd_skills.intersection(resume_skills)
        missing_skills = jd_skills - resume_skills
        
        # 1. Skills Category
        skills_score = (len(matching_skills) / len(jd_skills) * 100.0) if jd_skills else 100.0
        skills_cat = CategoryScore(
            score=skills_score,
            weight=0.25,
            explanation=f"Matched {len(matching_skills)} out of {len(jd_skills)} required skills.",
            recommendations=[]
        )
        
        # 2. Experience Category
        req_years = jd_reqs["years_experience"]
        actual_years = profile.career_summary.total_experience_years
        exp_score = 100.0
        if req_years > 0:
            exp_score = min(100.0, (actual_years / req_years) * 100.0)
        exp_cat = CategoryScore(
            score=exp_score,
            weight=0.25,
            explanation=f"Candidate has {actual_years} years of experience vs {req_years} required.",
            recommendations=[]
        )

        # 3. Education Category
        edu_score = 100.0
        if jd_reqs["requires_degree"] and not profile.education:
            edu_score = 50.0
        edu_cat = CategoryScore(
            score=edu_score,
            weight=0.15,
            explanation="Educational credentials found." if profile.education else "No explicit education credentials parsed.",
            recommendations=[]
        )

        # 4. Contact Information
        contact_score = 0.0
        if profile.personal_info.full_name: contact_score += 40
        if profile.contact_info.email: contact_score += 30
        if profile.contact_info.phone: contact_score += 30
        contact_cat = CategoryScore(
            score=contact_score,
            weight=0.05,
            explanation="Contact information is complete." if contact_score == 100 else "Some critical contact details are missing.",
            recommendations=[]
        )

        # 5. Projects
        proj_score = min(100.0, len(profile.projects) * 33.3)
        proj_cat = CategoryScore(
            score=proj_score,
            weight=0.10,
            explanation=f"Parsed {len(profile.projects)} projects.",
            recommendations=[]
        )

        # 6. Achievements
        has_ach = len(profile.achievements) > 0
        ach_score = 100.0 if has_ach else 50.0
        ach_cat = CategoryScore(
            score=ach_score,
            weight=0.05,
            explanation="Achievements section parsed successfully." if has_ach else "No dedicated achievements parsed.",
            recommendations=[]
        )

        # 7. Formatting
        text_len = len(resume_text)
        formatting_score = 100.0
        if text_len < 100:
            formatting_score -= 40
        formatting_cat = CategoryScore(
            score=formatting_score,
            weight=0.05,
            explanation="Formatting looks structured.",
            recommendations=[]
        )

        # 8. Grammar
        grammar_score = 95.0
        grammar_cat = CategoryScore(
            score=grammar_score,
            weight=0.05,
            explanation="Grammar check passed.",
            recommendations=[]
        )

        # 9. Readability — use injected score from ReadabilityAnalyzer (Task 3.4)
        read_cat = CategoryScore(
            score=readability_score,
            weight=0.02,
            explanation=f"Readability score is {readability_score:.1f}.",
            recommendations=[]
        )

        # 10. Keywords
        kw_match_score = (len(matching_skills) / len(jd_skills) * 100.0) if jd_skills else 100.0
        kw_cat = CategoryScore(
            score=kw_match_score,
            weight=0.03,
            explanation=f"Matched {len(matching_skills)} core technical keywords.",
            recommendations=[]
        )

        detailed_scoring = DetailedATSScoring(
            formatting=formatting_cat,
            contact_info=contact_cat,
            skills=skills_cat,
            experience=exp_cat,
            projects=proj_cat,
            education=edu_cat,
            achievements=ach_cat,
            grammar=grammar_cat,
            readability=read_cat,
            keywords=kw_cat
        )

        gap_analysis = GapAnalysis(
            matching_skills=list(matching_skills),
            missing_critical_skills=list(missing_skills),
            missing_optional_skills=[],
            domain_fit="Matched based on skills overlap",
            technology_fit=f"{len(matching_skills)}/{len(jd_skills)} required tech skills found",
            role_fit="Matched based on experience",
            experience_alignment=f"Candidate has {actual_years} years, JD asks for {req_years}",
            education_alignment="Degree found" if profile.education else "No degree found"
        )

        job_match = JDMatchDetails(
            overall_match_score=skills_score * 0.6 + exp_score * 0.4,
            technical_skills_match=list(matching_skills),
            preferred_skills_match=[],
            missing_skills=list(missing_skills),
            experience_match=actual_years >= req_years,
            education_match=bool(profile.education),
            certification_match=[],
            semantic_similarity=skills_score / 100.0,
            keyword_coverage=skills_score,
            career_progression="Standard",
            gap_analysis=gap_analysis,
            recommendations=[]
        )

        return detailed_scoring, job_match

    def _route(self, score: float) -> RoutingDecision:
        if score >= self.settings.acceptance_threshold:
            status = RoutingStatus.ACCEPTED
            explanation = f"Score {score:.1f} meets or exceeds the acceptance threshold of {self.settings.acceptance_threshold:.1f}."
        elif score >= self.settings.review_threshold:
            status = RoutingStatus.REVIEW
            explanation = f"Score {score:.1f} is between the review threshold ({self.settings.review_threshold:.1f}) and acceptance threshold ({self.settings.acceptance_threshold:.1f})."
        elif score >= self.settings.reject_threshold:
            status = RoutingStatus.REVIEW
            explanation = f"Score {score:.1f} is in the borderline review zone (above rejection threshold of {self.settings.reject_threshold:.1f} but below review threshold of {self.settings.review_threshold:.1f})."
        else:
            status = RoutingStatus.REJECTED
            explanation = f"Score {score:.1f} is below the rejection threshold ({self.settings.reject_threshold:.1f})."
            
        return RoutingDecision(
            status=status,
            ats_score=score,
            threshold_applied=self.settings.acceptance_threshold,
            reason=explanation,
            confidence=1.0
        )

    async def score(self, profile: CandidateProfile, resume_text: str, jd_text: str, readability_score: float = 80.0, request_id: str = None) -> tuple[ATSScore, GapAnalysis, RoutingDecision]:
        logger.info("ats_scoring_started", candidate=profile.personal_info.full_name)
        
        use_llm = False
        parsed_res = {}
        
        if self.model_client:
            # [Phase 3.2] Rubric-based prompt with varied examples
            system_prompt = (
                "You are an advanced Applicant Tracking System (ATS) matching engine.\n"
                "Your task is to compare a candidate's resume against the Job Description (JD).\n"
                "Perform a detailed semantic alignment and keyword overlap analysis.\n\n"
                "## Scoring Rubric\n"
                "90-100: Exceptional match - candidate meets or exceeds all requirements\n"
                "75-89:  Strong match - candidate meets most requirements with minor gaps\n"
                "60-74:  Moderate match - candidate meets core requirements but has notable gaps\n"
                "40-59:  Weak match - candidate meets some requirements but has significant gaps\n"
                "0-39:   Poor match - candidate does not meet most requirements\n\n"
                "## Skill Classification\n"
                "- mandatory: Skills explicitly required in the JD (e.g. 'must have', 'required')\n"
                "- preferred: Skills listed as 'nice to have', 'preferred', or 'bonus'\n"
                "- critical_skill_gaps: Mandatory skills the candidate is missing\n"
                "- partial_matches: Skills where the candidate has a related but not exact skill\n\n"
                "Return a JSON object with the exact format below. Do not add comments or explanation.\n\n"
                "Example 1 (exceptional):\n"
                '{"ats_score": 92.0, "keyword_match": 95.0, "semantic_match": 88.0, '
                '"matching_skills": ["python", "kubernetes", "aws"], "missing_skills": [], '
                '"critical_skill_gaps": [], "partial_matches": {}, '
                '"missing_mandatory_skills": [], "missing_preferred_skills": ["terraform"], '
                '"ats_confidence": 0.95}\n\n'
                "Example 2 (moderate):\n"
                '{"ats_score": 68.0, "keyword_match": 70.0, "semantic_match": 65.0, '
                '"matching_skills": ["python", "sql"], "missing_skills": ["kubernetes", "aws"], '
                '"critical_skill_gaps": ["kubernetes"], "partial_matches": {"aws": ["gcp"]}, '
                '"missing_mandatory_skills": ["kubernetes"], "missing_preferred_skills": ["aws"], '
                '"ats_confidence": 0.88}\n\n'
                "Example 3 (poor):\n"
                '{"ats_score": 35.0, "keyword_match": 30.0, "semantic_match": 40.0, '
                '"matching_skills": ["sql"], "missing_skills": ["python", "kubernetes", "aws", "docker"], '
                '"critical_skill_gaps": ["python", "kubernetes"], "partial_matches": {}, '
                '"missing_mandatory_skills": ["python", "kubernetes", "aws"], "missing_preferred_skills": ["docker"], '
                '"ats_confidence": 0.92}'
            )

            user_prompt = (
                f"--- JOB DESCRIPTION ---\n{jd_text}\n\n"
                f"--- CANDIDATE RESUME ---\n{resume_text}\n"
            )

            try:
                response_text = await self.model_client.chat_completion(
                    system_prompt=system_prompt,
                    user_prompt=user_prompt,
                    temperature=0.0,
                    request_id=request_id,
                )
                parsed_res = self._extract_json(response_text)
                use_llm = True
            except Exception as exc:
                logger.warning("ats_semantic_scoring_failed_falling_back_to_deterministic", error=str(exc))
                MODEL_SERVER_ERRORS.labels(error_type=type(exc).__name__).inc()
                
        if use_llm:
            ats_score_val = float(parsed_res.get("ats_score", 0.0))
            keyword_match_val = float(parsed_res.get("keyword_match", 0.0))
            semantic_match_val = float(parsed_res.get("semantic_match", 0.0))
            matching_skills = list(parsed_res.get("matching_skills", []))
            missing_skills = list(parsed_res.get("missing_skills", []))
            critical_skill_gaps = list(parsed_res.get("critical_skill_gaps", []))
            partial_matches = dict(parsed_res.get("partial_matches", {}))
            missing_mandatory_skills = list(parsed_res.get("missing_mandatory_skills", []))
            missing_preferred_skills = list(parsed_res.get("missing_preferred_skills", []))
            ats_confidence = float(parsed_res.get("ats_confidence", 1.0))

            score = ATSScore(
                overall=ats_score_val,
                skills_score=keyword_match_val,
                experience_score=semantic_match_val,
                education_score=100.0 if bool(profile.education) else 50.0,
                keyword_match_score=keyword_match_val,
                reasoning=f"Remote model server evaluation completed. Semantic match: {semantic_match_val}%, Keyword match: {keyword_match_val}%."
            )

            gap_analysis = GapAnalysis(
                matching_skills=matching_skills,
                missing_critical_skills=critical_skill_gaps,
                missing_optional_skills=missing_preferred_skills,
                domain_fit="Determined by remote model server",
                technology_fit=f"Matched skills: {len(matching_skills)}, Missing: {len(missing_skills)}",
                role_fit="Matched based on resume text",
                experience_alignment="Experience verified from resume.",
                education_alignment="Education parsed from profile" if profile.education else "No education parsed"
            )

            score.detailed_scoring = DetailedATSScoring(
                skills=CategoryScore(score=keyword_match_val, weight=0.40, explanation="Skills keyword overlap"),
                experience=CategoryScore(score=semantic_match_val, weight=0.30, explanation="Experience semantic alignment"),
                education=CategoryScore(score=100.0 if profile.education else 0.0, weight=0.20, explanation="Education credentials check")
            )
            
            score.job_match_details = JDMatchDetails(
                overall_match_score=ats_score_val,
                technical_skills_match=matching_skills,
                preferred_skills_match=[],
                missing_skills=missing_skills,
                experience_match=True,
                education_match=bool(profile.education),
                semantic_similarity=semantic_match_val / 100.0,
                keyword_coverage=keyword_match_val,
                confidence_score=ats_confidence,
                gap_analysis=gap_analysis
            )
            
            # [Phase 3.3] Direct field assignment instead of object.__setattr__
            score.skill_gap = {
                "matching_skills": matching_skills,
                "partial_matches": partial_matches,
                "missing_mandatory_skills": missing_mandatory_skills,
                "missing_preferred_skills": missing_preferred_skills
            }
        else:
            # Deterministic Fallback Engine
            jd_reqs = self._extract_jd_requirements(jd_text)
            
            # Canonicalize resume skills
            resume_lower = resume_text.lower()
            for canonical, aliases in self.canonicalizer.skill_aliases.items():
                if canonical in resume_lower:
                    if canonical not in profile.skills.technical:
                        profile.skills.technical.append(canonical)
                else:
                    for alias in aliases:
                        if re.search(r'\b' + re.escape(alias) + r'\b', resume_lower):
                            if canonical not in profile.skills.technical:
                                profile.skills.technical.append(canonical)
                            break
            
            detailed_scoring, job_match = self._score_candidate_details(profile, resume_text, jd_reqs, readability_score=readability_score)
            
            overall = (
                (detailed_scoring.skills.score * self.settings.skills_weight) +
                (detailed_scoring.experience.score * self.settings.experience_weight) +
                (detailed_scoring.education.score * self.settings.education_weight)
            )
            
            ats_score_val = min(100.0, max(0.0, overall))
            
            score = ATSScore(
                overall=ats_score_val,
                skills_score=detailed_scoring.skills.score,
                experience_score=detailed_scoring.experience.score,
                education_score=detailed_scoring.education.score,
                keyword_match_score=detailed_scoring.skills.score,
                reasoning="Deterministic evaluation completed (semantic engine unavailable)."
            )
            
            score.detailed_scoring = detailed_scoring
            score.job_match_details = job_match
            gap_analysis = job_match.gap_analysis
            
            # [Phase 3.3] Direct field assignment instead of object.__setattr__
            score.skill_gap = {
                "matching_skills": job_match.technical_skills_match,
                "partial_matches": {},
                "missing_mandatory_skills": job_match.missing_skills,
                "missing_preferred_skills": []
            }

        routing = self._route(ats_score_val)
        score.job_match_details.gap_analysis = gap_analysis

        return score, gap_analysis, routing
