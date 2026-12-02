from sqlalchemy import (
    Column, Integer, String, Text, DateTime,
    ForeignKey, UniqueConstraint
)
from sqlalchemy.sql import func
from backend.database import Base


class Story(Base):
    __tablename__ = "stories"

    id = Column(Integer, primary_key=True, index=True)
    idea = Column(Text, nullable=False)
    outline = Column(Text, nullable=True)
    characters = Column(Text, nullable=True)
    draft = Column(Text, nullable=True)
    content = Column(Text, nullable=True)
    status = Column(String, default="in_progress")
    current_version = Column(Integer, nullable=False, default=1)
    updated_at = Column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now()
    )


class StoryVersion(Base):
    __tablename__ = "story_versions"

    id = Column(Integer, primary_key=True)
    story_id = Column(Integer, ForeignKey("stories.id"), nullable=False)
    version_number = Column(Integer, nullable=False)
    outline = Column(Text, nullable=True)
    characters = Column(Text, nullable=True)
    draft = Column(Text, nullable=True)
    content = Column(Text, nullable=True)
    status = Column(String, nullable=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now())

    __table_args__ = (
        UniqueConstraint("story_id", "version_number"),
    )


class AgentContribution(Base):
    __tablename__ = "agent_contributions"

    id = Column(Integer, primary_key=True)
    story_id = Column(Integer, ForeignKey("stories.id"), nullable=False)
    version_number = Column(Integer, nullable=False)
    agent = Column(String, nullable=False)
    duration_ms = Column(Integer, nullable=True)
    result = Column(Text, nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())


class Job(Base):
    __tablename__ = "jobs"

    id = Column(Integer, primary_key=True)
    story_id = Column(Integer, ForeignKey("stories.id"), nullable=False)
    idempotency_key = Column(
        String(255),
        nullable=True,
        unique=True,
        index=True
    )
    status = Column(String, default="pending", nullable=False)
    current_agent = Column(String, nullable=True)
    error = Column(Text, nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now()
    )