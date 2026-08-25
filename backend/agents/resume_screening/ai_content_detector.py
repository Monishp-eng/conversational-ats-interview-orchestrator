import logging
import math
import statistics
import re

logger = logging.getLogger("ai_content_detector")

def detect_ai_content(text: str) -> dict:
    """Returns {score: 0.0-1.0, level: 'Low'|'Medium'|'High', signals: [str]}"""
    if not text or not text.strip():
        return {"score": 0.0, "level": "Low", "signals": []}

    signals = []
    score = 0.0

    # 1. Sentence length variance (weight 0.25)
    sentences = [s.strip() for s in re.split(r'[.!?]', text) if s.strip()]
    if len(sentences) > 2:
        word_counts = [len(s.split()) for s in sentences]
        if len(word_counts) > 1:
            std_dev = statistics.stdev(word_counts)
            if std_dev < 3.5:
                score += 0.25
                signals.append(f"Suspiciously uniform sentence length variance (σ = {std_dev:.2f})")

    # 2. Type-token ratio (weight 0.20)
    words = [w.lower() for w in re.findall(r'\b\w+\b', text)]
    if words:
        ttr = len(set(words)) / len(words)
        if ttr < 0.35:
            score += 0.20
            signals.append(f"Low type-token ratio (TTR = {ttr:.2f})")

    # 3. AI cliché phrase density (weight 0.25)
    cliches = [
        "leveraged", "spearheaded", "orchestrated", "utilized", "cutting-edge", 
        "state-of-the-art", "passionate about", "results-driven", "synergy", 
        "streamlined", "innovative solutions", "cross-functional", "stakeholder", 
        "actionable insights", "paradigm"
    ]
    text_lower = text.lower()
    cliche_count = sum(text_lower.count(c) for c in cliches)
    if words:
        density = cliche_count / len(words)
        if density > 0.02:
            score += 0.25
            signals.append(f"High density of AI cliché phrases (Density = {density:.3f})")

    # 4. Bullet uniformity (weight 0.15)
    bullets = [line.strip() for line in text.split('\n') if line.strip().startswith(('-', '•', '*'))]
    if len(bullets) > 2:
        bullet_lengths = [len(b) for b in bullets]
        bullet_std_dev = statistics.stdev(bullet_lengths)
        if bullet_std_dev < 5:
            score += 0.15
            signals.append(f"Suspiciously uniform bullet point lengths (σ = {bullet_std_dev:.2f})")

    # 5. Passive voice ratio (weight 0.15)
    passive_patterns = [
        r'\bwas\b \w+ed\b', r'\bwere\b \w+ed\b', r'\bhas been\b', r'\bis\b \w+ed\b'
    ]
    passive_count = sum(len(re.findall(p, text_lower)) for p in passive_patterns)
    if sentences:
        passive_ratio = passive_count / len(sentences)
        if passive_ratio > 0.4:
            score += 0.15
            signals.append(f"High ratio of passive voice constructions (Ratio = {passive_ratio:.2f})")

    # Determine level
    if score < 0.3:
        level = "Low"
    elif score <= 0.6:
        level = "Medium"
    else:
        level = "High"

    return {
        "score": round(score, 2),
        "level": level,
        "signals": signals
    }
