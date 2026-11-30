from datetime import datetime, timezone
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from backend.app.adaptive.glicko2 import Rating
from backend.app.adaptive.weakness import weakness, WeaknessConfig
from backend.app.db.session import get_db
from backend.app.db.models import (
    LearnerCategoryRating,
    LessonProgress,
    Lesson,
    Attempt,
    Item,
)
from backend.app.services.periods import close_periods, get_or_create_learner
from backend.app.routers.auth import current_learner_id

router = APIRouter(prefix="/profile", tags=["profile"])


@router.get("")
def get_profile(learner_id: int = Depends(current_learner_id), db: Session = Depends(get_db)):
    today = datetime.now(timezone.utc).date()
    get_or_create_learner(db, learner_id=learner_id)
    close_periods(db, learner_id=learner_id, today=today)

    cat_ratings = (
        db.query(LearnerCategoryRating)
        .filter(LearnerCategoryRating.learner_id == learner_id)
        .all()
    )

    all_attempts = (
        db.query(Attempt)
        .filter(Attempt.learner_id == learner_id)
        .all()
    )
    items_map = {it.id: it for it in db.query(Item).all()}

    categories_data = {}
    for cr in cat_ratings:
        cat_name = cr.category

        # Attempts for this category
        cat_attempts = [
            a for a in all_attempts
            if (a.error_category == cat_name)
            or (a.error_category is None and items_map.get(a.item_id) and items_map[a.item_id].primary_error_category == cat_name)
        ]
        total_att = len(cat_attempts)
        correct_att = sum(1 for a in cat_attempts if a.correct)
        accuracy = (correct_att / total_att) if total_att > 0 else 0.0

        last_att = (
            db.query(Attempt)
            .filter(
                Attempt.learner_id == learner_id,
                (Attempt.error_category == cat_name) | (Attempt.error_category.is_(None)),
            )
            .order_by(Attempt.date.desc(), Attempt.ts.desc())
            .first()
        )
        days_since_att = (today - last_att.date).days if last_att and last_att.date <= today else 0

        last_err = (
            db.query(Attempt)
            .filter(
                Attempt.learner_id == learner_id,
                Attempt.correct.is_(False),
                Attempt.error_category == cat_name,
            )
            .order_by(Attempt.date.desc(), Attempt.ts.desc())
            .first()
        )
        days_since_err = (today - last_err.date).days if last_err and last_err.date <= today else None

        w_val = weakness(
            Rating(cr.r, cr.rd, cr.sigma),
            target=1500.0,
            days_since_attempt=days_since_att,
            days_since_error=days_since_err,
            cfg=WeaknessConfig(),
        )

        categories_data[cat_name] = {
            "category": cat_name,
            "rating": round(cr.r, 1),
            "rd": round(cr.rd, 1),
            "sigma": round(cr.sigma, 4),
            "weakness": round(w_val, 3),
            "accuracy": round(accuracy * 100, 1),
            "total_attempts": total_att,
            "correct_attempts": correct_att,
            "last_period_date": str(cr.last_period_date) if cr.last_period_date else None,
        }

    # Completed lessons
    completed_lp = (
        db.query(LessonProgress)
        .filter(LessonProgress.learner_id == learner_id, LessonProgress.completed.is_(True))
        .all()
    )
    completed_ids = {lp.lesson_id for lp in completed_lp}
    completed_lessons = (
        db.query(Lesson)
        .filter(Lesson.id.in_(completed_ids))
        .order_by(Lesson.order.asc())
        .all()
    ) if completed_ids else []

    all_lessons = db.query(Lesson).order_by(Lesson.order.asc()).all()

    total_all_attempts = len(all_attempts)
    total_all_correct = sum(1 for a in all_attempts if a.correct)
    global_accuracy = (total_all_correct / total_all_attempts * 100) if total_all_attempts > 0 else 0.0

    return {
        "learner_id": learner_id,
        "categories": categories_data,
        "completed_lessons": [
            {"id": l.id, "title": l.title, "order": l.order} for l in completed_lessons
        ],
        "completed_lessons_count": len(completed_lessons),
        "total_lessons_count": len(all_lessons),
        "total_attempts": total_all_attempts,
        "total_correct": total_all_correct,
        "global_accuracy": round(global_accuracy, 1),
    }
