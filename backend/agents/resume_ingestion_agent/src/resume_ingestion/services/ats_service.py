"""
ATS Scoring Service.
Deterministic rules-based scoring engine for ATS evaluations.
LLM (ModelClient) is ONLY used optionally for semantic reason generation.
"""
from __future__ import annotations

import re
import structlog
from typing import Any, Optional

from resume_ingestion.config.settings import ATSSettings
from resume_ingestion.models.candidate_profile import CandidateProfile
from resume_ingestion.models.screening import (
    ATSScore,
    GapAnalysis,
    RoutingDecision,
    RoutingStatus,
)
from resume_ingestion.services.model_client import ModelClient, ModelServerError, ModelServerTimeoutError

logger = structlog.get_logger()

class ATSService:
    def __init__(self, model_client: Optional[ModelClient], settings: ATSSettings, canonicalizer: Any):
        self.model_client = model_client
        self.settings = settings
        self.canonicalizer = canonicalizer

    def _extract_jd_requirements(self, jd_text: str) -> dict:
        """Deterministically extract requirements from the JD."""
        jd_lower = jd_text.lower()
        
        # 1. Extract required years of experience (naive regex for \d+ years)
        exp_match = re.search(r'(\d+)\+?\s*years?', jd_lower)
        req_years = int(exp_match.group(1)) if exp_match else 0
        
        # 2. Extract required skills (using Canonicalizer's known aliases)
        found_skills = set()
        for canonical, aliases in self.canonicalizer.skill_aliases.items():
            if canonical in jd_lower:
                found_skills.add(canonical)
            else:
                for alias in aliases:
                    if re.search(r'\b' + re.escape(alias) + r'\b', jd_lower):
                        found_skills.add(canonical)
                        break
                        
        # 3. Check for degree requirements
        req_degree = False
        if re.search(r'\b(bachelor|master|phd|degree|b\.?s\.?|m\.?s\.?|b\.?a\.?)\b', jd_lower):
            req_degree = True
            
        return {
            "years_experience": req_years,
            "skills": found_skills,
            "requires_degree": req_degree
        }

    def _evaluate_candidate(self, profile: CandidateProfile, jd_reqs: dict) -> tuple[ATSScore, GapAnalysis]:
        """Calculate deterministic scores comparing profile to JD requirements."""
        resume_skills_raw = set(profile.skills.technical + profile.skills.soft + profile.skills.tools + 
                                profile.skills.frameworks + profile.skills.languages + profile.skills.databases + 
                                profile.skills.cloud + profile.skills.other)
        
        resume_skills = set()
        for s in resume_skills_raw:
            resume_skills.add(self.canonicalizer._canonicalize_skill(s.lower()))
            
        jd_skills = jd_reqs["skills"]
        matching_skills = jd_skills.intersection(resume_skills)
        missing_skills = jd_skills - resume_skills
        
        skills_score = 0.0
        if jd_skills:
            skills_score = (len(matching_skills) / len(jd_skills)) * 100.0
        else:
            skills_score = 100.0 if resume_skills else 50.0 
            
        req_years = jd_reqs["years_experience"]
        actual_years = profile.career_summary.total_experience_years
        
        experience_score = 100.0
        if req_years > 0:
            if actual_years >= req_years:
                experience_score = 100.0
            else:
                experience_score = (actual_years / req_years) * 100.0
                
        education_score = 100.0
        if jd_reqs["requires_degree"] and not profile.education:
            education_score = 0.0
            
        overall = (
            (skills_score * self.settings.skills_weight) +
            (experience_score * self.settings.experience_weight) +
            (education_score * self.settings.education_weight)
        )
        
        score = ATSScore(
            overall=min(100.0, max(0.0, overall)),
            skills_score=skills_score,
            experience_score=experience_score,
            education_score=education_score,
            keyword_match_score=skills_score,
            reasoning="Deterministic evaluation completed."
        )
        
        gaps = GapAnalysis(
            matching_skills=list(matching_skills),
            missing_critical_skills=list(missing_skills),
            missing_optional_skills=[],
            domain_fit="Matched based on skills overlap",
            technology_fit=f"{len(matching_skills)}/{len(jd_skills)} required tech skills found",
            role_fit="Matched based on experience",
            experience_alignment=f"Candidate has {actual_years} years, JD asks for {req_years}",
            education_alignment="Degree found" if profile.education else "No degree found"
        )
        
        return score, gaps

    def _route(self, score: float) -> RoutingDecision:
        status = RoutingStatus.REJECTED
        threshold = self.settings.acceptance_threshold
        
        if score >= threshold:
            status = RoutingStatus.ACCEPTED
        elif score >= (threshold - 5.0):
            status = RoutingStatus.REVIEW
            
        return RoutingDecision(
            status=status,
            ats_score=score,
            threshold_applied=threshold,
            reason=f"Score {score:.1f} vs threshold {threshold:.1f}",
            confidence=1.0
        )

    async def score(self, profile: CandidateProfile, resume_text: str, jd_text: str) -> tuple[ATSScore, GapAnalysis, RoutingDecision]:
        try:
            logger.info("ats_scoring_started", candidate=profile.personal_info.full_name)
            
            jd_reqs = self._extract_jd_requirements(jd_text)
            
            resume_lower = resume_text.lower()
            for canonical, aliases in self.canonicalizer.skill_aliases.items():
                if canonical in resume_lower:
                    profile.skills.technical.append(canonical)
                else:
                    for alias in aliases:
                        if re.search(r'\b' + re.escape(alias) + r'\b', resume_lower):
                            profile.skills.technical.append(canonical)
                            break
            
            score, gaps = self._evaluate_candidate(profile, jd_reqs)
            routing = self._route(score.overall)
            
            if self.model_client:
                logger.info("ats_semantic_enrichment_started")
                prompt = (
                    f"You are an expert HR recruiter.\n"
                    f"Candidate scored {score.overall:.1f}/100 deterministically.\n"
                    f"Matching skills: {', '.join(gaps.matching_skills)}\n"
                    f"Missing skills: {', '.join(gaps.missing_critical_skills)}\n"
                    f"Please write a 2-sentence reasoning summary for this candidate."
                )
                try:
                    reasoning = await self.model_client.chat_completion(prompt)
                    score.reasoning = reasoning.strip("\"\n{} ")
                except (ModelServerError, ModelServerTimeoutError) as e:
                    logger.warning("semantic_enrichment_failed", error=str(e))
                    score.reasoning = "Deterministic evaluation (semantic engine unavailable)."
            
            return score, gaps, routing
            
        except Exception as e:
            logger.exception("ats_scoring_failed")
            raise  # <--- RE-RAISE TO SEE TRACEBACK IN TESTS!