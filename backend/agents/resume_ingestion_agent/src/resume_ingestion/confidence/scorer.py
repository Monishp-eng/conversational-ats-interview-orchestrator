from resume_ingestion.models.candidate_profile import CandidateProfile

class ConfidenceScorer:
    def score(self, profile: CandidateProfile) -> CandidateProfile:
        # Simple heuristic confidence scoring based on completeness
        # In a real system, this would aggregate parser confidence + LLM confidence + heuristic checks
        
        score = profile.confidence.overall
        
        # Penalty for missing core fields
        if not profile.personal_info.full_name: score -= 0.2
        if not profile.contact_info.email: score -= 0.1
        if not profile.experience: score -= 0.1
        
        # Reward for detailed extraction
        if len(profile.skills.technical) > 5: score += 0.05
        if profile.education and any(e.degree for e in profile.education): score += 0.05
        
        profile.confidence.overall = max(0.0, min(1.0, score))
        return profile
