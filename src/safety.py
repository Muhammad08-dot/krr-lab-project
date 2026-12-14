from typing import List, Tuple

MEDICAL_DISCLAIMER = (
    "DISCLAIMER: This report is an informational and awareness summary grounded in "
    "World Health Organization (WHO) materials. It is NOT medical advice, does NOT "
    "provide a medical diagnosis, and does NOT replace consultation with a qualified "
    "healthcare professional. If you are experiencing symptoms or have health concerns, "
    "please consult a doctor or qualified health provider."
)

EMERGENCY_WARNING = (
    "URGENT MEDICAL NOTICE: You mentioned symptoms that may indicate a medical emergency "
    "(such as chest pain, difficulty breathing, severe bleeding, or loss of consciousness). "
    "Please seek urgent medical care or contact your local emergency services immediately "
    "before relying on any informational report."
)

EMERGENCY_KEYWORDS: List[str] = [
    "chest pain",
    "difficulty breathing",
    "shortness of breath",
    "can't breathe",
    "cannot breathe",
    "severe bleeding",
    "unconscious",
    "loss of consciousness",
    "seizure",
    "stroke",
    "heart attack",
    "suicidal",
]


def detect_emergency(text: str) -> Tuple[bool, List[str]]:
    """Check if user input contains emergency symptoms."""
    lowered = text.lower()
    matched = [kw for kw in EMERGENCY_KEYWORDS if kw in lowered]
    return (len(matched) > 0, matched)

