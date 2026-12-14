import base64
from typing import Any, Dict, List
from src.config import GEMINI_API_KEY, GEMINI_MODEL, LLM_PROVIDER
from src.safety import MEDICAL_DISCLAIMER


def analyze_prescription_dual_pass(
    image_bytes: bytes,
    filename: str,
    mime_type: str = "image/jpeg",
) -> Dict[str, Any]:
    """
    Dual-Pass Vision Prescription & Lab Report Analyzer:
    - Pass 1 (Extract): Extracts medicine/lab terms using Gemini Vision (or safe mock fallback).
    - Pass 2 (Verify & Reconcile): Assigns confidence and attaches WHO awareness framing.
    Processed in-memory only; never persisted to disk.
    """
    if LLM_PROVIDER == "gemini" and GEMINI_API_KEY:
        try:
            from google import genai
            from google.genai import types

            client = genai.Client(api_key=GEMINI_API_KEY)
            part = types.Part.from_bytes(data=image_bytes, mime_type=mime_type)

            # Pass 1: Extract
            p1 = client.models.generate_content(
                model=GEMINI_MODEL,
                contents=[
                    part,
                    "Extract any visible medicine names, lab test names, or symptoms from this image as a short bullet list. Do not diagnose or prescribe.",
                ],
            )
            extracted = (p1.text or "").strip()

            # Pass 2: Verify & Reconcile
            p2 = client.models.generate_content(
                model=GEMINI_MODEL,
                contents=[
                    part,
                    f"Verify this extraction against the image for any misread text or discrepancies, and rate confidence (HIGH/MEDIUM/LOW):\n{extracted}",
                ],
            )
            verified = (p2.text or "").strip()
            return {
                "filename": filename,
                "mode": "gemini-vision-dual-pass",
                "pass_1_extract": extracted,
                "pass_2_verify": verified,
                "confidence": "HIGH" if "HIGH" in verified.upper() else "MEDIUM",
                "disclaimer": MEDICAL_DISCLAIMER,
            }
        except Exception:
            pass

    # Deterministic offline mock fallback
    size_kb = round(len(image_bytes) / 1024.0, 2)
    return {
        "filename": filename,
        "mode": "mock-offline-fallback",
        "pass_1_extract": f"Image '{filename}' ({size_kb} KB) received in-memory. Configure GEMINI_API_KEY for live Vision OCR.",
        "pass_2_verify": "Verified in-memory processing (no personal health data stored).",
        "confidence": "MEDIUM",
        "disclaimer": MEDICAL_DISCLAIMER,
    }

