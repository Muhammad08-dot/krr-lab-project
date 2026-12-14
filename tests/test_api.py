from fastapi.testclient import TestClient
from api.main import app
from src.agents.report_agent import ReportAgent
from src.agents.research_agent import ResearchAgent
from src.grounding import measure_grounding

client = TestClient(app)


def test_health():
    resp = client.get("/api/health")
    assert resp.status_code == 200
    data = resp.json()
    assert data["status"] == "ok"


def test_chat_vague():
    resp = client.post("/api/chat", json={"message": "report about fever", "session_id": "t_vague"})
    assert resp.status_code == 200
    data = resp.json()
    assert data["needs_clarification"] is True
    assert data["clarification_question"]


def test_chat_full_and_download():
    resp = client.post(
        "/api/chat",
        json={"message": "Make a Word report on dengue: symptoms, prevention, and statistics.", "session_id": "t_full"},
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["needs_clarification"] is False
    assert data["download_url"]
    dl = client.get(data["download_url"])
    assert dl.status_code == 200
    assert len(dl.content) > 0


def test_grounding_metric():
    research = ResearchAgent().run("dengue symptoms prevention")
    draft = ReportAgent().draft("dengue", research)
    _, _, pct, _ = measure_grounding(draft)
    assert pct >= 95.0

