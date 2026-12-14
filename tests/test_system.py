from pathlib import Path
import pytest

from src.agents.parent_agent import ParentAgent
from src.krr.knowledge_base import HealthKnowledgeGraph
from src.rag.retriever import WhoRetriever
from src.safety import MEDICAL_DISCLAIMER, EMERGENCY_WARNING, detect_emergency
from src.schemas import OutputFormat


def test_krr_diseases_and_rules():
    kb = HealthKnowledgeGraph()
    diseases = kb.get_diseases()
    assert len(diseases) >= 12
    assert "Dengue" in diseases

    inf = kb.infer("I have high fever and body aches")
    assert "Dengue" in inf.matched_diseases
    assert "vector-borne" in inf.disease_categories
    assert inf.include_vector_control_section is True
    assert inf.include_at_risk_section is True
    assert len(inf.reasoning_trace) >= 2


def test_rag_retriever():
    retriever = WhoRetriever()
    results = retriever.retrieve("dengue symptoms prevention", top_k=3)
    assert len(results) >= 1
    assert "who.int" in results[0].source_url
    assert results[0].relevance_score > 0.0


def test_emergency_detection():
    is_emerg, matched = detect_emergency("I have severe chest pain and difficulty breathing")
    assert is_emerg is True
    assert "chest pain" in matched


def test_parent_agent_dengue_docx(tmp_path, monkeypatch):
    monkeypatch.setattr("src.agents.parent_agent.OUTPUT_DIR", tmp_path)
    agent = ParentAgent()
    res = agent.run("Make a Word report on dengue: symptoms, prevention, and statistics.")
    assert res["is_emergency"] is False
    assert res["needs_clarification"] is False
    out_file = Path(res["output_path"])
    assert out_file.exists()
    assert out_file.suffix == ".docx"
    assert MEDICAL_DISCLAIMER in res["final_response"]


def test_parent_agent_vague_request():
    agent = ParentAgent()
    res = agent.run("report about fever")
    assert res["needs_clarification"] is True
    assert "clarify" in res["clarification_question"].lower()


def test_parent_agent_tb_pptx(tmp_path, monkeypatch):
    monkeypatch.setattr("src.agents.parent_agent.OUTPUT_DIR", tmp_path)
    agent = ParentAgent()
    res = agent.run("Prepare a PowerPoint on tuberculosis prevention for students")
    out_file = Path(res["output_path"])
    assert out_file.exists()
    assert out_file.suffix == ".pptx"


def test_parent_agent_pdf_export(tmp_path, monkeypatch):
    monkeypatch.setattr("src.agents.parent_agent.OUTPUT_DIR", tmp_path)
    agent = ParentAgent()
    res = agent.run("Create a PDF report on malaria prevention and risk groups")
    out_file = Path(res["output_path"])
    assert out_file.exists()
    assert out_file.suffix == ".pdf"


def test_parent_agent_emergency():
    agent = ParentAgent()
    res = agent.run("I have chest pain and cannot breathe")
    assert res["is_emergency"] is True
    assert res["final_response"] == EMERGENCY_WARNING


def test_prescription_analyzer_empty_and_sample():
    from src.vision_analyzer import analyze_prescription_image

    empty_res = analyze_prescription_image(b"")
    assert "No image data" in empty_res["summary"]
    assert empty_res["disclaimer"] == MEDICAL_DISCLAIMER

    sample_path = Path("images/sample_prescription.png")
    if sample_path.exists():
        res = analyze_prescription_image(sample_path.read_bytes(), mime_type="image/png")
        assert res["summary"]
        assert res["disclaimer"] == MEDICAL_DISCLAIMER


