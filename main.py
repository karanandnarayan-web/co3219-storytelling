from fastapi import FastAPI, Depends, HTTPException, Header
from pydantic import BaseModel
from sqlalchemy.orm import Session
from sqlalchemy.exc import IntegrityError

from backend.agents.story_planner import StoryPlanner
from backend.agents.character_agent import CharacterAgent
from backend.agents.writer_agent import WriterAgent
from backend.agents.editor_agent import EditorAgent

from backend.services.story_crew import StoryCrew
from backend.database import Base, engine, get_db
from backend.models.story import Story, Job

from backend.services.story_storage import (
    create_story,
    get_story,
    update_story,
    get_latest_story,
    create_job,
    get_job,
    get_job_by_key,
    record_contribution,
    VersionConflict
)

app = FastAPI(title="Multi-Agent Story Generator")


@app.on_event("startup")
def create_tables():
    Base.metadata.create_all(bind=engine)


planner = StoryPlanner()
character_agent = CharacterAgent()
writer_agent = WriterAgent()
editor_agent = EditorAgent()
story_crew = StoryCrew()


class StoryRequest(BaseModel):
    idea: str


class EditRequest(BaseModel):
    story: str


class StoryUpdateRequest(BaseModel):
    base_version: int
    outline: str | None = None
    characters: str | None = None
    draft: str | None = None
    content: str | None = None
    status: str | None = None


def update_job_status(db, job_id, status, current_agent=None, error=None):
    job = db.query(Job).filter(Job.id == job_id).first()

    if job is not None:
        job.status = status
        job.current_agent = current_agent
        job.error = error
        db.commit()


def story_response(story, job):
    return {
        "story_id": story.id,
        "id": story.id,
        "version": story.current_version,
        "job_id": job.id,
        "idea": story.idea,
        "outline": story.outline,
        "characters": story.characters,
        "draft": story.draft,
        "story": story.content,
        "status": story.status,
        "job_status": job.status
    }


def existing_request_response(db, job):
    story = get_story(db, job.story_id)

    if story is None:
        raise HTTPException(
            status_code=404,
            detail="The story linked to this request could not be found."
        )

    if job.status == "complete":
        return story_response(story, job)

    return {
        "story_id": story.id,
        "job_id": job.id,
        "version": story.current_version,
        "status": story.status,
        "job_status": job.status,
        "current_agent": job.current_agent,
        "error": job.error,
        "duplicate_request": True
    }


@app.get("/")
def home():
    return {"message": "Multi-Agent Story Generator is running!"}


@app.get("/health")
def health():
    return {"status": "healthy"}


@app.post("/plan-story")
def plan_story(request: StoryRequest):
    return planner.create_outline(request.idea)


@app.post("/create-characters")
def create_characters(request: StoryRequest):
    return character_agent.create_characters(request.idea)


@app.post("/write-story")
def write_story(request: StoryRequest):
    characters = character_agent.create_characters(request.idea)
    return writer_agent.write_story(request.idea, characters)


@app.post("/edit-story")
def edit_story(request: EditRequest):
    return editor_agent.edit_story(request.story)


@app.post("/generate-story")
def generate_story(
    request: StoryRequest,
    db: Session = Depends(get_db),
    idempotency_key: str | None = Header(
        default=None,
        alias="Idempotency-Key",
        max_length=255
    )
):
    if idempotency_key:
        existing_job = get_job_by_key(db, idempotency_key)

        if existing_job is not None:
            return existing_request_response(db, existing_job)

    story = create_story(db, request.idea)

    try:
        job = create_job(
            db,
            story.id,
            idempotency_key=idempotency_key
        )
    except IntegrityError:
        db.rollback()

        if idempotency_key:
            existing_job = get_job_by_key(db, idempotency_key)

            if existing_job is not None:
                return existing_request_response(db, existing_job)

        raise HTTPException(
            status_code=409,
            detail="Could not create the job because of a database conflict."
        )

    target_version = story.current_version + 1

    def progress_callback(agent, status, duration_ms=None, result=None):
        if status == "running":
            update_job_status(
                db, job.id, "running", current_agent=agent
            )

        elif status == "complete":
            record_contribution(
                db,
                story.id,
                target_version,
                agent,
                duration_ms,
                result
            )

    try:
        result = story_crew.generate_story(
            request.idea,
            progress_callback=progress_callback
        )

        story = update_story(
            db,
            story.id,
            base_version=story.current_version,
            outline=result["outline"],
            characters=result["characters"],
            draft=result["draft"],
            content=result["story"],
            status="complete"
        )

        update_job_status(
            db, job.id, "complete", current_agent=None
        )

        db.refresh(job)
        return story_response(story, job)

    except Exception as error:
        db.rollback()

        update_job_status(
            db,
            job.id,
            "failed",
            current_agent=None,
            error=str(error)
        )

        current_story = get_story(db, story.id)

        if current_story is not None:
            update_story(
                db,
                story.id,
                base_version=current_story.current_version,
                status="failed"
            )

        raise HTTPException(
            status_code=500,
            detail=f"Story generation failed: {str(error)}"
        )


@app.post("/stories")
def save_story(
    request: StoryRequest,
    db: Session = Depends(get_db),
    idempotency_key: str | None = Header(
        default=None,
        alias="Idempotency-Key",
        max_length=255
    )
):
    if idempotency_key:
        existing_job = get_job_by_key(db, idempotency_key)

        if existing_job is not None:
            return existing_request_response(db, existing_job)

    story = create_story(db, request.idea)

    try:
        job = create_job(
            db,
            story.id,
            idempotency_key=idempotency_key
        )
    except IntegrityError:
        db.rollback()

        if idempotency_key:
            existing_job = get_job_by_key(db, idempotency_key)

            if existing_job is not None:
                return existing_request_response(db, existing_job)

        raise HTTPException(
            status_code=409,
            detail="Could not create the job because of a database conflict."
        )

    return {
        "story_id": story.id,
        "version": story.current_version,
        "job_id": job.id,
        "status": job.status
    }


@app.get("/stories/latest")
def latest_story(db: Session = Depends(get_db)):
    story = get_latest_story(db)

    if story is None:
        raise HTTPException(status_code=404, detail="No stories found")

    return {
        "story_id": story.id,
        "version": story.current_version,
        "idea": story.idea,
        "outline": story.outline,
        "characters": story.characters,
        "draft": story.draft,
        "content": story.content,
        "status": story.status
    }


@app.get("/stories/{story_id}")
def retrieve_story(
    story_id: int,
    db: Session = Depends(get_db)
):
    story = get_story(db, story_id)

    if story is None:
        raise HTTPException(status_code=404, detail="Story not found")

    return {
        "story_id": story.id,
        "id": story.id,
        "version": story.current_version,
        "idea": story.idea,
        "outline": story.outline,
        "characters": story.characters,
        "draft": story.draft,
        "content": story.content,
        "status": story.status
    }


@app.get("/jobs/{job_id}")
def retrieve_job(
    job_id: int,
    db: Session = Depends(get_db)
):
    job = get_job(db, job_id)

    if job is None:
        raise HTTPException(status_code=404, detail="Job not found")

    return {
        "job_id": job.id,
        "story_id": job.story_id,
        "status": job.status,
        "current_agent": job.current_agent,
        "error": job.error
    }


@app.put("/stories/{story_id}")
def modify_story(
    story_id: int,
    request: StoryUpdateRequest,
    db: Session = Depends(get_db)
):
    updates = request.model_dump(
        exclude={"base_version"},
        exclude_unset=True
    )

    try:
        story = update_story(
            db,
            story_id,
            base_version=request.base_version,
            **updates
        )

    except VersionConflict as error:
        raise HTTPException(status_code=409, detail=str(error))

    if story is None:
        raise HTTPException(status_code=404, detail="Story not found")

    return {
        "story_id": story.id,
        "version": story.current_version,
        "idea": story.idea,
        "outline": story.outline,
        "characters": story.characters,
        "draft": story.draft,
        "content": story.content,
        "status": story.status
    }
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles


@app.get("/ui")
def frontend():
    return FileResponse("fronten/index.html")
