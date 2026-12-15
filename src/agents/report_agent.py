from pathlib import Path
from typing import List, Optional
from src.config import CREWAI_ENABLED
from src.export.exporters import export_report
from src.llm import synthesize_text
from src.progress import ProgressTracker
from src.safety import MEDICAL_DISCLAIMER
from src.schedule import SCHEDULE_DISCLAIMER
from src.schemas import (
    MedicineOverviewItem,
    MedicineSchedule,
    OutputFormat,
    ReportDraft,
    ReportSection,
    ResearchOutput,
)

try:
    from crewai import Agent as CrewAgent
    _CREWAI_AVAILABLE = True
except Exception:
    _CREWAI_AVAILABLE = False


def format_schedule_text(schedule: MedicineSchedule) -> str:
    """Format MedicineSchedule deterministically as a table + day-timeline + disclaimer."""
    if not schedule.rows:
        return (
            "No medicines were listed on the confirmed prescription.\n\n"
            f"{SCHEDULE_DISCLAIMER}"
        )

    lines = [
        "| Medicine | Strength | How much | When | Before/after meal | Duration |",
        "| :--- | :--- | :--- | :--- | :--- | :--- |",
    ]
    for r in schedule.rows:
        lines.append(
            f"| {r.medicine} | {r.strength or '-'} | {r.how_much} | {r.when} | {r.before_after_meal} | {r.duration} |"
        )

    lines.append("")
    lines.append("Day Timeline:")
    for slot in ["Morning", "Afternoon", "Evening", "Night", "As Needed / Other"]:
        items = schedule.timeline.get(slot, [])
        if items:
            lines.append(f"• {slot}: " + "; ".join(items))
        else:
            lines.append(f"• {slot}: None")

    lines.append("")
    lines.append(SCHEDULE_DISCLAIMER)
    return "\n".join(lines)


class ReportAgent:
    """Child Agent 2: Drafts WHO-grounded reports with reasoning trace and exports them."""

    def _build_rag_context(self, research: ResearchOutput) -> str:
        passages_text = "\n\n".join(
            f"[Source: {p.title} | URL: {p.source_url} | Relevance: {p.relevance_score}]\n{p.content}"
            for p in research.passages
        )
        inf = research.knowledge_inference
        krr_text = (
            f"Matched Diseases: {', '.join(inf.matched_diseases) or 'None'}\n"
            f"Categories: {', '.join(inf.disease_categories) or 'General Health'}\n"
            f"Prevention Measures: {', '.join(inf.prevention_measures) or 'Standard hygiene'}\n"
            f"High-Risk Groups: {', '.join(inf.high_risk_groups) or 'General population'}"
        )
        return f"=== WHO RAG PASSAGES ===\n{passages_text}\n\n=== KRR KNOWLEDGE GRAPH ===\n{krr_text}"

    def draft(
        self,
        topic: str,
        research: ResearchOutput,
        tracker: Optional[ProgressTracker] = None,
        medicine_overviews: Optional[List[MedicineOverviewItem]] = None,
        medicine_schedule: Optional[MedicineSchedule] = None,
        is_prescription_report: bool = False,
    ) -> ReportDraft:
        if CREWAI_ENABLED and _CREWAI_AVAILABLE:
            try:
                _writer = CrewAgent(
                    role="Health Report Writer",
                    goal="Write a structured WHO-cited report with disclaimer",
                    backstory="You never make unsourced claims.",
                    verbose=False,
                    allow_delegation=False,
                )
            except Exception:
                pass
        passages = research.passages
        inf = research.knowledge_inference
        citations = list(dict.fromkeys(p.source_url for p in passages))
        rag_context = self._build_rag_context(research)

        sections: List[ReportSection] = []
        missing_source_sections: List[str] = []

        if not passages:
            missing_source_sections.append("Summary")

        # 1. Summary
        fallback_summary = (
            f"This awareness report summarizes World Health Organization (WHO) information on '{topic}'. "
            f"Related WHO categories identified by symbolic reasoning: {', '.join(inf.disease_categories) or 'General Health'}."
        )
        summary_prompt = (
            f"You are a WHO-grounded public health report writer. Based ONLY on the retrieved WHO RAG passages "
            f"and KRR knowledge graph below, write a clear, informative 4-5 sentence executive summary on '{topic}'. "
            f"Explain what the condition is, how it spreads or develops, and its public health significance. "
            f"Do NOT invent statistics or give personal medical diagnosis.\n\n{rag_context}"
        )
        summary_body = synthesize_text(summary_prompt, fallback_summary)
        sections.append(
            ReportSection(
                heading="Summary",
                body=summary_body,
                citations=citations[:2],
            )
        )

        # 2. WHO Findings & Symptoms
        if passages:
            fallback_findings = "\n\n".join(f"{p.title}: {p.content}" for p in passages)
            findings_prompt = (
                f"Using ONLY the retrieved WHO RAG passages and KRR symptoms below, write a well-structured, "
                f"detailed description of '{topic}' covering key WHO findings, transmission/causes, and common symptoms "
                f"(use clear short paragraphs and bullet points for symptoms). Do not add unsourced claims.\n\n{rag_context}"
            )
            findings_body = synthesize_text(findings_prompt, fallback_findings)
            sections.append(
                ReportSection(
                    heading="WHO Findings & Symptoms",
                    body=findings_body,
                    citations=citations,
                )
            )
        else:
            missing_source_sections.append("WHO Findings & Symptoms")

        # 3. Prevention Measures
        if inf.prevention_measures:
            fallback_prev = "Recommended prevention measures from WHO knowledge rules:\n" + "\n".join(
                f"• {m}" for m in inf.prevention_measures
            )
        else:
            fallback_prev = "Follow standard WHO hygiene, vaccination, and public health guidance."
        prev_prompt = (
            f"Using ONLY the WHO RAG passages and KRR prevention measures below, explain practical prevention "
            f"and control measures for '{topic}' in clear bullet points with brief explanations of why each measure helps. "
            f"Do not give personal medical prescriptions.\n\n{rag_context}"
        )
        prev_body = synthesize_text(prev_prompt, fallback_prev)
        sections.append(
            ReportSection(
                heading="Prevention Measures",
                body=prev_body,
                citations=citations,
            )
        )

        # 4. At-Risk Groups (KRR Rule R3)
        if inf.include_at_risk_section and inf.high_risk_groups:
            fallback_risk = "Populations at higher risk according to WHO knowledge rules:\n" + "\n".join(
                f"• {g}" for g in inf.high_risk_groups
            )
            risk_prompt = (
                f"Using ONLY the WHO RAG passages and KRR high-risk groups below, clearly describe which populations "
                f"are at higher risk for '{topic}' and what precautions are highlighted by WHO.\n\n{rag_context}"
            )
            risk_body = synthesize_text(risk_prompt, fallback_risk)
            sections.append(
                ReportSection(
                    heading="At-Risk Groups",
                    body=risk_body,
                    citations=citations,
                )
            )

        if is_prescription_report:
            # 5. Your medicines: overview
            ov_lines: List[str] = []
            ov_cites: List[str] = []
            if medicine_overviews:
                for ov in medicine_overviews:
                    if ov.found:
                        ov_lines.append(
                            f"• {ov.name} ({ov.generic_name} — {ov.drug_class}): "
                            f"{ov.general_use} Precautions: {ov.precautions} "
                            f"Source: {ov.source_name}. {ov.note}"
                        )
                        if ov.source_url and ov.source_url not in ov_cites:
                            ov_cites.append(ov.source_url)
                    else:
                        ov_lines.append(f"• {ov.name}: {ov.general_use} {ov.note}")
            else:
                ov_lines.append("No medicines were listed on the confirmed prescription.")
            sections.append(
                ReportSection(
                    heading="Your medicines: overview",
                    body="\n".join(ov_lines),
                    citations=ov_cites or citations[:1],
                )
            )

            # 6. Doctor's schedule (verbatim, NOT rewritten by LLM)
            sched_body = (
                format_schedule_text(medicine_schedule)
                if medicine_schedule is not None
                else f"No schedule available.\n\n{SCHEDULE_DISCLAIMER}"
            )
            sections.append(
                ReportSection(
                    heading="Doctor's schedule (as written on your prescription)",
                    body=sched_body,
                    citations=[],
                )
            )

        if tracker is not None:
            tracker.update(
                "report_draft",
                "Report Agent",
                "active",
                f"Drafted {len(sections)} WHO-grounded sections",
                loop_count=tracker.redraft_count,
            )

        return ReportDraft(
            title=f"Carely — WHO-Grounded Health Awareness Report: {topic.title()}",
            topic=topic,
            disclaimer=MEDICAL_DISCLAIMER,
            sections=sections,
            reasoning_trace=inf.reasoning_trace,
            references=citations,
            missing_source_sections=missing_source_sections,
            is_prescription_report=is_prescription_report,
            medicine_schedule=medicine_schedule,
        )

    def export(self, draft: ReportDraft, fmt: OutputFormat, output_path: Path) -> Path:
        return export_report(draft, fmt, output_path)
