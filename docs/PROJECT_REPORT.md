# Project Report: WHO-Grounded Multi-Agent Health Report Generator

**Course:** Knowledge Representation & Reasoning · BS Artificial Intelligence · NUML  
**Date:** December 2026  

## 1. Architecture
| Component | Implementation |
| :--- | :--- |
| `api/main.py` | FastAPI backend (7 endpoints: `health`, `chat`, `clarify`, `generate`, `download`, `logs`, `sessions`) |
| `frontend/` | React + Vite UI (multi-turn chat, clarify flow, format selector, download, logs panel) |
| `src/agents/parent_agent.py` | LangGraph `StateGraph` Parent Agent (emergency check, clarification, retries, feedback loop) |
| `src/agents/research_agent.py` | CrewAI child agent (`WHO Health Researcher`) with LangGraph/custom fallback |
| `src/agents/report_agent.py` | CrewAI child agent (`Health Report Writer`) with LangGraph/custom fallback |
| `src/krr/knowledge_base.py` | NetworkX directed graph + 4 forward-chaining rules (12 WHO diseases) |
| `src/rag/retriever.py` | TF-IDF cosine-similarity retriever over 13 WHO fact sheets |
| `src/export/exporters.py` | PDF (`reportlab`), DOCX (`python-docx`), PPTX (`python-pptx`) exporters |
| `src/schemas.py` & `src/config.py` | Pydantic request/response models and environment config loader |
| `app.py` | Optional Streamlit demo UI |

## 2. Technology Decisions
- **Parent Agent:** LangGraph (`StateGraph` with conditional edges, retrieval retries max 2, Report-to-Research feedback loop max 2).
- **Child Agents:** CrewAI (PRD default); graceful fallback to custom callables if `crewai` is unavailable.
- **RAG:** TF-IDF cosine similarity (chosen over ChromaDB/FAISS for offline reliability, zero API cost, and deterministic demo on the 13-doc corpus; `retriever.py` is modular for vector DB swap).
- **KRR:** NetworkX graph + 4 forward-chaining rules (`R1_SYMPTOM_OVERLAP` / `R1_TOPIC_MATCH`, `R2_VECTOR_BORNE_CONTROL`, `R3_HIGH_RISK_GROUPS`, `R4_HYGIENE_PREVENTION`) across 12 diseases.
- **UI:** React + Vite primary web app; Streamlit optional demo UI.

## 3. Verification & Evaluation — 10-Step Audit
| Step | Command | Result | Verdict |
| :--- | :--- | :--- | :--- |
| 1 | `python -m pytest -v` | 12/12 passed, no stubs | PASS |
| 2 | `python -m scripts.evaluate` | Top-3 100%, KRR 12/12, Grounding 100% | PASS |
| 3 | `uvicorn api.main:app --port 8000` | Health 200 | PASS |
| 4 | `GET /api/health` | `{"status":"ok","version":"1.0.0"}` | PASS |
| 5 | `POST /api/chat` (chest pain) | `is_emergency=true`, no download | PASS |
| 6 | `POST /api/chat` (fever) | `needs_clarification=true` | PASS |
| 7 | `POST /api/chat` (dengue docx) | download + disclaimer + logs | PASS |
| 8 | backend stop | stopped | PASS |
| 9 | `frontend` `npm run build` | `npm` not installed in environment | ENV-BLOCKED |
| 10 | code-level audit | 27/27 agent checks | PASS |

## 4. Known Limitations
- TF-IDF retrieval instead of dense vector DB (justified above for offline reliability).
- Corpus of 13 WHO fact sheets (PRD target 20–30; expandable).
- Live WHO fetch (`FR-13`) is optional.

