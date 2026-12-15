import json
import re
from typing import Any, Dict, List

from src.config import GEMINI_API_KEYS, GEMINI_MODEL, LLM_PROVIDER
from src.safety import MEDICAL_DISCLAIMER
from src.schemas import MedicineItem, PrescriptionAnalysis

_VISION_PROMPT = """You are reading a doctor's prescription or clinical note image.
Extract ONLY what is clearly written on the image and return a strict JSON object with this exact schema:
{
  "diseases": ["..."],
  "symptoms": ["..."],
  "medicines": [
    {
      "name": "",
      "strength": "",
      "form": "",
      "dose": "",
      "frequency_raw": "",
      "timing_raw": "",
      "duration": "",
      "instructions": "",
      "confidence": "high" | "medium" | "low",
      "unclear_fields": []
    }
  ],
  "confidence": "high" | "medium" | "low",
  "unclear_fields": [],
  "suggested_topic": ""
}

Strict rules:
- NEVER guess or invent unreadable handwriting. Leave unreadable fields as "" and list the field name in "unclear_fields", and set "confidence" to "low".
- Restate frequency_raw and timing_raw EXACTLY as written (e.g. "1+0+1", "BD", "TDS", "HS", "after meals", "PC").
- Do NOT compute, change, or recommend any dose, frequency, or medicine.
- Return ONLY valid JSON."""


def _clean_str_list(val: Any) -> List[str]:
    if not isinstance(val, list):
        return []
    return [str(x).strip() for x in val if str(x).strip()]


def parse_prescription_json(raw_text: str) -> PrescriptionAnalysis:
    """Parse structured prescription JSON into PrescriptionAnalysis without guessing."""
    cleaned = raw_text.strip()
    fence = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", cleaned, flags=re.S | re.I)
    if fence:
        cleaned = fence.group(1)
    else:
        brace = re.search(r"\{.*\}", cleaned, flags=re.S)
        if brace:
            cleaned = brace.group(0)

    data: Dict[str, Any] = json.loads(cleaned)
    meds: List[MedicineItem] = []
    for m in data.get("medicines") or []:
        if not isinstance(m, dict):
            continue
        conf = str(m.get("confidence", "low")).strip().lower()
        if conf not in {"high", "medium", "low"}:
            conf = "low"
        meds.append(
            MedicineItem(
                name=str(m.get("name", "")).strip(),
                strength=str(m.get("strength", "")).strip(),
                form=str(m.get("form", "")).strip(),
                dose=str(m.get("dose", "")).strip(),
                frequency_raw=str(m.get("frequency_raw", "")).strip(),
                timing_raw=str(m.get("timing_raw", "")).strip(),
                duration=str(m.get("duration", "")).strip(),
                instructions=str(m.get("instructions", "")).strip(),
                confidence=conf,
                unclear_fields=_clean_str_list(m.get("unclear_fields")),
            )
        )

    overall_conf = str(data.get("confidence", "low")).strip().lower()
    if overall_conf not in {"high", "medium", "low"}:
        overall_conf = "low"

    diseases = _clean_str_list(data.get("diseases"))
    symptoms = _clean_str_list(data.get("symptoms"))
    unclear = _clean_str_list(data.get("unclear_fields"))
    suggested_topic = str(data.get("suggested_topic", "")).strip()
    if not suggested_topic:
        suggested_topic = diseases[0] if diseases else (symptoms[0] if symptoms else "general health awareness")

    summary_parts = []
    if diseases:
        summary_parts.append(f"Diseases/Topics: {', '.join(diseases)}")
    if symptoms:
        summary_parts.append(f"Symptoms: {', '.join(symptoms)}")
    if meds:
        summary_parts.append(f"Medicines extracted: {len(meds)}")
    else:
        summary_parts.append("No medicines listed.")
    summary = " | ".join(summary_parts)

    return PrescriptionAnalysis(
        diseases=diseases,
        symptoms=symptoms,
        medicines=meds,
        confidence=overall_conf,
        unclear_fields=unclear,
        suggested_topic=suggested_topic,
        summary=summary,
        disclaimer=MEDICAL_DISCLAIMER,
    )


def analyze_prescription_image(image_bytes: bytes, mime_type: str = "image/png") -> Dict[str, Any]:
    """
    Analyze an uploaded doctor's prescription image IN MEMORY ONLY using Gemini Vision.
    Never saves image bytes to disk or logs image contents.
    """
    if not image_bytes:
        empty = PrescriptionAnalysis(
            confidence="low",
            unclear_fields=["empty_image"],
            summary="No image data provided.",
            disclaimer=MEDICAL_DISCLAIMER,
        )
        return {
            "summary": empty.summary,
            "suggested_topic": "",
            "disclaimer": MEDICAL_DISCLAIMER,
            "analysis": empty.model_dump(),
        }

    if LLM_PROVIDER == "gemini" and GEMINI_API_KEYS:
        try:
            from google import genai
            from google.genai import types

            resp = None
            for key in GEMINI_API_KEYS:
                try:
                    client = genai.Client(api_key=key)
                    resp = client.models.generate_content(
                        model=GEMINI_MODEL,
                        contents=[
                            types.Part.from_bytes(data=image_bytes, mime_type=mime_type),
                            _VISION_PROMPT,
                        ],
                    )
                    if resp and resp.text:
                        break
                except Exception:
                    resp = None
            if resp and resp.text:
                parsed = parse_prescription_json(resp.text)
                return {
                    "summary": parsed.summary,
                    "suggested_topic": parsed.suggested_topic,
                    "disclaimer": MEDICAL_DISCLAIMER,
                    "analysis": parsed.model_dump(),
                }
        except Exception:
            pass

    fallback = PrescriptionAnalysis(
        confidence="low",
        unclear_fields=["offline_or_unreadable"],
        suggested_topic="general health awareness",
        summary="Vision API unavailable or unreadable; please review and enter fields manually.",
        disclaimer=MEDICAL_DISCLAIMER,
    )
    return {
        "summary": fallback.summary,
        "suggested_topic": fallback.suggested_topic,
        "disclaimer": MEDICAL_DISCLAIMER,
        "analysis": fallback.model_dump(),
    }
