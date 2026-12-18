"""Tests for JSON repair, continuity analysis grounding, review workflow, RAG chat, and exports."""

from pathlib import Path

from fastapi.testclient import TestClient

from backend.dependencies import get_llm_client
from backend.main import app
from backend.schemas.schemas import RawAIAnalysisBatch
from backend.services.gemini_client import GeminiClient
from backend.services.local_llm import LocalOfflineLLMClient
from backend.utils.json_repair import parse_and_validate


def test_json_repair_recovers_from_malformed_llm_output():
    bad_json = "Sure! Here is the JSON:\n```json\n{\"issues\": [], \"notes\": \"ok\",}\n```"
    parsed = parse_and_validate(bad_json, RawAIAnalysisBatch)
    assert parsed.issues == []
    assert parsed.notes == "ok"


def test_continuity_analysis_grounding_chat_review_and_exports(test_env):
    client: TestClient = test_env["client"]
    mock_llm = test_env["mock_llm"]
    mock_llm.mode = "include_hallucinated_scene"

    proj = client.post("/api/projects", json={"name": "Meridian", "description": "Series", "genre": "Thriller"}).json()
    pid = proj["id"]

    ep1 = client.post(f"/api/projects/{pid}/episodes", json={"season_number": 1, "episode_number": 1, "title": "Vault"}).json()
    ep2 = client.post(f"/api/projects/{pid}/episodes", json={"season_number": 1, "episode_number": 2, "title": "Seals"}).json()

    samples_dir = Path(__file__).resolve().parent.parent / "sample_scripts"
    client.post(f"/api/episodes/{ep1['id']}/upload", files={"file": ("ep1.txt", (samples_dir / "episode_01.txt").read_bytes())})
    client.post(f"/api/episodes/{ep2['id']}/upload", files={"file": ("ep2.txt", (samples_dir / "episode_02.txt").read_bytes())})

    # Run continuity analysis on Episode 2
    run_resp = client.post(f"/api/analysis/episode/{ep2['id']}", json={"top_k": 5, "include_character_extraction": True})
    assert run_resp.status_code == 200
    run_data = run_resp.json()
    assert run_data["status"] == "completed"
    # Hallucinated scene_id=999999 MUST be rejected, leaving only valid grounded contradiction
    assert run_data["total_issues"] >= 1

    # Verify GET /api/analysis/{analysis_id}
    fetched_run = client.get(f"/api/analysis/{run_data['id']}")
    assert fetched_run.status_code == 200

    # Verify Character profiles extracted
    chars = client.get(f"/api/projects/{pid}/characters").json()
    assert any(c["character_name"] == "ELENA VANCE" for c in chars)

    # Verify Issues & Review workflow
    issues = client.get(f"/api/projects/{pid}/issues").json()
    assert len(issues) >= 1
    assert all(i["related_scene_id"] != 999999 for i in issues)
    issue_id = issues[0]["id"]

    patched = client.patch(f"/api/issues/{issue_id}/status", json={"review_status": "accepted"})
    assert patched.status_code == 200
    assert patched.json()["review_status"] == "accepted"

    cmt = client.post(f"/api/issues/{issue_id}/comments", json={"comment": "Confirmed with showrunner."})
    assert cmt.status_code == 201

    # Verify RAG Chat Q&A with grounded citations
    chat = client.post(
        "/api/chat/query",
        json={"project_id": pid, "question": "Does Elena's occupation remain consistent?"},
    )
    assert chat.status_code == 200
    chat_data = chat.json()
    assert chat_data["grounded"] is True
    assert len(chat_data["citations"]) >= 1

    # Verify Reports & PDF / CSV / JSON exports
    rep = client.get(f"/api/reports/{pid}")
    assert rep.status_code == 200
    assert rep.json()["total_contradictions"] >= 1

    pdf_resp = client.get(f"/api/reports/{pid}/export/pdf")
    assert pdf_resp.status_code == 200
    assert pdf_resp.content.startswith(b"%PDF-")

    csv_resp = client.get(f"/api/reports/{pid}/export/csv")
    assert csv_resp.status_code == 200
    assert b"Issue ID" in csv_resp.content

    json_resp = client.get(f"/api/reports/{pid}/export/json")
    assert json_resp.status_code == 200
    assert b"Meridian" in json_resp.content


def test_missing_gemini_key_returns_clear_503_without_fabricating_results(test_env):
    client: TestClient = test_env["client"]
    proj = client.post("/api/projects", json={"name": "NoKey", "description": "", "genre": "Drama"}).json()
    ep1 = client.post(f"/api/projects/{proj['id']}/episodes", json={"season_number": 1, "episode_number": 1, "title": "E1"}).json()
    client.post(f"/api/episodes/{ep1['id']}/upload", files={"file": ("e1.txt", b"INT. ROOM - DAY\nALICE\nHello.", "text/plain")})

    # Override LLM client with a real GeminiClient that has an empty API key
    app.dependency_overrides[get_llm_client] = lambda: GeminiClient(api_key="")
    resp = client.post("/api/chat/query", json={"project_id": proj["id"], "question": "Who is in the room?"})
    assert resp.status_code == 503
    assert "GEMINI_API_KEY" in resp.json()["detail"]


def test_local_offline_mode_works_without_any_api_key(test_env):
    client: TestClient = test_env["client"]
    app.dependency_overrides[get_llm_client] = lambda: LocalOfflineLLMClient()

    proj = client.post("/api/projects", json={"name": "OfflineSeries", "description": "", "genre": "Thriller"}).json()
    pid = proj["id"]
    ep1 = client.post(f"/api/projects/{pid}/episodes", json={"season_number": 1, "episode_number": 1, "title": "E1"}).json()
    ep2 = client.post(f"/api/projects/{pid}/episodes", json={"season_number": 1, "episode_number": 2, "title": "E2"}).json()
    ep3 = client.post(f"/api/projects/{pid}/episodes", json={"season_number": 1, "episode_number": 3, "title": "E3"}).json()

    samples_dir = Path(__file__).resolve().parent.parent / "sample_scripts"
    client.post(f"/api/episodes/{ep1['id']}/upload", files={"file": ("ep1.txt", (samples_dir / "episode_01.txt").read_bytes())})
    client.post(f"/api/episodes/{ep2['id']}/upload", files={"file": ("ep2.txt", (samples_dir / "episode_02.txt").read_bytes())})
    client.post(f"/api/episodes/{ep3['id']}/upload", files={"file": ("ep3.txt", (samples_dir / "episode_03.txt").read_bytes())})

    run_resp = client.post(f"/api/analysis/project/{pid}", json={"top_k": 5, "include_character_extraction": True})
    assert run_resp.status_code == 200
    run_data = run_resp.json()
    assert run_data["status"] == "completed"
    assert "local-offline-heuristic" in run_data["provider"]
    assert run_data["total_issues"] >= 2

    chat = client.post("/api/chat/query", json={"project_id": pid, "question": "Where is the silver briefcase?"})
    assert chat.status_code == 200
    assert "Local Offline" in chat.json()["answer"]
    assert len(chat.json()["citations"]) >= 1
