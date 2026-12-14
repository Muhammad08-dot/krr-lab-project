import re
from pathlib import Path
from typing import Any, Dict, List, Optional, TypedDict
from langgraph.graph import StateGraph, END
try:
    from langgraph_supervisor import create_supervisor  # noqa: F401
    _SUPERVISOR_AVAILABLE = True
except Exception:
    _SUPERVISOR_AVAILABLE = False

from src.agents.report_agent import ReportAgent
from src.agents.research_agent import ResearchAgent
from src.config import (
    MAX_REPORT_RESEARCH_LOOPS,
    MAX_RETRIEVAL_RETRIES,
    MIN_RELEVANCE_SCORE,
    MIN_SOURCES_REQUIRED,
    OUTPUT_DIR,
)
from src.safety import EMERGENCY_WARNING, detect_emergency
from src.schemas import AgentLogEntry, OutputFormat, ReportDraft, ResearchOutput


class AgentState(TypedDict):
    user_query: str
    topic: str
    output_format: OutputFormat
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
        self.graph = self._build_graph()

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
        is_emerg, matched = detect_emergency(state["user_query"])
        logs = self._log(
            state,
            "check_safety",
            "ParentAgent",
            f"Emergency check: {is_emerg}",
            matched=matched,
        )
        if is_emerg:
            return {
                "is_emergency": True,
                "emergency_message": EMERGENCY_WARNING,
                "final_response": EMERGENCY_WARNING,
                "logs": logs,
            }
        return {"is_emergency": False, "logs": logs}

    def _node_clarify(self, state: AgentState) -> Dict[str, Any]:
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
            return {
                "needs_clarification": True,
                "clarification_question": q,
                "final_response": q,
                "logs": logs,
            }
        topic = state.get("topic") or query
        fmt = state.get("output_format") or self._detect_format(query)
        logs = self._log(state, "clarify", "ParentAgent", f"Proceeding with topic='{topic}', format={fmt.value}")
        return {
            "needs_clarification": False,
            "topic": topic,
            "output_format": fmt,
            "logs": logs,
        }

    def _node_research(self, state: AgentState) -> Dict[str, Any]:
        query = state["topic"]
        if state.get("retrieval_retries", 0) > 0:
            query = f"{query} WHO fact sheet symptoms prevention statistics"
        res = self.research_agent.run(query)
        logs = self._log(
            state,
            "research",
            "ResearchAgent",
            f"Retrieved {len(res.passages)} passages (avg_rel={res.avg_relevance}), "
            f"matched_diseases={res.knowledge_inference.matched_diseases}",
        )
        return {"research_output": res, "logs": logs}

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
        retries = state.get("retrieval_retries", 0) + 1
        logs = self._log(state, "retry_research", "ParentAgent", f"Retrying retrieval (attempt {retries})")
        return {"retrieval_retries": retries, "logs": logs}

    def _node_report(self, state: AgentState) -> Dict[str, Any]:
        res = state["research_output"]
        assert res is not None
        draft = self.report_agent.draft(state["topic"], res)
        logs = self._log(
            state,
            "report",
            "ReportAgent",
            f"Drafted report with {len(draft.sections)} sections, missing={draft.missing_source_sections}",
        )
        return {"report_draft": draft, "logs": logs}

    def _route_after_report(self, state: AgentState) -> str:
        draft = state.get("report_draft")
        loops = state.get("research_loops", 0)
        if draft and draft.missing_source_sections and loops < MAX_REPORT_RESEARCH_LOOPS:
            return "loop_research"
        return "export"

    def _node_increment_loop(self, state: AgentState) -> Dict[str, Any]:
        loops = state.get("research_loops", 0) + 1
        logs = self._log(state, "loop_research", "ParentAgent", f"ReportAgent requested more research (loop {loops})")
        return {"research_loops": loops, "logs": logs}

    def _node_export(self, state: AgentState) -> Dict[str, Any]:
        draft = state["report_draft"]
        assert draft is not None
        fmt = state["output_format"]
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
        return {"output_path": str(exported), "final_response": summary, "logs": logs}

    def _build_graph(self):
        sg = StateGraph(AgentState)
        sg.add_node("check_safety", self._node_check_safety)
        sg.add_node("clarify", self._node_clarify)
        sg.add_node("research", self._node_research)
        sg.add_node("retry_research", self._node_increment_retry)
        sg.add_node("report", self._node_report)
        sg.add_node("loop_research", self._node_increment_loop)
        sg.add_node("export", self._node_export)

        sg.set_entry_point("check_safety")
        sg.add_conditional_edges(
            "check_safety",
            lambda s: END if s["is_emergency"] else "clarify",
            {END: END, "clarify": "clarify"},
        )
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
        sg.add_conditional_edges(
            "report",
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
    ) -> AgentState:
        initial_state: AgentState = {
            "user_query": user_query,
            "topic": topic,
            "output_format": output_format or self._detect_format(user_query),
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
        return self.graph.invoke(initial_state)

