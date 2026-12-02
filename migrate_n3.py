
from sqlalchemy import text
from backend.database import Base, engine

# Import all models so SQLAlchemy knows about all four tables.
from backend.models.story import (
    Story,
    StoryVersion,
    AgentContribution,
    Job
)

# Create the three new tables.
Base.metadata.create_all(bind=engine)

# Add the version pointer to the existing stories table.
with engine.begin() as connection:
    connection.execute(text("""
        ALTER TABLE stories
        ADD COLUMN IF NOT EXISTS current_version
        INTEGER NOT NULL DEFAULT 1
    """))

print("N3 database migration completed.")
