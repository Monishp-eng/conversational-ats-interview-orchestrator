import re
import structlog
from typing import Optional

from resume_ingestion.models.candidate_profile import PersonalInfo, ContactInfo
from resume_ingestion.models.provenance import FieldProvenance

logger = structlog.get_logger()

class ContactExtractor:
    def __init__(self, phone_region: Optional[str] = None):
        self.phone_region = phone_region

    def extract(self, text: str, sections: dict[str, str]) -> tuple[PersonalInfo, ContactInfo, dict[str, FieldProvenance]]:
        prov = {}

        # Heuristic for name: first non-empty line of unclassified or text
        name = None
        unclassified = sections.get("unclassified", "")
        if unclassified:
            lines = [l.strip() for l in unclassified.split('\n') if l.strip()]
            if lines:
                name = lines[0]
                prov["full_name"] = FieldProvenance(section="unclassified", extraction_method="heuristic")

        # Summary
        summary = sections.get("summary", None)
        if summary:
            prov["summary"] = FieldProvenance(section="summary", extraction_method="heuristic")

        # Regex for email
        email = None
        email_match = re.search(r'[\w.+-]+@[\w-]+\.[\w.-]+', text)
        if email_match:
            email = email_match.group(0)
            prov["email"] = FieldProvenance(extraction_method="regex")

        # Phone - use configured region or None for international detection
        phone = None
        try:
            import phonenumbers
            region = self.phone_region if self.phone_region else None
            for match in phonenumbers.PhoneNumberMatcher(text, region):
                phone = phonenumbers.format_number(match.number, phonenumbers.PhoneNumberFormat.E164)
                prov["phone"] = FieldProvenance(extraction_method="regex")
                break
        except Exception as e:
            logger.warning("phone_extraction_failed", error=str(e))

        # Links
        linkedin = None
        github = None
        portfolio = None
        other_links = []

        # Simple URL extraction (HTTP/HTTPS or common domains)
        urls = re.findall(r'(?:https?://)?(?:www\.)?[-a-zA-Z0-9@:%._\+~#=]{1,256}\.[a-zA-Z0-9()]{1,6}\b(?:[-a-zA-Z0-9()@:%_\+.~#?&//=]*)', text)

        for url in urls:
            if not url.startswith("http"):
                full_url = f"https://{url}"
            else:
                full_url = url

            if "linkedin.com" in url.lower():
                linkedin = full_url
                prov["linkedin"] = FieldProvenance(extraction_method="regex")
            elif "github.com" in url.lower():
                github = full_url
                prov["github"] = FieldProvenance(extraction_method="regex")
            elif email and email in url:
                continue
            else:
                if not portfolio:
                    portfolio = full_url
                    prov["portfolio"] = FieldProvenance(extraction_method="regex")
                elif full_url not in other_links and full_url != linkedin and full_url != github:
                    other_links.append(full_url)

        if other_links:
            prov["other_links"] = FieldProvenance(extraction_method="regex")

        personal_info = PersonalInfo(full_name=name, summary=summary)
        contact_info = ContactInfo(
            email=email,
            phone=phone,
            linkedin=linkedin,
            github=github,
            portfolio=portfolio,
            other_links=other_links
        )

        return personal_info, contact_info, prov
