# Carely — WHO-Grounded Multi-Agent Health Report Generator

Knowledge Representation & Reasoning (BS AI, NUML) — Multi-agent system that produces trustworthy, WHO-grounded health awareness reports in **PDF**, **DOCX**, and **PPTX** formats.

## Architecture
- **Parent Agent** (`src/agents/parent_agent.py`): LangGraph state machine with safety/emergency detection, clarifying questions, retrieval retries (max 2), and Report-to-Research feedback loops (max 2).
- **Research Agent** (`src/agents/research_agent.py`): Combines WHO RAG retrieval (`src/rag/retriever.py`) with the symbolic KRR layer (`src/krr/knowledge_base.py`).
- **Knowledge Layer** (`src/krr/knowledge_base.py`): NetworkX knowledge graph with 12 WHO diseases, `has_symptom`, `belongs_to`, `prevented_by`, and `high_risk` relations, plus forward-chaining rules and a visible reasoning trace.
- **Report Agent** (`src/agents/report_agent.py` & `src/export/exporters.py`): Drafts structured reports with WHO citations, reasoning trace, and medical disclaimer, and exports to PDF, DOCX, or PPTX.
- **UI** (`app.py`): Streamlit chat interface with file download and agent execution logs.

## Quick Start

### 1. Backend & Streamlit UI
```bash
pip install -r requirements.txt
python -m pytest -v
streamlit run app.py
```

### 2. FastAPI + React + Firebase Firestore Frontend
```bash
# Terminal 1: Start FastAPI backend
uvicorn api.main:app --reload --port 8000

# Terminal 2: Start React frontend
cd frontend
cp .env.example .env   # add your Firebase config
npm install
npm run dev
```

## API Endpoints (`api/main.py`)
| Method | Endpoint | Description |
| :--- | :--- | :--- |
| `GET` | `/api/health` | Health check (`{"status":"ok","version":"1.0.0"}`) |
| `POST` | `/api/chat` | Multi-turn Parent Agent chat |
| `POST` | `/api/clarify` | Resume after clarification question |
| `POST` | `/api/generate` | Direct report generation |
| `GET` | `/api/download/{report_id}` | Download generated PDF/DOCX/PPTX |
| `GET` | `/api/logs/{report_id}` | Agent steps + KRR reasoning trace |
| `GET` | `/api/sessions/{session_id}` | Session chat history |

Example:
```bash
curl http://localhost:8000/api/health
curl -X POST http://localhost:8000/api/chat -H "Content-Type: application/json" -d "{\"message\":\"Make a Word report on dengue\",\"session_id\":\"s1\"}"
```

## Technology Decisions
- **Parent Agent:** LangGraph (`StateGraph` with conditional edges, max 2 retries, max 2 feedback loops).
- **Child Agents:** CrewAI (`WHO Health Researcher`, `Health Report Writer`) with custom fallback.
- **RAG:** TF-IDF cosine similarity for offline deterministic reliability (modular for vector DB swap).
- **KRR:** NetworkX graph + 4 forward-chaining rules across 12 WHO diseases.
- **UI:** React + Vite primary; Streamlit (`app.py`) optional demo UI.

## Complete Project Workflow
1. **User Input:** User sends a health query (or uploads a prescription image in-memory via `/api/upload-prescription`).
2. **Safety Check:** `ParentAgent` checks for emergency keywords (`chest pain`, `difficulty breathing`, etc.) and immediately advises urgent medical care if detected.
3. **Clarification:** If the request is vague (e.g., `"report about fever"`), `ParentAgent` asks a clarifying question (`/api/clarify`).
4. **Research (RAG + KRR):** `ResearchAgent` retrieves WHO passages via TF-IDF (`WhoRetriever`) and runs `HealthKnowledgeGraph` forward-chaining rules (`R1`–`R4`).
5. **Quality Retry:** If retrieval relevance or source count is low, `ParentAgent` reformulates the query and retries (max 2).
6. **Report Drafting & Gap Loop:** `ReportAgent` drafts the structured report with WHO citations, reasoning trace, and disclaimer. If any section lacks a source, it requests more research (max 2 loops).
7. **Export & Delivery:** Report is exported to **PDF**, **DOCX**, or **PPTX** and returned with a download link and execution logs.

