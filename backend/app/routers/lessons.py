from datetime import datetime, timezone
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from backend.app.db.session import get_db
from backend.app.db.models import Lesson, Concept, LessonProgress
from backend.app.services.periods import get_or_create_learner
from backend.app.routers.auth import current_learner_id

router = APIRouter(prefix="/lessons", tags=["lessons"])


def completed_concepts(db: Session, learner_id: int, lessons: list[Lesson]) -> set[str]:
    completed_progress = (
        db.query(LessonProgress)
        .filter(
            LessonProgress.learner_id == learner_id,
            LessonProgress.completed.is_(True),
        )
        .all()
    )
    completed_lesson_ids = {lp.lesson_id for lp in completed_progress}

    return {
        concept_id
        for lesson in lessons if lesson.id in completed_lesson_ids
        for concept_id in lesson.concept_ids
    }


def lesson_has_missing_prerequisites(lesson: Lesson, concepts: dict[str, Concept], completed_ids: set[str]) -> bool:
    allowed = completed_ids.union(lesson.concept_ids)
    return any(
        not allowed.issuperset(concepts[concept_id].prerequisites)
        for concept_id in lesson.concept_ids if concept_id in concepts
    )


def is_lesson_locked(db: Session, lesson: Lesson, learner_id: int) -> bool:
    concepts = {concept.id: concept for concept in db.query(Concept).all()}
    completed = completed_concepts(db, learner_id, db.query(Lesson).all())
    return lesson_has_missing_prerequisites(lesson, concepts, completed)


@router.get("")
def list_lessons(learner_id: int = Depends(current_learner_id), db: Session = Depends(get_db)):
    get_or_create_learner(db, learner_id=learner_id)
    lessons = db.query(Lesson).order_by(Lesson.order.asc()).all()
    concepts = {concept.id: concept for concept in db.query(Concept).all()}
    completed_concept_ids = completed_concepts(db, learner_id, lessons)

    progress_map = {
        lp.lesson_id: lp.completed
        for lp in db.query(LessonProgress).filter(LessonProgress.learner_id == learner_id).all()
    }

    result = []
    for l in lessons:
        completed = progress_map.get(l.id, False)
        locked = lesson_has_missing_prerequisites(l, concepts, completed_concept_ids)
        result.append(
            {
                "id": l.id,
                "title": l.title,
                "concept_ids": l.concept_ids,
                "order": l.order,
                "completed": completed,
                "locked": locked,
            }
        )
    return result


@router.get("/{lesson_id}")
def get_lesson(lesson_id: str, learner_id: int = Depends(current_learner_id), db: Session = Depends(get_db)):
    get_or_create_learner(db, learner_id=learner_id)
    lesson = db.query(Lesson).filter(Lesson.id == lesson_id).first()
    if not lesson:
        raise HTTPException(status_code=404, detail=f"Lesson '{lesson_id}' not found.")

    progress = (
        db.query(LessonProgress)
        .filter(LessonProgress.learner_id == learner_id, LessonProgress.lesson_id == lesson_id)
        .first()
    )
    completed = progress.completed if progress else False
    locked = is_lesson_locked(db, lesson, learner_id)

    return {
        "id": lesson.id,
        "title": lesson.title,
        "content": lesson.content,
        "examples": lesson.examples,
        "concept_ids": lesson.concept_ids,
        "order": lesson.order,
        "completed": completed,
        "locked": locked,
    }


@router.post("/{lesson_id}/complete")
def complete_lesson(lesson_id: str, learner_id: int = Depends(current_learner_id), db: Session = Depends(get_db)):
    get_or_create_learner(db, learner_id=learner_id)
    lesson = db.query(Lesson).filter(Lesson.id == lesson_id).first()
    if not lesson:
        raise HTTPException(status_code=404, detail=f"Lesson '{lesson_id}' not found.")

    if is_lesson_locked(db, lesson, learner_id):
        raise HTTPException(
            status_code=409,
            detail="Cannot complete lesson: prerequisite concepts are not yet completed.",
        )

    progress = (
        db.query(LessonProgress)
        .filter(LessonProgress.learner_id == learner_id, LessonProgress.lesson_id == lesson_id)
        .first()
    )
    if not progress:
        progress = LessonProgress(
            learner_id=learner_id,
            lesson_id=lesson_id,
            completed=True,
            completed_at=datetime.now(timezone.utc),
        )
        db.add(progress)
    else:
        progress.completed = True
        progress.completed_at = datetime.now(timezone.utc)

    db.commit()
    return {"success": True, "lesson_id": lesson_id, "completed": True}
