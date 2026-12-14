import re
from typing import Optional
import urllib.request


def fetch_who_page_text(url: str, timeout: int = 8) -> Optional[str]:
    """
    Optional live fetch (FR-13) from a WHO URL.
    Returns extracted plain text or None if offline/unreachable.
    """
    if not url.startswith("https://www.who.int/"):
        raise ValueError("Only official who.int URLs are permitted.")
    try:
        req = urllib.request.Request(
            url,
            headers={"User-Agent": "WHO-Grounded-KRR-Student-Project/1.0"},
        )
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            html = resp.read().decode("utf-8", errors="ignore")
        text = re.sub(r"<script.*?>.*?</script>", " ", html, flags=re.S | re.I)
        text = re.sub(r"<style.*?>.*?</style>", " ", text, flags=re.S | re.I)
        text = re.sub(r"<[^>]+>", " ", text)
        text = re.sub(r"\s+", " ", text).strip()
        return text[:4000] if text else None
    except Exception:
        return None

