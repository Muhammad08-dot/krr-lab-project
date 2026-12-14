from pathlib import Path
from typing import List
from src.config import CREWAI_ENABLED
from src.export.exporters import export_report
from src.llm import synthesize_text
from src.safety import MEDICAL_DISCLAIMER
from src.schemas import OutputFormat, ReportDraft, ReportSection, ResearchOutput

try:
    from crewai import Agent as CrewAgent
    _CREWAI_AVAILABLE = True
except Exception:
    _CREWAI_AVAILABLE = False


class ReportAgent:
    """Child Agent 2: Drafts WHO-grounded reports with reasoning trace and exports them."""

    def draft(self, topic: str, research: ResearchOutput) -> ReportDraft:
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

        sections: List[ReportSection] = []
        missing_source_sections: List[str] = []

        if not passages:
            missing_source_sections.append("Summary")

        # 1. Summary
        fallback_summary = (
            f"This awareness report summarizes World Health Organization (WHO) information on '{topic}'. "
            f"Related WHO categories identified by symbolic reasoning: {', '.join(inf.disease_categories) or 'General Health'}."
        )
        context_snippets = "\n".join(f"- {p.title}: {p.content[:300]}" for p in passages[:2])
        summary_prompt = (
            f"Write a concise, objective 3-sentence health awareness summary on '{topic}' "
            f"grounded ONLY in these WHO passages. Do not give medical advice or diagnosis.\n\n{context_snippets}"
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
            findings_body = "\n\n".join(f"{p.title}: {p.content}" for p in passages)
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
            prev_body = "Recommended prevention measures from WHO knowledge rules:\n" + "\n".join(
                f"• {m}" for m in inf.prevention_measures
            )
        else:
            prev_body = "Follow standard WHO hygiene, vaccination, and public health guidance."
        sections.append(
            ReportSection(
                heading="Prevention Measures",
                body=prev_body,
                citations=citations,
            )
        )

        # 4. At-Risk Groups (KRR Rule R3)
        if inf.include_at_risk_section and inf.high_risk_groups:
            risk_body = "Populations at higher risk according to WHO knowledge rules:\n" + "\n".join(
                f"• {g}" for g in inf.high_risk_groups
            )
            sections.append(
                ReportSection(
                    heading="At-Risk Groups",
                    body=risk_body,
                    citations=citations,
                )
            )

        return ReportDraft(
            title=f"WHO-Grounded Health Awareness Report: {topic.title()}",
            topic=topic,
            disclaimer=MEDICAL_DISCLAIMER,
            sections=sections,
            reasoning_trace=inf.reasoning_trace,
            references=citations,
            missing_source_sections=missing_source_sections,
        )

    def export(self, draft: ReportDraft, fmt: OutputFormat, output_path: Path) -> Path:
        return export_report(draft, fmt, output_path)

