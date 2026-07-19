import json
import re
from pathlib import Path
from typing import Optional

from resume_ingestion.config.settings import Settings
from resume_ingestion.models.screening import GrammarAnalysis

# Unicode bullet characters commonly used in resumes
BULLET_CHARS = {'\u2022', '-', '*', '\u25e6', '\u25aa', '\u25ab', '\u2023', '\u25b8', '\u25b9'}


class GrammarAnalyzer:
    def __init__(self, settings: Settings, resources_dir: Optional[Path] = None):
        self.settings = settings
        self.weights = settings.grammar_weights

        # Load common misspellings from resource file or fall back to hardcoded set
        self.common_typos: dict[str, str] = {}
        if resources_dir:
            typo_path = resources_dir / "common_misspellings.json"
            if typo_path.exists():
                with open(typo_path, encoding="utf-8") as f:
                    self.common_typos = json.load(f)

        if not self.common_typos:
            self.common_typos = {
                "recieve": "receive", "seperate": "separate", "accomodate": "accommodate",
                "definately": "definitely", "goverment": "government", "occured": "occurred",
                "enviroment": "environment", "untill": "until", "refered": "referred",
                "truely": "truly", "sucessful": "successful"
            }

    def _is_bullet_line(self, line: str) -> bool:
        """Return True if the line starts with a bullet character."""
        stripped = line.strip()
        if not stripped:
            return False
        return stripped[0] in BULLET_CHARS

    def analyze(self, resume_text: str) -> GrammarAnalysis:
        # Split into sentences using a simple lookbehind pattern
        sentences = re.split(r'(?<=[.!?])\s+', resume_text.strip())
        sentences = [s.strip() for s in sentences if s.strip()]

        issue_count = 0
        cap_issues = 0
        punc_issues = 0
        typo_issues = 0
        consistency_issues = 0

        # Check capitalization & sentence consistency
        for s in sentences:
            if not s or len(s.split()) < 3:
                continue

            # Skip bullet-point lines from sentence-ending checks
            if self._is_bullet_line(s):
                continue

            # Sentence should start with capital letter or digit
            if s[0].islower():
                cap_issues += 1
                issue_count += 1

            # Sentence should end with standard punctuation if it looks like a complete sentence
            if s[-1] not in [".", "!", "?", ";"]:
                if len(s.split()) > 8:
                    consistency_issues += 1
                    issue_count += 1

        # Check double words
        double_words = re.findall(r'\b(\w+)\s+\1\b', resume_text.lower())
        typo_issues += len(double_words)
        issue_count += len(double_words)

        # Check spacing before punctuation (e.g. "word , word")
        spacing_punc = re.findall(r'\s+[,.;:!?]', resume_text)
        punc_issues += len(spacing_punc)
        issue_count += len(spacing_punc)

        # Check double punctuation (e.g. ",,", "??", "!!")
        double_punc = re.findall(r'[,;:!?]{2,}', resume_text)
        punc_issues += len(double_punc)
        issue_count += len(double_punc)

        # Check common typos
        words = re.findall(r'\b\w+\b', resume_text.lower())
        for w in words:
            if w in self.common_typos:
                typo_issues += 1
                issue_count += 1

        # Calculate Grammar Score
        deduction = (
            cap_issues * self.weights.capitalization_weight * 5.0 +
            punc_issues * self.weights.punctuation_weight * 4.0 +
            typo_issues * self.weights.typos_weight * 8.0 +
            consistency_issues * self.weights.sentence_consistency_weight * 4.0
        )
        grammar_score = max(0.0, 100.0 - deduction)

        # Calculate confidence
        text_len = len(resume_text)
        if text_len < 100:
            confidence = 0.5
        else:
            confidence = max(0.1, min(1.0, 1.0 - (issue_count / max(1, (text_len / 100.0)))))

        return GrammarAnalysis(
            grammar_score=round(grammar_score, 1),
            issue_count=issue_count,
            confidence=round(confidence, 2)
        )
