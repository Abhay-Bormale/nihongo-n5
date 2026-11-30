from collections import defaultdict
from datetime import datetime, timezone, timedelta, date
from sqlalchemy.orm import Session

from backend.app.adaptive.glicko2 import Rating, expected_score
from backend.app.adaptive.weakness import weakness, WeaknessConfig
from backend.app.db.models import (
    LessonProgress,
    Concept,
    Lesson,
    Item,
    Attempt,
    LearnerCategoryRating,
    ItemRating,
)
from backend.app.services.periods import close_periods, get_or_create_item_rating


def info_score(p: float) -> float:
    """info(p) = 1 for p in [0.6, 0.8], linear to 0 at 0.3 and 1.0."""
    if p < 0.3 or p > 1.0:
        return 0.0
    if 0.6 <= p <= 0.8:
        return 1.0
    if p < 0.6:
        return (p - 0.3) / 0.3
    return (1.0 - p) / 0.2


def select_chapter_items(
    db: Session,
    learner_id: int = 1,
    minutes: int = 10,
    today: date | None = None,
    now: datetime | None = None,
    rd_review_threshold: float = 200.0,
    review_bonus_weight: float = 0.25,
    weakness_cfg: WeaknessConfig = WeaknessConfig(),
) -> list[dict]:
    """Selects an optimal chapter of practice items using greedy adaptive algorithm."""
    if today is None:
        today = datetime.now(timezone.utc).date()
    if now is None:
        now = datetime.now(timezone.utc)

    # 1. Close past periods lazily
    close_periods(db, learner_id=learner_id, today=today)

    # 2. Get completed lessons
    completed_progress = (
        db.query(LessonProgress)
        .filter(
            LessonProgress.learner_id == learner_id,
            LessonProgress.completed.is_(True),
        )
        .all()
    )
    completed_lesson_ids = {lp.lesson_id for lp in completed_progress}

    # Map all concepts and lessons
    all_concepts = {c.id: c for c in db.query(Concept).all()}
    all_lessons = {l.id: l for l in db.query(Lesson).all()}

    # Check completed concept IDs
    completed_concept_ids = set()
    for l_id in completed_lesson_ids:
        lesson = all_lessons.get(l_id)
        if lesson:
            for cid in lesson.concept_ids:
                completed_concept_ids.add(cid)

    # Filter candidate items:
    # 1) item.lesson_id completed
    # 2) item concept prerequisites all in completed_concept_ids
    # 3) item not attempted in last 24h
    cutoff_24h = now - timedelta(hours=24)
    recent_attempt_item_ids = {
        a.item_id
        for a in db.query(Attempt)
        .filter(Attempt.learner_id == learner_id, Attempt.ts >= cutoff_24h)
        .all()
    }

    all_items = db.query(Item).all()
    candidate_items = []
    for it in all_items:
        if it.id in recent_attempt_item_ids:
            continue
        if it.lesson_id not in completed_lesson_ids:
            continue
        concept = all_concepts.get(it.concept_id)
        if concept:
            prereqs_met = all(prereq in completed_concept_ids for prereq in concept.prerequisites)
            if not prereqs_met:
                continue
        candidate_items.append(it)

    if not candidate_items:
        return []

    # Compute weakness per category for learner
    cat_ratings = {
        r.category: r
        for r in db.query(LearnerCategoryRating)
        .filter(LearnerCategoryRating.learner_id == learner_id)
        .all()
    }

    category_weakness = {}
    category_rating_map = {}

    for cat_name, cat_rec in cat_ratings.items():
        player_rat = Rating(cat_rec.r, cat_rec.rd, cat_rec.sigma)
        category_rating_map[cat_name] = player_rat

        # Days since last attempt in this category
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

        # Days since last error in this category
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
            rating=player_rat,
            target=1500.0,
            days_since_attempt=days_since_att,
            days_since_error=days_since_err,
            cfg=weakness_cfg,
        )
        category_weakness[cat_name] = w_val

    # Score each candidate item
    item_ratings = {rating.item_id: rating for rating in db.query(ItemRating)}
    scored_candidates = []
    for it in candidate_items:
        cat_name = it.primary_error_category
        cat_rat = category_rating_map.get(cat_name, Rating(1500.0, 350.0, 0.06))
        w_val = category_weakness.get(cat_name, 0.5)

        item_rat_rec = item_ratings.get(it.id)
        if item_rat_rec is None:
            item_rat_rec = get_or_create_item_rating(db, it.id)
        item_rat = Rating(item_rat_rec.r, item_rat_rec.rd, item_rat_rec.sigma)

        p = expected_score(cat_rat, item_rat)
        info = info_score(p)
        value = w_val * info

        # Review bonus when category RD > threshold
        if cat_rat.rd > rd_review_threshold:
            bonus = review_bonus_weight * min(1.0, (cat_rat.rd - rd_review_threshold) / (350.0 - rd_review_threshold))
            value += bonus

        scored_candidates.append((value, it))

    # Sort candidates by value descending
    scored_candidates.sort(key=lambda x: x[0], reverse=True)

    # Greedy Selection under constraints
    budget_seconds = minutes * 60
    selected_items: list[Item] = []
    used_templates = set()
    cat_counts = defaultdict(int)
    total_est = 0

    for score_val, it in scored_candidates:
        if len(selected_items) >= 12:
            break
        if it.template_id in used_templates:
            continue
        if cat_counts[it.primary_error_category] >= 4:
            continue
        if total_est + it.est_seconds > budget_seconds:
            continue

        selected_items.append(it)
        used_templates.add(it.template_id)
        cat_counts[it.primary_error_category] += 1
        total_est += it.est_seconds

    # If < 5 items selected, try to relax budget constraint if candidates available without violating hard uniqueness/category constraints
    if len(selected_items) < 5:
        for score_val, it in scored_candidates:
            if it in selected_items:
                continue
            if len(selected_items) >= 12:
                break
            if it.template_id in used_templates:
                continue
            if cat_counts[it.primary_error_category] >= 4:
                continue
            selected_items.append(it)
            used_templates.add(it.template_id)
            cat_counts[it.primary_error_category] += 1
            total_est += it.est_seconds
            if len(selected_items) >= 5:
                break

    # Format response without leaking answers
    sanitized = []
    for it in selected_items:
        clean_options = [{"id": opt["id"], "text": opt["text"]} for opt in it.options]
        sanitized.append(
            {
                "id": it.id,
                "lesson_id": it.lesson_id,
                "concept_id": it.concept_id,
                "primary_error_category": it.primary_error_category,
                "question_type": it.question_type,
                "prompt": it.prompt,
                "options": clean_options,
                "est_seconds": it.est_seconds,
                "template_id": it.template_id,
            }
        )

    return sanitized
