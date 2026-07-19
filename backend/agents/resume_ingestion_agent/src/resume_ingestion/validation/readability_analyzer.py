import re
from resume_ingestion.config.settings import Settings
from resume_ingestion.models.screening import ReadabilityAnalysis, ReadabilityMetrics

class ReadabilityAnalyzer:
    def __init__(self, settings: Settings):
        self.settings = settings
        self.weights = settings.readability_weights

    def _calculate_flesch_ease(self, text: str) -> float:
        words = re.findall(r'\b\w+\b', text)
        sentences = re.split(r'[.!?]+', text)
        sentences = [s for s in sentences if s.strip()]
        
        total_words = len(words)
        total_sentences = len(sentences)
        if total_words == 0 or total_sentences == 0:
            return 100.0
            
        vowels = "aeiouy"
        total_syllables = 0
        for w in words:
            w_lower = w.lower()
            count = 0
            if w_lower[0] in vowels:
                count += 1
            for index in range(1, len(w_lower)):
                if w_lower[index] in vowels and w_lower[index - 1] not in vowels:
                    count += 1
            if w_lower.endswith("e"):
                count -= 1
            if count <= 0:
                count = 1
            total_syllables += count
            
        score = 206.835 - 1.015 * (total_words / total_sentences) - 84.6 * (total_syllables / total_words)
        return min(100.0, max(0.0, score))

    def analyze(self, resume_text: str) -> ReadabilityAnalysis:
        words = re.findall(r'\b\w+\b', resume_text)
        sentences = re.split(r'[.!?\n]+', resume_text)
        sentences = [s.strip() for s in sentences if len(s.strip().split()) > 2]
        
        total_words = len(words)
        total_sentences = len(sentences)
        
        avg_sentence_len = total_words / max(1, total_sentences)
        
        # Paragraphs count
        paragraphs = [p.strip() for p in resume_text.split('\n\n') if p.strip()]
        paragraph_count = len(paragraphs)
        avg_para_len = total_sentences / max(1, paragraph_count)

        # Bullet consistency check
        lines = [line.strip() for line in resume_text.split('\n') if line.strip()]
        bullets = [line[0] for line in lines if line[0] in ['â€¢', '-', '*', 'â–ª', 'â—¦', 'â–ª']]
        if not bullets:
            bullet_consistency = 100.0
        else:
            most_common_bullet = max(set(bullets), key=bullets.count)
            bullet_consistency = (bullets.count(most_common_bullet) / len(bullets)) * 100.0

        flesch_score = self._calculate_flesch_ease(resume_text)
        
        # Sentence length score: standard target is 10-18 words per sentence.
        if 10 <= avg_sentence_len <= 18:
            sentence_score = 100.0
        elif 5 <= avg_sentence_len <= 25:
            sentence_score = 75.0
        else:
            sentence_score = 45.0

        # Paragraph structure score: standard is 2-4 sentences per paragraph.
        if 1 <= avg_para_len <= 4:
            para_score = 100.0
        elif avg_para_len <= 7:
            para_score = 75.0
        else:
            para_score = 50.0

        # Text density score: character count to word count ratio
        char_count = len(resume_text)
        density_val = char_count / max(1, total_words) if total_words > 0 else 0
        if 4.5 <= density_val <= 6.5:
            density_score = 100.0
        else:
            density_score = 70.0

        # Composite Readability Score
        readability_score = (
            flesch_score * self.weights.flesch_reading_ease_weight +
            sentence_score * self.weights.sentence_length_weight +
            para_score * self.weights.paragraph_structure_weight +
            bullet_consistency * self.weights.bullet_consistency_weight
        )
        
        readability_conf = 1.0 if total_words > 50 else 0.5

        return ReadabilityAnalysis(
            readability_score=round(readability_score, 1),
            metrics=ReadabilityMetrics(
                flesch_reading_ease=round(flesch_score, 1),
                avg_sentence_length_words=round(avg_sentence_len, 1),
                paragraph_count=paragraph_count,
                avg_paragraph_length_sentences=round(avg_para_len, 1),
                bullet_consistency_ratio=round(bullet_consistency, 1),
                text_density_char_per_page=round(char_count, 1)
            ),
            confidence=round(readability_conf, 2)
        )
