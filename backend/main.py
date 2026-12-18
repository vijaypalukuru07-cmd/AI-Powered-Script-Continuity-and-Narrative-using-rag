"""FastAPI application entry point configuring routes, logging, CORS, and startup DB init."""

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from backend.api import (
    analysis,
    characters,
    chat,
    episodes,
    issues,
    projects,
    reports,
    scenes,
    scripts,
    system,
)
from backend.config import get_settings
from backend.database.db import init_db

settings = get_settings()

logging.basicConfig(
    level=getattr(logging, settings.log_level.upper(), logging.INFO),
    format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
)


@asynccontextmanager
async def lifespan(_app: FastAPI):
    init_db()
    yield


app = FastAPI(
    title="AI-Powered Script Continuity & Narrative Consistency System",
    description="RAG-based multi-episode script continuity analysis API powered by LlamaIndex, Qdrant, Hugging Face Embeddings, and Gemini 2.5 Flash.",
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:8501", "http://127.0.0.1:8501"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(system.router)
app.include_router(projects.router)
app.include_router(episodes.router)
app.include_router(scripts.router)
app.include_router(scenes.router)
app.include_router(characters.router)
app.include_router(analysis.router)
app.include_router(chat.router)
app.include_router(reports.router)
app.include_router(issues.router)
