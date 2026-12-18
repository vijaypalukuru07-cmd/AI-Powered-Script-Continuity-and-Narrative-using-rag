"""Pydantic schemas for REST API requests, responses, and structured AI outputs."""

from datetime import datetime
from enum import Enum
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, ConfigDict, Field


class SeverityLevel(str, Enum):
    CRITICAL = "Critical"
    MAJOR = "Major"
    MINOR = "Minor"
    INFORMATIONAL = "Informational"


class IssueCategory(str, Enum):
    CHARACTER = "Character Contradiction"
    RELATIONSHIP = "Character Relationship Inconsistency"
    OBJECT = "Object & Prop Continuity"
    TIMELINE = "Timeline & Chronological Conflict"
    LOCATION = "Location & Scene Inconsistency"
    STORYLINE = "Storyline & Plot Contradiction"
    APPEARANCE = "Character Appearance/Disappearance"
    KNOWLEDGE = "Character Knowledge & Dialogue"


class ReviewStatus(str, Enum):
    OPEN = "open"
    ACCEPTED = "accepted"
    REJECTED = "rejected"
    RESOLVED = "resolved"
    NEEDS_REVIEW = "needs_review"


# ---------------------------------------------------------------------------
# Project & Episode Schemas
# ---------------------------------------------------------------------------


class ProjectCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=200)
    description: str = Field(default="", max_length=3000)
    genre: str = Field(default="Drama", max_length=100)


class ProjectOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    description: str
    genre: str
    created_at: datetime
    episode_count: int = 0
    scene_count: int = 0
    issue_count: int = 0


class EpisodeCreate(BaseModel):
    season_number: int = Field(default=1, ge=1, le=100)
    episode_number: int = Field(..., ge=1, le=1000)
    title: str = Field(..., min_length=1, max_length=250)


class EpisodeOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    project_id: int
    season_number: int
    episode_number: int
    title: str
    uploaded_at: datetime
    script_count: int = 0
    scene_count: int = 0
    latest_status: Optional[str] = None


# ---------------------------------------------------------------------------
# Script & Scene Schemas
# ---------------------------------------------------------------------------


class ScriptOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    episode_id: int
    filename: str
    file_type: str
    processing_status: str
    error_message: Optional[str] = None
    page_count: int
    created_at: datetime
    scene_count: int = 0


class SceneOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    script_id: int
    project_id: int
    season_number: int
    episode_number: int
    scene_number: int
    scene_heading: str
    location: str
    int_ext: str
    time_of_day: str
    scene_text: str
    dialogue_text: str
    description_text: str
    characters: List[str] = Field(default_factory=list)
    objects: List[str] = Field(default_factory=list)
    metadata: Dict[str, Any] = Field(default_factory=dict)
    page_number: Optional[int] = None


class SceneSearchRequest(BaseModel):
    project_id: int
    query: str = Field(..., min_length=1, max_length=1000)
    top_k: int = Field(default=5, ge=1, le=20)
    season_number: Optional[int] = None
    episode_number: Optional[int] = None


class SceneSearchHit(BaseModel):
    scene: SceneOut
    score: float


# ---------------------------------------------------------------------------
# Character Schemas
# ---------------------------------------------------------------------------


class CharacterOut(BaseModel):
    id: int
    project_id: int
    character_name: str
    profile: Dict[str, Any]
    evidence: List[Dict[str, Any]]
    updated_at: datetime


# ---------------------------------------------------------------------------
# Structured AI Extraction & Analysis Schemas
# ---------------------------------------------------------------------------


class ExtractedCharacterFact(BaseModel):
    character_name: str
    age: Optional[str] = None
    physical_description: List[str] = Field(default_factory=list)
    occupation: Optional[str] = None
    relationships: List[str] = Field(default_factory=list)
    attributes: List[str] = Field(default_factory=list)
    knowledge: List[str] = Field(default_factory=list)
    locations: List[str] = Field(default_factory=list)
    status: Optional[str] = None
    history_events: List[str] = Field(default_factory=list)
    abilities: List[str] = Field(default_factory=list)
    evidence_quote: str = ""
    scene_id: Optional[int] = None


class SceneEntityExtractionResult(BaseModel):
    characters: List[ExtractedCharacterFact] = Field(default_factory=list)
    objects_props: List[str] = Field(default_factory=list)
    narrative_events: List[str] = Field(default_factory=list)


class RawAIContradictionItem(BaseModel):
    """Schema validated against Gemini structured JSON output."""

    category: str
    title: str
    description: str
    severity: SeverityLevel
    confidence: int = Field(..., ge=0, le=100)
    current_scene_id: int
    related_scene_id: Optional[int] = None
    supporting_evidence: str
    ai_explanation: str
    suggested_correction: str
    is_potential_only: bool = False


class RawAIAnalysisBatch(BaseModel):
    issues: List[RawAIContradictionItem] = Field(default_factory=list)
    notes: str = ""


class AnalysisRequest(BaseModel):
    top_k: int = Field(default=5, ge=1, le=20)
    include_character_extraction: bool = True
    categories: Optional[List[str]] = None
    background: bool = False


class AnalysisRunOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    project_id: int
    episode_id: Optional[int] = None
    scope: str
    status: str
    provider: str
    summary: str
    total_issues: int
    critical_count: int
    major_count: int
    minor_count: int
    info_count: int
    consistency_score: float
    error_message: Optional[str] = None
    created_at: datetime
    completed_at: Optional[datetime] = None


# ---------------------------------------------------------------------------
# Issues, Comments, Chat, Reports & Dashboard
# ---------------------------------------------------------------------------


class ReviewerCommentCreate(BaseModel):
    comment: str = Field(..., min_length=1, max_length=2000)


class ReviewerCommentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    issue_id: int
    comment: str
    created_at: datetime


class IssueStatusUpdate(BaseModel):
    review_status: ReviewStatus


class ContinuityIssueOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    issue_code: str
    project_id: int
    episode_id: int
    analysis_run_id: Optional[int] = None
    category: str
    title: str
    description: str
    severity: str
    confidence: int
    current_scene_id: int
    related_scene_id: Optional[int] = None
    current_reference: str = ""
    related_reference: str = ""
    supporting_evidence: str
    ai_explanation: str
    suggested_correction: str
    review_status: str
    created_at: datetime
    comments: List[ReviewerCommentOut] = Field(default_factory=list)


class ChatQueryRequest(BaseModel):
    project_id: int
    question: str = Field(..., min_length=2, max_length=2000)
    top_k: int = Field(default=6, ge=1, le=20)
    season_number: Optional[int] = None
    episode_number: Optional[int] = None


class ChatCitation(BaseModel):
    scene_id: int
    reference: str
    scene_heading: str
    relevance_score: float
    excerpt: str


class ChatQueryResponse(BaseModel):
    answer: str
    citations: List[ChatCitation] = Field(default_factory=list)
    provider: str
    grounded: bool = True


class ProjectReportOut(BaseModel):
    project: ProjectOut
    total_episodes: int
    total_scenes: int
    total_contradictions: int
    severity_breakdown: Dict[str, int]
    category_breakdown: Dict[str, int]
    consistency_score: float
    episodes: List[EpisodeOut]
    issues: List[ContinuityIssueOut]


class DashboardSummaryOut(BaseModel):
    total_projects: int
    total_episodes: int
    total_scenes: int
    total_contradictions: int
    critical_issues: int
    major_issues: int
    minor_issues: int
    informational_issues: int
    overall_consistency_score: float
    by_category: Dict[str, int]
    by_severity: Dict[str, int]
    episode_trends: List[Dict[str, Any]]
    recent_analyses: List[AnalysisRunOut]
