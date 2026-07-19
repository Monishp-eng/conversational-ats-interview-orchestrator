import time
import structlog
from pathlib import Path
from typing import Optional

from resume_ingestion.config.settings import Settings
from resume_ingestion.models.candidate_profile import CandidateProfile, DocumentMetadata
from resume_ingestion.parsers.base import ParseResult

from .section_detector import SectionDetector
from .contact_extractor import ContactExtractor
from .education_extractor import EducationExtractor
from .experience_extractor import ExperienceExtractor
from .skills_extractor import SkillsExtractor
from .projects_extractor import ProjectsExtractor
from .certifications_extractor import CertificationsExtractor
from .languages_extractor import LanguagesExtractor
from .publications_extractor import PublicationsExtractor
from .achievements_extractor import AchievementsExtractor
from .volunteer_extractor import VolunteerExtractor

from resume_ingestion.validation.experience_calculator import calculate_career_summary
from resume_ingestion.validation.field_validators import (
    validate_email, validate_phone, validate_url, validate_date_string
)

logger = structlog.get_logger()

class ProfileAssembler:
    def __init__(self, settings: Settings, resources_dir: Optional[Path] = None):
        self.settings = settings

        headers_path = resources_dir / "section_headers.json" if resources_dir else None
        self.section_detector = SectionDetector(headers_path=headers_path)

        self.contact_ext = ContactExtractor(phone_region=settings.extraction.phone_region)
        self.edu_ext = EducationExtractor()
        self.exp_ext = ExperienceExtractor()
        self.skills_ext = SkillsExtractor(resources_dir)
        self.proj_ext = ProjectsExtractor()
        self.cert_ext = CertificationsExtractor()
        self.lang_ext = LanguagesExtractor()
        self.pub_ext = PublicationsExtractor()
        self.ach_ext = AchievementsExtractor()
        self.vol_ext = VolunteerExtractor()

    def assemble(self, parse_result: ParseResult, metadata: DocumentMetadata) -> CandidateProfile:
        start_time = time.time()

        # 1. Detect Sections
        sections = self.section_detector.detect_sections(parse_result.text)
        logger.info("sections_detected", sections=list(sections.keys()))

        # 2. Extract fields
        prov_map = {}

        personal, contact, c_prov = self.contact_ext.extract(parse_result.text, sections)
        prov_map.update(c_prov)

        edu, e_prov = self.edu_ext.extract(sections.get("education", ""))
        prov_map.update(e_prov)

        exp, ex_prov = self.exp_ext.extract(sections.get("experience", ""))
        prov_map.update(ex_prov)

        skills, s_prov = self.skills_ext.extract(sections.get("skills", ""), parse_result.text)
        prov_map.update(s_prov)

        proj, p_prov = self.proj_ext.extract(sections.get("projects", ""))
        prov_map.update(p_prov)

        certs, c_prov2 = self.cert_ext.extract(sections.get("certifications", ""))
        prov_map.update(c_prov2)

        langs, l_prov = self.lang_ext.extract(sections.get("languages", ""))
        prov_map.update(l_prov)

        pubs, pb_prov = self.pub_ext.extract(sections.get("publications", ""))
        prov_map.update(pb_prov)

        achs, a_prov = self.ach_ext.extract(sections.get("awards", ""))
        prov_map.update(a_prov)

        vols, v_prov = self.vol_ext.extract(sections.get("volunteer", ""))
        prov_map.update(v_prov)

        # 3. Validate extracted fields
        validation_warnings = []

        valid, msg = validate_email(contact.email)
        if not valid:
            validation_warnings.append(msg)
            contact.email = None

        valid, msg = validate_phone(contact.phone)
        if not valid:
            validation_warnings.append(msg)

        valid, msg = validate_url(contact.linkedin)
        if not valid:
            validation_warnings.append(msg)
            contact.linkedin = None

        valid, msg = validate_url(contact.github)
        if not valid:
            validation_warnings.append(msg)
            contact.github = None

        for e in exp:
            valid, msg = validate_date_string(e.start_date, field_name="experience.start_date")
            if not valid:
                validation_warnings.append(msg)
            valid, msg = validate_date_string(e.end_date, field_name="experience.end_date")
            if not valid:
                validation_warnings.append(msg)

        for ed in edu:
            valid, msg = validate_date_string(ed.start_date, field_name="education.start_date")
            if not valid:
                validation_warnings.append(msg)
            valid, msg = validate_date_string(ed.end_date, field_name="education.end_date")
            if not valid:
                validation_warnings.append(msg)

        logger.info("field_validation_complete", warnings_count=len(validation_warnings))

        # Apply global provenance properties
        for k, p in prov_map.items():
            p.parser_used = parse_result.parser_name
            p.ocr_used = parse_result.ocr_used

        # Update metadata duration
        metadata.processing_duration_ms += (time.time() - start_time) * 1000

        # Construct profile
        profile = CandidateProfile(
            metadata=metadata,
            personal_info=personal,
            contact_info=contact,
            education=edu,
            experience=exp,
            projects=proj,
            skills=skills,
            certifications=certs,
            languages=langs,
            publications=pubs,
            achievements=achs,
            volunteer_experience=vols,
            provenance=prov_map
        )

        # Simple heuristic for confidence
        profile.confidence.overall = parse_result.confidence

        # Compute career summary from extracted experience dates
        if profile.experience:
            profile.career_summary = calculate_career_summary(profile.experience)
            logger.info(
                "career_summary_computed",
                total_months=profile.career_summary.total_experience_months,
                positions=profile.career_summary.number_of_positions,
                gaps=len(profile.career_summary.career_gaps),
            )

        return profile
