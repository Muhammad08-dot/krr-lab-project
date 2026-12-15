import re
from pathlib import Path
from typing import Any, Dict, List, Optional, TypedDict
from langgraph.graph import StateGraph, END
try:
    from langgraph_supervisor import create_supervisor  # noqa: F401
    _SUPERVISOR_AVAILABLE = True
except Exception:
    _SUPERVISOR_AVAILABLE = False

from src.agents.report_agent import ReportAgent, format_schedule_text
from src.agents.research_agent import ResearchAgent
from src.config import (
    MAX_REPORT_RESEARCH_LOOPS,
    MAX_RETRIEVAL_RETRIES,
    MIN_RELEVANCE_SCORE,
    MIN_SOURCES_REQUIRED,
    OUTPUT_DIR,
)
from src.progress import ProgressTracker
from src.safety import EMERGENCY_WARNING, detect_emergency
from src.schedule import build_schedule
from src.schemas import (
    AgentLogEntry,
    MedicineItem,
    MedicineOverviewItem,
    MedicineSchedule,
    OutputFormat,
    ReportDraft,
    ResearchOutput,
)
from src.vision_analyzer import analyze_prescription_image


class AgentState(TypedDict):
    user_query: str
    topic: str
    output_format: OutputFormat
    image_bytes: Optional[bytes]
    image_mime_type: str
    has_prescription: bool
    confirmed_medicines: Optional[List[MedicineItem]]
    medicine_overviews: Optional[List[MedicineOverviewItem]]
    medicine_schedule: Optional[MedicineSchedule]
    is_emergency: bool
    emergency_message: str
    needs_clarification: bool
    clarification_question: str
    research_output: Optional[ResearchOutput]
    report_draft: Optional[ReportDraft]
    retrieval_retries: int
    research_loops: int
    output_path: str
    logs: List[AgentLogEntry]
    final_response: str


class ParentAgent:
    """LangGraph-based Parent Agent coordinating Research and Report child agents."""

    def __init__(
        self,
        research_agent: ResearchAgent | None = None,
        report_agent: ReportAgent | None = None,
    ) -> None:
        self.research_agent = research_agent or ResearchAgent()
        self.report_agent = report_agent or ReportAgent()
        self._tracker: Optional[ProgressTracker] = None
        self.graph = self._build_graph()

    def _track(
        self,
        step_id: str,
        agent: str,
        status: str,
        message: str = "",
        loop_count: int = 0,
    ) -> None:
        if self._tracker is not None:
            self._tracker.update(step_id, agent, status, message, loop_count=loop_count)

    def _log(self, state: AgentState, step: str, agent: str, message: str, **meta: Any) -> List[AgentLogEntry]:
        logs = list(state.get("logs", []))
        logs.append(AgentLogEntry(step=step, agent=agent, message=message, metadata=meta))
        return logs

    def _detect_format(self, text: str, default: OutputFormat = OutputFormat.PDF) -> OutputFormat:
        lowered = text.lower()
        if "word" in lowered or "docx" in lowered:
            return OutputFormat.DOCX
        if "powerpoint" in lowered or "pptx" in lowered or "slide" in lowered:
            return OutputFormat.PPTX
        if "pdf" in lowered:
            return OutputFormat.PDF
        return default

    def _node_check_safety(self, state: AgentState) -> Dict[str, Any]:
        self._track("safety_check", "Parent", "active", "Checking for emergency symptoms")
        try:
            is_emerg, matched = detect_emergency(state["user_query"])
            logs = self._log(
                state,
                "check_safety",
                "ParentAgent",
                f"Emergency check: {is_emerg}",
                matched=matched,
            )
            if is_emerg:
                self._track("safety_check", "Parent", "done", f"Emergency keywords: {', '.join(matched)}")
                self._track("emergency_stop", "Parent", "active", "Halting pipeline with urgent care notice")
                self._track("emergency_stop", "Parent", "done", "Urgent care notice displayed")
                if self._tracker is not None:
                    self._tracker.mark_remaining_skipped("safety_check", "Halted due to emergency")
                return {
                    "is_emergency": True,
                    "emergency_message": EMERGENCY_WARNING,
                    "final_response": EMERGENCY_WARNING,
                    "logs": logs,
                }
            self._track("safety_check", "Parent", "done", "No emergency keywords detected")
            return {"is_emergency": False, "logs": logs}
        except Exception as exc:
            self._track("safety_check", "Parent", "failed", str(exc))
            raise

    def _node_prescription_read(self, state: AgentState) -> Dict[str, Any]:
        img_bytes = state.get("image_bytes")
        has_rx = state.get("has_prescription", False) or bool(img_bytes)
        if not has_rx:
            self._track("prescription_read", "Parent", "skipped", "Text-only query (no image)")
            return {}

        self._track("prescription_read", "Parent", "active", "Reading prescription image in memory")
        try:
            if img_bytes:
                rx = analyze_prescription_image(img_bytes, mime_type=state.get("image_mime_type", "image/png"))
                suggested = rx.get("suggested_topic") or state.get("topic") or state["user_query"]
                self._track("prescription_read", "Parent", "done", f"Extracted topic: {suggested}")
                logs = self._log(state, "prescription_read", "ParentAgent", f"Prescription analyzed -> topic='{suggested}'")
                return {"topic": suggested, "logs": logs}
            self._track("prescription_read", "Parent", "done", "Prescription context provided")
            return {}
        except Exception as exc:
            self._track("prescription_read", "Parent", "failed", str(exc))
            raise

    def _node_clarify(self, state: AgentState) -> Dict[str, Any]:
        self._track("clarify", "Parent", "active", "Evaluating query specificity")
        try:
            query = state["user_query"].strip()
            words = query.split()
            # Vague if very short (<= 4 words) and doesn't name a specific format
            is_vague = len(words) <= 4 and not any(
                k in query.lower() for k in ["pdf", "word", "docx", "pptx", "slide", "powerpoint"]
            )
            if is_vague and not state.get("topic"):
                q = (
                    "Could you clarify which specific health topic or symptoms you'd like covered, "
                    "and your preferred output format (PDF, DOCX, or PPTX)?"
                )
                logs = self._log(state, "clarify", "ParentAgent", "Request is vague; asking clarifying question.")
                self._track("clarify", "Parent", "done", "Asked clarifying question")
                if self._tracker is not None:
                    self._tracker.mark_remaining_skipped("clarify", "Waiting for user clarification")
                return {
                    "needs_clarification": True,
                    "clarification_question": q,
                    "final_response": q,
                    "logs": logs,
                }
            topic = state.get("topic") or query
            fmt = state.get("output_format") or self._detect_format(query)
            logs = self._log(state, "clarify", "ParentAgent", f"Proceeding with topic='{topic}', format={fmt.value}")
            self._track("clarify", "Parent", "skipped", "Query is clear")
            return {
                "needs_clarification": False,
                "topic": topic,
                "output_format": fmt,
                "logs": logs,
            }
        except Exception as exc:
            self._track("clarify", "Parent", "failed", str(exc))
            raise

    def _node_research(self, state: AgentState) -> Dict[str, Any]:
        retries = state.get("retrieval_retries", 0)
        self._track(
            "research",
            "Research Agent",
            "active",
            "Running TF-IDF/ChromaDB RAG & KRR rules R1-R4",
            loop_count=retries,
        )
        try:
            query = state["topic"]
            if retries > 0:
                query = f"{query} WHO fact sheet symptoms prevention statistics"
            res = self.research_agent.run(query, tracker=self._tracker)
            logs = self._log(
                state,
                "research",
                "ResearchAgent",
                f"Retrieved {len(res.passages)} passages (avg_rel={res.avg_relevance}), "
                f"matched_diseases={res.knowledge_inference.matched_diseases}",
            )
            self._track(
                "research",
                "Research Agent",
                "done",
                f"Found {len(res.passages)} WHO passages (avg={res.avg_relevance:.2f})",
                loop_count=retries,
            )
            confirmed_meds = state.get("confirmed_medicines")
            is_rx = state.get("has_prescription", False) or (confirmed_meds is not None)
            if is_rx:
                meds_list = confirmed_meds or []
                overviews = self.research_agent.lookup_medicines(meds_list, tracker=self._tracker)
                schedule = build_schedule(meds_list)
                self._track(
                    "medicine_schedule",
                    "Report Agent",
                    "done",
                    f"Built schedule for {len(schedule.rows)} medicine(s)",
                )
                return {
                    "research_output": res,
                    "medicine_overviews": overviews,
                    "medicine_schedule": schedule,
                    "logs": logs,
                }
            else:
                self._track("medicine_schedule", "Research Agent", "skipped", "Text-only query")
                return {"research_output": res, "logs": logs}
        except Exception as exc:
            self._track("research", "Research Agent", "failed", str(exc), loop_count=retries)
            raise

    def _route_after_research(self, state: AgentState) -> str:
        res = state.get("research_output")
        retries = state.get("retrieval_retries", 0)
        if res is None or (
            (res.avg_relevance < MIN_RELEVANCE_SCORE or len(res.passages) < MIN_SOURCES_REQUIRED)
            and retries < MAX_RETRIEVAL_RETRIES
        ):
            return "retry_research"
        return "report"

    def _node_increment_retry(self, state: AgentState) -> Dict[str, Any]:
        retries = min(state.get("retrieval_retries", 0) + 1, MAX_RETRIEVAL_RETRIES)
        if self._tracker is not None:
            self._tracker.retry_count = retries
        self._track("research", "Parent", "active", f"Retry {retries}/{MAX_RETRIEVAL_RETRIES}", loop_count=retries)
        logs = self._log(state, "retry_research", "ParentAgent", f"Retrying retrieval (attempt {retries})")
        return {"retrieval_retries": retries, "logs": logs}

    def _node_report(self, state: AgentState) -> Dict[str, Any]:
        loops = state.get("research_loops", 0)
        self._track("report_draft", "Report Agent", "active", "Drafting WHO-grounded sections", loop_count=loops)
        try:
            res = state["research_output"]
            assert res is not None
            is_rx = state.get("has_prescription", False) or (state.get("confirmed_medicines") is not None)
            draft = self.report_agent.draft(
                state["topic"],
                res,
                tracker=self._tracker,
                medicine_overviews=state.get("medicine_overviews"),
                medicine_schedule=state.get("medicine_schedule"),
                is_prescription_report=is_rx,
            )
            logs = self._log(
                state,
                "report",
                "ReportAgent",
                f"Drafted report with {len(draft.sections)} sections, missing={draft.missing_source_sections}",
            )
            self._track("report_draft", "Report Agent", "done", f"Drafted {len(draft.sections)} sections", loop_count=loops)
            return {"report_draft": draft, "logs": logs}
        except Exception as exc:
            self._track("report_draft", "Report Agent", "failed", str(exc), loop_count=loops)
            raise

    def _node_verify(self, state: AgentState) -> Dict[str, Any]:
        loops = state.get("research_loops", 0)
        self._track("verify", "Research Agent", "active", "Verifying sections against WHO sources", loop_count=loops)
        draft = state["report_draft"]
        assert draft is not None

        # Verify schedule section by exact comparison with confirmed_medicines
        confirmed_meds = state.get("confirmed_medicines")
        if draft.is_prescription_report and confirmed_meds is not None:
            expected_sched = build_schedule(confirmed_meds)
            expected_text = format_schedule_text(expected_sched)
            for sec in draft.sections:
                if sec.heading == "Doctor's schedule (as written on your prescription)":
                    if sec.body != expected_text:
                        sec.body = expected_text
                        draft.medicine_schedule = expected_sched
                        self._track(
                            "verify",
                            "Research Agent",
                            "active",
                            "Schedule mismatch detected -> rebuilt from confirmed prescription",
                            loop_count=loops,
                        )
                    break

        if draft.missing_source_sections:
            self._track(
                "verify",
                "Research Agent",
                "done",
                f"FAIL: missing sources in {', '.join(draft.missing_source_sections)}",
                loop_count=loops,
            )
        else:
            self._track("verify", "Research Agent", "done", "PASS: all sections WHO-grounded", loop_count=loops)
        return {}

    def _route_after_report(self, state: AgentState) -> str:
        draft = state.get("report_draft")
        loops = state.get("research_loops", 0)
        if draft and draft.missing_source_sections and loops < MAX_REPORT_RESEARCH_LOOPS:
            return "loop_research"
        return "export"

    def _node_increment_loop(self, state: AgentState) -> Dict[str, Any]:
        loops = min(state.get("research_loops", 0) + 1, MAX_REPORT_RESEARCH_LOOPS)
        if self._tracker is not None:
            self._tracker.redraft_count = loops
        self._track("verify", "Parent", "active", f"Re-draft {loops}/{MAX_REPORT_RESEARCH_LOOPS}", loop_count=loops)
        logs = self._log(state, "loop_research", "ParentAgent", f"ReportAgent requested more research (loop {loops})")
        return {"research_loops": loops, "logs": logs}

    def _node_export(self, state: AgentState) -> Dict[str, Any]:
        fmt = state["output_format"]
        self._track("export", "Report Agent", "active", f"Exporting {fmt.value.upper()} report")
        try:
            draft = state["report_draft"]
            assert draft is not None
            safe_name = re.sub(r"[^a-zA-Z0-9_-]+", "_", state["topic"].lower()).strip("_")[:40] or "health_report"
            out_path = OUTPUT_DIR / f"{safe_name}.{fmt.value}"
            exported = self.report_agent.export(draft, fmt, out_path)
            summary = (
                f"Generated {fmt.value.upper()} report at `{exported}`.\n\n"
                f"**Sources:** {len(draft.references)} WHO references | "
                f"**Rules fired:** {len(draft.reasoning_trace)}\n\n"
                f"{draft.disclaimer}"
            )
            logs = self._log(state, "export", "ReportAgent", f"Exported report to {exported}")
            self._track("export", "Report Agent", "done", f"Saved {Path(exported).name}")
            return {"output_path": str(exported), "final_response": summary, "logs": logs}
        except Exception as exc:
            self._track("export", "Report Agent", "failed", str(exc))
            raise

    def _build_graph(self):
        sg = StateGraph(AgentState)
        sg.add_node("check_safety", self._node_check_safety)
        sg.add_node("prescription_read", self._node_prescription_read)
        sg.add_node("clarify", self._node_clarify)
        sg.add_node("research", self._node_research)
        sg.add_node("retry_research", self._node_increment_retry)
        sg.add_node("report", self._node_report)
        sg.add_node("verify", self._node_verify)
        sg.add_node("loop_research", self._node_increment_loop)
        sg.add_node("export", self._node_export)

        sg.set_entry_point("check_safety")
        sg.add_conditional_edges(
            "check_safety",
            lambda s: END if s["is_emergency"] else "prescription_read",
            {END: END, "prescription_read": "prescription_read"},
        )
        sg.add_edge("prescription_read", "clarify")
        sg.add_conditional_edges(
            "clarify",
            lambda s: END if s["needs_clarification"] else "research",
            {END: END, "research": "research"},
        )
        sg.add_conditional_edges(
            "research",
            self._route_after_research,
            {"retry_research": "retry_research", "report": "report"},
        )
        sg.add_edge("retry_research", "research")
        sg.add_edge("report", "verify")
        sg.add_conditional_edges(
            "verify",
            self._route_after_report,
            {"loop_research": "loop_research", "export": "export"},
        )
        sg.add_edge("loop_research", "research")
        sg.add_edge("export", END)
        return sg.compile()

    def run(
        self,
        user_query: str,
        topic: str = "",
        output_format: OutputFormat | None = None,
        tracker: ProgressTracker | None = None,
        image_bytes: bytes | None = None,
        image_mime_type: str = "image/png",
        has_prescription: bool = False,
        confirmed_medicines: Optional[List[MedicineItem]] = None,
    ) -> AgentState:
        self._tracker = tracker
        self._track("user_input", "User", "done", f"Query received ({len(user_query)} chars)")
        initial_state: AgentState = {
            "user_query": user_query,
            "topic": topic,
            "output_format": output_format or self._detect_format(user_query),
            "image_bytes": image_bytes,
            "image_mime_type": image_mime_type,
            "has_prescription": has_prescription or (confirmed_medicines is not None),
            "confirmed_medicines": confirmed_medicines,
            "medicine_overviews": None,
            "medicine_schedule": None,
            "is_emergency": False,
            "emergency_message": "",
            "needs_clarification": False,
            "clarification_question": "",
            "research_output": None,
            "report_draft": None,
            "retrieval_retries": 0,
            "research_loops": 0,
            "output_path": "",
            "logs": [],
            "final_response": "",
        }
        try:
            return self.graph.invoke(initial_state)
        finally:
            self._tracker = None

