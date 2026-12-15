from enum import Enum
from typing import List, Optional, Dict, Any
from pydantic import BaseModel, Field


class OutputFormat(str, Enum):
    PDF = "pdf"
    DOCX = "docx"
    PPTX = "pptx"


class ReportDepth(str, Enum):
    BRIEF = "brief"
    STANDARD = "standard"
    DETAILED = "detailed"


class RetrievedPassage(BaseModel):
    doc_id: str
    title: str
    source_url: str
    content: str
    relevance_score: float = Field(ge=0.0, le=1.0)


class RuleTraceItem(BaseModel):
    rule_id: str
    rule_name: str
    condition: str
    conclusion: str
    matched_entities: List[str] = Field(default_factory=list)


class KnowledgeInference(BaseModel):
    matched_diseases: List[str] = Field(default_factory=list)
    disease_categories: List[str] = Field(default_factory=list)
    prevention_measures: List[str] = Field(default_factory=list)
    high_risk_groups: List[str] = Field(default_factory=list)
    include_at_risk_section: bool = False
    include_vector_control_section: bool = False
    reasoning_trace: List[RuleTraceItem] = Field(default_factory=list)


class ResearchOutput(BaseModel):
    query: str
    passages: List[RetrievedPassage] = Field(default_factory=list)
    knowledge_inference: KnowledgeInference = Field(default_factory=KnowledgeInference)
    avg_relevance: float = 0.0
    needs_clarification: bool = False
    clarification_question: Optional[str] = None


class ReportSection(BaseModel):
    heading: str
    body: str
    citations: List[str] = Field(default_factory=list)


class MedicineItem(BaseModel):
    name: str = ""
    strength: str = ""
    form: str = ""
    dose: str = ""
    frequency_raw: str = ""
    timing_raw: str = ""
    duration: str = ""
    instructions: str = ""
    confidence: str = "low"
    unclear_fields: List[str] = Field(default_factory=list)


class PrescriptionAnalysis(BaseModel):
    diseases: List[str] = Field(default_factory=list)
    symptoms: List[str] = Field(default_factory=list)
    medicines: List[MedicineItem] = Field(default_factory=list)
    confidence: str = "low"
    unclear_fields: List[str] = Field(default_factory=list)
    suggested_topic: str = ""
    summary: str = ""
    disclaimer: str = ""


class MedicineOverviewItem(BaseModel):
    name: str
    generic_name: str = ""
    drug_class: str = ""
    general_use: str = ""
    precautions: str = ""
    source_name: str = ""
    source_url: str = ""
    found: bool = False
    note: str = "Take only as prescribed by your doctor."


class ScheduleRow(BaseModel):
    medicine: str
    strength: str = ""
    how_much: str = ""
    when: str = ""
    before_after_meal: str = ""
    duration: str = ""
    instructions: str = ""


class MedicineSchedule(BaseModel):
    rows: List[ScheduleRow] = Field(default_factory=list)
    timeline: Dict[str, List[str]] = Field(
        default_factory=lambda: {"Morning": [], "Afternoon": [], "Evening": [], "Night": [], "As Needed / Other": []}
    )
    unmapped_notes: List[str] = Field(default_factory=list)


class ReportDraft(BaseModel):
    title: str
    topic: str
    disclaimer: str
    sections: List[ReportSection] = Field(default_factory=list)
    reasoning_trace: List[RuleTraceItem] = Field(default_factory=list)
    references: List[str] = Field(default_factory=list)
    missing_source_sections: List[str] = Field(default_factory=list)
    is_prescription_report: bool = False
    medicine_schedule: Optional[MedicineSchedule] = None


class AgentLogEntry(BaseModel):
    step: str
    agent: str
    message: str
    metadata: Dict[str, Any] = Field(default_factory=dict)


class ChatRequest(BaseModel):
    message: str
    session_id: str = "default"
    format: Optional[OutputFormat] = None


class ClarifyRequest(BaseModel):
    session_id: str
    answer: str
    format: Optional[OutputFormat] = None


class ChatResponse(BaseModel):
    reply: str
    needs_clarification: bool = False
    clarification_question: Optional[str] = None
    is_emergency: bool = False
    report_id: Optional[str] = None
    download_url: Optional[str] = None
    references: List[str] = Field(default_factory=list)
    reasoning_trace: List[RuleTraceItem] = Field(default_factory=list)
    logs: List[str] = Field(default_factory=list)


class HealthResponse(BaseModel):
    status: str
    version: str

