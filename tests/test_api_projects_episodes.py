"""Integration tests for Projects, Episodes, Script Uploads (PDF/DOCX/TXT), and Scenes APIs."""

from pathlib import Path

import fitz
from docx import Document


def test_full_project_episode_upload_and_scene_apis(test_env):
    client = test_env["client"]
    tmp_path: Path = test_env["tmp_path"]

    # 1. Create Project
    r = client.post(
        "/api/projects",
        json={"name": "Meridian Chronicles", "description": "Sci-fi medical mystery", "genre": "Sci-Fi"},
    )
    assert r.status_code == 201
    project = r.json()
    pid = project["id"]

    # 2. Create Episodes 1, 2, 3
    ep1 = client.post(f"/api/projects/{pid}/episodes", json={"season_number": 1, "episode_number": 1, "title": "Pilot"}).json()
    ep2 = client.post(f"/api/projects/{pid}/episodes", json={"season_number": 1, "episode_number": 2, "title": "Broken Seals"}).json()
    ep3 = client.post(f"/api/projects/{pid}/episodes", json={"season_number": 1, "episode_number": 3, "title": "Phantom Floor"}).json()

    # Duplicate episode conflict check
    dup = client.post(f"/api/projects/{pid}/episodes", json={"season_number": 1, "episode_number": 1, "title": "Dup"})
    assert dup.status_code == 409

    # 3. Upload TXT to ep1
    ep1_txt = Path(__file__).resolve().parent.parent / "sample_scripts" / "episode_01.txt"
    up1 = client.post(
        f"/api/episodes/{ep1['id']}/upload",
        files={"file": ("episode_01.txt", ep1_txt.read_bytes(), "text/plain")},
    )
    assert up1.status_code == 201
    assert up1.json()["processing_status"] == "completed"
    assert up1.json()["scene_count"] >= 3

    # 4. Upload DOCX to ep2
    docx_path = tmp_path / "ep2.docx"
    d = Document()
    ep2_txt = Path(__file__).resolve().parent.parent / "sample_scripts" / "episode_02.txt"
    for line in ep2_txt.read_text(encoding="utf-8").splitlines():
        d.add_paragraph(line)
    d.save(str(docx_path))

    up2 = client.post(
        f"/api/episodes/{ep2['id']}/upload",
        files={"file": ("episode_02.docx", docx_path.read_bytes(), "application/vnd.openxmlformats-officedocument.wordprocessingml.document")},
    )
    assert up2.status_code == 201
    assert up2.json()["file_type"] == "docx"
    assert up2.json()["scene_count"] >= 3

    # 5. Upload PDF to ep3
    pdf_path = tmp_path / "ep3.pdf"
    pdf = fitz.open()
    page = pdf.new_page()
    ep3_txt = Path(__file__).resolve().parent.parent / "sample_scripts" / "episode_03.txt"
    page.insert_textbox(fitz.Rect(40, 40, 550, 760), ep3_txt.read_text(encoding="utf-8"), fontsize=10)
    pdf.save(str(pdf_path))
    pdf.close()

    up3 = client.post(
        f"/api/episodes/{ep3['id']}/upload",
        files={"file": ("episode_03.pdf", pdf_path.read_bytes(), "application/pdf")},
    )
    assert up3.status_code == 201
    assert up3.json()["file_type"] == "pdf"
    assert up3.json()["scene_count"] >= 2

    # 6. Verify scenes endpoints
    scenes_ep1 = client.get(f"/api/episodes/{ep1['id']}/scenes").json()
    assert len(scenes_ep1) >= 3
    single_scene = client.get(f"/api/scenes/{scenes_ep1[0]['id']}").json()
    assert single_scene["project_id"] == pid

    # 7. Delete project cleans up cleanly
    del_resp = client.delete(f"/api/projects/{pid}")
    assert del_resp.status_code == 200
    assert client.get(f"/api/projects/{pid}").status_code == 404
