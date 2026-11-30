from datetime import datetime, timezone, date
from fastapi import HTTPException
from sqlalchemy.orm import Session

from backend.app.db.models import Item, Concept, Attempt
from backend.app.services.periods import close_periods, get_or_create_learner


def process_attempt(
    db: Session,
    item_id: str,
    option_id: str,
    learner_id: int = 1,
    today: date | None = None,
    now: datetime | None = None,
) -> dict:
    if today is None:
        today = datetime.now(timezone.utc).date()
    if now is None:
        now = datetime.now(timezone.utc)

    # 1. Ensure learner exists and close past periods
    get_or_create_learner(db, learner_id=learner_id)
    close_periods(db, learner_id=learner_id, today=today)

    # 2. Fetch item
    item = db.query(Item).filter(Item.id == item_id).first()
    if not item:
        raise HTTPException(status_code=404, detail=f"Item '{item_id}' not found.")

    # 3. Concept name
    concept = db.query(Concept).filter(Concept.id == item.concept_id).first()
    concept_name = concept.name if concept else item.concept_id

    # 4. Check correctness & classify error deterministically
    is_correct = (option_id == item.correct_option_id)
    why_wrong = None
    error_category = None

    if is_correct:
        error_category = None
        why_wrong = None
    else:
        # Find matching option
        matched_opt = None
        for opt in item.options:
            if opt.get("id") == option_id:
                matched_opt = opt
                break
        if matched_opt:
            why_wrong = matched_opt.get("why_wrong")
            error_category = matched_opt.get("error_category") or item.primary_error_category
        else:
            why_wrong = "Incorrect option selected."
            error_category = item.primary_error_category

    # 5. Record attempt
    attempt = Attempt(
        learner_id=learner_id,
        item_id=item_id,
        option_id=option_id,
        correct=is_correct,
        error_category=error_category,
        ts=now,
        date=today,
        processed=False,
    )
    db.add(attempt)
    db.commit()

    return {
        "correct": is_correct,
        "correct_option_id": item.correct_option_id,
        "explanation": item.explanation,
        "why_wrong": why_wrong,
        "error_category": error_category,
        "concept_name": concept_name,
    }
