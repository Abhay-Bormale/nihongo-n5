from collections import defaultdict
from datetime import date, datetime, timezone
from sqlalchemy.orm import Session

from backend.app.adaptive.glicko2 import Rating, idle, update
from backend.app.curriculum.concepts import ErrorCategory
from backend.app.db.models import (
    Learner,
    LearnerCategoryRating,
    ItemRating,
    Attempt,
    Item,
)


def get_or_create_learner(db: Session, learner_id: int = 1) -> Learner:
    learner = db.query(Learner).filter(Learner.id == learner_id).first()
    if not learner:
        learner = Learner(id=learner_id, created_at=datetime.now(timezone.utc))
        db.add(learner)
        db.flush()

    # Ensure all error categories exist for this learner
    for cat in ErrorCategory:
        cat_val = cat.value
        rating_rec = (
            db.query(LearnerCategoryRating)
            .filter(
                LearnerCategoryRating.learner_id == learner.id,
                LearnerCategoryRating.category == cat_val,
            )
            .first()
        )
        if not rating_rec:
            rating_rec = LearnerCategoryRating(
                learner_id=learner.id,
                category=cat_val,
                r=1500.0,
                rd=350.0,
                sigma=0.06,
                last_period_date=None,
            )
            db.add(rating_rec)
    db.commit()
    db.refresh(learner)
    return learner


def get_or_create_item_rating(db: Session, item_id: str) -> ItemRating:
    rating_rec = db.query(ItemRating).filter(ItemRating.item_id == item_id).first()
    if not rating_rec:
        rating_rec = ItemRating(
            item_id=item_id,
            r=1500.0,
            rd=350.0,
            sigma=0.06,
            last_period_date=None,
        )
        db.add(rating_rec)
        db.flush()
    return rating_rec


def close_periods(db: Session, learner_id: int = 1, today: date | None = None) -> None:
    """Closes all past periods (calendar days < today) with pending attempts.
    Updates learner ratings per category once per day and touched items once per day.
    Applies idle for gap days.
    """
    if today is None:
        today = datetime.now(timezone.utc).date()

    get_or_create_learner(db, learner_id)

    # Find pending attempts from days strictly before today
    pending_attempts = (
        db.query(Attempt)
        .filter(
            Attempt.learner_id == learner_id,
            Attempt.processed.is_(False),
            Attempt.date < today,
        )
        .order_by(Attempt.date.asc(), Attempt.ts.asc())
        .all()
    )

    if not pending_attempts:
        return

    # Distinct past dates in ascending order
    past_dates = sorted(list({a.date for a in pending_attempts}))

    # Cache items
    item_map = {it.id: it for it in db.query(Item).all()}

    for day_date in past_dates:
        day_attempts = [a for a in pending_attempts if a.date == day_date]
        if not day_attempts:
            continue

        # Group attempts by category for this day
        cat_attempts = defaultdict(list)
        for a in day_attempts:
            cat = a.error_category
            if not cat:
                item = item_map.get(a.item_id)
                cat = item.primary_error_category if item else ErrorCategory.PARTICLE.value
            cat_attempts[cat].append(a)

        # Map touched items for this day: item_id -> list of (player_rating, score_against_item)
        touched_items = defaultdict(list)

        # Process each category rating for the learner
        category_ratings = (
            db.query(LearnerCategoryRating)
            .filter(LearnerCategoryRating.learner_id == learner_id)
            .all()
        )

        for cat_rec in category_ratings:
            cat_val = cat_rec.category

            # 1. Apply idle for gap days before day_date
            if cat_rec.last_period_date is not None:
                gap = (day_date - cat_rec.last_period_date).days - 1
                if gap > 0:
                    idled = idle(
                        Rating(cat_rec.r, cat_rec.rd, cat_rec.sigma), periods=gap
                    )
                    cat_rec.r = idled.r
                    cat_rec.rd = idled.rd
                    cat_rec.sigma = idled.sigma

            # 2. Update with day's attempts or idle 1 period if no attempts
            attempts_for_cat = cat_attempts.get(cat_val, [])
            if attempts_for_cat:
                start_player_rating = Rating(cat_rec.r, cat_rec.rd, cat_rec.sigma)
                learner_results = []
                for att in attempts_for_cat:
                    score = 1.0 if att.correct else 0.0
                    item_rat = get_or_create_item_rating(db, att.item_id)
                    opp_rating = Rating(item_rat.r, item_rat.rd, item_rat.sigma)
                    learner_results.append((opp_rating, score))
                    # Item perspective: 1 - score against the learner's rating at start of day
                    touched_items[att.item_id].append((start_player_rating, 1.0 - score))

                new_cat_rating = update(start_player_rating, learner_results, tau=0.5)
                cat_rec.r = new_cat_rating.r
                cat_rec.rd = new_cat_rating.rd
                cat_rec.sigma = new_cat_rating.sigma
                cat_rec.last_period_date = day_date
            else:
                # If category had a last_period_date before day_date, it gets 1 idle period for day_date
                if cat_rec.last_period_date is not None and cat_rec.last_period_date < day_date:
                    idled = idle(Rating(cat_rec.r, cat_rec.rd, cat_rec.sigma), periods=1)
                    cat_rec.r = idled.r
                    cat_rec.rd = idled.rd
                    cat_rec.sigma = idled.sigma
                    cat_rec.last_period_date = day_date
                elif cat_rec.last_period_date is None:
                    cat_rec.last_period_date = day_date

        # Update touched items once for this day
        for item_id, item_results in touched_items.items():
            item_rat_rec = get_or_create_item_rating(db, item_id)
            current_item_rating = Rating(
                item_rat_rec.r, item_rat_rec.rd, item_rat_rec.sigma
            )
            updated_item_rating = update(current_item_rating, item_results, tau=0.5)
            item_rat_rec.r = updated_item_rating.r
            item_rat_rec.rd = updated_item_rating.rd
            item_rat_rec.sigma = updated_item_rating.sigma
            item_rat_rec.last_period_date = day_date

        # Mark all attempts for this day as processed
        for att in day_attempts:
            att.processed = True

    db.commit()
