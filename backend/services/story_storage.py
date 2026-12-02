from backend.models.story import (
    Story,
    StoryVersion,
    AgentContribution,
    Job
)


class VersionConflict(Exception):
    pass


def save_version(db, story):
    version = StoryVersion(
        story_id=story.id,
        version_number=story.current_version,
        outline=story.outline,
        characters=story.characters,
        draft=story.draft,
        content=story.content,
        status=story.status
    )
    db.add(version)


def create_story(db, idea):
    story = Story(
        idea=idea,
        status="in_progress",
        current_version=1
    )

    db.add(story)
    db.flush()

    save_version(db, story)

    db.commit()
    db.refresh(story)
    return story


def get_story(db, story_id):
    return db.query(Story).filter(Story.id == story_id).first()


def get_latest_story(db):
    return db.query(Story).order_by(Story.updated_at.desc()).first()


def update_story(db, story_id, base_version=None, **updates):
    story = (
        db.query(Story)
        .filter(Story.id == story_id)
        .with_for_update()
        .first()
    )

    if story is None:
        return None

    if base_version is not None and base_version != story.current_version:
        raise VersionConflict(
            f"Version conflict. Current version is {story.current_version}."
        )

    allowed_fields = [
        "outline",
        "characters",
        "draft",
        "content",
        "status"
    ]

    for field, value in updates.items():
        if field in allowed_fields:
            setattr(story, field, value)

    story.current_version += 1

    save_version(db, story)
    db.commit()
    db.refresh(story)

    return story


def create_job(db, story_id, idempotency_key=None):
    job = Job(
        story_id=story_id,
        status="pending",
        idempotency_key=idempotency_key
    )
    db.add(job)
    db.commit()
    db.refresh(job)
    return job


def get_job(db, job_id):
    return db.query(Job).filter(Job.id == job_id).first()


def get_job_by_key(db, idempotency_key):
    if not idempotency_key:
        return None

    return (
        db.query(Job)
        .filter(Job.idempotency_key == idempotency_key)
        .first()
    )


def record_contribution(
    db, story_id, version_number, agent, duration_ms, result
):
    contribution = AgentContribution(
        story_id=story_id,
        version_number=version_number,
        agent=agent,
        duration_ms=duration_ms,
        result=str(result)
    )
    db.add(contribution)
    db.commit()
    return contribution