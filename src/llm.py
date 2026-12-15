from typing import Optional
from src.config import (
    GEMINI_API_KEY,
    GEMINI_API_KEYS,
    GEMINI_MODEL,
    LLM_PROVIDER,
    OPENAI_API_KEY,
    OPENAI_MODEL,
)


def synthesize_text(prompt: str, fallback: str) -> str:
    """
    Synthesize text using the configured LLM provider (openai, gemini, or mock).
    Always falls back cleanly to the deterministic grounded text if no key is set
    or if the provider call fails.
    """
    if LLM_PROVIDER == "openai" and OPENAI_API_KEY:
        try:
            from openai import OpenAI

            client = OpenAI(api_key=OPENAI_API_KEY)
            resp = client.chat.completions.create(
                model=OPENAI_MODEL,
                messages=[{"role": "user", "content": prompt}],
                temperature=0.2,
            )
            return resp.choices[0].message.content or fallback
        except Exception:
            return fallback

    if LLM_PROVIDER == "gemini" and GEMINI_API_KEYS:
        from google import genai

        for key in GEMINI_API_KEYS:
            try:
                client = genai.Client(api_key=key)
                resp = client.models.generate_content(
                    model=GEMINI_MODEL,
                    contents=prompt,
                )
                if resp.text:
                    return resp.text
            except Exception:
                continue
        return fallback

    return fallback

