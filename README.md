# Carely: WHO-Grounded Health Report Generator (RAG, LangGraph & CrewAI)

A Knowledge Representation & Reasoning (KRR) multi-agent system with 1 Parent Agent and 2 Child Agents that generates WHO-grounded health awareness reports in PDF, DOCX, and PPTX, including prescription reading, grounded medicine overviews, and deterministic medicine schedules.

## Architecture
- **Parent Agent** (`src/agents/parent_agent.py`): LangGraph `StateGraph` orchestrator handling safety/emergency checks, prescription reading, query clarification, retrieval retry (max 2), report-to-research verification loop (max 2), and live progress tracking.
- **Research Agent** (`src/agents/research_agent.py`): Child agent combining Hybrid RAG (`src/rag/retriever.py`, `src/rag/live_fetch.py`), KRR graph reasoning (`src/krr/knowledge_base.py`), and grounded medicine lookup (`data/medicine_info.json`).
- **Report Agent** (`src/agents/report_agent.py`): Child agent that drafts WHO-grounded awareness reports, inserts the deterministic doctor's medicine schedule (`src/schedule.py`), and exports to PDF, DOCX, or PPTX (`src/export/exporters.py`).
- **Vision Analyzer** (`src/vision_analyzer.py`): In-memory prescription image analyzer using Gemini Vision (`src/llm.py`) with structured JSON output and no disk persistence.
- **KRR Layer** (`src/krr/knowledge_base.py`): NetworkX directed graph covering 12 WHO diseases, semantic relations, and 4 forward-chaining rules (`R1`–`R4`).
- **Streamlit UI** (`app.py`): Interactive interface with text chat, prescription image upload + mandatory medicine confirmation table, live workflow diagram (`src/ui/workflow_diagram.py`), and file download.

## Safety Rules
- Awareness report only: no personal diagnosis, no dose recommendations, and no treatment changes.
- Prescription schedule **only restates** what the doctor wrote on the prescription; unmappable values fall back to the doctor's raw written instruction.
- Emergency keywords (e.g., chest pain, difficulty breathing) halt the pipeline immediately with urgent-care guidance.

## Workflow
1. **Safety Check**: Screens user input for emergency symptoms.
2. **Prescription Reading & Confirmation**: Extracts structured medicines/symptoms in memory and requires user confirmation via an editable table.
3. **Clarification**: Requests clarification if a text query is too vague.
4. **Hybrid Research & Medicine Lookup**: Retrieves WHO fact sheets, runs KRR rules `R1`–`R4`, and looks up confirmed medicines in `data/medicine_info.json`.
5. **Report Drafting & Verification Loop**: Drafts the report, inserts the deterministic schedule, and verifies claims against WHO sources and confirmed prescription data (max 2 loops).
6. **Export**: Generates downloadable PDF, DOCX, or PPTX report with citations, KRR trace, and medical disclaimer.

## Quick Start
```bash
pip install -r requirements.txt
python -m pytest -v
streamlit run app.py
```

## Branches
- `main`: Final clean submission version (stable, always runnable).
- `dev`: Working integration branch created from `main`.
- `feature/prescription-upload`: Vision extraction, confirmation, and hybrid RAG with `who.int` fallback.
- `feature/medicine-schedule`: Grounded medicines overview (`data/medicine_info.json`) and deterministic schedule builder (`src/schedule.py`).
- `feature/live-workflow-diagram`: Progress tracker (`src/progress.py`) and live Streamlit workflow diagram (`src/ui/workflow_diagram.py`).
- `test/e2e-verification`: Unit tests, end-to-end verification scripts, and test outputs.
- `archive/full-web-version`: Archived full web stack (React, FastAPI, Firebase) from the earlier prototype.

## Folder Structure
```text
krr-lab-project/
├── app.py
├── pytest.ini
├── requirements.txt
├── .env.example
├── README.md
├── data/
│   ├── medicine_info.json
│   └── who_docs/
│       └── who_fact_sheets.json
├── docs/
│   └── PROJECT_REPORT.md
├── scripts/
│   ├── evaluate.py
│   └── run_e2e_part5.py
├── src/
│   ├── config.py
│   ├── grounding.py
│   ├── llm.py
│   ├── progress.py
│   ├── safety.py
│   ├── schedule.py
│   ├── schemas.py
│   ├── vision_analyzer.py
│   ├── agents/
│   │   ├── parent_agent.py
│   │   ├── research_agent.py
│   │   └── report_agent.py
│   ├── export/
│   │   └── exporters.py
│   ├── krr/
│   │   └── knowledge_base.py
│   ├── rag/
│   │   ├── live_fetch.py
│   │   └── retriever.py
│   └── ui/
│       └── workflow_diagram.py
└── tests/
    └── test_system.py
```
