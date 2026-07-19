import re
import structlog
from resume_ingestion.models.candidate_profile import Experience
from resume_ingestion.models.provenance import FieldProvenance

logger = structlog.get_logger()

# Compound date range patterns for extracting start/end dates from experience entries
DATE_RANGE_PATTERN = re.compile(
    r'(?P<start>'
    r'(?:Jan(?:uary)?|Feb(?:ruary)?|Mar(?:ch)?|Apr(?:il)?|May|Jun(?:e)?|'
    r'Jul(?:y)?|Aug(?:ust)?|Sep(?:tember)?|Oct(?:ober)?|Nov(?:ember)?|Dec(?:ember)?)'
    r'\s+\d{4}|\d{4}-\d{2}(?:-\d{2})?|\d{4})'
    r'\s*[-\u2013\u2014to]+\s*'
    r'(?P<end>Present|Current|Till\s*Date|Ongoing|Now|'
    r'(?:Jan(?:uary)?|Feb(?:ruary)?|Mar(?:ch)?|Apr(?:il)?|May|Jun(?:e)?|'
    r'Jul(?:y)?|Aug(?:ust)?|Sep(?:tember)?|Oct(?:ober)?|Nov(?:ember)?|Dec(?:ember)?)'
    r'\s+\d{4}|\d{4}-\d{2}(?:-\d{2})?|\d{4})',
    re.IGNORECASE
)

CURRENT_KEYWORDS = {"present", "current", "till date", "ongoing", "now"}

# Indicators that a line is more likely a company name than a job title
COMPANY_INDICATORS = re.compile(
    r'\b(?:Inc|LLC|Corp|Ltd|Technologies|Solutions|Labs|Group|Services|'
    r'Pvt|Private|Limited|Company|Co\.|Consulting|Systems|'
    r'Enterprises|Foundation|Institute|University|College|Software Solutions|Software Systems)\b',
    re.IGNORECASE
)


class ExperienceExtractor:
    def extract(self, section_text: str) -> tuple[list[Experience], dict[str, FieldProvenance]]:
        prov = {}
        experience_list = []
        if not section_text:
            return experience_list, prov

        # Basic splitting by double newlines or date-like lines
        entries = re.split(r'\n\s*\n', section_text)

        for i, entry in enumerate(entries):
            if not entry.strip():
                continue

            lines = [l.strip() for l in entry.split('\n') if l.strip()]
            if not lines:
                continue

            # Extract date range from any line in the entry
            start_date = None
            end_date = None
            is_current = False
            date_line_indices = set()

            for idx, line in enumerate(lines):
                dm = DATE_RANGE_PATTERN.search(line)
                if dm:
                    start_date = dm.group("start").strip()
                    end_date = dm.group("end").strip()
                    is_current = end_date.lower() in CURRENT_KEYWORDS
                    date_line_indices.add(idx)
                    break  # Use the first date range found

            # Separate non-date lines for title/company disambiguation
            non_date_lines = [
                lines[idx] for idx in range(len(lines))
                if idx not in date_line_indices
            ]

            # Disambiguate title vs company from non-date lines
            title = None
            company = None

            if len(non_date_lines) >= 2:
                # Check if second line looks like a company name
                if COMPANY_INDICATORS.search(non_date_lines[1]):
                    title = non_date_lines[0]
                    company = non_date_lines[1]
                elif COMPANY_INDICATORS.search(non_date_lines[0]):
                    company = non_date_lines[0]
                    title = non_date_lines[1]
                else:
                    # Default: first line is title, second is company
                    title = non_date_lines[0]
                    company = non_date_lines[1]
            elif len(non_date_lines) == 1:
                title = non_date_lines[0]
            elif lines:
                title = lines[0]

            # Clean up company/title from pipe or dash separators (e.g. "Acme Corp | Jan 2022 - Present")
            if company:
                company = re.split(r'\s*[|]\s*', company)[0].strip()
            if title:
                title = re.split(r'\s*[|]\s*', title)[0].strip()

            exp = Experience(
                title=title,
                company=company,
                start_date=start_date,
                end_date=end_date,
                is_current=is_current,
                description=entry.strip()
            )
            experience_list.append(exp)

            base_key = f"experience_{i}"
            prov[f"{base_key}.title"] = FieldProvenance(section="experience", extraction_method="heuristic")
            if company:
                prov[f"{base_key}.company"] = FieldProvenance(section="experience", extraction_method="heuristic")
            if start_date:
                prov[f"{base_key}.start_date"] = FieldProvenance(section="experience", extraction_method="regex")
            if end_date:
                prov[f"{base_key}.end_date"] = FieldProvenance(section="experience", extraction_method="regex")

        return experience_list, prov
