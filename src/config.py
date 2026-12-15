import os
from pathlib import Path
from dotenv import load_dotenv

load_dotenv()

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"
WHO_DOCS_DIR = DATA_DIR / "who_docs"
OUTPUT_DIR = Path(os.getenv("OUTPUT_DIR", str(BASE_DIR / "outputs")))
VECTOR_DB_DIR = Path(os.getenv("VECTOR_DB_DIR", str(DATA_DIR / "chroma_db")))

LLM_PROVIDER = os.getenv("LLM_PROVIDER", "mock").lower()
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY", "")
OPENAI_MODEL = os.getenv("OPENAI_MODEL", "gpt-4o-mini")
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "")
GEMINI_API_KEYS = [
    k.strip()
    for k in os.getenv("GEMINI_API_KEYS", GEMINI_API_KEY).split(",")
    if k.strip()
]
if GEMINI_API_KEY and GEMINI_API_KEY not in GEMINI_API_KEYS:
    GEMINI_API_KEYS.insert(0, GEMINI_API_KEY)
GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite")

EMBEDDING_MODEL = os.getenv("EMBEDDING_MODEL", "all-MiniLM-L6-v2")
USE_LOCAL_TFIDF_FALLBACK = os.getenv("USE_LOCAL_TFIDF_FALLBACK", "true").lower() == "true"

MAX_RETRIEVAL_RETRIES = 2
MAX_REPORT_RESEARCH_LOOPS = 2
MIN_RELEVANCE_SCORE = 0.25
MIN_SOURCES_REQUIRED = 1

API_HOST = os.getenv("API_HOST", "0.0.0.0")
API_PORT = int(os.getenv("API_PORT", "8000"))
CORS_ORIGINS = [
    o.strip()
    for o in os.getenv("CORS_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173").split(",")
    if o.strip()
]
CREWAI_ENABLED = os.getenv("CREWAI_ENABLED", "true").lower() == "true"
DEMO_STEP_DELAY = float(os.getenv("DEMO_STEP_DELAY", "0.6"))

