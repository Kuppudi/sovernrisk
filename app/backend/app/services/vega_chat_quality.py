"""Transparent citation diagnostics, not a measure of answer correctness."""

import re
from collections import Counter


def citation_diagnostics(answer: str, sources: list[dict]) -> dict:
    references = re.findall(r"\[(R\d+)\]", answer, flags=re.IGNORECASE)
    source_ids = Counter(
        source_id.upper()
        for source in sources
        if isinstance((source_id := source.get("id")), str)
        and re.fullmatch(r"R\d+", source_id, flags=re.IGNORECASE)
    )
    resolved = sum(source_ids[reference.upper()] == 1 for reference in references)
    return {
        "confidence": None,
        "confidence_status": "not_calibrated",
        "citation_reference_score": round(100 * resolved / len(references)) if references else None,
        "citation_references": len(references),
        "resolved_citation_references": resolved,
    }