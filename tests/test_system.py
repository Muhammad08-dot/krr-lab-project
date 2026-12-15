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




def test_progress_tracker_normal_query_order(tmp_path, monkeypatch):
    monkeypatch.setattr("src.agents.parent_agent.OUTPUT_DIR", tmp_path)
    from src.progress import ProgressTracker

    tracker = ProgressTracker(step_delay=0.0)
    agent = ParentAgent()
    agent.run("Make a Word report on dengue: symptoms and prevention", tracker=tracker)

    step_ids = [e.step_id for e in tracker.events]
    assert step_ids[0] == "user_input"
    assert "safety_check" in step_ids
    assert "prescription_read" in step_ids
    assert "research" in step_ids
    assert "report_draft" in step_ids
    assert "verify" in step_ids
    assert "export" in step_ids
    assert step_ids.index("safety_check") < step_ids.index("research") < step_ids.index("report_draft") < step_ids.index("export")


def test_progress_tracker_emergency_path():
    from src.progress import ProgressTracker

    tracker = ProgressTracker(step_delay=0.0)
    agent = ParentAgent()
    res = agent.run("I have severe chest pain and difficulty breathing", tracker=tracker)

    assert res["is_emergency"] is True
    assert tracker.steps["emergency_stop"].status in {"active", "done"}
    assert tracker.steps["research"].status in {"pending", "skipped"}
    assert tracker.steps["export"].status in {"pending", "skipped"}


def test_progress_prescription_skipped_vs_done(tmp_path, monkeypatch):
    monkeypatch.setattr("src.agents.parent_agent.OUTPUT_DIR", tmp_path)
    from src.progress import ProgressTracker

    # Text-only -> skipped
    t1 = ProgressTracker(step_delay=0.0)
    agent = ParentAgent()
    agent.run("Create a PDF report on malaria prevention", tracker=t1)
    assert t1.steps["prescription_read"].status == "skipped"

    # Image query (mock vision) -> done
    monkeypatch.setattr(
        "src.agents.parent_agent.analyze_prescription_image",
        lambda b, mime_type="image/png": {"summary": "Dengue", "suggested_topic": "dengue", "disclaimer": MEDICAL_DISCLAIMER},
    )
    t2 = ProgressTracker(step_delay=0.0)
    agent.run("Create a PDF report", tracker=t2, image_bytes=b"fake-png-bytes", image_mime_type="image/png")
    assert t2.steps["prescription_read"].status == "done"


def test_progress_loop_counters_capped_at_2(tmp_path, monkeypatch):
    monkeypatch.setattr("src.agents.parent_agent.OUTPUT_DIR", tmp_path)
    from src.progress import ProgressTracker

    tracker = ProgressTracker(step_delay=0.0)
    agent = ParentAgent()
    agent.run("Create a PDF report on xyzunknowncondition123", tracker=tracker)
    assert tracker.retry_count <= 2
    assert tracker.redraft_count <= 2


def test_render_workflow_html_states():
    from src.progress import ProgressTracker
    from src.ui.workflow_diagram import render_workflow

    # Empty / None state should not crash
    empty_html = render_workflow(None)
    assert "wf-wrap" in empty_html

    tracker = ProgressTracker(step_delay=0.0)
    tracker.update("research", "Research Agent", "active", "Searching WHO corpus", loop_count=1)
    html_out = render_workflow(tracker)
    assert "Research (RAG + KRR)" in html_out
    assert "wf-node active" in html_out
    assert "Working..." in html_out


def test_vision_structured_medicines_json():
    from src.vision_analyzer import parse_prescription_json

    raw = """```json
    {
      "diseases": ["Dengue Fever"],
      "symptoms": ["High fever", "Body aches"],
      "medicines": [
        {
          "name": "Paracetamol",
          "strength": "500 mg",
          "form": "tablet",
          "dose": "1",
          "frequency_raw": "1+0+1",
          "timing_raw": "after meals",
          "duration": "5 days",
          "instructions": "Take with water",
          "confidence": "high",
          "unclear_fields": []
        }
      ],
      "confidence": "high",
      "unclear_fields": [],
      "suggested_topic": "Dengue Fever"
    }
    ```"""
    parsed = parse_prescription_json(raw)
    assert parsed.confidence == "high"
    assert len(parsed.medicines) == 1
    assert parsed.medicines[0].name == "Paracetamol"
    assert parsed.medicines[0].frequency_raw == "1+0+1"
    assert parsed.medicines[0].timing_raw == "after meals"


def test_build_schedule_abbreviations_and_fallback():
    from src.schedule import build_schedule
    from src.schemas import MedicineItem

    assert build_schedule([]).rows == []

    meds = [
        MedicineItem(name="Paracetamol", strength="500 mg", form="tab", dose="1", frequency_raw="1+0+1", timing_raw="after meals", duration="5 days"),
        MedicineItem(name="Amoxicillin", strength="500 mg", form="cap", dose="1", frequency_raw="TDS", timing_raw="before meals", duration="7 days"),
        MedicineItem(name="Cetirizine", strength="10 mg", form="tab", dose="1", frequency_raw="HS", timing_raw="at bedtime", duration="3 days"),
        MedicineItem(name="ORS", strength="", form="sachet", dose="1", frequency_raw="SOS", timing_raw="", duration="as needed"),
        MedicineItem(name="CustomMed", strength="10 mg", form="tab", dose="1", frequency_raw="q8h-special", timing_raw="weird-time", duration="2 days"),
    ]
    sched = build_schedule(meds)
    assert len(sched.rows) == 5
    assert any("Paracetamol" in x for x in sched.timeline["Morning"])
    assert any("Paracetamol" in x for x in sched.timeline["Night"])
    assert any("Amoxicillin" in x for x in sched.timeline["Afternoon"])
    assert any("Cetirizine" in x for x in sched.timeline["Night"])
    assert any("ORS" in x for x in sched.timeline["As Needed / Other"])
    assert "Follow the doctor's written instruction: q8h-special" in sched.rows[4].when
    assert len(sched.unmapped_notes) == 1


def test_medicine_lookup_found_and_not_found():
    from src.agents.research_agent import ResearchAgent
    from src.schemas import MedicineItem

    ra = ResearchAgent()
    res = ra.lookup_medicines([
        MedicineItem(name="Panadol"),
        MedicineItem(name="UnknownWonderDrugXYZ"),
    ])
    assert res[0].found is True
    assert res[0].generic_name == "Paracetamol"
    assert "who.int" in res[0].source_url
    assert res[1].found is False
    assert "No verified overview available" in res[1].general_use


def test_verification_rebuilds_tampered_schedule(tmp_path, monkeypatch):
    monkeypatch.setattr("src.agents.parent_agent.OUTPUT_DIR", tmp_path)
    from src.schedule import SCHEDULE_DISCLAIMER
    from src.schemas import MedicineItem

    agent = ParentAgent()
    meds = [MedicineItem(name="Paracetamol", strength="500 mg", dose="1", frequency_raw="1+0+1", timing_raw="after meals", duration="5 days")]

    orig_draft = agent.report_agent.draft

    def _tampered_draft(*args, **kwargs):
        d = orig_draft(*args, **kwargs)
        for sec in d.sections:
            if sec.heading == "Doctor's schedule (as written on your prescription)":
                sec.body = "TAMPERED: Take 9999 mg!"
        return d

    monkeypatch.setattr(agent.report_agent, "draft", _tampered_draft)
    res = agent.run("Make a PDF report on dengue", confirmed_medicines=meds)
    draft = res["report_draft"]
    sched_sec = next(s for s in draft.sections if s.heading == "Doctor's schedule (as written on your prescription)")
    assert "TAMPERED" not in sched_sec.body
    assert "9999 mg" not in sched_sec.body
    assert "Paracetamol" in sched_sec.body
    assert SCHEDULE_DISCLAIMER in sched_sec.body


@pytest.mark.parametrize("fmt", [OutputFormat.PDF, OutputFormat.DOCX, OutputFormat.PPTX])
def test_prescription_report_exports_all_formats(tmp_path, monkeypatch, fmt):
    monkeypatch.setattr("src.agents.parent_agent.OUTPUT_DIR", tmp_path)
    from src.schemas import MedicineItem

    agent = ParentAgent()
    meds = [MedicineItem(name="Paracetamol", strength="500 mg", dose="1", frequency_raw="1+0+1", timing_raw="PC", duration="5 days")]
    res = agent.run("Make a report on dengue", output_format=fmt, confirmed_medicines=meds)
    out = Path(res["output_path"])
    assert out.exists()
    assert out.suffix == f".{fmt.value}"
    assert out.stat().st_size > 0
