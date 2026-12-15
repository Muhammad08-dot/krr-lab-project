from dataclasses import dataclass, field
from datetime import datetime
import time
from typing import Callable, Dict, List, Optional


VALID_STATUSES = {"pending", "active", "done", "skipped", "failed"}

WORKFLOW_STEPS: List[Dict[str, str]] = [
    {"id": "user_input", "label": "User Input", "owner": "User"},
    {"id": "safety_check", "label": "Safety & Clarity Check", "owner": "Parent"},
    {"id": "prescription_read", "label": "Prescription Reading", "owner": "Parent"},
    {"id": "clarify", "label": "Clarification", "owner": "Parent"},
    {"id": "research", "label": "Research (RAG + KRR)", "owner": "Research Agent"},
    {"id": "medicine_schedule", "label": "Medicines & Schedule", "owner": "Research Agent"},
    {"id": "report_draft", "label": "Report Draft", "owner": "Report Agent"},
    {"id": "verify", "label": "Verify Claims", "owner": "Research Agent"},
    {"id": "export", "label": "Export Report", "owner": "Report Agent"},
    {"id": "emergency_stop", "label": "Emergency Stop", "owner": "Parent"},
]


@dataclass
class ProgressEvent:
    step_id: str
    agent: str
    status: str
    message: str
    timestamp: str
    loop_count: int = 0


@dataclass
class StepState:
    step_id: str
    label: str
    owner: str
    status: str = "pending"
    message: str = ""
    loop_count: int = 0


class ProgressTracker:
    """Records live workflow step states and activity events for the UI."""

    def __init__(
        self,
        on_update: Optional[Callable[["ProgressTracker"], None]] = None,
        step_delay: float = 0.0,
    ) -> None:
        self.on_update = on_update
        self.step_delay = max(0.0, float(step_delay))
        self.steps: Dict[str, StepState] = {
            s["id"]: StepState(step_id=s["id"], label=s["label"], owner=s["owner"])
            for s in WORKFLOW_STEPS
        }
        self.events: List[ProgressEvent] = []
        self.current_agent: str = "User"
        self.current_step_label: str = "Waiting for input"
        self.retry_count: int = 0
        self.redraft_count: int = 0

    def update(
        self,
        step_id: str,
        agent: str,
        status: str,
        message: str = "",
        loop_count: int = 0,
    ) -> None:
        if status not in VALID_STATUSES:
            raise ValueError(f"Invalid status '{status}'. Must be one of {VALID_STATUSES}.")

        ts = datetime.now().strftime("%H:%M:%S")
        if step_id in self.steps:
            st = self.steps[step_id]
            st.status = status
            if message:
                st.message = message
            st.loop_count = loop_count
            if status == "active":
                self.current_agent = agent
                self.current_step_label = st.label

        self.events.append(
            ProgressEvent(
                step_id=step_id,
                agent=agent,
                status=status,
                message=message,
                timestamp=ts,
                loop_count=loop_count,
            )
        )

        if self.on_update is not None:
            self.on_update(self)

        if status == "active" and self.step_delay > 0:
            time.sleep(self.step_delay)

    def mark_remaining_skipped(self, after_step_id: str, reason: str = "Skipped") -> None:
        seen = False
        for s in WORKFLOW_STEPS:
            sid = s["id"]
            if sid == after_step_id:
                seen = True
                continue
            if seen and sid != "emergency_stop" and self.steps[sid].status == "pending":
                self.steps[sid].status = "skipped"
                self.steps[sid].message = reason

