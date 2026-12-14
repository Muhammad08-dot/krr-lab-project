from typing import List, Tuple
from src.schemas import ReportDraft


def measure_grounding(draft: ReportDraft) -> Tuple[int, int, float, List[str]]:
    """
    Measure the percentage of report sections/claims grounded in valid who.int URLs.
    Returns (cited_count, total_count, percentage, unsourced_headings).
    """
    total = len(draft.sections)
    if total == 0:
        return (0, 0, 0.0, [])
    cited = 0
    unsourced: List[str] = []
    for sec in draft.sections:
        if sec.citations and all("who.int" in c for c in sec.citations):
            cited += 1
        else:
            unsourced.append(sec.heading)
    pct = round((cited / total) * 100.0, 2)
    return (cited, total, pct, unsourced)

