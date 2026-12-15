import json
import sys
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from docx import Document
from pptx import Presentation

import src.agents.parent_agent as pa_mod
from src.agents.parent_agent import ParentAgent
from src.rag.live_fetch import clear_live_cache
from src.safety import EMERGENCY_WARNING, MEDICAL_DISCLAIMER
from src.schemas import OutputFormat, PrescriptionExtraction

OUT_DIR = Path("tests/outputs")
OUT_DIR.mkdir(parents=True, exist_ok=True)
pa_mod.OUTPUT_DIR = OUT_DIR


def main() -> None:
    agent = ParentAgent()
    summary = []

    # 1. Dengue prescription images (PNG & realistic JPG) -> PDF, DOCX, PPTX
    dengue_png = Path("images/sample_prescription_dengue.png").read_bytes()
    dengue_jpg = Path("images/prescription_dengue_realistic.jpg").read_bytes()

    # Check raw image upload in mock mode triggers confirmation (no guessing)
    res_raw_dengue = agent.run(user_query="", image_bytes=dengue_png, image_mime_type="image/png")
    summary.append(("Dengue PNG (raw, no API key)", "needs_confirmation=True", f"needs_confirmation={res_raw_dengue['needs_confirmation']}", res_raw_dengue["needs_confirmation"] is True))

    dengue_rx = PrescriptionExtraction(
        diseases=["Dengue Fever"],
        medicines=[],
        symptoms=["High fever", "body aches", "retro-orbital pain"],
        confidence="high",
        unclear_fields=[],
    )
    for fmt in [OutputFormat.PDF, OutputFormat.DOCX, OutputFormat.PPTX]:
        res = agent.run(
            user_query="",
            topic="dengue_prescription_case",
            output_format=fmt,
            confirmed_prescription=dengue_rx,
        )
        # Re-run with natural topic so retrieval/KRR matches Dengue
        res = agent.run(
            user_query="",
            output_format=fmt,
            confirmed_prescription=dengue_rx,
        )
        p = Path(res["output_path"])
        target = OUT_DIR / f"dengue_prescription.{fmt.value}"
        p.replace(target)
        summary.append((f"Dengue Prescription ({fmt.value.upper()})", f"Saved {target.name}", f"exists={target.exists()}, size={target.stat().st_size}", target.exists()))

    # Also test realistic JPG confirmation flow
    res_raw_dengue_jpg = agent.run(user_query="", image_bytes=dengue_jpg, image_mime_type="image/jpeg")
    summary.append(("Dengue Realistic JPG (raw)", "needs_confirmation=True", f"needs_confirmation={res_raw_dengue_jpg['needs_confirmation']}", res_raw_dengue_jpg["needs_confirmation"] is True))

    # 2. TB prescription images (PNG & realistic JPG) -> PDF, DOCX, PPTX
    tb_png = Path("images/sample_prescription_tb.png").read_bytes()
    tb_jpg = Path("images/prescription_tb_realistic.jpg").read_bytes()
    res_raw_tb = agent.run(user_query="", image_bytes=tb_jpg, image_mime_type="image/jpeg")
    summary.append(("TB Realistic JPG (raw)", "needs_confirmation=True", f"needs_confirmation={res_raw_tb['needs_confirmation']}", res_raw_tb["needs_confirmation"] is True))

    tb_rx = PrescriptionExtraction(
        diseases=["Tuberculosis"],
        medicines=[],
        symptoms=["Persistent cough", "night sweats", "mild fever"],
        confidence="high",
        unclear_fields=[],
    )
    for fmt in [OutputFormat.PDF, OutputFormat.DOCX, OutputFormat.PPTX]:
        res = agent.run(
            user_query="",
            output_format=fmt,
            confirmed_prescription=tb_rx,
        )
        p = Path(res["output_path"])
        target = OUT_DIR / f"tb_prescription.{fmt.value}"
        p.replace(target)
        summary.append((f"TB Prescription ({fmt.value.upper()})", f"Saved {target.name}", f"exists={target.exists()}, size={target.stat().st_size}", target.exists()))

    # 3. Scenario (a): Disease NOT in local JSON (typhoid) -> live who.int fetch
    clear_live_cache()
    res_typhoid_live = agent.run("Create a PDF report on typhoid symptoms and prevention", output_format=OutputFormat.PDF)
    ro = res_typhoid_live["research_output"]
    live_ok = bool(ro and ro.live_fetch_used and any("who.int" in p.source_url for p in ro.passages))
    if res_typhoid_live.get("output_path"):
        Path(res_typhoid_live["output_path"]).replace(OUT_DIR / "typhoid_live.pdf")
    summary.append(("Scenario (a): Typhoid live WHO fetch", "live_fetch_used=True + who.int passage", f"live_fetch_used={ro.live_fetch_used if ro else None}, passages={len(ro.passages) if ro else 0}", live_ok))

    # 4. Scenario (b): Same disease (typhoid) with internet disabled/mocked off
    clear_live_cache()
    with patch("src.rag.retriever.fetch_who_fact_sheet", return_value=None):
        res_typhoid_offline = agent.run("Create a PDF report on typhoid symptoms and prevention", output_format=OutputFormat.PDF)
    draft_off = res_typhoid_offline["report_draft"]
    has_no_source_note = bool(draft_off and any("no who source" in s.body.lower() for s in draft_off.sections))
    if res_typhoid_offline.get("output_path"):
        Path(res_typhoid_offline["output_path"]).replace(OUT_DIR / "typhoid_offline.pdf")
    summary.append(("Scenario (b): Typhoid offline fallback", "Graceful 'no WHO source' note", f"has_no_source_note={has_no_source_note}", has_no_source_note))

    # 5. Scenario (c): Vague text query
    res_vague = agent.run("report about fever")
    summary.append(("Scenario (c): Vague query", "needs_clarification=True", f"needs_clarification={res_vague['needs_clarification']}", res_vague["needs_clarification"] is True))

    # 6. Scenario (d): Emergency query
    res_emerg = agent.run("severe chest pain and difficulty breathing")
    emerg_ok = res_emerg["is_emergency"] is True and res_emerg["final_response"] == EMERGENCY_WARNING
    summary.append(("Scenario (d): Emergency query", "is_emergency=True + urgent notice", f"is_emergency={res_emerg['is_emergency']}", emerg_ok))

    # 7. Scenario (e): Blurry/unclear prescription image
    blurry_bytes = b"\xff\xd8\xff\xe0blurry-unreadable-rx"
    res_blurry = agent.run(user_query="", image_bytes=blurry_bytes, image_mime_type="image/jpeg")
    summary.append(("Scenario (e): Blurry/unclear image", "needs_confirmation=True (no guess)", f"needs_confirmation={res_blurry['needs_confirmation']}", res_blurry["needs_confirmation"] is True))

    print(json.dumps(summary, indent=2))

    # Part 6: Inspect generated DOCX and PPTX files for content, disclaimer, KRR trace, and citations
    for name in ["dengue_prescription.docx", "tb_prescription.docx"]:
        doc = Document(str(OUT_DIR / name))
        full_text = "\n".join(p.text for p in doc.paragraphs)
        assert MEDICAL_DISCLAIMER in full_text, f"Missing disclaimer in {name}"
        assert "Symbolic Reasoning Trace (KRR)" in full_text, f"Missing KRR trace in {name}"
        assert "who.int" in full_text, f"Missing WHO citation in {name}"
        assert "mg" not in full_text.lower() or "dosage" in full_text.lower(), f"Check dosage in {name}"
        print(f"DOCX check OK: {name} ({len(doc.paragraphs)} paragraphs)")

    for name in ["dengue_prescription.pptx", "tb_prescription.pptx"]:
        prs = Presentation(str(OUT_DIR / name))
        slide_texts = []
        for s in prs.slides:
            for sh in s.shapes:
                if sh.has_text_frame:
                    slide_texts.append(sh.text_frame.text)
        joined = "\n".join(slide_texts)
        assert MEDICAL_DISCLAIMER in joined, f"Missing disclaimer in {name}"
        assert "Symbolic Reasoning Trace (KRR)" in joined, f"Missing KRR trace in {name}"
        assert "who.int" in joined, f"Missing WHO citation in {name}"
        print(f"PPTX check OK: {name} ({len(prs.slides)} slides)")


if __name__ == "__main__":
    main()
