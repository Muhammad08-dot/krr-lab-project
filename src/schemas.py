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


class ReportDraft(BaseModel):
    title: str
    topic: str
    disclaimer: str
    sections: List[ReportSection] = Field(default_factory=list)
    reasoning_trace: List[RuleTraceItem] = Field(default_factory=list)
    references: List[str] = Field(default_factory=list)
    missing_source_sections: List[str] = Field(default_factory=list)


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

