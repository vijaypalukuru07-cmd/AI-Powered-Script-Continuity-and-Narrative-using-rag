"""Shared pytest fixtures for isolated DB, Qdrant, and deterministic AI tests."""

import json
import sys
from pathlib import Path
from typing import List, Type, TypeVar

import pytest
from fastapi.testclient import TestClient
from pydantic import BaseModel
from qdrant_client import QdrantClient
from sqlalchemy.orm import sessionmaker

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from backend.database.db import Base, build_engine, get_db
from backend.dependencies import get_embedding_service, get_llm_client, get_vector_store
from backend.main import app
from backend.services.embedding_service import EmbeddingService
from backend.services.vector_store import VectorStoreService

T = TypeVar("T", bound=BaseModel)


class DeterministicFakeEmbedder:
    """Fast deterministic hash-based 32-dim embedder for unit/API tests without network model download."""

    def get_text_embedding(self, text: str) -> List[float]:
        vec = [0.0] * 32
        tokens = text.lower().split()
        for tok in tokens:
            idx = sum(ord(c) for c in tok) % 32
            vec[idx] += 1.0
        norm = sum(v * v for v in vec) ** 0.5 or 1.0
        return [v / norm for v in vec]

    def get_text_embedding_batch(self, texts: List[str]) -> List[List[float]]:
        return [self.get_text_embedding(t) for t in texts]


class DeterministicEmbeddingService(EmbeddingService):
    def __init__(self):
        super().__init__(model_name="test-deterministic-embedder")
        self._fake = DeterministicFakeEmbedder()

    def get_embed_model(self):
        # Return a LlamaIndex-compatible minimal object when needed or fake embedder
        from llama_index.core.embeddings import BaseEmbedding

        class _TestLlamaEmbed(BaseEmbedding):
            def _get_query_embedding(self, query: str) -> List[float]:
                return DeterministicFakeEmbedder().get_text_embedding(query)

            def _get_text_embedding(self, text: str) -> List[float]:
                return DeterministicFakeEmbedder().get_text_embedding(text)

            async def _aget_query_embedding(self, query: str) -> List[float]:
                return self._get_query_embedding(query)

            async def _aget_text_embedding(self, text: str) -> List[float]:
                return self._get_text_embedding(text)

        return _TestLlamaEmbed()

    def embed_text(self, text: str) -> List[float]:
        return self._fake.get_text_embedding(text)

    def embed_texts(self, texts: List[str]) -> List[List[float]]:
        return self._fake.get_text_embedding_batch(texts)


class MockGeminiClient:
    """Test double simulating Gemini structured JSON and RAG Q&A responses."""

    def __init__(self, mode: str = "valid"):
        self.model_name = "mock-gemini-2.5-flash"
        self.mode = mode
        self.calls: List[str] = []

    def generate_text(self, prompt: str, system_instruction: str = "") -> str:
        self.calls.append(prompt)
        if "RAG" in prompt or "USER QUESTION:" in prompt:
            return (
                "Based on Season 1, Episode 1, Scene 1, Dr. Elena Vance is introduced as a 34-year-old "
                "cardiac surgeon at Mercy General Hospital, whereas in Season 1, Episode 2, Scene 1 she is "
                "described as a homicide detective of fifteen years."
            )
        return '{"issues": [], "notes": "repaired"}'

    def generate_structured(
        self,
        prompt: str,
        response_model: Type[T],
        system_instruction: str = "",
    ) -> T:
        self.calls.append(prompt)
        model_name = response_model.__name__

        if model_name == "SceneEntityExtractionResult":
            payload = {
                "characters": [
                    {
                        "character_name": "ELENA VANCE",
                        "age": "34" if "34" in prompt else None,
                        "physical_description": ["silver scar across left wrist"] if "scar" in prompt.lower() else [],
                        "occupation": "cardiac surgeon" if "cardiac surgeon" in prompt.lower() else (
                            "homicide detective" if "homicide detective" in prompt.lower() else None
                        ),
                        "relationships": ["Works with Detective Marcus Cole"],
                        "attributes": [],
                        "knowledge": ["Vault code 4819"] if "4819" in prompt else [],
                        "locations": ["Mercy General Hospital"] if "MERCY GENERAL" in prompt else [],
                        "status": "Active",
                        "history_events": [],
                        "abilities": [],
                        "evidence_quote": "Dr. Elena Vance, cardiac surgeon",
                        "scene_id": None,
                    }
                ],
                "objects_props": ["silver briefcase"] if "briefcase" in prompt.lower() else [],
                "narrative_events": ["Scene analyzed"],
            }
            return response_model.model_validate(payload)

        # Continuity analysis batch
        import re

        cur_match = re.search(r"CURRENT SCENE \(scene_id=(\d+)", prompt)
        cur_id = int(cur_match.group(1)) if cur_match else 1
        rel_match = re.search(r"Allowed related_scene_id values:\s*\[([^\]]+)\]", prompt)
        rel_ids = [int(x.strip()) for x in rel_match.group(1).split(",") if x.strip().isdigit()] if rel_match else []
        first_rel = rel_ids[0] if rel_ids else None

        issues = []
        if "homicide detective" in prompt.lower() and first_rel is not None:
            issues.append(
                {
                    "category": "Character Contradiction",
                    "title": "Conflicting Character Occupation for Elena Vance",
                    "description": "Elena is established as a cardiac surgeon in Ep 1 but called a 15-year homicide detective in Ep 2.",
                    "severity": "Critical",
                    "confidence": 94,
                    "current_scene_id": cur_id,
                    "related_scene_id": first_rel,
                    "supporting_evidence": "Current: 'homicide detective for fifteen years' | Prior: 'cardiac surgeon'",
                    "ai_explanation": "No narrative explanation or time jump accounts for switching from cardiac surgeon to 15-year detective.",
                    "suggested_correction": "Align Elena's profession across episodes or clarify undercover/flashback context.",
                    "is_potential_only": False,
                }
            )
            if self.mode == "include_hallucinated_scene":
                issues.append(
                    {
                        "category": "Storyline & Plot Contradiction",
                        "title": "Hallucinated Scene Reference",
                        "description": "Should be rejected by grounding check.",
                        "severity": "Major",
                        "confidence": 80,
                        "current_scene_id": cur_id,
                        "related_scene_id": 999999,
                        "supporting_evidence": "Fake quote",
                        "ai_explanation": "Fake explanation",
                        "suggested_correction": "Fake correction",
                        "is_potential_only": False,
                    }
                )
        return response_model.model_validate({"issues": issues, "notes": "Mock analysis complete"})


@pytest.fixture()
def test_env(tmp_path):
    db_file = tmp_path / "test_continuity.db"
    engine = build_engine(f"sqlite:///{db_file.as_posix()}")
    Base.metadata.create_all(bind=engine)
    TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine, future=True)

    qdrant_client = QdrantClient(":memory:")
    emb_service = DeterministicEmbeddingService()
    vector_store = VectorStoreService(
        qdrant_url=":memory:",
        embedding_service=emb_service,
        client=qdrant_client,
    )
    mock_llm = MockGeminiClient()

    def _override_get_db():
        db = TestingSessionLocal()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = _override_get_db
    app.dependency_overrides[get_embedding_service] = lambda: emb_service
    app.dependency_overrides[get_vector_store] = lambda: vector_store
    app.dependency_overrides[get_llm_client] = lambda: mock_llm

    with TestClient(app) as client:
        yield {
            "client": client,
            "session_factory": TestingSessionLocal,
            "vector_store": vector_store,
            "mock_llm": mock_llm,
            "tmp_path": tmp_path,
        }

    app.dependency_overrides.clear()
    engine.dispose()
