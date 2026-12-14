from typing import Dict
from src.config import GEMINI_API_KEY, GEMINI_MODEL, LLM_PROVIDER
from src.safety import MEDICAL_DISCLAIMER


def analyze_prescription_image(image_bytes: bytes, mime_type: str = "image/png") -> Dict[str, str]:
    """
    Analyze an uploaded doctor's prescription image using Gemini Vision.
    Returns structured summary, a suggested WHO report topic, and the medical disclaimer.
    """
    if not image_bytes:
        return {
            "summary": "No image data provided.",
            "suggested_topic": "",
            "disclaimer": MEDICAL_DISCLAIMER,
        }

    if LLM_PROVIDER == "gemini" and GEMINI_API_KEY:
        try:
            from google import genai
            from google.genai import types

            client = genai.Client(api_key=GEMINI_API_KEY)
            prompt = (
                "You are a careful medical-record reading assistant. Read this doctor's prescription image "
                "and return:\n"
                "1. Visible Diagnosis / Symptoms (if written)\n"
                "2. Prescribed Medications & Dosages (list each clearly)\n"
                "3. General Care / Follow-up Notes (if written)\n"
                "4. On the final line, write exactly: SUGGESTED_TOPIC: <short disease or health topic name>\n\n"
                "Do not invent unreadable text; mark unclear items as [unclear]. Do not give new medical advice."
            )
            resp = client.models.generate_content(
                model=GEMINI_MODEL,
                contents=[
                    types.Part.from_bytes(data=image_bytes, mime_type=mime_type),
                    prompt,
                ],
            )
            text = (resp.text or "").strip()
            import re

            suggested_topic = "general health awareness"
            lines = []
            for line in text.splitlines():
                m = re.search(r"SUGGESTED_TOPIC:\s*(.+)$", line, flags=re.IGNORECASE)
                if m:
                    suggested_topic = m.group(1).strip().strip("*`") or suggested_topic
                else:
                    lines.append(line)
            return {
                "summary": "\n".join(lines).strip() or text,
                "suggested_topic": suggested_topic,
                "disclaimer": MEDICAL_DISCLAIMER,
            }
        except Exception as exc:
            return {
                "summary": f"Could not analyze prescription image with Gemini Vision ({exc}).",
                "suggested_topic": "",
                "disclaimer": MEDICAL_DISCLAIMER,
            }

    return {
        "summary": (
            "Prescription image received. Configure LLM_PROVIDER=gemini and GEMINI_API_KEY in .env "
            "to enable automatic Gemini Vision prescription reading."
        ),
        "suggested_topic": "",
        "disclaimer": MEDICAL_DISCLAIMER,
    }
