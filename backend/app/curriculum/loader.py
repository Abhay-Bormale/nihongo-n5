import json
from pathlib import Path
from sqlalchemy.orm import Session
from backend.app.db.session import engine, Base
from backend.app.db.models import Concept, Lesson, Item, ItemRating
from backend.app.curriculum.drills import load_practice_drills

CURRICULUM_DIR = Path(__file__).parent


def load_seed_data(
    concepts_path: Path | str | None = None,
    lessons_path: Path | str | None = None,
    items_path: Path | str | None = None,
) -> tuple[list[dict], list[dict], list[dict]]:
    concepts_file = Path(concepts_path) if concepts_path else CURRICULUM_DIR / "seed_concepts.json"
    lessons_file = Path(lessons_path) if lessons_path else CURRICULUM_DIR / "seed_lessons.json"
    items_file = Path(items_path) if items_path else CURRICULUM_DIR / "seed_items.json"

    with open(concepts_file, "r", encoding="utf-8") as f:
        concepts = json.load(f)

    with open(lessons_file, "r", encoding="utf-8") as f:
        lessons = json.load(f)

    with open(items_file, "r", encoding="utf-8") as f:
        items = json.load(f)

    if concepts_path is None and lessons_path is None and items_path is None:
        items.extend(load_practice_drills(lessons, concepts))

    # Validate N5 strictly: reject jlpt_level != 5
    for c in concepts:
        lvl = c.get("jlpt_level", 5)
        if lvl != 5:
            raise ValueError(f"Concept {c.get('id')} has invalid JLPT level {lvl}. Only N5 (level=5) is supported.")

    for it in items:
        lvl = it.get("jlpt_level", 5)
        if lvl != 5:
            raise ValueError(f"Item {it.get('id')} has invalid JLPT level {lvl}. Only N5 (level=5) is supported.")

    return concepts, lessons, items


def init_database(db: Session | None = None) -> None:
    Base.metadata.create_all(bind=engine)
    if db is None:
        return

    concepts, lessons, items = load_seed_data()

    # Seed concepts
    for c_data in concepts:
        existing = db.query(Concept).filter(Concept.id == c_data["id"]).first()
        if not existing:
            concept = Concept(
                id=c_data["id"],
                name=c_data["name"],
                domain=c_data.get("domain", "grammar"),
                jlpt_level=c_data.get("jlpt_level", 5),
                prerequisites=c_data.get("prerequisites", []),
                error_categories=c_data.get("error_categories", []),
            )
            db.add(concept)

    # Seed lessons
    for l_data in lessons:
        existing = db.query(Lesson).filter(Lesson.id == l_data["id"]).first()
        if not existing:
            lesson = Lesson(
                id=l_data["id"],
                title=l_data["title"],
                content=l_data["content"],
                examples=l_data.get("examples", []),
                concept_ids=l_data.get("concept_ids", []),
                order=l_data.get("order", 0),
            )
            db.add(lesson)

    # Seed new items and their ratings while keeping saved ratings for existing items.
    existing_item_ids = {item_id for (item_id,) in db.query(Item.id)}
    existing_rating_ids = {item_id for (item_id,) in db.query(ItemRating.item_id)}
    for i_data in items:
        if i_data["id"] not in existing_item_ids:
            item = Item(
                id=i_data["id"],
                lesson_id=i_data["lesson_id"],
                concept_id=i_data["concept_id"],
                primary_error_category=i_data["primary_error_category"],
                question_type=i_data.get("question_type", "mcq"),
                prompt=i_data["prompt"],
                options=i_data["options"],
                correct_option_id=i_data["correct_option_id"],
                explanation=i_data["explanation"],
                est_seconds=i_data.get("est_seconds", 30),
                template_id=i_data["template_id"],
            )
            db.add(item)

        if i_data["id"] not in existing_rating_ids:
            item_rating = ItemRating(
                item_id=i_data["id"],
                r=1500.0,
                rd=350.0,
                sigma=0.06,
                last_period_date=None,
            )
            db.add(item_rating)

    db.commit()
