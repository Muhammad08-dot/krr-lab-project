import html
from pathlib import Path
from docx import Document
from pptx import Presentation
from pptx.util import Inches, Pt
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer

from src.schemas import OutputFormat, ReportDraft


def export_docx(draft: ReportDraft, output_path: Path) -> Path:
    output_path.parent.mkdir(parents=True, exist_ok=True)
    doc = Document()
    doc.add_heading(draft.title, level=0)

    p_disc = doc.add_paragraph()
    run = p_disc.add_run(draft.disclaimer)
    run.bold = True

    for sec in draft.sections:
        doc.add_heading(sec.heading, level=1)
        doc.add_paragraph(sec.body)
        if sec.citations:
            doc.add_paragraph("Sources: " + "; ".join(sec.citations))

    if draft.reasoning_trace:
        doc.add_heading("Symbolic Reasoning Trace (KRR)", level=1)
        for item in draft.reasoning_trace:
            doc.add_paragraph(
                f"[{item.rule_id}] {item.rule_name}: IF {item.condition} THEN {item.conclusion}",
                style="List Bullet",
            )

    if draft.references:
        doc.add_heading("References", level=1)
        for ref in draft.references:
            doc.add_paragraph(ref, style="List Bullet")

    doc.save(str(output_path))
    return output_path


def export_pptx(draft: ReportDraft, output_path: Path) -> Path:
    output_path.parent.mkdir(parents=True, exist_ok=True)
    prs = Presentation()

    # Title slide
    title_slide = prs.slides.add_slide(prs.slide_layouts[0])
    title_slide.shapes.title.text = draft.title
    title_slide.placeholders[1].text = f"Topic: {draft.topic}\n\n{draft.disclaimer}"

    # Content slides
    for sec in draft.sections:
        slide = prs.slides.add_slide(prs.slide_layouts[1])
        slide.shapes.title.text = sec.heading
        tf = slide.placeholders[1].text_frame
        tf.text = sec.body[:900]
        if sec.citations:
            p = tf.add_paragraph()
            p.text = "Sources: " + "; ".join(sec.citations)
            p.font.size = Pt(11)

    # Reasoning trace slide
    if draft.reasoning_trace:
        slide = prs.slides.add_slide(prs.slide_layouts[1])
        slide.shapes.title.text = "Symbolic Reasoning Trace (KRR)"
        tf = slide.placeholders[1].text_frame
        tf.text = "\n".join(
            f"• [{r.rule_id}] {r.condition} → {r.conclusion}"
            for r in draft.reasoning_trace[:6]
        )

    # References slide
    if draft.references:
        slide = prs.slides.add_slide(prs.slide_layouts[1])
        slide.shapes.title.text = "WHO References"
        tf = slide.placeholders[1].text_frame
        tf.text = "\n".join(f"• {ref}" for ref in draft.references)

    prs.save(str(output_path))
    return output_path


def export_pdf(draft: ReportDraft, output_path: Path) -> Path:
    output_path.parent.mkdir(parents=True, exist_ok=True)
    doc = SimpleDocTemplate(str(output_path), pagesize=letter)
    styles = getSampleStyleSheet()
    story = []

    story.append(Paragraph(html.escape(draft.title), styles["Title"]))
    story.append(Spacer(1, 12))
    story.append(Paragraph(f"<b>{html.escape(draft.disclaimer)}</b>", styles["Normal"]))
    story.append(Spacer(1, 12))

    for sec in draft.sections:
        story.append(Paragraph(html.escape(sec.heading), styles["Heading2"]))
        safe_body = html.escape(sec.body).replace("\n", "<br/>")
        story.append(Paragraph(safe_body, styles["Normal"]))
        if sec.citations:
            safe_cites = html.escape("; ".join(sec.citations))
            story.append(Paragraph(f"<i>Sources: {safe_cites}</i>", styles["Normal"]))
        story.append(Spacer(1, 10))

    if draft.reasoning_trace:
        story.append(Paragraph("Symbolic Reasoning Trace (KRR)", styles["Heading2"]))
        for r in draft.reasoning_trace:
            story.append(
                Paragraph(
                    f"• <b>[{html.escape(r.rule_id)}]</b> {html.escape(r.condition)} &rarr; {html.escape(r.conclusion)}",
                    styles["Normal"],
                )
            )
        story.append(Spacer(1, 10))

    if draft.references:
        story.append(Paragraph("WHO References", styles["Heading2"]))
        for ref in draft.references:
            story.append(Paragraph(f"• {html.escape(ref)}", styles["Normal"]))

    doc.build(story)
    return output_path


def export_report(draft: ReportDraft, fmt: OutputFormat, output_path: Path) -> Path:
    if fmt == OutputFormat.DOCX:
        return export_docx(draft, output_path)
    if fmt == OutputFormat.PPTX:
        return export_pptx(draft, output_path)
    return export_pdf(draft, output_path)

