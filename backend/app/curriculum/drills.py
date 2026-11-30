from pathlib import Path

from backend.app.curriculum.concepts import ErrorCategory


DRILL_FILE = Path(__file__).with_name("practice_drills.txt")


def load_practice_drills(lessons: list[dict], concepts: list[dict]) -> list[dict]:
    """Expand each grammar rule and its sentence variants into the existing item format."""
    lessons_by_order = {lesson["order"]: lesson for lesson in lessons}
    concept_ids = {concept["id"] for concept in concepts}
    items = []
    template_ids = set()
    # Headers contain lesson order, rule ID, concept, category, four choices (correct first),
    # and the explanation. Keep published sentences in order so their item IDs stay stable.
    for section in DRILL_FILE.read_text(encoding="utf-8").strip().split("\n\n"):
        lines = section.splitlines()
        if len(lines) % 6:
            raise ValueError("Each drill header must have five sentence variants.")
        for start in range(0, len(lines), 6):
            order, rule, concept, category, answer, first, second, third, explanation = lines[start].split("|")
            lesson = lessons_by_order[int(order)]
            template_id = f"drill_{order}_{rule}"
            choices = [answer, first, second, third]
            if template_id in template_ids or concept not in concept_ids or concept not in lesson["concept_ids"]:
                raise ValueError(f"Invalid drill classification: {template_id}")
            if len(set(choices)) != 4 or not all(choices) or not explanation:
                raise ValueError(f"Invalid drill choices: {template_id}")
            ErrorCategory(category)
            template_ids.add(template_id)

            for number, prompt in enumerate(lines[start + 1:start + 6], start=1):
                if prompt.count("_____") != 1:
                    raise ValueError(f"Expected a single blank: {prompt}")
                offset = len(items) % len(choices)
                rotated = choices[offset:] + choices[:offset]
                options = [
                    {
                        "id": f"opt_{index}",
                        "text": choice,
                        "error_category": None if choice == answer else category,
                        "why_wrong": None if choice == answer else f"「{choice}」does not fit here. The correct form is 「{answer}」.",
                    }
                    for index, choice in enumerate(rotated, start=1)
                ]
                items.append({
                    "id": f"{template_id}_{number}",
                    "lesson_id": lesson["id"],
                    "concept_id": concept,
                    "primary_error_category": category,
                    "question_type": "mcq",
                    "prompt": prompt,
                    "options": options,
                    "correct_option_id": f"opt_{rotated.index(answer) + 1}",
                    "explanation": explanation,
                    "est_seconds": 30,
                    "template_id": template_id,
                })
    return items
