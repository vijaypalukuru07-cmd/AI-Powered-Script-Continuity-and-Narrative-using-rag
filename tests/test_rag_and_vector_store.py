"""Tests for Qdrant indexing, semantic retrieval, metadata filtering, and project isolation."""


def test_qdrant_semantic_search_and_project_isolation(test_env):
    client = test_env["client"]

    # Create two isolated projects
    p_alpha = client.post("/api/projects", json={"name": "Alpha", "description": "Medical", "genre": "Drama"}).json()
    p_beta = client.post("/api/projects", json={"name": "Beta", "description": "Space", "genre": "Sci-Fi"}).json()

    ep_a1 = client.post(f"/api/projects/{p_alpha['id']}/episodes", json={"season_number": 1, "episode_number": 1, "title": "A1"}).json()
    ep_a2 = client.post(f"/api/projects/{p_alpha['id']}/episodes", json={"season_number": 1, "episode_number": 2, "title": "A2"}).json()
    ep_b1 = client.post(f"/api/projects/{p_beta['id']}/episodes", json={"season_number": 1, "episode_number": 1, "title": "B1"}).json()

    client.post(
        f"/api/episodes/{ep_a1['id']}/upload",
        files={"file": ("a1.txt", b"INT. MEDBAY - NIGHT\nELENA\nLock the silver briefcase inside the vault.", "text/plain")},
    )
    client.post(
        f"/api/episodes/{ep_a2['id']}/upload",
        files={"file": ("a2.txt", b"EXT. HARBOR - DAY\nMARCUS\nSearching the harbor docks for clues.", "text/plain")},
    )
    client.post(
        f"/api/episodes/{ep_b1['id']}/upload",
        files={"file": ("b1.txt", b"INT. SPACESHIP BRIDGE - NIGHT\nCOMMANDER ZANE\nEngage hyperdrive toward Orion.", "text/plain")},
    )

    # Search inside Project Alpha for spaceship hyperdrive -> must NOT return Project Beta scenes!
    hits_alpha = client.post(
        "/api/scenes/search",
        json={"project_id": p_alpha["id"], "query": "spaceship hyperdrive Orion", "top_k": 5},
    ).json()
    assert all(h["scene"]["project_id"] == p_alpha["id"] for h in hits_alpha)
    assert not any("ORION" in h["scene"]["scene_text"].upper() for h in hits_alpha)

    # Metadata filter inside Project Alpha for Episode 1 only
    hits_ep1 = client.post(
        "/api/scenes/search",
        json={"project_id": p_alpha["id"], "query": "briefcase vault", "top_k": 5, "season_number": 1, "episode_number": 1},
    ).json()
    assert len(hits_ep1) == 1
    assert hits_ep1[0]["scene"]["episode_number"] == 1
    assert "silver briefcase" in hits_ep1[0]["scene"]["scene_text"].lower()
