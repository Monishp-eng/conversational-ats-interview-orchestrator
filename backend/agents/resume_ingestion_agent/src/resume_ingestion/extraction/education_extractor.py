import re
import structlog
from resume_ingestion.models.candidate_profile import Education
from resume_ingestion.models.provenance import FieldProvenance

logger = structlog.get_logger()

# Date range pattern for education entries (e.g. "2015 - 2019", "2020 - Present")
EDUCATION_DATE_RANGE = re.compile(
    r'(\d{4})\s*[-\u2013\u2014to]+\s*(\d{4}|Present|Current|Ongoing)',
    re.IGNORECASE
)

# Common field-of-study keywords for extraction from degree lines
FIELD_OF_STUDY_KEYWORDS = re.compile(
    r'(?:in|of)\s+'
    r'(Computer\s+Science|Information\s+Technology|Software\s+Engineering|'
    r'Electrical\s+Engineering|Electronics|Mechanical\s+Engineering|'
    r'Civil\s+Engineering|Chemical\s+Engineering|'
    r'Data\s+Science|Artificial\s+Intelligence|Machine\s+Learning|'
    r'Mathematics|Statistics|Physics|Chemistry|Biology|'
    r'Business\s+Administration|Management|Finance|Accounting|Economics|'
    r'Marketing|Human\s+Resources|'
    r'Psychology|Sociology|Political\s+Science|History|English|'
    r'Communications|Journalism|Design|Architecture|'
    r'Biotechnology|Bioinformatics|Environmental\s+Science|'
    r'Aerospace\s+Engineering|Industrial\s+Engineering|'
    r'Information\s+Systems|Cyber\s+Security|Networking|'
    r'Applied\s+Mathematics|Computational\s+Science)',
    re.IGNORECASE
)


class EducationExtractor:
    def extract(self, section_text: str) -> tuple[list[Education], dict[str, FieldProvenance]]:
        prov = {}
        education_list = []
        if not section_text:
            return education_list, prov

        # Heuristic splitting: blank lines often separate entries
        entries = re.split(r'\n\s*\n', section_text)

        degree_pattern = re.compile(r'(?i)(bachelor|master|phd|b\.tech|m\.s\.|b\.s\.|b\.a\.|m\.a\.|degree|diploma)')
        gpa_pattern = re.compile(r'(?i)(?:gpa|cgpa)[\s:]*([0-9]\.[0-9]+)')

        for i, entry in enumerate(entries):
            if not entry.strip():
                continue

            inst = None
            deg = None
            gpa = None
            start_date = None
            end_date = None
            field_of_study = None

            lines = entry.split('\n')
            for line in lines:
                if degree_pattern.search(line) and not deg:
                    deg = line.strip()
                elif ('university' in line.lower() or 'college' in line.lower() or 'institute' in line.lower()) and not inst:
                    inst = line.strip()

                gpa_match = gpa_pattern.search(line)
                if gpa_match and not gpa:
                    gpa = gpa_match.group(1)

                # Extract date range from any line
                if not start_date:
                    date_match = EDUCATION_DATE_RANGE.search(line)
                    if date_match:
                        start_date = date_match.group(1)
                        end_date = date_match.group(2)

            # Extract field of study from degree line
            if deg:
                fos_match = FIELD_OF_STUDY_KEYWORDS.search(deg)
                if fos_match:
                    field_of_study = fos_match.group(1).strip()

            if inst or deg:
                ed = Education(
                    institution=inst,
                    degree=deg,
                    field_of_study=field_of_study,
                    start_date=start_date,
                    end_date=end_date,
                    gpa=gpa,
                    description=entry.strip()
                )
                education_list.append(ed)
                base_key = f"education_{i}"
                if inst: prov[f"{base_key}.institution"] = FieldProvenance(section="education", extraction_method="pattern")
                if deg: prov[f"{base_key}.degree"] = FieldProvenance(section="education", extraction_method="pattern")
                if gpa: prov[f"{base_key}.gpa"] = FieldProvenance(section="education", extraction_method="regex")
                if start_date: prov[f"{base_key}.start_date"] = FieldProvenance(section="education", extraction_method="regex")
                if end_date: prov[f"{base_key}.end_date"] = FieldProvenance(section="education", extraction_method="regex")
                if field_of_study: prov[f"{base_key}.field_of_study"] = FieldProvenance(section="education", extraction_method="regex")

        return education_list, prov
