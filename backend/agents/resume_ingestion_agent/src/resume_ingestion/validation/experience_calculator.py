"""
Deterministic experience calculator.
Computes total months, career span, gaps, and overlapping jobs using
interval merging — zero LLM involvement.
"""
from __future__ import annotations

import re
from datetime import date
from typing import Optional

import structlog

from resume_ingestion.models.candidate_profile import Experience, CareerSummary, CareerGap, OverlappingJob

logger = structlog.get_logger()

_MONTH_MAP = {
    "jan": 1, "feb": 2, "mar": 3, "apr": 4, "may": 5, "jun": 6,
    "jul": 7, "aug": 8, "sep": 9, "oct": 10, "nov": 11, "dec": 12,
}


def _parse_date(date_str: Optional[str]) -> Optional[date]:
    """Parse a variety of resume date formats into a Python date object."""
    if not date_str:
        return None
    s = date_str.strip().lower()
    if s in ("present", "current", "till date", "ongoing", "now"):
        return date.today()
    # YYYY-MM-DD
    m = re.match(r"^(\d{4})-(\d{2})-(\d{2})$", s)
    if m:
        return date(int(m.group(1)), int(m.group(2)), int(m.group(3)))
    # YYYY-MM
    m = re.match(r"^(\d{4})-(\d{2})$", s)
    if m:
        return date(int(m.group(1)), int(m.group(2)), 1)
    # YYYY
    m = re.match(r"^(\d{4})$", s)
    if m:
        return date(int(m.group(1)), 1, 1)
    # Jan 2023 / January 2023
    m = re.match(r"^([a-z]{3})\w*\s+(\d{4})$", s)
    if m:
        month = _MONTH_MAP.get(m.group(1), 1)
        return date(int(m.group(2)), month, 1)
    return None


def _months_between(start: date, end: date) -> int:
    """Return non-negative month count between two dates."""
    delta = (end.year - start.year) * 12 + (end.month - start.month)
    return max(0, delta)


def calculate_career_summary(experiences: list[Experience]) -> CareerSummary:
    """
    Deterministically compute career metrics from a list of Experience entries.
    Uses interval merging to handle overlapping jobs.
    """
    intervals: list[tuple[date, date, str]] = []

    for exp in experiences:
        start = _parse_date(exp.start_date)
        end = _parse_date(exp.end_date) if not exp.is_current else date.today()
        if start is None:
            continue
        if end is None:
            end = date.today()
        if end < start:
            end = start
        label = f"{exp.company or '?'} — {exp.title or '?'}"
        intervals.append((start, end, label))

    if not intervals:
        return CareerSummary()

    # Sort by start date
    intervals.sort(key=lambda x: x[0])

    # Detect overlapping jobs
    overlapping_jobs: list[OverlappingJob] = []
    for i in range(len(intervals)):
        for j in range(i + 1, len(intervals)):
            a_start, a_end, a_label = intervals[i]
            b_start, b_end, b_label = intervals[j]
            if b_start < a_end:
                overlap = _months_between(b_start, min(a_end, b_end))
                if overlap > 0:
                    overlapping_jobs.append(
                        OverlappingJob(job_a=a_label, job_b=b_label, overlap_months=overlap)
                    )

    # Merge overlapping intervals to compute total non-overlapping experience
    merged: list[tuple[date, date]] = []
    cur_start, cur_end = intervals[0][0], intervals[0][1]
    for start, end, _ in intervals[1:]:
        if start <= cur_end:
            cur_end = max(cur_end, end)
        else:
            merged.append((cur_start, cur_end))
            cur_start, cur_end = start, end
    merged.append((cur_start, cur_end))

    # Compute gaps between merged intervals
    career_gaps: list[CareerGap] = []
    for i in range(len(merged) - 1):
        gap_start = merged[i][1]
        gap_end = merged[i + 1][0]
        gap_months = _months_between(gap_start, gap_end)
        if gap_months > 1:   # Ignore 1-month transitions
            career_gaps.append(
                CareerGap(
                    start_date=gap_start.isoformat(),
                    end_date=gap_end.isoformat(),
                    duration_months=gap_months,
                )
            )

    total_months = sum(_months_between(s, e) for s, e in merged)
    career_span = _months_between(merged[0][0], merged[-1][1])

    return CareerSummary(
        total_experience_months=total_months,
        total_experience_years=round(total_months / 12, 1),
        career_span_months=career_span,
        number_of_positions=len(intervals),
        career_gaps=career_gaps,
        overlapping_jobs=overlapping_jobs,
    )
