"""SQLAlchemy ORM models for projects, scripts, scenes, characters, and continuity issues."""

from datetime import datetime, timezone
from typing import List, Optional

from sqlalchemy import (
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from backend.database.db import Base


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class Project(Base):
    __tablename__ = "projects"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    name: Mapped[str] = mapped_column(String(200), nullable=False, index=True)
    description: Mapped[str] = mapped_column(Text, default="", nullable=False)
    genre: Mapped[str] = mapped_column(String(100), default="Drama", nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    episodes: Mapped[List["Episode"]] = relationship(
        "Episode", back_populates="project", cascade="all, delete-orphan"
    )
    characters: Mapped[List["Character"]] = relationship(
        "Character", back_populates="project", cascade="all, delete-orphan"
    )
    issues: Mapped[List["ContinuityIssue"]] = relationship(
        "ContinuityIssue", back_populates="project", cascade="all, delete-orphan"
    )
    analysis_runs: Mapped[List["AnalysisRun"]] = relationship(
        "AnalysisRun", back_populates="project", cascade="all, delete-orphan"
    )


class Episode(Base):
    __tablename__ = "episodes"
    __table_args__ = (
        UniqueConstraint("project_id", "season_number", "episode_number", name="uq_project_season_episode"),
        Index("ix_episodes_project_season_ep", "project_id", "season_number", "episode_number"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    project_id: Mapped[int] = mapped_column(ForeignKey("projects.id", ondelete="CASCADE"), nullable=False, index=True)
    season_number: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    episode_number: Mapped[int] = mapped_column(Integer, nullable=False)
    title: Mapped[str] = mapped_column(String(250), nullable=False)
    uploaded_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    project: Mapped["Project"] = relationship("Project", back_populates="episodes")
    scripts: Mapped[List["Script"]] = relationship(
        "Script", back_populates="episode", cascade="all, delete-orphan"
    )
    issues: Mapped[List["ContinuityIssue"]] = relationship(
        "ContinuityIssue", back_populates="episode", cascade="all, delete-orphan"
    )


class Script(Base):
    __tablename__ = "scripts"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    episode_id: Mapped[int] = mapped_column(ForeignKey("episodes.id", ondelete="CASCADE"), nullable=False, index=True)
    filename: Mapped[str] = mapped_column(String(255), nullable=False)
    file_type: Mapped[str] = mapped_column(String(20), nullable=False)
    file_path: Mapped[str] = mapped_column(String(500), nullable=False)
    processing_status: Mapped[str] = mapped_column(String(50), default="pending", nullable=False, index=True)
    error_message: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    page_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    episode: Mapped["Episode"] = relationship("Episode", back_populates="scripts")
    scenes: Mapped[List["Scene"]] = relationship(
        "Scene", back_populates="script", cascade="all, delete-orphan"
    )


class Scene(Base):
    __tablename__ = "scenes"
    __table_args__ = (
        Index("ix_scenes_project_ep_num", "project_id", "season_number", "episode_number", "scene_number"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    script_id: Mapped[int] = mapped_column(ForeignKey("scripts.id", ondelete="CASCADE"), nullable=False, index=True)
    project_id: Mapped[int] = mapped_column(ForeignKey("projects.id", ondelete="CASCADE"), nullable=False, index=True)
    season_number: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    episode_number: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    scene_number: Mapped[int] = mapped_column(Integer, nullable=False)
    scene_heading: Mapped[str] = mapped_column(String(300), nullable=False)
    location: Mapped[str] = mapped_column(String(200), default="UNKNOWN", nullable=False, index=True)
    int_ext: Mapped[str] = mapped_column(String(20), default="UNKNOWN", nullable=False)
    time_of_day: Mapped[str] = mapped_column(String(60), default="UNKNOWN", nullable=False)
    scene_text: Mapped[str] = mapped_column(Text, nullable=False)
    dialogue_text: Mapped[str] = mapped_column(Text, default="", nullable=False)
    description_text: Mapped[str] = mapped_column(Text, default="", nullable=False)
    characters_json: Mapped[str] = mapped_column(Text, default="[]", nullable=False)
    objects_json: Mapped[str] = mapped_column(Text, default="[]", nullable=False)
    metadata_json: Mapped[str] = mapped_column(Text, default="{}", nullable=False)
    page_number: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)

    script: Mapped["Script"] = relationship("Script", back_populates="scenes")
    scene_characters: Mapped[List["SceneCharacter"]] = relationship(
        "SceneCharacter", back_populates="scene", cascade="all, delete-orphan"
    )


class Character(Base):
    __tablename__ = "characters"
    __table_args__ = (
        UniqueConstraint("project_id", "character_name", name="uq_project_character_name"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    project_id: Mapped[int] = mapped_column(ForeignKey("projects.id", ondelete="CASCADE"), nullable=False, index=True)
    character_name: Mapped[str] = mapped_column(String(150), nullable=False, index=True)
    character_profile: Mapped[str] = mapped_column(Text, default="{}", nullable=False)
    evidence_json: Mapped[str] = mapped_column(Text, default="[]", nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)

    project: Mapped["Project"] = relationship("Project", back_populates="characters")
    scene_links: Mapped[List["SceneCharacter"]] = relationship(
        "SceneCharacter", back_populates="character", cascade="all, delete-orphan"
    )


class SceneCharacter(Base):
    __tablename__ = "scene_characters"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    scene_id: Mapped[int] = mapped_column(ForeignKey("scenes.id", ondelete="CASCADE"), nullable=False, index=True)
    character_id: Mapped[int] = mapped_column(ForeignKey("characters.id", ondelete="CASCADE"), nullable=False, index=True)
    character_context: Mapped[str] = mapped_column(Text, default="", nullable=False)

    scene: Mapped["Scene"] = relationship("Scene", back_populates="scene_characters")
    character: Mapped["Character"] = relationship("Character", back_populates="scene_links")


class AnalysisRun(Base):
    __tablename__ = "analysis_runs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    project_id: Mapped[int] = mapped_column(ForeignKey("projects.id", ondelete="CASCADE"), nullable=False, index=True)
    episode_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("episodes.id", ondelete="SET NULL"), nullable=True, index=True
    )
    scope: Mapped[str] = mapped_column(String(50), default="episode", nullable=False)
    status: Mapped[str] = mapped_column(String(50), default="pending", nullable=False, index=True)
    provider: Mapped[str] = mapped_column(String(100), default="gemini-2.5-flash", nullable=False)
    summary: Mapped[str] = mapped_column(Text, default="", nullable=False)
    total_issues: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    critical_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    major_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    minor_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    info_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    consistency_score: Mapped[float] = mapped_column(Float, default=100.0, nullable=False)
    error_message: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    completed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)

    project: Mapped["Project"] = relationship("Project", back_populates="analysis_runs")
    issues: Mapped[List["ContinuityIssue"]] = relationship(
        "ContinuityIssue", back_populates="analysis_run"
    )


class ContinuityIssue(Base):
    __tablename__ = "continuity_issues"
    __table_args__ = (
        Index("ix_issues_project_severity_cat", "project_id", "severity", "category"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    issue_code: Mapped[str] = mapped_column(String(30), nullable=False, index=True)
    project_id: Mapped[int] = mapped_column(ForeignKey("projects.id", ondelete="CASCADE"), nullable=False, index=True)
    episode_id: Mapped[int] = mapped_column(ForeignKey("episodes.id", ondelete="CASCADE"), nullable=False, index=True)
    analysis_run_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("analysis_runs.id", ondelete="SET NULL"), nullable=True, index=True
    )
    category: Mapped[str] = mapped_column(String(100), nullable=False, index=True)
    title: Mapped[str] = mapped_column(String(300), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    severity: Mapped[str] = mapped_column(String(30), nullable=False, index=True)
    confidence: Mapped[int] = mapped_column(Integer, default=50, nullable=False)
    current_scene_id: Mapped[int] = mapped_column(ForeignKey("scenes.id", ondelete="CASCADE"), nullable=False, index=True)
    related_scene_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("scenes.id", ondelete="SET NULL"), nullable=True, index=True
    )
    supporting_evidence: Mapped[str] = mapped_column(Text, default="", nullable=False)
    ai_explanation: Mapped[str] = mapped_column(Text, default="", nullable=False)
    suggested_correction: Mapped[str] = mapped_column(Text, default="", nullable=False)
    review_status: Mapped[str] = mapped_column(String(40), default="open", nullable=False, index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    project: Mapped["Project"] = relationship("Project", back_populates="issues")
    episode: Mapped["Episode"] = relationship("Episode", back_populates="issues")
    analysis_run: Mapped[Optional["AnalysisRun"]] = relationship("AnalysisRun", back_populates="issues")
    comments: Mapped[List["ReviewerComment"]] = relationship(
        "ReviewerComment", back_populates="issue", cascade="all, delete-orphan"
    )


class ReviewerComment(Base):
    __tablename__ = "reviewer_comments"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    issue_id: Mapped[int] = mapped_column(ForeignKey("continuity_issues.id", ondelete="CASCADE"), nullable=False, index=True)
    comment: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    issue: Mapped["ContinuityIssue"] = relationship("ContinuityIssue", back_populates="comments")
