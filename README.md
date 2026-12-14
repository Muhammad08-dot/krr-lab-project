# WHO-Grounded Multi-Agent Health Report Generator

A Knowledge Representation & Reasoning (KRR) multi-agent system with 1 Parent Agent and 2 Child Agents that generates WHO-grounded health reports in PDF, DOCX, and PPTX.

## Architecture
- **Parent Agent** (`src/agents/parent_agent.py`): LangGraph `StateGraph` orchestrator handling safety/emergency checks, query clarification, retrieval retry (max 2), and report-to-research feedback loop (max 2).
- **Research Agent** (`src/agents/research_agent.py`): Child agent combining local TF-IDF RAG (`src/rag/retriever.py`) over WHO fact sheets with KRR graph reasoning (`src/krr/knowledge_base.py`).
- **Report Agent** (`src/agents/report_agent.py`): Child agent that drafts structured health reports, flags evidence gaps, and exports to PDF, DOCX, or PPTX (`src/export/exporters.py`).
- **KRR Layer** (`src/krr/knowledge_base.py`): NetworkX directed graph covering 12 WHO diseases, semantic relations, and 4 forward-chaining rules (`R1`–`R4`).
- **Streamlit UI** (`app.py`): Interactive web interface for querying, clarification, report preview, and file download.

## Workflow
1. **Safety Check**: Screens user input for emergency symptoms and halts with urgent care guidance if detected.
2. **Clarification**: Requests clarification if the query is too vague.
3. **Research**: Research Agent retrieves relevant WHO fact sheets (TF-IDF) and runs KRR forward-chaining rules.
4. **Quality Retry**: Parent Agent retries retrieval (up to 2 times) if evidence quality is insufficient.
5. **Report Drafting & Gap Loop**: Report Agent drafts the report; if gaps remain, loops back to Research Agent (up to 2 times).
6. **Export**: Generates downloadable PDF, DOCX, or PPTX report with grounding citations and medical disclaimer.

## Tech Decisions
- **LangGraph**: Deterministic state-machine orchestration with conditional edges and bounded retry/feedback loops.
- **CrewAI (with fallback)**: Used for child agent roles, with automatic fallback to custom callables if unavailable.
- **TF-IDF**: Chosen for offline determinism, zero API cost, and reproducible retrieval over the local WHO corpus.
- **NetworkX**: Lightweight in-memory directed graph for disease-symptom-prevention representation and rule inference.

## Quick Start
```bash
pip install -r requirements.txt
python -m pytest -v
streamlit run app.py
```

## Folder Structure
```text
krr-lab-project/
├── app.py
├── requirements.txt
├── .env.example
├── README.md
├── data/
│   └── who_docs/
│       └── who_fact_sheets.json
├── docs/
│   └── PROJECT_REPORT.md
├── scripts/
│   └── evaluate.py
├── src/
│   ├── config.py
│   ├── grounding.py
│   ├── llm.py
│   ├── safety.py
│   ├── schemas.py
│   ├── agents/
│   │   ├── parent_agent.py
│   │   ├── research_agent.py
│   │   └── report_agent.py
│   ├── export/
│   │   └── exporters.py
│   ├── krr/
│   │   └── knowledge_base.py
│   └── rag/
│       └── retriever.py
└── tests/
    └── test_system.py
```
