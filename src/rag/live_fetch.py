import html as html_lib
import re
from typing import Dict, List, Optional
from urllib.parse import urlparse
import urllib.request

# In-memory per-session cache of fetched WHO pages (key -> dict or None)
_SESSION_CACHE: Dict[str, Optional[Dict[str, str]]] = {}

_TOPIC_SLUG_ALIASES: Dict[str, List[str]] = {
    "typhoid": ["typhoid"],
    "hepatitis": ["hepatitis-b", "hepatitis-a", "hepatitis-c"],
    "hepatitis a": ["hepatitis-a"],
    "hepatitis b": ["hepatitis-b"],
    "hepatitis c": ["hepatitis-c"],
    "dengue": ["dengue-and-severe-dengue"],
    "malaria": ["malaria"],
    "tuberculosis": ["tuberculosis"],
    "cholera": ["cholera"],
    "measles": ["measles"],
    "rabies": ["rabies"],
    "polio": ["poliomyelitis"],
    "ebola": ["ebola-virus-disease"],
    "zika": ["zika-virus"],
    "mpox": ["mpox"],
    "pneumonia": ["pneumonia"],
}

_STOP_WORDS = {
    "report", "about", "awareness", "symptoms", "prevention", "who",
    "fact", "sheet", "pdf", "docx", "pptx", "word", "powerpoint",
    "for", "and", "the", "with", "on", "of", "in", "to", "a", "an",
    "make", "create", "prepare", "generate", "give", "me", "please",
    "disease", "fever", "infection",
}


def clear_live_cache() -> None:
    """Clear the in-memory WHO live-fetch session cache."""
    _SESSION_CACHE.clear()


def is_allowed_who_url(url: str) -> bool:
    """Allow only HTTPS URLs on who.int or subdomains of who.int."""
    parsed = urlparse(url)
    host = (parsed.hostname or "").lower()
    return parsed.scheme == "https" and (host == "who.int" or host.endswith(".who.int"))


def _extract_title_and_text(raw_html: str) -> tuple[str, str]:
    title_match = re.search(r"<h1[^>]*>(.*?)</h1>", raw_html, flags=re.S | re.I)
    if not title_match:
        title_match = re.search(r"<title[^>]*>(.*?)</title>", raw_html, flags=re.S | re.I)
    raw_title = re.sub(r"<[^>]+>", " ", title_match.group(1)) if title_match else "WHO Fact Sheet"
    title = re.sub(r"\s+", " ", html_lib.unescape(raw_title)).strip()

    # Focus on main/article body if present to avoid nav/footer boilerplate
    main_match = re.search(r"<(?:main|article)[^>]*>(.*?)</(?:main|article)>", raw_html, flags=re.S | re.I)
    body_html = main_match.group(1) if main_match else raw_html

    cleaned = re.sub(r"<script.*?>.*?</script>", " ", body_html, flags=re.S | re.I)
    cleaned = re.sub(r"<style.*?>.*?</style>", " ", cleaned, flags=re.S | re.I)
    cleaned = re.sub(r"<nav.*?>.*?</nav>", " ", cleaned, flags=re.S | re.I)
    cleaned = re.sub(r"<footer.*?>.*?</footer>", " ", cleaned, flags=re.S | re.I)
    cleaned = re.sub(r"<[^>]+>", " ", cleaned)
    cleaned = html_lib.unescape(cleaned)
    text = re.sub(r"\s+", " ", cleaned).strip()
    return title, text


def fetch_who_page_text(url: str, timeout: int = 10) -> Optional[str]:
    """
    Fetch plain text from an official who.int URL with a 10s timeout.
    Returns extracted plain text or None if offline/unreachable.
    """
    if not is_allowed_who_url(url):
        raise ValueError("Only official who.int URLs are permitted.")

    if url in _SESSION_CACHE:
        cached = _SESSION_CACHE[url]
        return cached["content"] if cached else None

    try:
        req = urllib.request.Request(
            url,
            headers={"User-Agent": "WHO-Grounded-KRR-Student-Project/1.0"},
        )
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            raw_html = resp.read().decode("utf-8", errors="ignore")
        title, text = _extract_title_and_text(raw_html)
        if not text:
            _SESSION_CACHE[url] = None
            return None
        snippet = text[:3800]
        if len(text) > 3800:
            last_period = snippet.rfind(".")
            if last_period > 500:
                snippet = snippet[: last_period + 1]
        _SESSION_CACHE[url] = {"title": title, "source_url": url, "content": snippet}
        return snippet
    except Exception:
        _SESSION_CACHE[url] = None
        return None


def _candidate_slugs(topic: str) -> List[str]:
    lowered = topic.lower()
    slugs: List[str] = []
    for key, mapped in _TOPIC_SLUG_ALIASES.items():
        if key in lowered:
            for s in mapped:
                if s not in slugs:
                    slugs.append(s)

    tokens = [t for t in re.findall(r"[a-z0-9]+", lowered) if t not in _STOP_WORDS and len(t) > 2]
    if tokens:
        joined = "-".join(tokens)
        if joined not in slugs:
            slugs.append(joined)
        for t in tokens:
            if t not in slugs:
                slugs.append(t)
    return slugs[:5]


def fetch_who_fact_sheet(topic: str, timeout: int = 10) -> Optional[Dict[str, str]]:
    """
    Attempt to fetch a matching WHO fact sheet from who.int for `topic`.
    Uses in-memory session cache and enforces 10s timeout + who.int domain allowlist.
    """
    cache_key = f"topic::{topic.strip().lower()}"
    if cache_key in _SESSION_CACHE:
        return _SESSION_CACHE[cache_key]

    for slug in _candidate_slugs(topic):
        url = f"https://www.who.int/news-room/fact-sheets/detail/{slug}"
        text = fetch_who_page_text(url, timeout=timeout)
        if text:
            cached = _SESSION_CACHE.get(url)
            if cached:
                _SESSION_CACHE[cache_key] = cached
                return cached

    _SESSION_CACHE[cache_key] = None
    return None
