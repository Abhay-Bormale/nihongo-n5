from enum import Enum
from typing import Literal
from pydantic import BaseModel


class ErrorCategory(str, Enum):
    PARTICLE = "particle"
    VERB_CONJUGATION = "verb_conjugation"
    VOCABULARY = "vocabulary"
    KANJI_READING = "kanji_reading"
    WORD_ORDER = "word_order"
    POLITENESS = "politeness"
    ADJECTIVE_CONJUGATION = "adjective_conjugation"
    QUANTITIES = "quantities"
    SENTENCE_PATTERNS = "sentence_patterns"


class GrammarConcept(BaseModel):
    id: str
    name: str
    domain: str                          # grammar | kanji | listening
    jlpt_level: Literal[5] = 5           # N4 is rejected at validation time
    prerequisites: list[str] = []
    error_categories: list[ErrorCategory] = []
N5_GRAMMAR_CONCEPTS = [
    GrammarConcept(
        id="particle_wa_ga",
        name="は / が",
        domain="grammar",
    )
]
