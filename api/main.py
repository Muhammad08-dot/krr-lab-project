"""
FastAPI Backend for WHO-Grounded Multi-Agent Health Report Generator.

Endpoints:
- GET  /api/health          -> HealthResponse {status, version}
- POST /api/chat            -> ChatResponse (ParentAgent LangGraph + CrewAI children)
- POST /api/clarify         -> ChatResponse (resumes after clarification)
- POST /api/generate        -> Direct report generation
- GET  /api/download/{id}   -> FileResponse (PDF/DOCX/PPTX)
- GET  /api/logs/{id}       -> Agent steps + KRR reasoning trace
- GET  /api/sessions/{id}   -> Session chat history (in-memory only)

Example:
  curl http://localhost:8000/api/health
  curl -X POST http://localhost:8000/api/chat -H "Content-Type: application/json" \
       -d '{"message":"Make a Word report on dengue","session_id":"demo1"}'
"""
import shutil
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, HTMLResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from src.agents.parent_agent import ParentAgent
from src.config import CORS_ORIGINS, OUTPUT_DIR
from src.safety import MEDICAL_DISCLAIMER
from src.schemas import ChatRequest, ChatResponse, ClarifyRequest, HealthResponse, OutputFormat
from src.vision_analyzer import analyze_prescription_dual_pass

app = FastAPI(title="Carely — WHO-Grounded Multi-Agent Health Report API", version="1.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=CORS_ORIGINS + ["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

parent_agent = ParentAgent()

# In-memory session & report log stores (no personal health data persisted to disk)
SESSIONS: Dict[str, Dict[str, Any]] = {}
REPORT_LOGS: Dict[str, Dict[str, Any]] = {}
REPORT_FILES: Dict[str, Path] = {}


class GenerateRequest(BaseModel):
    query: str
    output_format: Optional[str] = None


def _ensure_session(session_id: str) -> Dict[str, Any]:
    if session_id not in SESSIONS:
        SESSIONS[session_id] = {"history": [], "pending_query": None, "last_report_id": None}
    return SESSIONS[session_id]


def _run_pipeline(query: str, fmt: Optional[OutputFormat], session_id: str) -> ChatResponse:
    if not query.strip():
        raise HTTPException(status_code=400, detail="Query must not be empty.")

    result = parent_agent.run(query, output_format=fmt)
    logs_formatted = [
        f"[{datetime.now(timezone.utc).strftime('%H:%M:%S')}] [{e.agent}] ({e.step}): {e.message}"
        for e in result.get("logs", [])
    ]

    if result.get("is_emergency"):
        reply = result.get("final_response", "")
        return ChatResponse(reply=reply, is_emergency=True, logs=logs_formatted)

    if result.get("needs_clarification"):
        sess = _ensure_session(session_id)
        sess["pending_query"] = query
        q = result.get("clarification_question", "")
        return ChatResponse(
            reply=f"{q}\n\n{MEDICAL_DISCLAIMER}",
            needs_clarification=True,
            clarification_question=q,
            logs=logs_formatted,
        )

    out_path_str = result.get("output_path", "")
    draft = result.get("report_draft")
    report_id = str(uuid.uuid4())[:8]
    download_url = None

    if out_path_str and Path(out_path_str).exists():
        src_path = Path(out_path_str)
        dest_path = OUTPUT_DIR / f"{report_id}{src_path.suffix}"
        shutil.copy2(src_path, dest_path)
        REPORT_FILES[report_id] = dest_path
        download_url = f"/api/download/{report_id}"

    REPORT_LOGS[report_id] = {
        "report_id": report_id,
        "logs": logs_formatted,
        "reasoning_trace": [r.model_dump() for r in draft.reasoning_trace] if draft else [],
        "references": draft.references if draft else [],
    }

    sess = _ensure_session(session_id)
    sess["last_report_id"] = report_id
    sess["pending_query"] = None

    return ChatResponse(
        reply=result.get("final_response", ""),
        needs_clarification=False,
        is_emergency=False,
        report_id=report_id,
        download_url=download_url,
        references=draft.references if draft else [],
        reasoning_trace=draft.reasoning_trace if draft else [],
        logs=logs_formatted,
    )


FRONTEND_DIST = Path(__file__).resolve().parent.parent / "frontend" / "dist"
if (FRONTEND_DIST / "assets").exists():
    app.mount("/assets", StaticFiles(directory=str(FRONTEND_DIST / "assets")), name="assets")


@app.get("/", response_class=HTMLResponse)
def serve_web_app():
    dist_index = FRONTEND_DIST / "index.html"
    if dist_index.exists():
        return HTMLResponse(content=dist_index.read_text(encoding="utf-8"))
    index_file = Path(__file__).resolve().parent / "static" / "index.html"
    return HTMLResponse(content=index_file.read_text(encoding="utf-8"))


@app.get("/api/health", response_model=HealthResponse)
def health() -> HealthResponse:
    return HealthResponse(status="ok", version="1.0.0")


@app.post("/api/chat", response_model=ChatResponse)
def chat(req: ChatRequest) -> ChatResponse:
    sess = _ensure_session(req.session_id)
    sess["history"].append({"role": "user", "content": req.message})
    resp = _run_pipeline(req.message, req.format, req.session_id)
    sess["history"].append({"role": "assistant", "content": resp.reply})
    return resp


@app.post("/api/clarify", response_model=ChatResponse)
def clarify(req: ClarifyRequest) -> ChatResponse:
    sess = _ensure_session(req.session_id)
    pending = sess.get("pending_query") or ""
    combined = f"{pending} {req.answer}".strip()
    sess["history"].append({"role": "user", "content": req.answer})
    resp = _run_pipeline(combined, req.format, req.session_id)
    sess["history"].append({"role": "assistant", "content": resp.reply})
    return resp


@app.post("/api/generate")
def generate_report(req: GenerateRequest):
    fmt = OutputFormat(req.output_format) if req.output_format in {"pdf", "docx", "pptx"} else None
    return _run_pipeline(req.query, fmt, "direct")


@app.get("/api/download/{report_id}")
def download_file(report_id: str):
    file_path = REPORT_FILES.get(report_id)
    if not file_path or not file_path.exists():
        raise HTTPException(status_code=404, detail="Report not found")
    return FileResponse(path=str(file_path), filename=file_path.name)


@app.get("/api/logs/{report_id}")
def get_logs(report_id: str):
    if report_id not in REPORT_LOGS:
        raise HTTPException(status_code=404, detail="Logs not found")
    return REPORT_LOGS[report_id]


@app.get("/api/sessions/{session_id}")
def get_session(session_id: str):
    if session_id not in SESSIONS:
        raise HTTPException(status_code=404, detail="Session not found")
    return SESSIONS[session_id]


@app.post("/api/upload-prescription")
async def upload_prescription(file: UploadFile = File(...)):
    """Dual-pass vision prescription/lab analyzer (in-memory only, never persisted)."""
    if not file.content_type or not file.content_type.startswith("image/"):
        raise HTTPException(status_code=400, detail="Only image files are supported.")
    raw_bytes = await file.read()
    analysis = analyze_prescription_dual_pass(
        image_bytes=raw_bytes,
        filename=file.filename or "upload.jpg",
        mime_type=file.content_type,
    )
    return {
        **analysis,
        "message": (
            f"[{analysis['mode']}] {analysis['pass_1_extract']}\n"
            f"Verification ({analysis['confidence']}): {analysis['pass_2_verify']}\n\n"
            f"{MEDICAL_DISCLAIMER}"
        ),
    }


@app.get("/{full_path:path}", include_in_schema=False)
def spa_fallback(full_path: str):
    if full_path.startswith("api/") or full_path in {"docs", "redoc", "openapi.json"}:
        raise HTTPException(status_code=404, detail="Not found")
    dist_index = FRONTEND_DIST / "index.html"
    if dist_index.exists():
        return HTMLResponse(content=dist_index.read_text(encoding="utf-8"))
    raise HTTPException(status_code=404, detail="Not found")
