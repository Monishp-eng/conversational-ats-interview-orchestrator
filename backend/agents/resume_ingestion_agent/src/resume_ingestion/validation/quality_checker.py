import structlog
from resume_ingestion.models.candidate_profile import CandidateProfile
from resume_ingestion.models.quality_report import QualityReport, ValidationWarning

logger = structlog.get_logger()

class QualityChecker:
    def check(self, profile: CandidateProfile, report: QualityReport) -> QualityReport:
        warnings = []
        
        # 1. Completeness Checks
        if not profile.personal_info.full_name:
            warnings.append(ValidationWarning(field="full_name", message="Missing candidate name", severity="error"))
            
        if not profile.contact_info.email and not profile.contact_info.phone:
            warnings.append(ValidationWarning(field="contact", message="Missing both email and phone", severity="error"))
            
        if not profile.experience:
            warnings.append(ValidationWarning(field="experience", message="No experience extracted", severity="warning"))
            
        if not profile.education:
            warnings.append(ValidationWarning(field="education", message="No education extracted", severity="warning"))

        # Calculate completeness ratio (very basic heuristic)
        fields_present = 0
        total_fields = 4 # name, contact, experience, education
        if profile.personal_info.full_name: fields_present += 1
        if profile.contact_info.email or profile.contact_info.phone: fields_present += 1
        if profile.experience: fields_present += 1
        if profile.education: fields_present += 1
        
        report.extraction_completeness = fields_present / total_fields
        report.validation_warnings.extend(warnings)
        
        return report
