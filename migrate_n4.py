from sqlalchemy import text
from backend.database import engine

with engine.begin() as connection:
    connection.execute(text("""
        ALTER TABLE jobs
        ADD COLUMN IF NOT EXISTS idempotency_key VARCHAR(255)
    """))

    connection.execute(text("""
        CREATE UNIQUE INDEX IF NOT EXISTS ix_jobs_idempotency_key
        ON jobs (idempotency_key)
    """))

print("N4 idempotency migration completed.")